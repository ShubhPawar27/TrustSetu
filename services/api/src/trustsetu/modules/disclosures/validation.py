"""
Financial, Period, and Privacy Validation for Controlled Disclosures — TrustSetu360 × JANVISHWAS (Phase 12).

Integrates directly with modules/accounting/calculations.py (Decimal exact math) so
disclosed aggregate figures correspond to recorded financial data and never conflate
missing values with zero or expose unapproved private ledger lines.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.errors import validation_error
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.accounting.calculations import (
    ZERO,
    get_organization_financial_summary,
    parse_api_money,
)
from trustsetu.modules.disclosures.public_field_policy import (
    ALLOWED_ITEM_TYPES,
    FINANCIAL_ITEM_TYPES,
    TEXT_ITEM_TYPES,
    scan_restricted_public_text,
    validate_public_source_url,
)


def validate_reporting_period_bounds(
    start: date | None,
    end: date | None,
) -> None:
    if start is not None and end is not None and end < start:
        raise validation_error(
            [
                {
                    "field": "reporting_period_end",
                    "code": "INVALID_REPORTING_PERIOD",
                    "message": "reporting_period_end cannot precede reporting_period_start.",
                }
            ]
        )


def parse_and_validate_item_values(
    *,
    item_type: str,
    raw_amount: str | None,
    raw_text: str | None,
    raw_currency: str | None,
) -> tuple[Decimal | None, str | None, str | None]:
    """
    Enforce exact Decimal INR representation for monetary items and text for narrative items.
    """
    if item_type not in ALLOWED_ITEM_TYPES:
        raise validation_error(
            [{"field": "item_type", "code": "DISALLOWED_ITEM_TYPE", "message": "Item type is not in the public allowlist."}]
        )

    has_amt = raw_amount is not None and raw_amount.strip() != ""
    has_txt = raw_text is not None and raw_text.strip() != ""
    if has_amt == has_txt:
        raise validation_error(
            [
                {
                    "field": "amount_value",
                    "code": "VALUE_XOR_REQUIRED",
                    "message": "Provide exactly one of amount_value or text_value.",
                }
            ]
        )

    if item_type in FINANCIAL_ITEM_TYPES and not has_amt:
        raise validation_error(
            [
                {
                    "field": "amount_value",
                    "code": "AMOUNT_REQUIRED_FOR_FINANCIAL_ITEM",
                    "message": f"Item type '{item_type}' requires a numeric INR amount_value (or use disclosure_availability for unavailable indicators).",
                }
            ]
        )

    if item_type in TEXT_ITEM_TYPES and has_amt:
        raise validation_error(
            [
                {
                    "field": "text_value",
                    "code": "TEXT_REQUIRED_FOR_INDICATOR",
                    "message": f"Item type '{item_type}' requires text_value rather than amount_value.",
                }
            ]
        )

    if has_amt:
        try:
            amt = parse_api_money(raw_amount, allow_zero=True)
        except ValueError as exc:
            raise validation_error(
                [{"field": "amount_value", "code": "INVALID_AMOUNT", "message": str(exc)}]
            ) from exc
        cur = (raw_currency or "INR").strip().upper()
        if cur != "INR":
            raise validation_error(
                [{"field": "currency", "code": "UNSUPPORTED_CURRENCY", "message": "Only INR currency is permitted in P0."}]
            )
        return amt, None, "INR"

    cleaned_txt = raw_text.strip() if raw_text else ""
    if not cleaned_txt:
        raise validation_error(
            [{"field": "text_value", "code": "TEXT_NONBLANK", "message": "text_value must not be blank."}]
        )
    return None, cleaned_txt, None


async def validate_financial_item_consistency(
    db: AsyncSession,
    *,
    organization_id: UUID,
    snapshot: PublicSnapshot,
    item_type: str,
    amount_value: Decimal | None,
    source_status: str,
    label: str,
) -> None:
    """
    Validate proposed financial disclosure figures against authoritative deterministic calculations.
    Permits externally observed sources when explicitly marked EXTERNAL_SOURCE_OBSERVED, while
    blocking unrecorded/inflated NGO claims beyond recorded grants/receipts/posted expenditures.
    """
    if amount_value is None or item_type not in FINANCIAL_ITEM_TYPES:
        return

    if source_status == "EXTERNAL_SOURCE_OBSERVED":
        return

    summary = await get_organization_financial_summary(
        db,
        organization_id,
        start_date=snapshot.reporting_period_start,
        end_date=snapshot.reporting_period_end,
    )

    total_awarded = Decimal(summary["total_awarded"] or "0.00")
    total_received = Decimal(summary["total_received"] or "0.00")
    recognized_str = summary["recognized_expenditure"]
    recognized_spend = Decimal(recognized_str) if recognized_str is not None else None

    if item_type == "funding_award":
        if total_awarded <= ZERO or amount_value > total_awarded:
            raise validation_error(
                [
                    {
                        "field": "amount_value",
                        "code": "FINANCIAL_SOURCE_MISMATCH",
                        "message": (
                            f"Disclosed funding award INR {amount_value:.2f} exceeds recorded "
                            f"authoritative grant total INR {total_awarded:.2f}."
                        ),
                    }
                ]
            )
    elif item_type == "funding_receipt":
        if total_received <= ZERO or amount_value > total_received:
            raise validation_error(
                [
                    {
                        "field": "amount_value",
                        "code": "FINANCIAL_SOURCE_MISMATCH",
                        "message": (
                            f"Disclosed funding receipts INR {amount_value:.2f} exceed recorded "
                            f"authoritative receipts INR {total_received:.2f}."
                        ),
                    }
                ]
            )
    elif item_type in ("expenditure_total", "expenditure_category"):
        if recognized_spend is None:
            raise validation_error(
                [
                    {
                        "field": "amount_value",
                        "code": "EXPENDITURE_UNAVAILABLE",
                        "message": (
                            "No posted expenditure records exist for the selected reporting period; "
                            "publish a 'disclosure_availability' / 'Not available' indicator instead of zero or invented totals."
                        ),
                    }
                ]
            )
        if amount_value > recognized_spend:
            raise validation_error(
                [
                    {
                        "field": "amount_value",
                        "code": "FINANCIAL_SOURCE_MISMATCH",
                        "message": (
                            f"Disclosed expenditure INR {amount_value:.2f} exceeds recognized posted "
                            f"expenditure INR {recognized_spend:.2f} for this reporting period."
                        ),
                    }
                ]
            )
        if item_type == "expenditure_category":
            # Verify no single-category disclosure exceeds recognized total and matches known categories when present
            known_cats = {
                c["category"].lower(): Decimal(c["recognized_expenditure"])
                for c in summary.get("category_allocations", [])
                if c.get("recognized_expenditure") is not None
            }
            for cat_name, cat_amt in known_cats.items():
                if cat_name in label.lower() and amount_value > cat_amt:
                    raise validation_error(
                        [
                            {
                                "field": "amount_value",
                                "code": "CATEGORY_FINANCIAL_MISMATCH",
                                "message": (
                                    f"Disclosed expenditure for category '{cat_name}' (INR {amount_value:.2f}) "
                                    f"exceeds recorded posted expenditure (INR {cat_amt:.2f})."
                                ),
                            }
                        ]
                    )


def evaluate_snapshot_privacy_checks(
    snapshot: PublicSnapshot,
    items: list[PublicSnapshotItem],
) -> list[dict[str, Any]]:
    """
    Build structured privacy & governance check results for NGO & Moderator review workspaces.
    """
    checks: list[dict[str, Any]] = []

    text_findings: list[dict[str, str]] = []
    text_findings.extend(scan_restricted_public_text("public_name", snapshot.public_name))
    text_findings.extend(scan_restricted_public_text("public_description", snapshot.public_description))
    for item in items:
        text_findings.extend(scan_restricted_public_text(f"item[{item.label}].label", item.label))
        text_findings.extend(scan_restricted_public_text(f"item[{item.label}].text_value", item.text_value))
        text_findings.extend(scan_restricted_public_text(f"item[{item.label}].source_name", item.public_source_name))

    checks.append(
        {
            "check_id": "PRIVACY_TEXT_SCAN",
            "label": "No private banking, PII, storage keys, or internal review notes detected",
            "passed": len(text_findings) == 0,
            "details": [f["message"] for f in text_findings],
        }
    )

    period_ok = (
        snapshot.reporting_period_start is not None
        and snapshot.reporting_period_end is not None
        and snapshot.reporting_period_end >= snapshot.reporting_period_start
    )
    checks.append(
        {
            "check_id": "REPORTING_PERIOD_BOUNDED",
            "label": "Explicit reporting period start and end dates specified",
            "passed": period_ok,
            "details": [] if period_ok else ["Reporting period start and end dates should both be set before publication."],
        }
    )

    has_items = len(items) > 0
    checks.append(
        {
            "check_id": "NON_EMPTY_PUBLIC_FACTS",
            "label": "At least one approved public snapshot item included",
            "passed": has_items,
            "details": [] if has_items else ["Add at least one sourced public fact before submission."],
        }
    )

    url_issues: list[str] = []
    for item in items:
        if item.public_source_url:
            try:
                validate_public_source_url(item.public_source_url)
            except Exception:
                url_issues.append(f"Unsafe source URL on item '{item.label}'.")
    checks.append(
        {
            "check_id": "PUBLIC_SOURCE_URLS_SAFE",
            "label": "All public source URLs pass SSRF and private-storage safety checks",
            "passed": len(url_issues) == 0,
            "details": url_issues,
        }
    )

    return checks
