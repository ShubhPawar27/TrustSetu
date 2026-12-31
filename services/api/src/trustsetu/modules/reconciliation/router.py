"""
GrantTrace deterministic reconciliation router — TrustSetu360 × JANVISHWAS.

Routes (mounted under /api/v1):
  POST /organizations/{org_id}/grants/{grant_id}/reconciliations
  GET  /organizations/{org_id}/grants/{grant_id}/reconciliations
  GET  /organizations/{org_id}/reconciliations/summary
  GET  /organizations/{org_id}/reconciliations/{run_id}
  GET  /organizations/{org_id}/reconciliations/{run_id}/findings
  GET  /organizations/{org_id}/findings/{finding_id}
  POST /organizations/{org_id}/grants/{grant_id}/reported-balances
  GET  /organizations/{org_id}/grants/{grant_id}/reported-balances

Authorization:
- POST (initiate / create reported balance): NGO_ADMIN or NGO_FINANCE only; Reviewers -> 403.
- GET  (read): NGO_ADMIN, NGO_FINANCE, or scoped Reviewer -> 200.
- Cross-tenant / Platform Admin / Moderator -> 404 concealment.
- Out-of-scope Reviewer -> 403 ACCESS_DENIED.

Rate limiting (API.md §13):
- 5 reconciliation initiations per 10 minutes per organization.
"""
from __future__ import annotations

import logging
import math
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import AppError, not_found
from trustsetu.core.permissions import (
    authorize_org_financial_read,
    authorize_org_financial_write,
)
from trustsetu.models.finance import Grant, ReportedBalance
from trustsetu.models.identity import User
from trustsetu.models.review_publication import RuleRun
from trustsetu.modules.accounting.calculations import (
    get_grant_financial_summary,
    parse_api_money,
)
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.reconciliation.fingerprints import compute_input_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import build_input_snapshot
from trustsetu.modules.reconciliation.registry import RULESET_VERSION
from trustsetu.modules.reconciliation.repository import (
    _run_to_dto,
    get_finding_detail,
    get_findings_for_run,
    get_reported_balances,
    get_rule_run,
    get_rule_runs_for_grant,
    get_run_finding_stats,
)
from trustsetu.modules.reconciliation.schemas import (
    CreateReportedBalanceRequest,
    GrantReconciliationSummaryDto,
    InitiateReconciliationRequest,
    ReportedBalanceDto,
)
from trustsetu.modules.reconciliation.service import initiate_or_reuse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["GrantTrace deterministic reconciliation"])

# Provisional pilot rate limit (API.md §13): 5 reconciliations / 10 min per org
_RATE_WINDOW_SECONDS = 600.0
_MAX_RECON_PER_WINDOW = 5
_RECON_ORG_TIMESTAMPS: dict[UUID, list[float]] = defaultdict(list)


def reset_rate_limiter() -> None:
    """Reset reconciliation rate limiter (used in automated tests)."""
    _RECON_ORG_TIMESTAMPS.clear()


def _check_recon_rate_limit(org_id: UUID) -> None:
    now = time.monotonic()
    cutoff = now - _RATE_WINDOW_SECONDS
    recent = [ts for ts in _RECON_ORG_TIMESTAMPS[org_id] if ts > cutoff]
    if len(recent) >= _MAX_RECON_PER_WINDOW:
        _RECON_ORG_TIMESTAMPS[org_id] = recent
        raise AppError(
            status_code=429,
            code="RATE_LIMIT_EXCEEDED",
            message="Reconciliation rate limit exceeded for this organization (max 5 per 10 minutes).",
        )
    recent.append(now)
    _RECON_ORG_TIMESTAMPS[org_id] = recent


# ---------------------------------------------------------------------------
# Reconciliation Runs
# ---------------------------------------------------------------------------

@router.post(
    "/organizations/{org_id}/grants/{grant_id}/reconciliations",
    summary="Initiate or reuse a GrantTrace reconciliation run",
)
async def initiate_reconciliation(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: InitiateReconciliationRequest | None = Body(default=None),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    actor_id = current_user.id
    await authorize_org_financial_write(db, actor_id, org_id)
    await set_rls_context(db, str(actor_id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    _check_recon_rate_limit(org_id)

    req_body = body or InitiateReconciliationRequest()
    threshold_dec: Decimal | None = (
        Decimal(req_body.evidence_required_above_amount)
        if req_body.evidence_required_above_amount is not None
        else None
    )

    # Reset read-only transaction so snapshot can set REPEATABLE READ cleanly
    await db.rollback()

    run_dto, is_new = await initiate_or_reuse(
        db,
        organization_id=org_id,
        grant_id=grant_id,
        actor_id=actor_id,
        request_id=request_id,
        reporting_period_start=req_body.reporting_period_start,
        reporting_period_end=req_body.reporting_period_end,
        evidence_required_above_amount=threshold_dec,
        required_evidence_categories=req_body.required_evidence_categories,
    )
    response.status_code = 201 if is_new else 200
    return {
        "data": run_dto.model_dump(),
        "request_id": request_id,
    }


@router.get(
    "/organizations/{org_id}/reconciliations/summary",
    summary="Get latest reconciliation summary per grant for organization dashboard",
)
async def get_org_reconciliation_summary(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grants = (
        await db.execute(select(Grant).where(Grant.organization_id == org_id))
    ).scalars().all()

    # Filter grants if scoped reviewer
    if role == "REVIEWER":
        has_org_scope = any(a.scope_type == "organization" for a in assignments)
        if not has_org_scope:
            allowed_gids = {a.grant_id for a in assignments if a.scope_type == "grant" and a.grant_id}
            grants = [g for g in grants if g.id in allowed_gids]

    grant_ids = [g.id for g in grants]
    summaries: list[GrantReconciliationSummaryDto] = []

    if grant_ids:
        runs = (
            await db.execute(
                select(RuleRun)
                .where(
                    RuleRun.organization_id == org_id,
                    RuleRun.grant_id.in_(grant_ids),
                )
                .order_by(RuleRun.started_at.desc(), RuleRun.id.desc())
            )
        ).scalars().all()

        latest_by_grant: dict[UUID, RuleRun] = {}
        for r in runs:
            if r.grant_id not in latest_by_grant:
                latest_by_grant[r.grant_id] = r

        latest_run_ids = [r.id for r in latest_by_grant.values()]
        cnt_map, by_rule_map = await get_run_finding_stats(db, latest_run_ids)

        for g in grants:
            lr = latest_by_grant.get(g.id)
            if lr is None:
                summaries.append(GrantReconciliationSummaryDto(grant_id=str(g.id)))
                continue

            is_stale = False
            if lr.status == "completed":
                snap = await build_input_snapshot(
                    db,
                    organization_id=org_id,
                    grant_id=g.id,
                    ruleset_version=RULESET_VERSION,
                )
                curr_fp = compute_input_fingerprint(snap.to_fingerprint_dict())
                is_stale = (lr.input_fingerprint != curr_fp) or (
                    lr.ruleset_version != RULESET_VERSION
                )

            summaries.append(
                GrantReconciliationSummaryDto(
                    grant_id=str(g.id),
                    latest_run_id=str(lr.id),
                    latest_run_status=lr.status,
                    ruleset_version=lr.ruleset_version,
                    completed_at=lr.completed_at.isoformat() if lr.completed_at else None,
                    started_at=lr.started_at.isoformat(),
                    finding_count=cnt_map.get(lr.id, 0),
                    findings_by_rule=by_rule_map.get(lr.id, {}),
                    is_stale=is_stale,
                )
            )

    return {
        "data": [s.model_dump() for s in summaries],
        "request_id": request_id,
    }


@router.get(
    "/organizations/{org_id}/grants/{grant_id}/reconciliations",
    summary="List reconciliation runs for a grant",
)
async def list_reconciliations(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    # Compute current live fingerprint (with default config) to detect staleness
    snap = await build_input_snapshot(
        db,
        organization_id=org_id,
        grant_id=grant_id,
        ruleset_version=RULESET_VERSION,
    )
    current_fp = compute_input_fingerprint(snap.to_fingerprint_dict())

    dtos, total = await get_rule_runs_for_grant(
        db,
        org_id,
        grant_id,
        page=page,
        page_size=page_size,
        current_fingerprint=current_fp,
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [d.model_dump() for d in dtos],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "current_input_fingerprint": current_fp,
        "ruleset_version": RULESET_VERSION,
        "request_id": request_id,
    }


@router.get(
    "/organizations/{org_id}/reconciliations/{run_id}",
    summary="Get a reconciliation run detail",
)
async def get_reconciliation_run(
    org_id: UUID,
    run_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    _, role, _ = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    run = await get_rule_run(db, org_id, run_id)
    if role == "REVIEWER":
        await authorize_org_financial_read(db, current_user.id, org_id, grant_id=run.grant_id)

    cnt_map, by_rule_map = await get_run_finding_stats(db, [run_id])

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == run.grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    fin_metrics = (
        (await get_grant_financial_summary(db, org_id, grant)).to_dict(currency=grant.currency)
        if grant
        else None
    )

    is_stale = False
    if run.status == "completed":
        snap = await build_input_snapshot(
            db,
            organization_id=org_id,
            grant_id=run.grant_id,
            ruleset_version=RULESET_VERSION,
        )
        curr_fp = compute_input_fingerprint(snap.to_fingerprint_dict())
        is_stale = (run.input_fingerprint != curr_fp) or (
            run.ruleset_version != RULESET_VERSION
        )

    dto = _run_to_dto(
        run,
        cnt_map.get(run_id, 0),
        by_rule_map.get(run_id, {}),
        is_stale=is_stale,
        financial_summary=fin_metrics,
    )
    return {
        "data": dto.model_dump(),
        "request_id": request_id,
    }


@router.get(
    "/organizations/{org_id}/reconciliations/{run_id}/findings",
    summary="List findings for a reconciliation run",
)
async def list_findings(
    org_id: UUID,
    run_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    rule_code: str | None = Query(default=None, description="Filter by rule code (e.g. RULE-01)"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    _, role, _ = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    run = await get_rule_run(db, org_id, run_id)
    if role == "REVIEWER":
        await authorize_org_financial_read(db, current_user.id, org_id, grant_id=run.grant_id)

    dtos, total = await get_findings_for_run(
        db,
        org_id,
        run_id,
        rule_code_filter=rule_code,
        page=page,
        page_size=page_size,
        grant_id=str(run.grant_id),
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [d.model_dump() for d in dtos],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "request_id": request_id,
    }


@router.get(
    "/organizations/{org_id}/findings/{finding_id}",
    summary="Get finding detail with supporting records",
)
async def get_finding(
    org_id: UUID,
    finding_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    _, role, _ = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    dto, grant_id = await get_finding_detail(db, org_id, finding_id)
    if role == "REVIEWER":
        await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)

    return {
        "data": dto.model_dump(),
        "request_id": request_id,
    }


# ---------------------------------------------------------------------------
# Reported Balances (for RULE-05)
# ---------------------------------------------------------------------------

@router.post(
    "/organizations/{org_id}/grants/{grant_id}/reported-balances",
    status_code=201,
    summary="Submit a reported balance for RULE-05 evaluation",
)
async def create_reported_balance(
    org_id: UUID,
    grant_id: UUID,
    body: CreateReportedBalanceRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    reported_amount = parse_api_money(body.reported_amount, allow_zero=True)

    now = datetime.now(UTC)
    rb = ReportedBalance(
        id=uuid.uuid4(),
        organization_id=org_id,
        grant_id=grant_id,
        balance_type=body.balance_type,
        reported_amount=reported_amount,
        reporting_period_start=body.reporting_period_start,
        reporting_period_end=body.reporting_period_end,
        source_description=body.source_description,
        created_by=current_user.id,
        created_at=now,
    )
    db.add(rb)

    await record_audit_event(
        db,
        event_type="reported_balance.created",
        entity_type="reported_balance",
        entity_id=rb.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "grant_id": str(grant_id),
            "balance_type": body.balance_type,
            "reported_amount": str(reported_amount),
        },
        request_id=request_id,
    )

    await db.commit()

    dto = ReportedBalanceDto(
        id=str(rb.id),
        organization_id=str(rb.organization_id),
        grant_id=str(rb.grant_id),
        balance_type=rb.balance_type,
        reported_amount=f"{rb.reported_amount:.2f}",
        reporting_period_start=(
            rb.reporting_period_start.isoformat() if rb.reporting_period_start else None
        ),
        reporting_period_end=(
            rb.reporting_period_end.isoformat() if rb.reporting_period_end else None
        ),
        source_description=rb.source_description,
        created_by=str(rb.created_by) if rb.created_by else None,
        created_at=rb.created_at.isoformat(),
    )
    return {
        "data": dto.model_dump(),
        "request_id": request_id,
    }


@router.get(
    "/organizations/{org_id}/grants/{grant_id}/reported-balances",
    summary="List reported balances for a grant",
)
async def list_reported_balances(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await authorize_org_financial_read(db, current_user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    dtos, total = await get_reported_balances(
        db, org_id, grant_id, page=page, page_size=page_size
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [d.model_dump() for d in dtos],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "request_id": request_id,
    }
