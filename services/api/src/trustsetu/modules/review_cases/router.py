"""
FastAPI Router for Reviewer Cases & NGO Clarification — TrustSetu360 × JANVISHWAS (Phase 11).

Endpoints:
- GET  /review/workload
- GET  /review/cases
- GET  /review/cases/{case_id}
- POST /review/cases/{case_id}/actions
- GET  /review/cases/{case_id}/events
- POST /review/cases
- POST /review/cases/{case_id}/assign
- GET  /admin/review-cases
- POST /organizations/{org_id}/findings/{finding_id}/review-case
- GET  /organizations/{org_id}/review-cases
- GET  /organizations/{org_id}/review-cases/{case_id}
- POST /organizations/{org_id}/review-cases/{case_id}/responses
"""
from __future__ import annotations

import math
import time
import uuid
from collections import defaultdict
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import AppError, access_denied, not_found, validation_error
from trustsetu.core.permissions import (
    PLATFORM_ADMIN,
    active_membership_filters,
    authorize_org_financial_write,
    require_platform_role,
)
from trustsetu.models.identity import OrganizationMembership, PlatformRole, User
from trustsetu.models.review_publication import ReviewCase
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.review_cases.assignment_service import (
    assign_reviewer_to_case,
    create_case_for_finding,
)
from trustsetu.modules.review_cases.permissions import (
    assignment_covers_scope,
    authorize_reviewer_case_access,
    get_finding_scope_requirements,
    get_reviewer_active_assignments,
)
from trustsetu.modules.review_cases.repository import (
    clear_org_rls_context,
    get_admin_review_cases_list,
    get_case_detail_dto,
    get_case_events,
    get_ngo_cases_list,
    get_reviewer_queue,
    get_reviewer_workload,
)
from trustsetu.modules.review_cases.schemas import (
    AssignReviewCaseRequest,
    CreateReviewCaseRequest,
    NgoCaseResponseRequest,
    ReviewerCaseActionRequest,
)
from trustsetu.modules.review_cases.service import (
    execute_reviewer_action,
    submit_ngo_response,
)
from trustsetu.modules.review_cases.state_machine import ALL_CASE_STATUSES

router = APIRouter(tags=["Reviewer cases and clarification"])

# In-memory sliding-window rate limiter on case action mutations
_ACTION_WINDOW_SECONDS = 60.0
_MAX_ACTIONS_PER_WINDOW = 60
_ACTION_TIMESTAMPS: dict[UUID, list[float]] = defaultdict(list)


def reset_review_rate_limiter() -> None:
    """Reset review case action rate limiter (for automated tests)."""
    _ACTION_TIMESTAMPS.clear()


def _enforce_case_action_rate_limit(user_id: UUID) -> None:
    now = time.monotonic()
    cutoff = now - _ACTION_WINDOW_SECONDS
    recent = [ts for ts in _ACTION_TIMESTAMPS[user_id] if ts > cutoff]
    if len(recent) >= _MAX_ACTIONS_PER_WINDOW:
        _ACTION_TIMESTAMPS[user_id] = recent
        raise AppError(
            status_code=429,
            code="RATE_LIMITED",
            message="Too many review case actions in a short window. Please wait briefly and retry.",
        )
    recent.append(now)
    _ACTION_TIMESTAMPS[user_id] = recent


async def _is_platform_admin(db: AsyncSession, user_id: UUID) -> bool:
    hit = (
        await db.execute(
            select(PlatformRole.id)
            .where(
                PlatformRole.user_id == user_id,
                PlatformRole.role == PLATFORM_ADMIN,
                PlatformRole.revoked_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return hit is not None


async def _authorize_case_creator(
    db: AsyncSession,
    *,
    user_id: UUID,
    finding_id: UUID,
    expected_org_id: UUID | None,
    has_initial_reviewer: bool,
) -> tuple[UUID, bool]:
    """
    Authorize creation of a ReviewCase for a finding.
    Allowed: active NGO member in the finding's org, active scoped Reviewer covering
    the finding, or PLATFORM_ADMIN.
    Only PLATFORM_ADMIN may specify assigned_reviewer_user_id on creation (D-05).
    Unrelated callers receive 404 concealment.
    """
    is_admin = await _is_platform_admin(db, user_id)

    finding, _, scope_info = await get_finding_scope_requirements(
        db, finding_id, expected_org_id=expected_org_id
    )
    org_id = finding.organization_id

    if is_admin:
        return org_id, True

    member = (
        await db.execute(
            select(OrganizationMembership.id)
            .where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.role.in_(["NGO_ADMIN", "NGO_FINANCE"]),
                *active_membership_filters(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if member is not None:
        if has_initial_reviewer:
            raise access_denied("Only Platform Administrators may assign reviewers to review cases.")
        return org_id, False

    assignments = await get_reviewer_active_assignments(db, user_id, organization_id=org_id)
    if assignments:
        if not assignment_covers_scope(assignments, scope_info):
            raise access_denied("Your reviewer assignment does not cover this finding's scope.")
        if has_initial_reviewer:
            raise access_denied("Only Platform Administrators may assign reviewers to review cases.")
        return org_id, False

    raise not_found("Finding")


# ---------------------------------------------------------------------------
# Reviewer Queue, Detail, Actions & Timeline
# ---------------------------------------------------------------------------

@router.get("/review/workload")
async def get_reviewer_workload_endpoint(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await clear_org_rls_context(db, str(current_user.id))

    assignments = await get_reviewer_active_assignments(db, current_user.id)
    if not assignments:
        raise access_denied("Active reviewer assignment is required to access the reviewer workspace.")

    workload = await get_reviewer_workload(
        db,
        reviewer_user_id=current_user.id,
        active_assignments=assignments,
    )
    return {
        "data": workload.model_dump(),
        "request_id": request_id,
    }


@router.get("/review/cases")
async def list_reviewer_cases(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status: str | None = Query(default=None),
    organization_id: UUID | None = Query(default=None),
    grant_id: UUID | None = Query(default=None),
    rule_code: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await clear_org_rls_context(db, str(current_user.id))

    if status is not None and status not in ALL_CASE_STATUSES:
        raise validation_error(
            [{"field": "status", "code": "INVALID_STATUS", "message": f"Unsupported status filter '{status}'."}]
        )

    assignments = await get_reviewer_active_assignments(db, current_user.id)
    if not assignments:
        raise access_denied("Active reviewer assignment is required to view review cases.")

    if organization_id is not None and organization_id not in {a.organization_id for a in assignments}:
        raise access_denied("You do not hold an active reviewer assignment for that organization.")

    items, total = await get_reviewer_queue(
        db,
        reviewer_user_id=current_user.id,
        active_assignments=assignments,
        status_filter=status,
        organization_id=organization_id,
        grant_id=grant_id,
        rule_code=rule_code,
        page=page,
        page_size=page_size,
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [item.model_dump() for item in items],
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "request_id": request_id,
    }


@router.get("/review/cases/{case_id}")
async def get_reviewer_case_detail(
    case_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await clear_org_rls_context(db, str(current_user.id))

    review_case, finding, rule_run, scope_info = await authorize_reviewer_case_access(
        db, current_user.id, case_id
    )
    await set_rls_context(db, str(current_user.id), str(review_case.organization_id))

    detail = await get_case_detail_dto(
        db,
        review_case=review_case,
        finding=finding,
        rule_run=rule_run,
        scope_info=scope_info,
        include_internal_notes=True,
        actor_kind="REVIEWER",
    )
    return {
        "data": detail.model_dump(),
        "request_id": request_id,
    }


@router.post("/review/cases/{case_id}/actions")
async def perform_reviewer_case_action(
    case_id: UUID,
    body: ReviewerCaseActionRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    _enforce_case_action_rate_limit(current_user.id)
    await clear_org_rls_context(db, str(current_user.id))

    updated_case = await execute_reviewer_action(
        db,
        case_id=case_id,
        actor_user_id=current_user.id,
        action=body.action,
        message=body.message,
        document_version_id=body.document_version_id,
        expected_version=body.expected_version,
        request_id=request_id,
    )

    # Return full updated case detail DTO
    review_case, finding, rule_run, scope_info = await authorize_reviewer_case_access(
        db, current_user.id, updated_case.id
    )
    detail = await get_case_detail_dto(
        db,
        review_case=review_case,
        finding=finding,
        rule_run=rule_run,
        scope_info=scope_info,
        include_internal_notes=True,
        actor_kind="REVIEWER",
    )
    return {
        "data": detail.model_dump(),
        "request_id": request_id,
    }


@router.get("/review/cases/{case_id}/events")
async def get_reviewer_case_events(
    case_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await clear_org_rls_context(db, str(current_user.id))

    review_case, _, _, _ = await authorize_reviewer_case_access(
        db, current_user.id, case_id
    )
    await set_rls_context(db, str(current_user.id), str(review_case.organization_id))

    events = await get_case_events(
        db,
        case_id=review_case.id,
        org_id=review_case.organization_id,
        include_internal_notes=True,
    )
    return {
        "data": [ev.model_dump() for ev in events],
        "request_id": request_id,
    }


# ---------------------------------------------------------------------------
# Case Creation & Platform Admin Assignment
# ---------------------------------------------------------------------------

def _serialize_case_summary(rc: ReviewCase, *, created: bool | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": str(rc.id),
        "organization_id": str(rc.organization_id),
        "finding_id": str(rc.finding_id),
        "assigned_reviewer_user_id": (
            str(rc.assigned_reviewer_user_id) if rc.assigned_reviewer_user_id else None
        ),
        "status": rc.status,
        "version": rc.version,
        "created_at": rc.created_at.isoformat(),
        "updated_at": rc.updated_at.isoformat(),
        "closed_at": rc.closed_at.isoformat() if rc.closed_at else None,
    }
    if created is not None:
        payload["created"] = created
    return payload


@router.post("/review/cases")
async def create_review_case_endpoint(
    body: CreateReviewCaseRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    org_id, _ = await _authorize_case_creator(
        db,
        user_id=current_user.id,
        finding_id=body.finding_id,
        expected_org_id=body.organization_id,
        has_initial_reviewer=body.assigned_reviewer_user_id is not None,
    )
    rc, created_new = await create_case_for_finding(
        db,
        finding_id=body.finding_id,
        actor_user_id=current_user.id,
        request_id=request_id,
        expected_org_id=org_id,
        assigned_reviewer_user_id=body.assigned_reviewer_user_id,
    )
    response.status_code = 201 if created_new else 200
    return {
        "data": _serialize_case_summary(rc, created=created_new),
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/findings/{finding_id}/review-case")
async def create_review_case_for_finding_endpoint(
    org_id: UUID,
    finding_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: AssignReviewCaseRequest | None = Body(default=None),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    reviewer_uid = body.reviewer_user_id if body is not None else None

    _, _ = await _authorize_case_creator(
        db,
        user_id=current_user.id,
        finding_id=finding_id,
        expected_org_id=org_id,
        has_initial_reviewer=reviewer_uid is not None,
    )
    rc, created_new = await create_case_for_finding(
        db,
        finding_id=finding_id,
        actor_user_id=current_user.id,
        request_id=request_id,
        expected_org_id=org_id,
        assigned_reviewer_user_id=reviewer_uid,
    )
    response.status_code = 201 if created_new else 200
    return {
        "data": _serialize_case_summary(rc, created=created_new),
        "request_id": request_id,
    }


@router.post("/review/cases/{case_id}/assign")
async def assign_reviewer_endpoint(
    case_id: UUID,
    body: AssignReviewCaseRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    updated = await assign_reviewer_to_case(
        db,
        case_id=case_id,
        reviewer_user_id=body.reviewer_user_id,
        actor_user_id=current_user.id,
        request_id=request_id,
        note=body.note,
    )
    return {
        "data": _serialize_case_summary(updated),
        "request_id": request_id,
    }


@router.get("/admin/review-cases")
async def list_admin_review_cases(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    organization_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    unassigned_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)
    if status is not None and status not in ALL_CASE_STATUSES:
        raise validation_error(
            [{"field": "status", "code": "INVALID_STATUS", "message": f"Unsupported status filter '{status}'."}]
        )

    items, total = await get_admin_review_cases_list(
        db,
        organization_id=organization_id,
        status_filter=status,
        unassigned_only=unassigned_only,
        page=page,
        page_size=page_size,
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": items,
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "request_id": request_id,
    }


# ---------------------------------------------------------------------------
# NGO Clarification Inbox, Case Detail & Response Submission
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/review-cases")
async def list_ngo_review_cases(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status: str | None = Query(default=None),
    grant_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    if status is not None and status not in ALL_CASE_STATUSES:
        raise validation_error(
            [{"field": "status", "code": "INVALID_STATUS", "message": f"Unsupported status filter '{status}'."}]
        )

    items, total = await get_ngo_cases_list(
        db,
        org_id=org_id,
        status_filter=status,
        grant_id=grant_id,
        page=page,
        page_size=page_size,
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [item.model_dump() for item in items],
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/review-cases/{case_id}")
async def get_ngo_review_case_detail(
    org_id: UUID,
    case_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    review_case = (
        await db.execute(
            select(ReviewCase).where(
                ReviewCase.id == case_id,
                ReviewCase.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if review_case is None:
        raise not_found("Review case")

    finding, rule_run, scope_info = await get_finding_scope_requirements(
        db, review_case.finding_id, expected_org_id=org_id
    )
    detail = await get_case_detail_dto(
        db,
        review_case=review_case,
        finding=finding,
        rule_run=rule_run,
        scope_info=scope_info,
        include_internal_notes=False,  # Strictly hide internal reviewer notes from NGO
        actor_kind="NGO",
    )
    return {
        "data": detail.model_dump(),
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/review-cases/{case_id}/responses")
async def submit_ngo_clarification_response(
    org_id: UUID,
    case_id: UUID,
    body: NgoCaseResponseRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await authorize_org_financial_write(db, current_user.id, org_id)
    _enforce_case_action_rate_limit(current_user.id)

    updated_case = await submit_ngo_response(
        db,
        org_id=org_id,
        case_id=case_id,
        actor_user_id=current_user.id,
        message=body.message,
        document_version_id=body.document_version_id,
        clarification_event_id=body.clarification_event_id,
        expected_version=body.expected_version,
        request_id=request_id,
    )

    finding, rule_run, scope_info = await get_finding_scope_requirements(
        db, updated_case.finding_id, expected_org_id=org_id
    )
    detail = await get_case_detail_dto(
        db,
        review_case=updated_case,
        finding=finding,
        rule_run=rule_run,
        scope_info=scope_info,
        include_internal_notes=False,
        actor_kind="NGO",
    )
    return {
        "data": detail.model_dump(),
        "request_id": request_id,
    }
