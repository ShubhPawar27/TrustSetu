"""
Expenditure Ledger and Historical Financial Corrections router
TrustSetu360 × JANVISHWAS (Phase 8).

Routes (mounted under /api/v1):
  GET/POST /organizations/{org_id}/expenditures
  GET/PATCH /organizations/{org_id}/expenditures/{expenditure_id}
  POST     /organizations/{org_id}/expenditures/{expenditure_id}/corrections

Financial & Security Contract (API.md §5, DATABASE.md §2.11 & §4, DECISIONS.md D-10/D-11):
- Strict Decimal arithmetic (no floats), currency='INR', amount > 0.00.
- Organization context is ALWAYS derived from authorized URL path (body organization_id rejected).
- Posted expenditures are IMMUTABLE in place (PATCH returns 409 STATE_CONFLICT).
- Corrections atomically lock original posted row (SELECT ... FOR UPDATE), mark original
  as 'superseded', insert replacement 'posted' row referencing supersedes_expenditure_id,
  preserve original amounts and original evidence links, optionally carry forward evidence
  as new links onto replacement, and record audit event in one transaction.
- Duplicate-looking invoice/transaction references are preserved as review candidates
  (idempotency_key handles retry safety without blocking distinct business entries).
- Scoped reviewers have read-only access restricted to assigned grants/projects.
"""

from __future__ import annotations

import csv
import io
import logging
import math
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import (
    access_denied,
    duplicate_resource,
    not_found,
    state_conflict,
    validation_error,
)
from trustsetu.core.permissions import (
    authorize_org_financial_read,
    authorize_org_financial_write,
)
from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    Grant,
    ImportBatch,
    Project,
)
from trustsetu.models.identity import ReviewerAssignment, User
from trustsetu.modules.accounting.calculations import (
    ZERO,
    format_money_str,
    get_grant_financial_summary,
    parse_api_money,
    to_decimal_money,
)
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.ingestion.parsers import sanitize_csv_cell

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Expenditures and financial corrections"])

ALLOWED_EXPENDITURE_STATUSES = frozenset({"draft", "posted", "superseded", "void"})
ALLOWED_CREATE_STATUSES = frozenset({"draft", "posted"})
ALLOWED_DRAFT_TRANSITIONS = frozenset({"draft", "posted", "void"})


# ---------------------------------------------------------------------------
# Request Schemas (extra="forbid" rejects organization_id override attempts)
# ---------------------------------------------------------------------------

class CreateExpenditureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grant_id: UUID
    project_id: UUID
    transaction_reference: str
    invoice_reference: str | None = None
    expense_date: date
    description: str
    category: str
    amount: Any
    currency: str = "INR"
    payment_method: str | None = None
    financial_year: str | None = None
    budget_category: str | None = None
    data_origin: str = "NGO_SUBMITTED"
    status: Literal["draft", "posted"] = "draft"
    idempotency_key: str | None = None

    @field_validator("transaction_reference", "description", "category")
    @classmethod
    def _nonblank(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("invoice_reference", "idempotency_key")
    @classmethod
    def _optional_clean(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None

    @field_validator("currency")
    @classmethod
    def _inr_only(cls, v: str) -> str:
        if v.strip().upper() != "INR":
            raise ValueError("Currency must be INR for MVP.")
        return "INR"

    @field_validator("amount")
    @classmethod
    def _valid_amount(cls, v: Any) -> Decimal:
        return parse_api_money(v, allow_zero=False)


class UpdateDraftExpenditureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grant_id: UUID | None = None
    project_id: UUID | None = None
    transaction_reference: str | None = None
    invoice_reference: str | None = None
    expense_date: date | None = None
    description: str | None = None
    category: str | None = None
    amount: Any | None = None
    currency: str | None = None
    status: str | None = None

    @field_validator("transaction_reference", "description", "category")
    @classmethod
    def _nonblank_if_set(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("currency")
    @classmethod
    def _inr_if_set(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if v.strip().upper() != "INR":
            raise ValueError("Currency must be INR for MVP.")
        return "INR"

    @field_validator("amount")
    @classmethod
    def _valid_amount_if_set(cls, v: Any) -> Decimal | None:
        if v is None:
            return None
        return parse_api_money(v, allow_zero=False)


class CorrectExpenditureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grant_id: UUID | None = None
    project_id: UUID | None = None
    transaction_reference: str | None = None
    invoice_reference: str | None = None
    expense_date: date | None = None
    description: str | None = None
    category: str | None = None
    amount: Any | None = None
    currency: str = "INR"
    correction_reason: str
    carry_forward_evidence: bool = True
    idempotency_key: str | None = None

    @field_validator("correction_reason")
    @classmethod
    def _reason_required(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Correction rationale is required.")
        return cleaned

    @field_validator("transaction_reference", "description", "category")
    @classmethod
    def _nonblank_if_set(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("currency")
    @classmethod
    def _inr_only(cls, v: str) -> str:
        if v.strip().upper() != "INR":
            raise ValueError("Currency must be INR for MVP.")
        return "INR"

    @field_validator("amount")
    @classmethod
    def _valid_amount_if_set(cls, v: Any) -> Decimal | None:
        if v is None:
            return None
        return parse_api_money(v, allow_zero=False)

    @field_validator("idempotency_key")
    @classmethod
    def _clean_idem(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


# ---------------------------------------------------------------------------
# Helpers & Serializers
# ---------------------------------------------------------------------------

def _serialize_expenditure(
    exp: Expenditure,
    *,
    grant_name: str | None = None,
    project_name: str | None = None,
    evidence_count: int = 0,
    replaced_by_id: UUID | None = None,
    import_batch_filename: str | None = None,
    import_committed_at: datetime | None = None,
    origin_import_batch_id: UUID | None = None,
    origin_source_row_number: int | None = None,
    origin_import_filename: str | None = None,
    origin_import_committed_at: datetime | None = None,
) -> dict[str, Any]:
    res: dict[str, Any] = {
        "id": str(exp.id),
        "organization_id": str(exp.organization_id),
        "grant_id": str(exp.grant_id),
        "project_id": str(exp.project_id),
        "transaction_reference": exp.transaction_reference,
        "invoice_reference": exp.invoice_reference,
        "expense_date": exp.expense_date.isoformat(),
        "description": exp.description,
        "category": exp.category,
        "amount": format_money_str(to_decimal_money(exp.amount)),
        "currency": exp.currency,
        "status": exp.status,
        "payment_method": getattr(exp, "payment_method", None),
        "financial_year": getattr(exp, "financial_year", None),
        "budget_category": getattr(exp, "budget_category", None),
        "data_origin": getattr(exp, "data_origin", "NGO_SUBMITTED"),
        "import_batch_id": str(exp.import_batch_id) if exp.import_batch_id else None,
        "source_row_number": exp.source_row_number,
        "import_batch_filename": import_batch_filename,
        "import_committed_at": import_committed_at.isoformat() if import_committed_at else None,
        "origin_import_batch_id": (
            str(origin_import_batch_id) if origin_import_batch_id else None
        ),
        "origin_source_row_number": origin_source_row_number,
        "origin_import_filename": origin_import_filename,
        "origin_import_committed_at": (
            origin_import_committed_at.isoformat() if origin_import_committed_at else None
        ),
        "supersedes_expenditure_id": (
            str(exp.supersedes_expenditure_id) if exp.supersedes_expenditure_id else None
        ),
        "replaced_by_expenditure_id": str(replaced_by_id) if replaced_by_id else None,
        "correction_reason": exp.correction_reason,
        "created_by": str(exp.created_by),
        "created_at": exp.created_at.isoformat(),
        "updated_at": exp.updated_at.isoformat(),
        "evidence_count": evidence_count,
    }
    if grant_name is not None:
        res["grant_name"] = grant_name
    if project_name is not None:
        res["project_name"] = project_name
    return res


async def _reviewer_scope_sets(
    db: AsyncSession,
    org_id: UUID,
    assignments: list[ReviewerAssignment],
) -> tuple[bool, set[UUID], set[UUID]]:
    if any(a.scope_type == "organization" for a in assignments):
        return True, set(), set()

    grant_ids = {a.grant_id for a in assignments if a.scope_type == "grant" and a.grant_id}
    project_ids = {a.project_id for a in assignments if a.scope_type == "project" and a.project_id}
    if project_ids:
        alloc_grants = (
            await db.execute(
                select(BudgetAllocation.grant_id).where(
                    BudgetAllocation.organization_id == org_id,
                    BudgetAllocation.project_id.in_(project_ids),
                )
            )
        ).scalars().all()
        grant_ids.update(alloc_grants)
    return False, grant_ids, project_ids


def _reviewer_covers_expenditure(
    exp: Expenditure,
    assignments: list[ReviewerAssignment],
    grant_ids: set[UUID],
    project_ids: set[UUID],
    is_org_scoped: bool,
) -> bool:
    if is_org_scoped:
        return True
    return exp.grant_id in grant_ids or exp.project_id in project_ids


async def _verify_org_grant_and_project(
    db: AsyncSession,
    org_id: UUID,
    grant_id: UUID,
    project_id: UUID,
) -> tuple[Grant, Project]:
    grant = (
        await db.execute(select(Grant).where(Grant.organization_id == org_id, Grant.id == grant_id))
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    project = (
        await db.execute(select(Project).where(Project.organization_id == org_id, Project.id == project_id))
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    return grant, project


async def _fetch_linked_evidence_for_expenditure(
    db: AsyncSession,
    org_id: UUID,
    expenditure_id: UUID,
) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(EvidenceLink, DocumentVersion, Document)
            .join(DocumentVersion, DocumentVersion.id == EvidenceLink.document_version_id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(
                EvidenceLink.organization_id == org_id,
                EvidenceLink.expenditure_id == expenditure_id,
            )
            .order_by(EvidenceLink.created_at.desc())
        )
    ).all()
    items: list[dict[str, Any]] = []
    for link, ver, doc in rows:
        items.append(
            {
                "id": str(link.id),
                "organization_id": str(link.organization_id),
                "document_version_id": str(ver.id),
                "expenditure_id": str(expenditure_id),
                "target_type": "expenditure",
                "target_id": str(expenditure_id),
                "linked_by": str(link.linked_by),
                "created_at": link.created_at.isoformat(),
                "document_id": str(doc.id),
                "document_title": doc.title,
                "document_type": doc.document_type,
                "version_number": ver.version_number,
                "original_filename": ver.original_filename,
                "mime_type": ver.mime_type,
                "size_bytes": ver.size_bytes,
                "sha256_checksum": ver.sha256_checksum,
                "processing_status": ver.processing_status,
                "scan_status": ver.scan_status,
            }
        )
    return items


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/expenditures", status_code=200)
async def list_expenditures(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    search: str | None = Query(default=None, max_length=200),
    grant_id: UUID | None = Query(default=None),
    project_id: UUID | None = Query(default=None),
    category: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, max_length=20),
    financial_year: str | None = Query(default=None, max_length=20),
    payment_method: str | None = Query(default=None, max_length=50),
    currency: str | None = Query(default=None, max_length=10),
    data_origin: str | None = Query(default=None, max_length=50),
    sort_by: Literal["expense_date_desc", "expense_date_asc", "amount_desc", "amount_asc"] = Query(default="expense_date_desc"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List expenditure ledger rows with filters, pagination, and deterministic summary totals."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(
        db, current_user.id, org_id, grant_id=grant_id, project_id=project_id
    )
    await set_rls_context(db, str(current_user.id), str(org_id))

    if start_date and end_date and end_date < start_date:
        raise validation_error(
            [{"field": "end_date", "code": "INVALID_DATE_RANGE", "message": "end_date must not precede start_date."}]
        )

    if status and status.strip():
        st = status.strip()
        if st not in ALLOWED_EXPENDITURE_STATUSES:
            raise validation_error(
                [{"field": "status", "code": "INVALID_STATUS", "message": "Invalid expenditure status filter."}]
            )

    query = select(Expenditure).where(Expenditure.organization_id == org_id)

    if role == "REVIEWER":
        is_org_scoped, rev_grants, rev_projects = await _reviewer_scope_sets(db, org_id, assignments)
        if not is_org_scoped:
            conds = []
            if rev_grants:
                conds.append(Expenditure.grant_id.in_(rev_grants))
            if rev_projects:
                conds.append(Expenditure.project_id.in_(rev_projects))
            if not conds:
                return {
                    "data": [],
                    "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                    "summary": {
                        "currency": "INR",
                        "recognized_expenditure": None,
                        "posted_count": 0,
                        "draft_count": 0,
                        "superseded_count": 0,
                        "void_count": 0,
                    },
                    "request_id": request_id,
                }
            query = query.where(or_(*conds))

    if grant_id is not None:
        query = query.where(Expenditure.grant_id == grant_id)
    if project_id is not None:
        query = query.where(Expenditure.project_id == project_id)
    if category and category.strip():
        query = query.where(Expenditure.category == category.strip())
    if status and status.strip():
        query = query.where(Expenditure.status == status.strip())
    if financial_year and financial_year.strip():
        query = query.where(Expenditure.financial_year == financial_year.strip())
    if payment_method and payment_method.strip():
        query = query.where(Expenditure.payment_method == payment_method.strip())
    if currency and currency.strip():
        query = query.where(Expenditure.currency == currency.strip().upper())
    if data_origin and data_origin.strip():
        query = query.where(Expenditure.data_origin == data_origin.strip())
    if start_date is not None:
        query = query.where(Expenditure.expense_date >= start_date)
    if end_date is not None:
        query = query.where(Expenditure.expense_date <= end_date)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Expenditure.transaction_reference.ilike(term),
                Expenditure.invoice_reference.ilike(term),
                Expenditure.description.ilike(term),
            )
        )

    sub = query.subquery()
    total = int((await db.execute(select(func.count()).select_from(sub))).scalar_one())

    # Deterministic breakdown of matching ledger items by status
    status_rows = (
        await db.execute(
            select(
                sub.c.status,
                func.coalesce(func.sum(sub.c.amount), ZERO),
                func.count(sub.c.id),
            ).group_by(sub.c.status)
        )
    ).all()
    counts_by_status: dict[str, int] = {}
    posted_sum = ZERO
    posted_count = 0
    for st_val, amt_sum, cnt in status_rows:
        counts_by_status[st_val] = int(cnt)
        if st_val == "posted":
            posted_sum = to_decimal_money(amt_sum)
            posted_count = int(cnt)

    order_cols = (
        (Expenditure.expense_date.asc(), Expenditure.created_at.asc())
        if sort_by == "expense_date_asc"
        else (Expenditure.amount.desc(), Expenditure.expense_date.desc())
        if sort_by == "amount_desc"
        else (Expenditure.amount.asc(), Expenditure.expense_date.desc())
        if sort_by == "amount_asc"
        else (Expenditure.expense_date.desc(), Expenditure.created_at.desc())
    )
    rows = (
        await db.execute(
            query.order_by(*order_cols)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    exp_ids = [e.id for e in rows]
    grant_ids_set = {e.grant_id for e in rows}
    project_ids_set = {e.project_id for e in rows}

    grant_names: dict[UUID, str] = {}
    if grant_ids_set:
        g_rows = (
            await db.execute(
                select(Grant.id, Grant.grant_name).where(
                    Grant.organization_id == org_id, Grant.id.in_(grant_ids_set)
                )
            )
        ).all()
        grant_names = dict(g_rows)

    project_names: dict[UUID, str] = {}
    if project_ids_set:
        p_rows = (
            await db.execute(
                select(Project.id, Project.name).where(
                    Project.organization_id == org_id, Project.id.in_(project_ids_set)
                )
            )
        ).all()
        project_names = dict(p_rows)

    evidence_counts: dict[UUID, int] = {}
    replaced_by_map: dict[UUID, UUID] = {}
    if exp_ids:
        ev_rows = (
            await db.execute(
                select(EvidenceLink.expenditure_id, func.count(EvidenceLink.id))
                .where(
                    EvidenceLink.organization_id == org_id,
                    EvidenceLink.expenditure_id.in_(exp_ids),
                )
                .group_by(EvidenceLink.expenditure_id)
            )
        ).all()
        evidence_counts = {eid: int(cnt) for eid, cnt in ev_rows if eid is not None}

        rep_rows = (
            await db.execute(
                select(Expenditure.supersedes_expenditure_id, Expenditure.id).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.supersedes_expenditure_id.in_(exp_ids),
                )
            )
        ).all()
        replaced_by_map = {orig_id: new_id for orig_id, new_id in rep_rows if orig_id is not None}

    batch_ids = {e.import_batch_id for e in rows if e.import_batch_id is not None}
    batch_info: dict[UUID, tuple[str, datetime | None]] = {}
    if batch_ids:
        b_rows = (
            await db.execute(
                select(ImportBatch.id, ImportBatch.original_filename, ImportBatch.committed_at).where(
                    ImportBatch.organization_id == org_id,
                    ImportBatch.id.in_(batch_ids),
                )
            )
        ).all()
        batch_info = {bid: (fname, cat) for bid, fname, cat in b_rows}

    distinct_currencies = sorted({(getattr(e, "currency", None) or "INR").upper() for e in rows})
    summary_curr = distinct_currencies[0] if len(distinct_currencies) == 1 else ("MIXED" if distinct_currencies else "INR")
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [
            _serialize_expenditure(
                e,
                grant_name=grant_names.get(e.grant_id),
                project_name=project_names.get(e.project_id),
                evidence_count=evidence_counts.get(e.id, 0),
                replaced_by_id=replaced_by_map.get(e.id),
                import_batch_filename=batch_info[e.import_batch_id][0]
                if e.import_batch_id and e.import_batch_id in batch_info
                else None,
                import_committed_at=batch_info[e.import_batch_id][1]
                if e.import_batch_id and e.import_batch_id in batch_info
                else None,
            )
            for e in rows
        ],
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "summary": {
            "currency": summary_curr,
            "recognized_expenditure": (
                format_money_str(posted_sum)
                if (posted_count > 0 and summary_curr != "MIXED")
                else None
            ),
            "posted_count": posted_count,
            "draft_count": counts_by_status.get("draft", 0),
            "superseded_count": counts_by_status.get("superseded", 0),
            "void_count": counts_by_status.get("void", 0),
        },
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/expenditures", status_code=201)
async def create_expenditure(
    org_id: UUID,
    body: CreateExpenditureRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    """
    Create a draft or posted expenditure entry.
    Duplicate-looking invoice/transaction references are allowed and retained as future
    GrantTrace candidates; accidental network retries are protected via optional idempotency_key.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant, project = await _verify_org_grant_and_project(db, org_id, body.grant_id, body.project_id)

    idem_key = (body.idempotency_key or idempotency_key_header or "").strip() or None
    if idem_key:
        existing = (
            await db.execute(
                select(Expenditure).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.idempotency_key == idem_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            same_payload = (
                existing.grant_id == body.grant_id
                and existing.project_id == body.project_id
                and existing.transaction_reference == body.transaction_reference
                and (existing.invoice_reference or None) == body.invoice_reference
                and existing.expense_date == body.expense_date
                and existing.category == body.category
                and to_decimal_money(existing.amount) == body.amount
                and existing.status == body.status
            )
            if not same_payload:
                raise duplicate_resource(
                    "Idempotency key already used for a different expenditure payload."
                )
            response.status_code = 200
            grant_summary = await get_grant_financial_summary(db, org_id, grant)
            return {
                "data": _serialize_expenditure(
                    existing, grant_name=grant.grant_name, project_name=project.name
                ),
                "grant_summary": grant_summary.to_dict(grant.currency),
                "idempotent_replay": True,
                "request_id": request_id,
            }

    now = datetime.now(tz=UTC)
    exp = Expenditure(
        id=uuid.uuid4(),
        organization_id=org_id,
        grant_id=body.grant_id,
        project_id=body.project_id,
        transaction_reference=body.transaction_reference,
        invoice_reference=body.invoice_reference,
        expense_date=body.expense_date,
        description=body.description,
        category=body.category,
        amount=body.amount,
        currency="INR",
        status=body.status,
        payment_method=body.payment_method.strip() if body.payment_method else None,
        financial_year=body.financial_year.strip() if body.financial_year else None,
        budget_category=body.budget_category.strip() if body.budget_category else None,
        data_origin=body.data_origin,
        idempotency_key=idem_key,
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(exp)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise duplicate_resource("Duplicate expenditure submission detected for this idempotency key.") from exc

    await record_audit_event(
        db,
        event_type="expenditure.posted" if exp.status == "posted" else "expenditure.created",
        entity_type="expenditure",
        entity_id=exp.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "grant_id": str(exp.grant_id),
            "project_id": str(exp.project_id),
            "transaction_reference": exp.transaction_reference,
            "invoice_reference": exp.invoice_reference,
            "amount": format_money_str(exp.amount),
            "category": exp.category,
            "status": exp.status,
            "expense_date": exp.expense_date.isoformat(),
        },
        request_id=request_id,
    )
    await db.commit()

    grant_summary = await get_grant_financial_summary(db, org_id, grant)
    return {
        "data": _serialize_expenditure(
            exp, grant_name=grant.grant_name, project_name=project.name
        ),
        "grant_summary": grant_summary.to_dict(grant.currency),
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/expenditures/export", status_code=200)
async def export_expenditures(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    format: Literal["csv", "json"] = Query(default="csv"),
    grant_id: UUID | None = Query(default=None),
    financial_year: str | None = Query(default=None, max_length=20),
    status: str | None = Query(default=None, max_length=20),
) -> Any:
    """Export authorized expenditure ledger entries as CSV or structured JSON."""
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    query = select(Expenditure).where(Expenditure.organization_id == org_id)
    if role == "REVIEWER":
        is_org_scoped, rev_grants, rev_projects = await _reviewer_scope_sets(db, org_id, assignments)
        if not is_org_scoped:
            conds = []
            if rev_grants:
                conds.append(Expenditure.grant_id.in_(rev_grants))
            if rev_projects:
                conds.append(Expenditure.project_id.in_(rev_projects))
            query = query.where(Expenditure.id.is_(None)) if not conds else query.where(or_(*conds))
    if grant_id is not None:
        query = query.where(Expenditure.grant_id == grant_id)
    if financial_year and financial_year.strip():
        query = query.where(Expenditure.financial_year == financial_year.strip())
    if status and status.strip():
        query = query.where(Expenditure.status == status.strip())

    rows = (await db.execute(query.order_by(Expenditure.expense_date.desc()).limit(5000))).scalars().all()
    serialized = [_serialize_expenditure(e) for e in rows]
    if format == "json":
        return {"data": serialized, "count": len(serialized), "request_id": getattr(request.state, "request_id", "unknown")}

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "grant_id", "project_id", "transaction_reference", "invoice_reference", "expense_date", "financial_year", "category", "payment_method", "amount", "currency", "status", "data_origin"])
    for item in serialized:
        writer.writerow([
            sanitize_csv_cell(item["id"]),
            sanitize_csv_cell(item["grant_id"]),
            sanitize_csv_cell(item["project_id"]),
            sanitize_csv_cell(item["transaction_reference"]),
            sanitize_csv_cell(item["invoice_reference"] or ""),
            sanitize_csv_cell(item["expense_date"]),
            sanitize_csv_cell(item["financial_year"] or ""),
            sanitize_csv_cell(item["category"]),
            sanitize_csv_cell(item["payment_method"] or ""),
            sanitize_csv_cell(item["amount"]),
            sanitize_csv_cell(item["currency"]),
            sanitize_csv_cell(item["status"]),
            sanitize_csv_cell(item["data_origin"]),
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="expenditures-{org_id}.csv"'},
    )


@router.get("/organizations/{org_id}/expenditures/{expenditure_id}", status_code=200)
async def get_expenditure_detail(
    org_id: UUID,
    expenditure_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve expenditure details, linked private evidence metadata, and full correction chain."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    exp = (
        await db.execute(
            select(Expenditure).where(
                Expenditure.organization_id == org_id,
                Expenditure.id == expenditure_id,
            )
        )
    ).scalar_one_or_none()
    if exp is None:
        raise not_found("Expenditure")

    if role == "REVIEWER":
        is_org_scoped, rev_grants, rev_projects = await _reviewer_scope_sets(db, org_id, assignments)
        if not _reviewer_covers_expenditure(exp, assignments, rev_grants, rev_projects, is_org_scoped):
            raise access_denied("Your reviewer assignment does not cover this expenditure.")

    grant = (
        await db.execute(select(Grant).where(Grant.organization_id == org_id, Grant.id == exp.grant_id))
    ).scalar_one_or_none()
    project = (
        await db.execute(select(Project).where(Project.organization_id == org_id, Project.id == exp.project_id))
    ).scalar_one_or_none()

    evidence = await _fetch_linked_evidence_for_expenditure(db, org_id, exp.id)

    # Walk full correction chain in this organization (backward & forward)
    chain_records: dict[UUID, Expenditure] = {exp.id: exp}
    cursor_prev = exp.supersedes_expenditure_id
    while cursor_prev and cursor_prev not in chain_records:
        prev_row = (
            await db.execute(
                select(Expenditure).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.id == cursor_prev,
                )
            )
        ).scalar_one_or_none()
        if prev_row is None:
            break
        chain_records[prev_row.id] = prev_row
        cursor_prev = prev_row.supersedes_expenditure_id

    cursor_next_id = exp.id
    replaced_by_id: UUID | None = None
    while True:
        next_row = (
            await db.execute(
                select(Expenditure).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.supersedes_expenditure_id == cursor_next_id,
                )
            )
        ).scalar_one_or_none()
        if next_row is None or next_row.id in chain_records:
            break
        if cursor_next_id == exp.id:
            replaced_by_id = next_row.id
        chain_records[next_row.id] = next_row
        cursor_next_id = next_row.id

    chain_sorted = sorted(chain_records.values(), key=lambda x: (x.created_at, x.id))
    next_lookup = {
        rec.supersedes_expenditure_id: rec.id
        for rec in chain_sorted
        if rec.supersedes_expenditure_id is not None
    }

    chain_batch_ids = {rec.import_batch_id for rec in chain_sorted if rec.import_batch_id is not None}
    chain_batch_info: dict[UUID, tuple[str, datetime | None]] = {}
    if chain_batch_ids:
        cb_rows = (
            await db.execute(
                select(ImportBatch.id, ImportBatch.original_filename, ImportBatch.committed_at).where(
                    ImportBatch.organization_id == org_id,
                    ImportBatch.id.in_(chain_batch_ids),
                )
            )
        ).all()
        chain_batch_info = {bid: (fname, cat) for bid, fname, cat in cb_rows}

    origin_row = next((rec for rec in chain_sorted if rec.import_batch_id is not None), None)
    origin_batch_meta = (
        chain_batch_info.get(origin_row.import_batch_id)
        if origin_row is not None and origin_row.import_batch_id is not None
        else None
    )

    grant_summary = (
        (await get_grant_financial_summary(db, org_id, grant)).to_dict(grant.currency)
        if grant is not None
        else None
    )

    return {
        "data": _serialize_expenditure(
            exp,
            grant_name=grant.grant_name if grant else None,
            project_name=project.name if project else None,
            evidence_count=len(evidence),
            replaced_by_id=replaced_by_id,
            import_batch_filename=chain_batch_info[exp.import_batch_id][0]
            if exp.import_batch_id and exp.import_batch_id in chain_batch_info
            else None,
            import_committed_at=chain_batch_info[exp.import_batch_id][1]
            if exp.import_batch_id and exp.import_batch_id in chain_batch_info
            else None,
            origin_import_batch_id=origin_row.import_batch_id if origin_row else None,
            origin_source_row_number=origin_row.source_row_number if origin_row else None,
            origin_import_filename=origin_batch_meta[0] if origin_batch_meta else None,
            origin_import_committed_at=origin_batch_meta[1] if origin_batch_meta else None,
        ),
        "linked_evidence": evidence,
        "correction_chain": [
            _serialize_expenditure(
                item,
                replaced_by_id=next_lookup.get(item.id),
                import_batch_filename=chain_batch_info[item.import_batch_id][0]
                if item.import_batch_id and item.import_batch_id in chain_batch_info
                else None,
                import_committed_at=chain_batch_info[item.import_batch_id][1]
                if item.import_batch_id and item.import_batch_id in chain_batch_info
                else None,
            )
            for item in chain_sorted
        ],
        "grant_summary": grant_summary,
        "request_id": request_id,
    }


@router.patch("/organizations/{org_id}/expenditures/{expenditure_id}", status_code=200)
async def update_draft_expenditure(
    org_id: UUID,
    expenditure_id: UUID,
    body: UpdateDraftExpenditureRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Edit a draft expenditure or transition a draft to 'posted' or 'void'.
    Posted, superseded, and void records are strictly immutable via PATCH (409 STATE_CONFLICT).
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    exp = (
        await db.execute(
            select(Expenditure)
            .where(Expenditure.organization_id == org_id, Expenditure.id == expenditure_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if exp is None:
        raise not_found("Expenditure")

    if exp.status != "draft":
        raise state_conflict(
            f"Expenditure in status '{exp.status}' cannot be edited in place. "
            "Use the historical correction workflow for posted records."
        )

    target_status = body.status.strip() if body.status else exp.status
    if target_status not in ALLOWED_DRAFT_TRANSITIONS:
        raise state_conflict(
            f"Draft expenditure cannot transition directly to '{target_status}'. Allowed: draft, posted, void."
        )

    new_grant_id = body.grant_id or exp.grant_id
    new_project_id = body.project_id or exp.project_id
    grant, project = await _verify_org_grant_and_project(db, org_id, new_grant_id, new_project_id)

    previous_status = exp.status
    previous_amount = format_money_str(to_decimal_money(exp.amount))

    if body.grant_id is not None:
        exp.grant_id = body.grant_id
    if body.project_id is not None:
        exp.project_id = body.project_id
    if body.transaction_reference is not None:
        exp.transaction_reference = body.transaction_reference
    if "invoice_reference" in body.model_fields_set:
        cleaned_inv = body.invoice_reference.strip() if body.invoice_reference else None
        exp.invoice_reference = cleaned_inv or None
    if body.expense_date is not None:
        exp.expense_date = body.expense_date
    if body.description is not None:
        exp.description = body.description
    if body.category is not None:
        exp.category = body.category
    if body.amount is not None:
        exp.amount = body.amount
    exp.status = target_status
    exp.updated_at = datetime.now(tz=UTC)

    event_type = "expenditure.updated"
    if previous_status == "draft" and target_status == "posted":
        event_type = "expenditure.posted"
    elif previous_status == "draft" and target_status == "void":
        event_type = "expenditure.voided"

    await record_audit_event(
        db,
        event_type=event_type,
        entity_type="expenditure",
        entity_id=exp.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "previous_status": previous_status,
            "new_status": target_status,
            "previous_amount": previous_amount,
            "new_amount": format_money_str(to_decimal_money(exp.amount)),
            "grant_id": str(exp.grant_id),
            "project_id": str(exp.project_id),
            "transaction_reference": exp.transaction_reference,
        },
        request_id=request_id,
    )
    await db.commit()

    grant_summary = await get_grant_financial_summary(db, org_id, grant)
    evidence_count = int(
        (
            await db.execute(
                select(func.count(EvidenceLink.id)).where(
                    EvidenceLink.organization_id == org_id,
                    EvidenceLink.expenditure_id == exp.id,
                )
            )
        ).scalar_one()
    )
    return {
        "data": _serialize_expenditure(
            exp,
            grant_name=grant.grant_name,
            project_name=project.name,
            evidence_count=evidence_count,
        ),
        "grant_summary": grant_summary.to_dict(grant.currency),
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/expenditures/{expenditure_id}/corrections", status_code=201)
async def correct_posted_expenditure(
    org_id: UUID,
    expenditure_id: UUID,
    body: CorrectExpenditureRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    """
    Atomically correct a posted expenditure (Decision D-10):
    1. Locks original posted record via SELECT ... FOR UPDATE.
    2. Verifies status == 'posted' and no replacement already exists.
    3. Marks original status = 'superseded' while preserving its amounts and evidence links.
    4. Creates new 'posted' replacement referencing supersedes_expenditure_id.
    5. Optionally carries forward existing document_version links onto replacement.
    6. Records audit event with rationale in the same transaction.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    idem_key = (body.idempotency_key or idempotency_key_header or "").strip() or None
    if idem_key:
        existing_idem = (
            await db.execute(
                select(Expenditure).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.idempotency_key == idem_key,
                )
            )
        ).scalar_one_or_none()
        if existing_idem is not None:
            if existing_idem.supersedes_expenditure_id != expenditure_id:
                raise duplicate_resource(
                    "Idempotency key already exists for a different expenditure record."
                )
            orig = (
                await db.execute(
                    select(Expenditure).where(
                        Expenditure.organization_id == org_id, Expenditure.id == expenditure_id
                    )
                )
            ).scalar_one()
            grant, project = await _verify_org_grant_and_project(
                db, org_id, existing_idem.grant_id, existing_idem.project_id
            )
            response.status_code = 200
            return {
                "data": {
                    "original": _serialize_expenditure(orig, replaced_by_id=existing_idem.id),
                    "replacement": _serialize_expenditure(
                        existing_idem, grant_name=grant.grant_name, project_name=project.name
                    ),
                },
                "grant_summary": (await get_grant_financial_summary(db, org_id, grant)).to_dict(
                    grant.currency
                ),
                "idempotent_replay": True,
                "request_id": request_id,
            }

    original = (
        await db.execute(
            select(Expenditure)
            .where(Expenditure.organization_id == org_id, Expenditure.id == expenditure_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if original is None:
        raise not_found("Expenditure")

    if original.status != "posted":
        raise state_conflict(
            f"Only posted expenditures can be corrected via replacement (current status: '{original.status}')."
        )

    existing_replacement = (
        await db.execute(
            select(Expenditure.id).where(
                Expenditure.organization_id == org_id,
                Expenditure.supersedes_expenditure_id == original.id,
            )
        )
    ).scalar_one_or_none()
    if existing_replacement is not None:
        raise state_conflict("This expenditure already has a replacement record.")

    new_grant_id = body.grant_id or original.grant_id
    new_project_id = body.project_id or original.project_id
    grant, project = await _verify_org_grant_and_project(db, org_id, new_grant_id, new_project_id)

    new_txn_ref = body.transaction_reference or original.transaction_reference
    if "invoice_reference" in body.model_fields_set:
        new_inv_ref = (body.invoice_reference.strip() if body.invoice_reference else None) or None
    else:
        new_inv_ref = original.invoice_reference
    new_date = body.expense_date or original.expense_date
    new_desc = body.description or original.description
    new_cat = body.category or original.category
    new_amount = body.amount if body.amount is not None else to_decimal_money(original.amount)

    now = datetime.now(tz=UTC)
    original.status = "superseded"
    original.updated_at = now

    replacement = Expenditure(
        id=uuid.uuid4(),
        organization_id=org_id,
        grant_id=new_grant_id,
        project_id=new_project_id,
        transaction_reference=new_txn_ref,
        invoice_reference=new_inv_ref,
        expense_date=new_date,
        description=new_desc,
        category=new_cat,
        amount=new_amount,
        currency="INR",
        status="posted",
        supersedes_expenditure_id=original.id,
        correction_reason=body.correction_reason,
        idempotency_key=idem_key,
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(replacement)

    try:
        await db.flush()

        carried_count = 0
        if body.carry_forward_evidence:
            orig_links = (
                await db.execute(
                    select(EvidenceLink).where(
                        EvidenceLink.organization_id == org_id,
                        EvidenceLink.expenditure_id == original.id,
                    )
                )
            ).scalars().all()
            for link in orig_links:
                db.add(
                    EvidenceLink(
                        id=uuid.uuid4(),
                        organization_id=org_id,
                        document_version_id=link.document_version_id,
                        expenditure_id=replacement.id,
                        linked_by=current_user.id,
                        created_at=now,
                    )
                )
                carried_count += 1
            if carried_count > 0:
                await db.flush()

        await record_audit_event(
            db,
            event_type="expenditure.corrected",
            entity_type="expenditure",
            entity_id=replacement.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={
                "original_expenditure_id": str(original.id),
                "replacement_expenditure_id": str(replacement.id),
                "previous_amount": format_money_str(to_decimal_money(original.amount)),
                "new_amount": format_money_str(to_decimal_money(replacement.amount)),
                "previous_category": original.category,
                "new_category": replacement.category,
                "correction_reason": body.correction_reason,
                "carried_forward_evidence_count": carried_count,
            },
            request_id=request_id,
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise state_conflict(
            "Concurrent or conflicting expenditure correction rejected."
        ) from exc
    except Exception:
        await db.rollback()
        raise

    grant_summary = await get_grant_financial_summary(db, org_id, grant)
    return {
        "data": {
            "original": _serialize_expenditure(original, replaced_by_id=replacement.id),
            "replacement": _serialize_expenditure(
                replacement,
                grant_name=grant.grant_name,
                project_name=project.name,
                evidence_count=carried_count,
            ),
        },
        "grant_summary": grant_summary.to_dict(grant.currency),
        "request_id": request_id,
    }
