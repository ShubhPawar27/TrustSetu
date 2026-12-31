"""
Grants, Funding Receipts & Budget Allocations router — TrustSetu360 × JANVISHWAS (Phase 6).

Routes:
  GET/POST /organizations/{org_id}/grants
  GET/PATCH /organizations/{org_id}/grants/{grant_id}
  GET/POST /organizations/{org_id}/grants/{grant_id}/receipts
  GET/POST /organizations/{org_id}/grants/{grant_id}/allocations
  GET      /organizations/{org_id}/allocations/{allocation_id}/history
  POST     /organizations/{org_id}/allocations/{allocation_id}/revisions
"""

from __future__ import annotations

import logging
import math
import re
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import BaseModel, field_validator, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import (
    duplicate_resource,
    not_found,
    state_conflict,
    validation_error,
)
from trustsetu.core.permissions import (
    authorize_org_financial_read,
    authorize_org_financial_write,
)
from trustsetu.models.finance import (
    BudgetAllocation,
    FundingReceipt,
    Grant,
    Project,
)
from trustsetu.models.identity import Organization, User
from trustsetu.models.ingestion import GrantInstallment
from trustsetu.modules.accounting.calculations import (
    ZERO,
    format_money_str,
    get_grant_financial_summary,
    parse_api_money,
    to_decimal_money,
)
from trustsetu.modules.auth.router import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Grants, receipts and allocations"])

ALLOWED_GRANT_STATUSES = {"draft", "active", "completed", "closed"}
ALLOWED_GRANT_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"draft", "active", "closed"},
    "active": {"active", "completed", "closed"},
    "completed": {"completed", "closed"},
    "closed": {"closed"},
}


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------

ALLOWED_FUNDING_CATEGORIES = {
    "indian_gov_grant",
    "csr",
    "domestic_philanthropy",
    "international_development",
    "international_grant",
    "multilateral_loan_credit",
    "other",
}


class CreateGrantRequest(BaseModel):
    grant_name: str
    funding_source: str
    sanction_reference: str | None = None
    reporting_period: str | None = None
    description: str | None = None
    award_amount: Any
    currency: str = "INR"
    start_date: date
    end_date: date | None = None
    status: str = "active"
    funding_category: str = "other"
    financial_year: str | None = None
    sanctioned_amount: Any | None = None
    released_amount: Any | None = None
    opening_balance: Any | None = None
    refunds_amount: Any | None = None
    other_inflows: Any | None = None
    other_outflows: Any | None = None
    inr_conversion_rate: Any | None = None
    fx_rate_source: str | None = None
    fx_rate_effective_date: date | None = None
    fx_conversion_direction: str | None = None
    fx_rounding_policy: str | None = None
    grant_conditions: str | None = None

    @field_validator("grant_name", "funding_source")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field must not be blank.")
        return v.strip()

    @field_validator("currency")
    @classmethod
    def _valid_iso_currency(cls, v: str) -> str:
        c = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", c):
            raise ValueError("Currency must be a 3-letter ISO code (e.g. INR, USD, EUR).")
        return c

    @field_validator("funding_category")
    @classmethod
    def _valid_funding_category(cls, v: str) -> str:
        c = v.strip().lower()
        if c not in ALLOWED_FUNDING_CATEGORIES:
            raise ValueError(f"funding_category must be one of: {', '.join(sorted(ALLOWED_FUNDING_CATEGORIES))}")
        return c

    @field_validator("award_amount")
    @classmethod
    def _valid_award(cls, v: Any) -> Decimal:
        return parse_api_money(v, allow_zero=True)

    @field_validator("sanctioned_amount", "released_amount", "opening_balance", "refunds_amount", "other_inflows", "other_outflows")
    @classmethod
    def _valid_optional_money(cls, v: Any) -> Decimal | None:
        if v is None or v == "":
            return None
        return parse_api_money(v, allow_zero=True)

    @field_validator("status")
    @classmethod
    def _valid_initial_status(cls, v: str) -> str:
        if v not in {"draft", "active"}:
            raise ValueError("Initial grant status must be 'draft' or 'active'.")
        return v

    @model_validator(mode="after")
    def _check_currency_fx(self) -> CreateGrantRequest:
        if self.currency != "INR":
            if self.funding_category != "international_development" or self.inr_conversion_rate is None:
                raise ValueError(
                    "Currency must be INR for MVP unless funding_category is international_development with explicit inr_conversion_rate."
                )
            rate = Decimal(str(self.inr_conversion_rate))
            if rate <= ZERO:
                raise ValueError("inr_conversion_rate must be positive.")
            self.inr_conversion_rate = rate
        return self


class UpdateGrantRequest(BaseModel):
    grant_name: str | None = None
    funding_source: str | None = None
    sanction_reference: str | None = None
    reporting_period: str | None = None
    description: str | None = None
    award_amount: Any = None
    start_date: date | None = None
    end_date: date | None = None
    status: str | None = None
    funding_category: str | None = None
    financial_year: str | None = None
    sanctioned_amount: Any | None = None
    released_amount: Any | None = None
    opening_balance: Any | None = None
    refunds_amount: Any | None = None
    other_inflows: Any | None = None
    other_outflows: Any | None = None
    grant_conditions: str | None = None

    @field_validator("grant_name", "funding_source")
    @classmethod
    def _nonempty_optional(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("Field must not be blank.")
        return v.strip() if v is not None else None

    @field_validator("award_amount")
    @classmethod
    def _valid_award_optional(cls, v: Any) -> Decimal | None:
        if v is None:
            return None
        return parse_api_money(v, allow_zero=True)

    @field_validator("status")
    @classmethod
    def _valid_status_optional(cls, v: str | None) -> str | None:
        if v is not None and v not in ALLOWED_GRANT_STATUSES:
            raise ValueError(
                f"Status must be one of: {', '.join(sorted(ALLOWED_GRANT_STATUSES))}"
            )
        return v


class CreateReceiptRequest(BaseModel):
    amount: Any
    received_date: date
    reference_number: str | None = None
    funding_source_reference: str | None = None
    description: str | None = None
    idempotency_key: str | None = None

    @field_validator("amount")
    @classmethod
    def _valid_receipt_amount(cls, v: Any) -> Decimal:
        return parse_api_money(v, allow_zero=False)


class CreateAllocationRequest(BaseModel):
    project_id: UUID
    category: str
    allocated_amount: Any
    effective_date: date | None = None
    notes: str | None = None

    @field_validator("category")
    @classmethod
    def _nonempty_category(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Category must not be blank.")
        return v.strip()

    @field_validator("allocated_amount")
    @classmethod
    def _valid_alloc_amount(cls, v: Any) -> Decimal:
        return parse_api_money(v, allow_zero=True)


class ReviseAllocationRequest(BaseModel):
    allocated_amount: Any
    effective_date: date | None = None
    notes: str | None = None

    @field_validator("allocated_amount")
    @classmethod
    def _valid_alloc_amount(cls, v: Any) -> Decimal:
        return parse_api_money(v, allow_zero=True)


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------

def _grant_base_response(grant: Grant) -> dict[str, Any]:
    sanctioned = getattr(grant, "sanctioned_amount", None)
    released = getattr(grant, "released_amount", None)
    return {
        "id": str(grant.id),
        "organization_id": str(grant.organization_id),
        "grant_name": grant.grant_name,
        "funding_source": grant.funding_source,
        "sanction_reference": grant.sanction_reference,
        "reporting_period": grant.reporting_period,
        "description": grant.description,
        "award_amount": format_money_str(to_decimal_money(grant.award_amount)),
        "currency": grant.currency,
        "start_date": grant.start_date.isoformat(),
        "end_date": grant.end_date.isoformat() if grant.end_date else None,
        "status": grant.status,
        "funding_category": getattr(grant, "funding_category", "other"),
        "financial_year": getattr(grant, "financial_year", None),
        "sanctioned_amount": (
            format_money_str(to_decimal_money(sanctioned)) if sanctioned is not None else None
        ),
        "released_amount": (
            format_money_str(to_decimal_money(released)) if released is not None else None
        ),
        "opening_balance": format_money_str(to_decimal_money(getattr(grant, "opening_balance", ZERO) or ZERO)),
        "refunds_amount": format_money_str(to_decimal_money(getattr(grant, "refunds_amount", ZERO) or ZERO)),
        "other_inflows": format_money_str(to_decimal_money(getattr(grant, "other_inflows", ZERO) or ZERO)),
        "other_outflows": format_money_str(to_decimal_money(getattr(grant, "other_outflows", ZERO) or ZERO)),
        "inr_conversion_rate": (
            str(grant.inr_conversion_rate) if grant.inr_conversion_rate is not None else None
        ),
        "fx_rate_source": grant.fx_rate_source,
        "fx_rate_effective_date": (
            grant.fx_rate_effective_date.isoformat()
            if grant.fx_rate_effective_date is not None
            else None
        ),
        "fx_conversion_direction": grant.fx_conversion_direction,
        "fx_rounding_policy": grant.fx_rounding_policy,
        "converted_inr_award_amount": (
            format_money_str(to_decimal_money(grant.converted_inr_award_amount))
            if grant.converted_inr_award_amount is not None
            else None
        ),
        "grant_conditions": getattr(grant, "grant_conditions", None),
        "environment_scope": getattr(grant, "environment_scope", "real_world"),
        "data_origin": getattr(grant, "data_origin", "NGO_SUBMITTED"),
        "created_by": str(grant.created_by),
        "created_at": grant.created_at.isoformat(),
        "updated_at": grant.updated_at.isoformat(),
    }


def _receipt_response(receipt: FundingReceipt) -> dict[str, Any]:
    return {
        "id": str(receipt.id),
        "organization_id": str(receipt.organization_id),
        "grant_id": str(receipt.grant_id),
        "amount": format_money_str(to_decimal_money(receipt.amount)),
        "currency": getattr(receipt, "currency", "INR"),
        "received_date": receipt.received_date.isoformat(),
        "reference_number": receipt.reference_number,
        "funding_source_reference": receipt.funding_source_reference,
        "description": receipt.description,
        "idempotency_key": receipt.idempotency_key,
        "created_by": str(receipt.created_by),
        "created_at": receipt.created_at.isoformat(),
    }


def _allocation_response(alloc: BudgetAllocation, project_name: str | None = None) -> dict[str, Any]:
    res = {
        "id": str(alloc.id),
        "organization_id": str(alloc.organization_id),
        "grant_id": str(alloc.grant_id),
        "project_id": str(alloc.project_id),
        "category": alloc.category,
        "allocated_amount": format_money_str(to_decimal_money(alloc.allocated_amount)),
        "currency": "INR",
        "effective_date": alloc.effective_date.isoformat(),
        "notes": alloc.notes,
        "revision_number": alloc.revision_number,
        "supersedes_allocation_id": (
            str(alloc.supersedes_allocation_id) if alloc.supersedes_allocation_id else None
        ),
        "is_current": alloc.is_current,
        "created_by": str(alloc.created_by),
        "created_at": alloc.created_at.isoformat(),
    }
    if project_name is not None:
        res["project_name"] = project_name
    return res


# ---------------------------------------------------------------------------
# Grants Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/grants", status_code=200)
async def list_grants(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    search: str | None = Query(default=None, max_length=200),
    status: str | None = Query(default=None, max_length=30),
    reporting_period: str | None = Query(default=None, max_length=60),
    funding_source: str | None = Query(default=None, max_length=200),
    funding_category: str | None = Query(default=None, max_length=50),
    financial_year: str | None = Query(default=None, max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List grants for an organization with financial summaries."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    query = select(Grant).where(Grant.organization_id == org_id)

    # Scoped reviewer filtering
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        assigned_grant_ids = {a.grant_id for a in assignments if a.scope_type == "grant" and a.grant_id}
        assigned_project_ids = {a.project_id for a in assignments if a.scope_type == "project" and a.project_id}
        if assigned_project_ids:
            alloc_grant_rows = (
                await db.execute(
                    select(BudgetAllocation.grant_id).where(
                        BudgetAllocation.organization_id == org_id,
                        BudgetAllocation.project_id.in_(assigned_project_ids),
                    )
                )
            ).scalars().all()
            assigned_grant_ids.update(alloc_grant_rows)
        if not assigned_grant_ids:
            return {
                "data": [],
                "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                "request_id": request_id,
            }
        query = query.where(Grant.id.in_(assigned_grant_ids))

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Grant.grant_name.ilike(term),
                Grant.funding_source.ilike(term),
                Grant.sanction_reference.ilike(term),
                Grant.description.ilike(term),
            )
        )
    if status and status.strip():
        query = query.where(Grant.status == status.strip())
    if reporting_period and reporting_period.strip():
        query = query.where(Grant.reporting_period == reporting_period.strip())
    if funding_source and funding_source.strip():
        query = query.where(Grant.funding_source.ilike(f"%{funding_source.strip()}%"))
    if funding_category and funding_category.strip():
        query = query.where(Grant.funding_category == funding_category.strip())
    if financial_year and financial_year.strip():
        query = query.where(Grant.financial_year == financial_year.strip())

    total = int(
        (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    grants = (
        await db.execute(
            query.order_by(Grant.start_date.desc(), Grant.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    grant_ids = [g.id for g in grants]
    receipt_totals: dict[UUID, Decimal] = {}
    alloc_totals: dict[UUID, Decimal] = {}

    if grant_ids:
        rec_rows = (
            await db.execute(
                select(
                    FundingReceipt.grant_id,
                    func.coalesce(func.sum(FundingReceipt.amount), ZERO),
                )
                .where(
                    FundingReceipt.organization_id == org_id,
                    FundingReceipt.grant_id.in_(grant_ids),
                )
                .group_by(FundingReceipt.grant_id)
            )
        ).all()
        receipt_totals = {r[0]: to_decimal_money(r[1]) for r in rec_rows}

        alloc_rows = (
            await db.execute(
                select(
                    BudgetAllocation.grant_id,
                    func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
                )
                .where(
                    BudgetAllocation.organization_id == org_id,
                    BudgetAllocation.grant_id.in_(grant_ids),
                    BudgetAllocation.is_current.is_(True),
                )
                .group_by(BudgetAllocation.grant_id)
            )
        ).all()
        alloc_totals = {r[0]: to_decimal_money(r[1]) for r in alloc_rows}

    data = []
    for g in grants:
        award = to_decimal_money(g.award_amount)
        received = receipt_totals.get(g.id, ZERO)
        allocated = alloc_totals.get(g.id, ZERO)
        item = _grant_base_response(g)
        item["funds_received"] = format_money_str(received)
        item["total_allocated"] = format_money_str(allocated)
        item["undisbursed_award"] = format_money_str(award - received)
        data.append(item)

    return {
        "data": data,
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/grants", status_code=201)
async def create_grant(
    org_id: UUID,
    body: CreateGrantRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Create a grant record with exact Decimal INR amount."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    if body.end_date is not None and body.end_date < body.start_date:
        raise validation_error(
            [{"field": "end_date", "code": "INVALID_DATE_RANGE", "message": "End date cannot be earlier than start date."}]
        )

    sanction_ref = body.sanction_reference.strip() if body.sanction_reference else None
    if sanction_ref:
        existing_ref = (
            await db.execute(
                select(Grant.id).where(
                    Grant.organization_id == org_id,
                    func.lower(Grant.sanction_reference) == sanction_ref.lower(),
                )
            )
        ).scalar_one_or_none()
        if existing_ref is not None:
            raise duplicate_resource("A grant with this sanction reference already exists in this organization.")

    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    env_scope = org.environment_scope if org is not None else "real_world"

    now = datetime.now(tz=UTC)
    grant = Grant(
        organization_id=org_id,
        grant_name=body.grant_name,
        funding_source=body.funding_source,
        sanction_reference=sanction_ref,
        reporting_period=body.reporting_period.strip() if body.reporting_period else None,
        description=body.description.strip() if body.description else None,
        award_amount=body.award_amount,
        currency=body.currency,
        start_date=body.start_date,
        end_date=body.end_date,
        status=body.status,
        funding_category=body.funding_category,
        financial_year=body.financial_year.strip() if body.financial_year else None,
        sanctioned_amount=body.sanctioned_amount,
        released_amount=body.released_amount,
        opening_balance=body.opening_balance if body.opening_balance is not None else ZERO,
        refunds_amount=body.refunds_amount if body.refunds_amount is not None else ZERO,
        other_inflows=body.other_inflows if body.other_inflows is not None else ZERO,
        other_outflows=body.other_outflows if body.other_outflows is not None else ZERO,
        inr_conversion_rate=body.inr_conversion_rate,
        fx_rate_source=body.fx_rate_source.strip() if body.fx_rate_source else None,
        fx_rate_effective_date=body.fx_rate_effective_date,
        fx_conversion_direction=(
            body.fx_conversion_direction.strip()
            if body.fx_conversion_direction
            else ("foreign_to_inr" if body.inr_conversion_rate is not None else None)
        ),
        fx_rounding_policy=(
            body.fx_rounding_policy.strip()
            if body.fx_rounding_policy
            else ("ROUND_HALF_UP_2DP" if body.inr_conversion_rate is not None else None)
        ),
        converted_inr_award_amount=(
            to_decimal_money(body.award_amount * body.inr_conversion_rate)
            if body.inr_conversion_rate is not None
            else (body.award_amount if body.currency == "INR" else None)
        ),
        grant_conditions=body.grant_conditions.strip() if body.grant_conditions else None,
        environment_scope=env_scope,
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(grant)
    await db.flush()

    await record_audit_event(
        db,
        event_type="grant.created",
        entity_type="grant",
        entity_id=grant.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "grant_name": grant.grant_name,
            "funding_source": grant.funding_source,
            "award_amount": format_money_str(grant.award_amount),
            "currency": grant.currency,
            "sanction_reference": grant.sanction_reference,
        },
        request_id=request_id,
    )
    await db.commit()

    summary = await get_grant_financial_summary(db, org_id, grant)
    payload = _grant_base_response(grant)
    payload["financial_summary"] = summary.to_dict(grant.currency)
    return {"data": payload, "request_id": request_id}


@router.get("/organizations/{org_id}/grants/{grant_id}", status_code=200)
async def get_grant(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve grant details and centralized deterministic financial summary."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    summary = await get_grant_financial_summary(db, org_id, grant)
    payload = _grant_base_response(grant)
    payload["financial_summary"] = summary.to_dict(grant.currency)
    payload["period"] = {
        "start_date": grant.start_date.isoformat(),
        "end_date": grant.end_date.isoformat() if grant.end_date else None,
        "reporting_period": grant.reporting_period,
    }
    return {"data": payload, "request_id": request_id}


@router.patch("/organizations/{org_id}/grants/{grant_id}", status_code=200)
async def update_grant(
    org_id: UUID,
    grant_id: UUID,
    body: UpdateGrantRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Update authorized grant metadata and status."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    new_start = body.start_date if body.start_date is not None else grant.start_date
    new_end = body.end_date if body.end_date is not None else grant.end_date
    if new_end is not None and new_end < new_start:
        raise validation_error(
            [{"field": "end_date", "code": "INVALID_DATE_RANGE", "message": "End date cannot be earlier than start date."}]
        )

    if body.status is not None:
        allowed_next = ALLOWED_GRANT_TRANSITIONS.get(grant.status, set())
        if body.status not in allowed_next:
            raise state_conflict(
                f"Cannot transition grant status from '{grant.status}' to '{body.status}'."
            )

    if body.sanction_reference is not None:
        sanction_ref = body.sanction_reference.strip() or None
        if sanction_ref and sanction_ref.lower() != (grant.sanction_reference or "").lower():
            dup = (
                await db.execute(
                    select(Grant.id).where(
                        Grant.organization_id == org_id,
                        Grant.id != grant_id,
                        func.lower(Grant.sanction_reference) == sanction_ref.lower(),
                    )
                )
            ).scalar_one_or_none()
            if dup is not None:
                raise duplicate_resource("Another grant already uses this sanction reference in this organization.")
    else:
        sanction_ref = grant.sanction_reference

    changes: dict[str, Any] = {}
    if body.grant_name is not None and body.grant_name != grant.grant_name:
        changes["grant_name"] = {"from": grant.grant_name, "to": body.grant_name}
        grant.grant_name = body.grant_name
    if body.funding_source is not None and body.funding_source != grant.funding_source:
        changes["funding_source"] = {"from": grant.funding_source, "to": body.funding_source}
        grant.funding_source = body.funding_source
    if body.sanction_reference is not None and sanction_ref != grant.sanction_reference:
        changes["sanction_reference"] = {"from": grant.sanction_reference, "to": sanction_ref}
        grant.sanction_reference = sanction_ref
    if body.reporting_period is not None:
        rp = body.reporting_period.strip() or None
        if rp != grant.reporting_period:
            changes["reporting_period"] = {"from": grant.reporting_period, "to": rp}
            grant.reporting_period = rp
    if body.description is not None:
        changes["description"] = True
        grant.description = body.description.strip() or None
    if body.award_amount is not None and body.award_amount != grant.award_amount:
        changes["award_amount"] = {
            "from": format_money_str(grant.award_amount),
            "to": format_money_str(body.award_amount),
        }
        grant.award_amount = body.award_amount
    if body.start_date is not None and body.start_date != grant.start_date:
        changes["start_date"] = {"from": grant.start_date.isoformat(), "to": body.start_date.isoformat()}
        grant.start_date = body.start_date
    if body.end_date is not None and body.end_date != grant.end_date:
        changes["end_date"] = {
            "from": grant.end_date.isoformat() if grant.end_date else None,
            "to": body.end_date.isoformat(),
        }
        grant.end_date = body.end_date
    if body.status is not None and body.status != grant.status:
        changes["status"] = {"from": grant.status, "to": body.status}
        grant.status = body.status
    if body.funding_category is not None and body.funding_category.strip():
        cat = body.funding_category.strip().lower()
        if cat not in ALLOWED_FUNDING_CATEGORIES:
            raise validation_error([{"field": "funding_category", "code": "INVALID_VALUE", "message": "Invalid funding_category."}])
        grant.funding_category = cat
        changes["funding_category"] = cat
    if body.financial_year is not None:
        grant.financial_year = body.financial_year.strip() or None
        changes["financial_year"] = grant.financial_year
    for mf in ("sanctioned_amount", "released_amount", "opening_balance", "refunds_amount", "other_inflows", "other_outflows"):
        raw_val = getattr(body, mf)
        if raw_val is not None and raw_val != "":
            setattr(grant, mf, parse_api_money(raw_val, allow_zero=True))
            changes[mf] = str(getattr(grant, mf))
    if body.grant_conditions is not None:
        grant.grant_conditions = body.grant_conditions.strip() or None
        changes["grant_conditions"] = True

    grant.updated_at = datetime.now(tz=UTC)
    db.add(grant)

    await record_audit_event(
        db,
        event_type="grant.updated",
        entity_type="grant",
        entity_id=grant.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary=changes or {"updated": True},
        request_id=request_id,
    )
    await db.commit()

    summary = await get_grant_financial_summary(db, org_id, grant)
    payload = _grant_base_response(grant)
    payload["financial_summary"] = summary.to_dict(grant.currency)
    return {"data": payload, "request_id": request_id}


class CreateInstallmentRequest(BaseModel):
    installment_number: int = 1
    tranche_reference: str | None = None
    financial_year: str | None = None
    sanctioned_amount: Any
    released_amount: Any | None = None
    release_date: date | None = None
    status: str = "released"

    @field_validator("status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        c = v.strip().lower()
        if c not in {"planned", "released", "received", "cancelled"}:
            raise ValueError("status must be planned, released, received, or cancelled.")
        return c


def _serialize_installment(r: GrantInstallment) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "grant_id": str(r.grant_id),
        "installment_number": r.installment_number,
        "tranche_reference": r.tranche_reference,
        "financial_year": r.financial_year,
        "sanctioned_amount": format_money_str(r.sanctioned_amount),
        "released_amount": format_money_str(r.released_amount) if r.released_amount is not None else None,
        "currency": r.currency,
        "release_date": r.release_date.isoformat() if r.release_date else None,
        "status": r.status,
        "created_at": r.created_at.isoformat(),
    }


@router.get("/organizations/{org_id}/grants/{grant_id}/installments", status_code=200)
async def list_grant_installments(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List grant release installments/tranches for a grant."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    rows = (
        await db.execute(
            select(GrantInstallment)
            .where(GrantInstallment.organization_id == org_id, GrantInstallment.grant_id == grant_id)
            .order_by(GrantInstallment.installment_number.asc(), GrantInstallment.created_at.asc())
        )
    ).scalars().all()
    return {
        "data": [_serialize_installment(r) for r in rows],
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/grants/{grant_id}/installments", status_code=201)
async def create_grant_installment(
    org_id: UUID,
    grant_id: UUID,
    body: CreateInstallmentRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Record a grant release installment/tranche."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (await db.execute(select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id))).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    now = datetime.now(tz=UTC)
    inst = GrantInstallment(
        id=uuid.uuid4(),
        organization_id=org_id,
        grant_id=grant_id,
        installment_number=max(1, body.installment_number),
        tranche_reference=body.tranche_reference.strip() if body.tranche_reference else None,
        financial_year=body.financial_year.strip() if body.financial_year else grant.financial_year,
        sanctioned_amount=parse_api_money(body.sanctioned_amount, allow_zero=True),
        released_amount=parse_api_money(body.released_amount, allow_zero=True) if body.released_amount is not None else None,
        release_date=body.release_date,
        currency=grant.currency,
        status=body.status,
        created_at=now,
    )
    db.add(inst)
    await record_audit_event(
        db,
        event_type="grant_installment.created",
        entity_type="grant_installment",
        entity_id=inst.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "grant_id": str(grant_id),
            "installment_number": inst.installment_number,
            "sanctioned_amount": format_money_str(inst.sanctioned_amount),
        },
        request_id=request_id,
    )
    await db.commit()
    return {
        "data": _serialize_installment(inst),
        "request_id": request_id,
    }


# ---------------------------------------------------------------------------
# Funding Receipts Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/grants/{grant_id}/receipts", status_code=200)
async def list_funding_receipts(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List funding receipts recorded against a grant."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    base_query = select(FundingReceipt).where(
        FundingReceipt.organization_id == org_id,
        FundingReceipt.grant_id == grant_id,
    )
    total = int(
        (await db.execute(select(func.count()).select_from(base_query.subquery()))).scalar_one()
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    receipts = (
        await db.execute(
            base_query.order_by(FundingReceipt.received_date.desc(), FundingReceipt.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    summary = await get_grant_financial_summary(db, org_id, grant)

    return {
        "data": [_receipt_response(r) for r in receipts],
        "summary": summary.to_dict(grant.currency),
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/grants/{grant_id}/receipts", status_code=201)
async def create_funding_receipt(
    org_id: UUID,
    grant_id: UUID,
    body: CreateReceiptRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    """
    Record actual funds received against a grant.
    Supports idempotent retries via Idempotency-Key header or body field.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    idem_key = (body.idempotency_key or idempotency_key_header or "").strip() or None
    ref_num = body.reference_number.strip() if body.reference_number else None
    src_ref = body.funding_source_reference.strip() if body.funding_source_reference else None
    desc = body.description.strip() if body.description else None

    if idem_key:
        existing = (
            await db.execute(
                select(FundingReceipt).where(
                    FundingReceipt.organization_id == org_id,
                    FundingReceipt.grant_id == grant_id,
                    FundingReceipt.idempotency_key == idem_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            same_payload = (
                to_decimal_money(existing.amount) == body.amount
                and existing.received_date == body.received_date
                and (existing.reference_number or None) == ref_num
            )
            if not same_payload:
                raise duplicate_resource(
                    "Idempotency key already exists for this grant with different receipt details."
                )
            response.status_code = 200
            summary = await get_grant_financial_summary(db, org_id, grant)
            return {
                "data": _receipt_response(existing),
                "summary": summary.to_dict(grant.currency),
                "idempotent_replay": True,
                "request_id": request_id,
            }

    now = datetime.now(tz=UTC)
    receipt = FundingReceipt(
        organization_id=org_id,
        grant_id=grant_id,
        amount=body.amount,
        received_date=body.received_date,
        reference_number=ref_num,
        funding_source_reference=src_ref,
        idempotency_key=idem_key,
        description=desc,
        created_by=current_user.id,
        created_at=now,
    )
    db.add(receipt)

    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise duplicate_resource("Duplicate funding receipt detected for this idempotency key.") from exc

    await record_audit_event(
        db,
        event_type="funding_receipt.created",
        entity_type="funding_receipt",
        entity_id=receipt.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "grant_id": str(grant_id),
            "amount": format_money_str(receipt.amount),
            "received_date": receipt.received_date.isoformat(),
            "reference_number": receipt.reference_number,
        },
        request_id=request_id,
    )
    await db.commit()

    summary = await get_grant_financial_summary(db, org_id, grant)
    return {
        "data": _receipt_response(receipt),
        "summary": summary.to_dict(grant.currency),
        "request_id": request_id,
    }


# ---------------------------------------------------------------------------
# Budget Allocations & Revision History Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/grants/{grant_id}/allocations", status_code=200)
async def list_grant_allocations(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    include_history: bool = Query(default=False),
    project_id: UUID | None = Query(default=None),
    category: str | None = Query(default=None, max_length=100),
) -> dict[str, Any]:
    """List budget allocations for a grant (current only by default)."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    stmt = (
        select(BudgetAllocation, Project.name)
        .join(Project, Project.id == BudgetAllocation.project_id)
        .where(
            BudgetAllocation.organization_id == org_id,
            BudgetAllocation.grant_id == grant_id,
        )
    )
    if not include_history:
        stmt = stmt.where(BudgetAllocation.is_current.is_(True))
    if project_id is not None:
        stmt = stmt.where(BudgetAllocation.project_id == project_id)
    if category and category.strip():
        stmt = stmt.where(BudgetAllocation.category.ilike(f"%{category.strip()}%"))

    rows = (
        await db.execute(
            stmt.order_by(
                Project.name,
                BudgetAllocation.category,
                BudgetAllocation.revision_number.desc(),
            )
        )
    ).all()

    data = [_allocation_response(alloc, project_name=proj_name) for alloc, proj_name in rows]

    # Category summary computed strictly from is_current=True rows for the grant
    cat_rows = (
        await db.execute(
            select(
                BudgetAllocation.category,
                func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
            )
            .where(
                BudgetAllocation.organization_id == org_id,
                BudgetAllocation.grant_id == grant_id,
                BudgetAllocation.is_current.is_(True),
            )
            .group_by(BudgetAllocation.category)
            .order_by(BudgetAllocation.category)
        )
    ).all()
    by_category = [
        {"category": r[0], "allocated_amount": format_money_str(to_decimal_money(r[1]))}
        for r in cat_rows
    ]
    total_allocated = sum((to_decimal_money(r[1]) for r in cat_rows), ZERO)
    award = to_decimal_money(grant.award_amount)

    return {
        "data": data,
        "summary": {
            "currency": grant.currency,
            "award_amount": format_money_str(award),
            "total_allocated": format_money_str(total_allocated),
            "unallocated_award": format_money_str(award - total_allocated),
            "by_category": by_category,
        },
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/grants/{grant_id}/allocations", status_code=201)
async def create_budget_allocation(
    org_id: UUID,
    grant_id: UUID,
    body: CreateAllocationRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Create an initial current budget allocation for (grant, project, category).
    Cross-organization project/grant references are rejected at both API and DB levels.
    If a current allocation already exists for this combination, returns 409; use /revisions instead.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    # Enforce same-organization project relationship
    project = (
        await db.execute(
            select(Project).where(
                Project.id == body.project_id,
                Project.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if project is None:
        raise validation_error(
            [
                {
                    "field": "project_id",
                    "code": "INVALID_PROJECT_REFERENCE",
                    "message": "The referenced project does not exist within this organization.",
                }
            ]
        )

    existing_current = (
        await db.execute(
            select(BudgetAllocation.id).where(
                BudgetAllocation.organization_id == org_id,
                BudgetAllocation.grant_id == grant_id,
                BudgetAllocation.project_id == body.project_id,
                func.lower(BudgetAllocation.category) == body.category.lower(),
                BudgetAllocation.is_current.is_(True),
            )
        )
    ).scalar_one_or_none()
    if existing_current is not None:
        raise duplicate_resource(
            "An active allocation already exists for this grant, project, and category. Create a revision instead."
        )

    now = datetime.now(tz=UTC)
    eff_date = body.effective_date or now.date()

    alloc = BudgetAllocation(
        organization_id=org_id,
        grant_id=grant_id,
        project_id=body.project_id,
        category=body.category,
        allocated_amount=body.allocated_amount,
        effective_date=eff_date,
        notes=body.notes.strip() if body.notes else None,
        revision_number=1,
        supersedes_allocation_id=None,
        is_current=True,
        created_by=current_user.id,
        created_at=now,
    )
    db.add(alloc)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise duplicate_resource(
            "An active allocation already exists for this grant, project, and category."
        ) from exc

    await record_audit_event(
        db,
        event_type="budget_allocation.created",
        entity_type="budget_allocation",
        entity_id=alloc.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "grant_id": str(grant_id),
            "project_id": str(body.project_id),
            "category": alloc.category,
            "allocated_amount": format_money_str(alloc.allocated_amount),
            "revision_number": 1,
        },
        request_id=request_id,
    )
    await db.commit()

    return {
        "data": _allocation_response(alloc, project_name=project.name),
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/allocations/{allocation_id}/history", status_code=200)
async def get_allocation_history(
    org_id: UUID,
    allocation_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return full immutable revision chain for an allocation."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    target = (
        await db.execute(
            select(BudgetAllocation).where(
                BudgetAllocation.id == allocation_id,
                BudgetAllocation.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if target is None:
        raise not_found("BudgetAllocation")

    # Enforce reviewer scope if reviewer
    await authorize_org_financial_read(
        db,
        current_user.id,
        org_id,
        grant_id=target.grant_id,
        project_id=target.project_id,
    )

    rows = (
        await db.execute(
            select(BudgetAllocation, Project.name)
            .join(Project, Project.id == BudgetAllocation.project_id)
            .where(
                BudgetAllocation.organization_id == org_id,
                BudgetAllocation.grant_id == target.grant_id,
                BudgetAllocation.project_id == target.project_id,
                BudgetAllocation.category == target.category,
            )
            .order_by(BudgetAllocation.revision_number.desc())
        )
    ).all()

    return {
        "data": [_allocation_response(a, project_name=proj_name) for a, proj_name in rows],
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/allocations/{allocation_id}/revisions", status_code=201)
async def revise_budget_allocation(
    org_id: UUID,
    allocation_id: UUID,
    body: ReviseAllocationRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Create a new budget allocation revision, atomically superseding the current version.
    Uses SELECT ... FOR UPDATE row locking to prevent concurrent conflicting revisions.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    target = (
        await db.execute(
            select(BudgetAllocation)
            .where(
                BudgetAllocation.id == allocation_id,
                BudgetAllocation.organization_id == org_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()

    if target is None:
        raise not_found("BudgetAllocation")

    if not target.is_current:
        raise state_conflict(
            "This budget allocation version has already been superseded. Please revise the current version."
        )

    project = (
        await db.execute(
            select(Project).where(
                Project.id == target.project_id,
                Project.organization_id == org_id,
            )
        )
    ).scalar_one()

    now = datetime.now(tz=UTC)
    eff_date = body.effective_date or now.date()

    # Supersede existing current version and flush BEFORE inserting new is_current=True
    previous_amount = target.allocated_amount
    target.is_current = False
    db.add(target)
    await db.flush()

    new_alloc = BudgetAllocation(
        organization_id=org_id,
        grant_id=target.grant_id,
        project_id=target.project_id,
        category=target.category,
        allocated_amount=body.allocated_amount,
        effective_date=eff_date,
        notes=body.notes.strip() if body.notes else None,
        revision_number=target.revision_number + 1,
        supersedes_allocation_id=target.id,
        is_current=True,
        created_by=current_user.id,
        created_at=now,
    )
    db.add(new_alloc)

    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise state_conflict("Concurrent revision detected; please refresh and retry.") from exc

    await record_audit_event(
        db,
        event_type="budget_allocation.revised",
        entity_type="budget_allocation",
        entity_id=new_alloc.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "grant_id": str(target.grant_id),
            "project_id": str(target.project_id),
            "category": target.category,
            "previous_allocation_id": str(target.id),
            "previous_revision": target.revision_number,
            "new_revision": new_alloc.revision_number,
            "previous_amount": format_money_str(previous_amount),
            "new_amount": format_money_str(new_alloc.allocated_amount),
        },
        request_id=request_id,
    )
    await db.commit()

    return {
        "data": _allocation_response(new_alloc, project_name=project.name),
        "request_id": request_id,
    }
