"""
CSV Expenditure Import Parsing, Normalization, Validation, and Export Helpers
TrustSetu360 × JANVISHWAS (Phase 9).

Design & Security Rules (API.md §6, DATABASE.md §2.10–2.11, SECURITY.md §5, DESIGN.md §6):
- Deterministic UTF-8 / UTF-8 BOM CSV parsing (CRLF & LF, quoted fields, escaped quotes,
  multiline quoted values).
- Logical source_row_number starts at 1 for the header row; data rows begin at 2.
- Strict exact Decimal monetary validation (no floats, no silent rounding, >0.00 INR,
  NUMERIC(18,2) max bound).
- Strict ISO-8601 YYYY-MM-DD date validation (no ambiguous locale date guessing).
- Organization-scoped grant/project UUID or unambiguous sanction_reference/name resolution
  in bulk queries (zero N+1 queries).
- Bounded validation_errors JSONB payload with explicit truncation reporting.
- Formula-injection protection when exporting error reports to CSV.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import get_settings
from trustsetu.models.finance import Grant, Project
from trustsetu.modules.accounting.calculations import parse_api_money

TEMPLATE_COLUMNS: tuple[str, ...] = (
    "grant_id",
    "project_id",
    "transaction_reference",
    "invoice_reference",
    "expense_date",
    "description",
    "category",
    "amount",
    "currency",
)

REQUIRED_COLUMNS: frozenset[str] = frozenset({
    "grant_id",
    "project_id",
    "transaction_reference",
    "expense_date",
    "description",
    "category",
    "amount",
    "currency",
})

OPTIONAL_COLUMNS: frozenset[str] = frozenset({"invoice_reference"})

FORBIDDEN_SECURITY_COLUMNS: frozenset[str] = frozenset({
    "id",
    "organization_id",
    "org_id",
    "created_by",
    "uploaded_by",
    "import_batch_id",
    "source_row_number",
    "supersedes_expenditure_id",
    "status",
})

COLUMN_ALIASES: dict[str, str] = {
    "grant_id": "grant_id",
    "grant_reference": "grant_id",
    "sanction_reference": "grant_id",
    "grant": "grant_id",
    "project_id": "project_id",
    "project_reference": "project_id",
    "project_name": "project_id",
    "project": "project_id",
    "transaction_reference": "transaction_reference",
    "txn_ref": "transaction_reference",
    "txn_reference": "transaction_reference",
    "transaction_ref": "transaction_reference",
    "invoice_reference": "invoice_reference",
    "invoice_ref": "invoice_reference",
    "invoice_no": "invoice_reference",
    "invoice_number": "invoice_reference",
    "expense_date": "expense_date",
    "date": "expense_date",
    "transaction_date": "expense_date",
    "description": "description",
    "narration": "description",
    "particulars": "description",
    "category": "category",
    "expense_category": "category",
    "budget_category": "category",
    "amount": "amount",
    "amount_inr": "amount",
    "inr_amount": "amount",
    "currency": "currency",
    "ccy": "currency",
}

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_WS_COLLAPSE_RE = re.compile(r"\s+")
_NUMERIC_18_2_MAX = Decimal("9999999999999999.99")
_FORMULA_PREFIX_CHARS = ("=", "+", "-", "@", "\t", "\r")


def normalize_header_token(raw: str) -> str:
    """Normalize a raw CSV column header for deterministic alias lookup."""
    cleaned = raw.strip().lstrip("\ufeff").lower()
    return re.sub(r"[\s\-]+", "_", cleaned)


def neutralize_csv_formula(value: Any) -> str:
    """
    Prevent spreadsheet formula execution (=, +, -, @, tab, CR) on CSV export.
    """
    text = "" if value is None else str(value)
    stripped = text.lstrip(" ")
    if text.startswith(_FORMULA_PREFIX_CHARS) or (stripped and stripped[0] in _FORMULA_PREFIX_CHARS):
        return f"'{text}"
    return text


def generate_template_csv_bytes() -> bytes:
    """Generate documented UTF-8 CSV header template with CRLF line endings."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(list(TEMPLATE_COLUMNS))
    return buf.getvalue().encode("utf-8")


@dataclass(frozen=True)
class ParsedCsvRow:
    source_row_number: int
    values: dict[str, str]  # keyed by canonical field name
    raw_extra_count: int = 0
    raw_missing_count: int = 0


@dataclass(frozen=True)
class CsvValidationErrorItem:
    row_number: int
    field: str
    code: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_number": self.row_number,
            "field": self.field,
            "code": self.code,
            "message": self.message,
        }


@dataclass(frozen=True)
class ParsedCsvDataset:
    raw_headers: list[str]
    column_mapping: dict[str, str]  # raw_header -> canonical_field
    mapped_columns: list[str]       # ordered canonical columns mapped from file
    rows: list[ParsedCsvRow]
    structural_errors: list[CsvValidationErrorItem]


@dataclass(frozen=True)
class ValidatedExpenditureCandidate:
    source_row_number: int
    grant_id: UUID
    project_id: UUID
    transaction_reference: str
    invoice_reference: str | None
    expense_date: date
    description: str
    category: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class CsvValidationReport:
    total_rows: int
    valid_rows: int
    invalid_rows: int
    total_error_count: int
    errors_truncated: bool
    errors: list[CsvValidationErrorItem]
    mapped_columns: list[str]
    candidates: list[ValidatedExpenditureCandidate]
    total_valid_amount: Decimal

    def to_validation_errors_jsonb(self) -> dict[str, Any]:
        return {
            "mapped_columns": self.mapped_columns,
            "total_error_count": self.total_error_count,
            "truncated": self.errors_truncated,
            "errors": [e.to_dict() for e in self.errors],
        }


def parse_csv_import_text(decoded_text: str) -> ParsedCsvDataset:
    """
    Parse UTF-8 CSV text deterministically without raising unhandled parser exceptions.

    Row numbering rule:
    - Header row = row_number 1.
    - Non-blank data records = sequential source_row_number starting at 2
      (consistent across CRLF/LF and multiline quoted fields).
    """
    settings = get_settings()
    max_rows = settings.MAX_CSV_IMPORT_ROWS
    max_field_len = settings.MAX_CSV_FIELD_LENGTH

    prev_limit = csv.field_size_limit()
    csv.field_size_limit(max(max_field_len * 4, 65536))
    structural_errors: list[CsvValidationErrorItem] = []

    try:
        stream = io.StringIO(decoded_text, newline="")
        reader = csv.reader(stream)
        try:
            raw_headers = next(reader, None)
        except csv.Error as exc:
            structural_errors.append(
                CsvValidationErrorItem(
                    row_number=1,
                    field="header",
                    code="MALFORMED_CSV",
                    message=f"Malformed CSV header: {exc}",
                )
            )
            return ParsedCsvDataset(
                raw_headers=[],
                column_mapping={},
                mapped_columns=[],
                rows=[],
                structural_errors=structural_errors,
            )

        if not raw_headers or all(not h.strip() for h in raw_headers):
            structural_errors.append(
                CsvValidationErrorItem(
                    row_number=1,
                    field="header",
                    code="MISSING_HEADER",
                    message="CSV header row is missing or blank.",
                )
            )
            return ParsedCsvDataset(
                raw_headers=[],
                column_mapping={},
                mapped_columns=[],
                rows=[],
                structural_errors=structural_errors,
            )

        column_mapping: dict[str, str] = {}
        seen_canonical: set[str] = set()
        index_to_canonical: list[str | None] = []
        mapped_columns: list[str] = []

        for raw_col in raw_headers:
            display_col = raw_col.strip()
            norm = normalize_header_token(raw_col)
            if not norm:
                structural_errors.append(
                    CsvValidationErrorItem(
                        row_number=1,
                        field="header",
                        code="BLANK_HEADER",
                        message="CSV header contains a blank column name.",
                    )
                )
                index_to_canonical.append(None)
                continue

            if norm in FORBIDDEN_SECURITY_COLUMNS:
                structural_errors.append(
                    CsvValidationErrorItem(
                        row_number=1,
                        field=display_col,
                        code="FORBIDDEN_COLUMN",
                        message=(
                            f"Column '{display_col}' cannot be supplied by CSV upload; "
                            "server-controlled attributes are set automatically."
                        ),
                    )
                )
                index_to_canonical.append(None)
                continue

            canonical = COLUMN_ALIASES.get(norm)
            if canonical is None:
                structural_errors.append(
                    CsvValidationErrorItem(
                        row_number=1,
                        field=display_col,
                        code="INVALID_COLUMN_MAPPING",
                        message=f"Unsupported CSV column '{display_col}'. Check the template columns.",
                    )
                )
                index_to_canonical.append(None)
                continue

            if canonical in seen_canonical:
                structural_errors.append(
                    CsvValidationErrorItem(
                        row_number=1,
                        field=display_col,
                        code="DUPLICATE_HEADER",
                        message=f"Duplicate header mapping to '{canonical}' ('{display_col}').",
                    )
                )
                index_to_canonical.append(None)
                continue

            seen_canonical.add(canonical)
            column_mapping[display_col] = canonical
            mapped_columns.append(canonical)
            index_to_canonical.append(canonical)

        for req_col in sorted(REQUIRED_COLUMNS):
            if req_col not in seen_canonical:
                structural_errors.append(
                    CsvValidationErrorItem(
                        row_number=1,
                        field=req_col,
                        code="MISSING_REQUIRED_COLUMN",
                        message=f"Required column '{req_col}' is missing from the CSV header.",
                    )
                )

        rows: list[ParsedCsvRow] = []
        row_num = 1
        expected_len = len(raw_headers)

        while True:
            try:
                raw_row = next(reader)
            except StopIteration:
                break
            except csv.Error as exc:
                structural_errors.append(
                    CsvValidationErrorItem(
                        row_number=row_num + 1,
                        field="row",
                        code="MALFORMED_CSV",
                        message=f"Malformed CSV syntax near row {row_num + 1}: {exc}",
                    )
                )
                break

            # Ignore completely empty lines
            if not raw_row or all(not cell.strip() for cell in raw_row):
                continue

            row_num += 1
            if len(rows) >= max_rows:
                structural_errors.append(
                    CsvValidationErrorItem(
                        row_number=row_num,
                        field="file",
                        code="ROW_LIMIT_EXCEEDED",
                        message=f"CSV exceeds the configured limit of {max_rows} data rows.",
                    )
                )
                break

            extra_cnt = max(0, len(raw_row) - expected_len)
            missing_cnt = max(0, expected_len - len(raw_row))
            values: dict[str, str] = {}
            for idx, canonical in enumerate(index_to_canonical):
                if canonical is None:
                    continue
                values[canonical] = raw_row[idx] if idx < len(raw_row) else ""

            rows.append(
                ParsedCsvRow(
                    source_row_number=row_num,
                    values=values,
                    raw_extra_count=extra_cnt,
                    raw_missing_count=missing_cnt,
                )
            )

        if not rows and not any(e.code == "EMPTY_DATASET" for e in structural_errors):
            structural_errors.append(
                CsvValidationErrorItem(
                    row_number=1,
                    field="file",
                    code="EMPTY_DATASET",
                    message="CSV contains headers but zero expenditure data rows.",
                )
            )

        return ParsedCsvDataset(
            raw_headers=[h.strip() for h in raw_headers],
            column_mapping=column_mapping,
            mapped_columns=mapped_columns,
            rows=rows,
            structural_errors=structural_errors,
        )
    finally:
        csv.field_size_limit(prev_limit)


class _ReferenceResolver:
    """Organization-scoped batch lookup for grants and projects (zero N+1 queries)."""

    def __init__(self, grants: list[Grant], projects: list[Project]) -> None:
        self.grant_by_id: dict[UUID, Grant] = {g.id: g for g in grants}
        self.project_by_id: dict[UUID, Project] = {p.id: p for p in projects}

        self.grant_by_sanction: dict[str, list[Grant]] = {}
        self.grant_by_name: dict[str, list[Grant]] = {}
        for g in grants:
            if g.sanction_reference and g.sanction_reference.strip():
                key = g.sanction_reference.strip().lower()
                self.grant_by_sanction.setdefault(key, []).append(g)
            name_key = _WS_COLLAPSE_RE.sub(" ", g.grant_name.strip()).lower()
            self.grant_by_name.setdefault(name_key, []).append(g)

        self.project_by_name: dict[str, list[Project]] = {}
        for p in projects:
            name_key = _WS_COLLAPSE_RE.sub(" ", p.name.strip()).lower()
            self.project_by_name.setdefault(name_key, []).append(p)

    def resolve_grant(self, raw_ref: str) -> tuple[Grant | None, str | None, str | None]:
        cleaned = raw_ref.strip()
        if not cleaned:
            return None, "REQUIRED_FIELD", "grant_id is required."

        try:
            uid = UUID(cleaned)
            g = self.grant_by_id.get(uid)
            if g is not None:
                return g, None, None
            return None, "INVALID_GRANT_REFERENCE", f"Grant '{cleaned}' was not found in this organization."
        except ValueError:
            pass

        key_lower = cleaned.lower()
        s_matches = self.grant_by_sanction.get(key_lower, [])
        if len(s_matches) == 1:
            return s_matches[0], None, None
        if len(s_matches) > 1:
            return None, "AMBIGUOUS_GRANT_REFERENCE", f"Grant sanction reference '{cleaned}' matches multiple grants."

        name_key = _WS_COLLAPSE_RE.sub(" ", cleaned).lower()
        n_matches = self.grant_by_name.get(name_key, [])
        if len(n_matches) == 1:
            return n_matches[0], None, None
        if len(n_matches) > 1:
            return None, "AMBIGUOUS_GRANT_REFERENCE", f"Grant name '{cleaned}' matches multiple grants; provide grant UUID."

        return None, "INVALID_GRANT_REFERENCE", f"Grant reference '{cleaned}' does not match any grant in this organization."

    def resolve_project(self, raw_ref: str) -> tuple[Project | None, str | None, str | None]:
        cleaned = raw_ref.strip()
        if not cleaned:
            return None, "REQUIRED_FIELD", "project_id is required."

        try:
            uid = UUID(cleaned)
            p = self.project_by_id.get(uid)
            if p is not None:
                return p, None, None
            return None, "INVALID_PROJECT_REFERENCE", f"Project '{cleaned}' was not found in this organization."
        except ValueError:
            pass

        name_key = _WS_COLLAPSE_RE.sub(" ", cleaned).lower()
        n_matches = self.project_by_name.get(name_key, [])
        if len(n_matches) == 1:
            return n_matches[0], None, None
        if len(n_matches) > 1:
            return None, "AMBIGUOUS_PROJECT_REFERENCE", f"Project name '{cleaned}' matches multiple projects; provide project UUID."

        return None, "INVALID_PROJECT_REFERENCE", f"Project reference '{cleaned}' does not match any project in this organization."


def _parse_iso_date(raw: str) -> date | None:
    cleaned = raw.strip()
    if not _ISO_DATE_RE.match(cleaned):
        return None
    try:
        return date.fromisoformat(cleaned)
    except ValueError:
        return None


async def validate_parsed_csv_dataset(
    db: AsyncSession,
    org_id: UUID,
    parsed: ParsedCsvDataset,
) -> CsvValidationReport:
    """
    Validate all parsed CSV rows against organization-scoped grants, projects,
    strict INR NUMERIC(18,2) money rules, ISO dates, and intra-file duplicates.
    """
    settings = get_settings()
    max_field_len = settings.MAX_CSV_FIELD_LENGTH
    max_errors_stored = settings.MAX_CSV_VALIDATION_ERRORS_STORED

    grants = (
        await db.execute(select(Grant).where(Grant.organization_id == org_id))
    ).scalars().all()
    projects = (
        await db.execute(select(Project).where(Project.organization_id == org_id))
    ).scalars().all()
    resolver = _ReferenceResolver(list(grants), list(projects))

    all_errors: list[CsvValidationErrorItem] = list(parsed.structural_errors)
    has_header_failure = any(e.row_number == 1 for e in parsed.structural_errors)

    valid_candidates: list[ValidatedExpenditureCandidate] = []
    invalid_row_numbers: set[int] = set()
    seen_exact_rows: dict[tuple[Any, ...], int] = {}
    total_valid_amount = Decimal("0.00")

    if not has_header_failure and parsed.rows:
        for row in parsed.rows:
            row_errors: list[CsvValidationErrorItem] = []

            if row.raw_extra_count > 0 or row.raw_missing_count > 0:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="row",
                        code="COLUMN_COUNT_MISMATCH",
                        message=(
                            f"Row has {'extra' if row.raw_extra_count else 'missing'} columns "
                            "compared to header."
                        ),
                    )
                )

            vals = row.values

            # Length bounds across all fields
            for field_name, raw_val in vals.items():
                if len(raw_val) > max_field_len:
                    row_errors.append(
                        CsvValidationErrorItem(
                            row_number=row.source_row_number,
                            field=field_name,
                            code="FIELD_TOO_LONG",
                            message=f"Field '{field_name}' exceeds maximum length of {max_field_len} characters.",
                        )
                    )

            # 1. Grant resolution (same org)
            grant, g_code, g_msg = resolver.resolve_grant(vals.get("grant_id", ""))
            if g_code and g_msg:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="grant_id",
                        code=g_code,
                        message=g_msg,
                    )
                )

            # 2. Project resolution (same org)
            project, p_code, p_msg = resolver.resolve_project(vals.get("project_id", ""))
            if p_code and p_msg:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="project_id",
                        code=p_code,
                        message=p_msg,
                    )
                )

            # 3. Transaction reference
            txn_ref = vals.get("transaction_reference", "").strip()
            if not txn_ref:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="transaction_reference",
                        code="REQUIRED_FIELD",
                        message="transaction_reference is required.",
                    )
                )
            elif len(txn_ref) > 120:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="transaction_reference",
                        code="FIELD_TOO_LONG",
                        message="transaction_reference must not exceed 120 characters.",
                    )
                )

            # 4. Optional invoice reference
            inv_raw = vals.get("invoice_reference", "").strip()
            inv_ref: str | None = inv_raw or None
            if inv_ref and len(inv_ref) > 120:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="invoice_reference",
                        code="FIELD_TOO_LONG",
                        message="invoice_reference must not exceed 120 characters.",
                    )
                )

            # 5. Expense date (strict ISO YYYY-MM-DD)
            raw_date = vals.get("expense_date", "").strip()
            parsed_date: date | None = None
            if not raw_date:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="expense_date",
                        code="REQUIRED_FIELD",
                        message="expense_date is required (ISO format YYYY-MM-DD).",
                    )
                )
            else:
                parsed_date = _parse_iso_date(raw_date)
                if parsed_date is None:
                    row_errors.append(
                        CsvValidationErrorItem(
                            row_number=row.source_row_number,
                            field="expense_date",
                            code="INVALID_DATE",
                            message="expense_date must be an unambiguous ISO date (YYYY-MM-DD).",
                        )
                    )

            # 6. Description & category
            desc = vals.get("description", "").strip()
            if not desc:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="description",
                        code="REQUIRED_FIELD",
                        message="description is required.",
                    )
                )

            cat = vals.get("category", "").strip()
            if not cat:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="category",
                        code="REQUIRED_FIELD",
                        message="category is required.",
                    )
                )
            elif len(cat) > 100:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="category",
                        code="FIELD_TOO_LONG",
                        message="category must not exceed 100 characters.",
                    )
                )

            # 7. Amount (strict Decimal > 0, <= 2 decimal places, NUMERIC(18,2) max)
            raw_amt = vals.get("amount", "").strip()
            parsed_amount: Decimal | None = None
            if not raw_amt:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="amount",
                        code="REQUIRED_FIELD",
                        message="amount is required.",
                    )
                )
            else:
                try:
                    amt_candidate = parse_api_money(raw_amt, allow_zero=False)
                    if amt_candidate > _NUMERIC_18_2_MAX:
                        row_errors.append(
                            CsvValidationErrorItem(
                                row_number=row.source_row_number,
                                field="amount",
                                code="INVALID_AMOUNT",
                                message="Amount exceeds maximum supported NUMERIC(18,2) precision.",
                            )
                        )
                    else:
                        parsed_amount = amt_candidate
                except ValueError as exc:
                    row_errors.append(
                        CsvValidationErrorItem(
                            row_number=row.source_row_number,
                            field="amount",
                            code="INVALID_AMOUNT",
                            message=str(exc),
                        )
                    )

            # 8. Currency (INR only)
            raw_ccy = vals.get("currency", "").strip().upper()
            if not raw_ccy:
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="currency",
                        code="REQUIRED_FIELD",
                        message="currency is required (INR).",
                    )
                )
            elif raw_ccy != "INR":
                row_errors.append(
                    CsvValidationErrorItem(
                        row_number=row.source_row_number,
                        field="currency",
                        code="INVALID_CURRENCY",
                        message="Only INR currency is supported in MVP.",
                    )
                )

            # 9. Intra-file accidental exact duplicate row check
            # (Note: distinct transaction_references sharing invoice_reference remain allowed
            # for GrantTrace RULE-01 evaluation!)
            if (
                not row_errors
                and grant is not None
                and project is not None
                and parsed_date is not None
                and parsed_amount is not None
            ):
                row_fingerprint = (
                    grant.id,
                    project.id,
                    txn_ref.lower(),
                    (inv_ref or "").lower(),
                    parsed_date,
                    cat.lower(),
                    parsed_amount,
                )
                first_row = seen_exact_rows.get(row_fingerprint)
                if first_row is not None:
                    row_errors.append(
                        CsvValidationErrorItem(
                            row_number=row.source_row_number,
                            field="transaction_reference",
                            code="DUPLICATE_ROW_IN_BATCH",
                            message=(
                                f"Exact duplicate expenditure row matching row {first_row} "
                                "within the same CSV file."
                            ),
                        )
                    )
                else:
                    seen_exact_rows[row_fingerprint] = row.source_row_number

            if row_errors:
                invalid_row_numbers.add(row.source_row_number)
                all_errors.extend(row_errors)
            else:
                assert grant is not None and project is not None and parsed_date is not None and parsed_amount is not None
                valid_candidates.append(
                    ValidatedExpenditureCandidate(
                        source_row_number=row.source_row_number,
                        grant_id=grant.id,
                        project_id=project.id,
                        transaction_reference=txn_ref,
                        invoice_reference=inv_ref,
                        expense_date=parsed_date,
                        description=desc,
                        category=cat,
                        amount=parsed_amount,
                        currency="INR",
                    )
                )
                total_valid_amount += parsed_amount
    elif has_header_failure and parsed.rows:
        # Mark all parsed rows invalid when structural header validation fails
        for row in parsed.rows:
            invalid_row_numbers.add(row.source_row_number)

    total_rows = len(parsed.rows)
    invalid_rows = len(invalid_row_numbers)
    valid_rows = max(0, total_rows - invalid_rows) if not has_header_failure else 0
    if has_header_failure:
        invalid_rows = total_rows

    total_error_count = len(all_errors)
    truncated = total_error_count > max_errors_stored
    stored_errors = all_errors[:max_errors_stored]

    return CsvValidationReport(
        total_rows=total_rows,
        valid_rows=valid_rows,
        invalid_rows=invalid_rows,
        total_error_count=total_error_count,
        errors_truncated=truncated,
        errors=stored_errors,
        mapped_columns=parsed.mapped_columns,
        candidates=valid_candidates if not has_header_failure and invalid_rows == 0 else [],
        total_valid_amount=total_valid_amount,
    )


def export_validation_errors_csv(batch_id: UUID, errors: list[dict[str, Any]]) -> bytes:
    """
    Generate a formula-injection-protected CSV error report for download.
    """
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(["import_batch_id", "row_number", "field", "code", "message"])
    for err in errors:
        writer.writerow([
            str(batch_id),
            str(err.get("row_number", "")),
            neutralize_csv_formula(err.get("field", "")),
            neutralize_csv_formula(err.get("code", "")),
            neutralize_csv_formula(err.get("message", "")),
        ])
    return buf.getvalue().encode("utf-8")
