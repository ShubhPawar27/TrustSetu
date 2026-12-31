"""
FastAPI Router for Controlled Disclosure & Moderation — TrustSetu360 × JANVISHWAS (Phase 12).

Endpoints (API.md §10):
- GET  /organizations/{org_id}/disclosures
- POST /organizations/{org_id}/disclosures
- GET  /organizations/{org_id}/disclosures/eligible-facts
- GET  /organizations/{org_id}/disclosures/{snapshot_id}
- PATCH /organizations/{org_id}/disclosures/{snapshot_id}
- POST /organizations/{org_id}/disclosures/{snapshot_id}/items
- PATCH /organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}
- DELETE /organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}
- POST /organizations/{org_id}/disclosures/{snapshot_id}/submit
- GET  /moderation/disclosures
- GET  /moderation/disclosures/{snapshot_id}
- POST /moderation/disclosures/{snapshot_id}/approve
- POST /moderation/disclosures/{snapshot_id}/return
- POST /moderation/disclosures/{snapshot_id}/retract
"""
from __future__ import annotations

import math
import time
import uuid
from collections import defaultdict
from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db
from trustsetu.core.errors import AppError, access_denied, not_found, validation_error
from trustsetu.core.permissions import (
    NGO_ADMIN,
    PUBLICATION_MODERATOR,
    active_membership_filters,
    authorize_org_financial_read,
    require_platform_role,
)
from trustsetu.models.identity import Organization, User
from trustsetu.models.review_publication import PublicSnapshot
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.disclosures.cache_invalidation import set_private_no_store_headers
from trustsetu.modules.disclosures.publication_service import (
    approve_and_publish_snapshot,
    retract_published_snapshot,
    return_submitted_snapshot,
)
from trustsetu.modules.disclosures.repository import (
    get_disclosure_detail_dto,
    get_moderator_queue,
    get_org_disclosures_list,
    serialize_snapshot_item,
    set_moderation_rls,
    set_org_disclosure_rls,
)
from trustsetu.modules.disclosures.schemas import (
    CreateDisclosureItemRequest,
    CreateDisclosureRequest,
    ModeratorApproveRequest,
    ModeratorReasonRequest,
    SubmitDisclosureRequest,
    UpdateDisclosureItemRequest,
    UpdateDisclosureRequest,
)
from trustsetu.modules.disclosures.service import (
    add_disclosure_item,
    create_disclosure_draft,
    get_eligible_facts_catalog,
    remove_disclosure_item,
    submit_disclosure_snapshot,
    update_disclosure_draft,
    update_disclosure_item,
)
from trustsetu.modules.disclosures.state_machine import ALL_DISCLOSURE_STATUSES

router = APIRouter(tags=["Disclosure approval and publication"])

_DISCLOSURE_WINDOW_SECONDS = 60.0
_MAX_DISCLOSURE_MUTATIONS = 60
_DISCLOSURE_TIMESTAMPS: dict[UUID, list[float]] = defaultdict(list)


def reset_disclosure_rate_limiter() -> None:
    _DISCLOSURE_TIMESTAMPS.clear()


def _enforce_rate_limit(user_id: UUID) -> None:
    now = time.monotonic()
    cutoff = now - _DISCLOSURE_WINDOW_SECONDS
    recent = [ts for ts in _DISCLOSURE_TIMESTAMPS[user_id] if ts > cutoff]
    if len(recent) >= _MAX_DISCLOSURE_MUTATIONS:
        _DISCLOSURE_TIMESTAMPS[user_id] = recent
        raise AppError(
            status_code=429,
            code="RATE_LIMITED",
            message="Too many disclosure actions in a short window. Please wait briefly and retry.",
        )
    recent.append(now)
    _DISCLOSURE_TIMESTAMPS[user_id] = recent


async def _authorize_ngo_disclosure_read(db: AsyncSession, user_id: UUID, org_id: UUID) -> str:
    """
    Allow active NGO_ADMIN and NGO_FINANCE members of org_id to view disclosure drafts & previews.
    Deny scoped reviewers (403) and conceal from unrelated users/admins/moderators (404).
    """
    _, role, _ = await authorize_org_financial_read(db, user_id, org_id)
    if role == "REVIEWER":
        raise access_denied(
            "Reviewers access published JANVISHWAS profiles and assigned cases rather than private NGO drafts."
        )
    return role


async def _authorize_ngo_disclosure_write(db: AsyncSession, user_id: UUID, org_id: UUID) -> None:
    """
    Strict NGO_ADMIN-only write/submission authority per API.md §10 & ROLE_PERMISSION_MATRIX.md.
    Conceals org existence with 404 for non-members/cross-tenant/admins/moderators; returns 403 to NGO_FINANCE/REVIEWER.
    """
    org = (
        await db.execute(select(Organization.id).where(Organization.id == org_id))
    ).scalar_one_or_none()
    if org is None:
        raise not_found("Organization")

    # Check if caller has ANY active org membership first (to distinguish 403 vs 404 concealment)
    from trustsetu.models.identity import OrganizationMembership

    mem = (
        await db.execute(
            select(OrganizationMembership.role)
            .where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == user_id,
                *active_membership_filters(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if mem is None:
        raise not_found("Organization")
    if mem != NGO_ADMIN:
        raise access_denied("Only an NGO Administrator may create, modify, or submit public disclosures.")


# ---------------------------------------------------------------------------
# NGO Disclosure Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/disclosures")
async def list_org_disclosures(
    org_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_read(db, current_user.id, org_id)
    await set_org_disclosure_rls(db, str(current_user.id), str(org_id))

    if status is not None and status not in ALL_DISCLOSURE_STATUSES:
        raise validation_error(
            [{"field": "status", "code": "INVALID_STATUS", "message": f"Invalid status filter '{status}'."}]
        )

    items, total = await get_org_disclosures_list(
        db, org_id=org_id, status_filter=status, page=page, page_size=page_size
    )
    set_private_no_store_headers(response)
    return {
        "data": [item.model_dump() for item in items],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": math.ceil(total / page_size) if total > 0 else 0,
        },
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/disclosures/eligible-facts")
async def get_disclosure_eligible_facts(
    org_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    period_start: date | None = Query(default=None),
    period_end: date | None = Query(default=None),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_read(db, current_user.id, org_id)
    await set_org_disclosure_rls(db, str(current_user.id), str(org_id))

    catalog = await get_eligible_facts_catalog(
        db, org_id=org_id, period_start=period_start, period_end=period_end
    )
    set_private_no_store_headers(response)
    return {"data": catalog, "request_id": request_id}


@router.post("/organizations/{org_id}/disclosures", status_code=201)
async def create_org_disclosure(
    org_id: UUID,
    body: CreateDisclosureRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_write(db, current_user.id, org_id)
    _enforce_rate_limit(current_user.id)

    snapshot = await create_disclosure_draft(
        db,
        org_id=org_id,
        actor_user_id=current_user.id,
        body=body,
        request_id=request_id,
    )
    detail = await get_disclosure_detail_dto(db, snapshot, actor_kind=NGO_ADMIN)
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}


@router.get("/organizations/{org_id}/disclosures/{snapshot_id}")
async def get_org_disclosure_detail(
    org_id: UUID,
    snapshot_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    role = await _authorize_ngo_disclosure_read(db, current_user.id, org_id)
    await set_org_disclosure_rls(db, str(current_user.id), str(org_id))

    snapshot = (
        await db.execute(
            select(PublicSnapshot).where(
                PublicSnapshot.organization_id == org_id,
                PublicSnapshot.id == snapshot_id,
            )
        )
    ).scalar_one_or_none()
    if snapshot is None:
        raise not_found("Disclosure snapshot")

    detail = await get_disclosure_detail_dto(db, snapshot, actor_kind=role)
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}


@router.patch("/organizations/{org_id}/disclosures/{snapshot_id}")
async def patch_org_disclosure(
    org_id: UUID,
    snapshot_id: UUID,
    body: UpdateDisclosureRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_write(db, current_user.id, org_id)
    _enforce_rate_limit(current_user.id)

    snapshot = await update_disclosure_draft(
        db,
        org_id=org_id,
        snapshot_id=snapshot_id,
        actor_user_id=current_user.id,
        body=body,
        request_id=request_id,
    )
    detail = await get_disclosure_detail_dto(db, snapshot, actor_kind=NGO_ADMIN)
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}


@router.post("/organizations/{org_id}/disclosures/{snapshot_id}/items", status_code=201)
async def add_org_disclosure_item(
    org_id: UUID,
    snapshot_id: UUID,
    body: CreateDisclosureItemRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_write(db, current_user.id, org_id)
    _enforce_rate_limit(current_user.id)

    item = await add_disclosure_item(
        db,
        org_id=org_id,
        snapshot_id=snapshot_id,
        actor_user_id=current_user.id,
        body=body,
        request_id=request_id,
    )
    set_private_no_store_headers(response)
    return {"data": serialize_snapshot_item(item).model_dump(), "request_id": request_id}


@router.patch("/organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}")
async def patch_org_disclosure_item(
    org_id: UUID,
    snapshot_id: UUID,
    item_id: UUID,
    body: UpdateDisclosureItemRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_write(db, current_user.id, org_id)
    _enforce_rate_limit(current_user.id)

    item = await update_disclosure_item(
        db,
        org_id=org_id,
        snapshot_id=snapshot_id,
        item_id=item_id,
        actor_user_id=current_user.id,
        body=body,
        request_id=request_id,
    )
    set_private_no_store_headers(response)
    return {"data": serialize_snapshot_item(item).model_dump(), "request_id": request_id}


@router.delete("/organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}", status_code=200)
async def delete_org_disclosure_item(
    org_id: UUID,
    snapshot_id: UUID,
    item_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_write(db, current_user.id, org_id)
    _enforce_rate_limit(current_user.id)

    await remove_disclosure_item(
        db,
        org_id=org_id,
        snapshot_id=snapshot_id,
        item_id=item_id,
        actor_user_id=current_user.id,
        request_id=request_id,
    )
    set_private_no_store_headers(response)
    return {"data": {"deleted": True, "item_id": str(item_id)}, "request_id": request_id}


@router.post("/organizations/{org_id}/disclosures/{snapshot_id}/submit")
async def submit_org_disclosure(
    org_id: UUID,
    snapshot_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: SubmitDisclosureRequest | None = None,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await _authorize_ngo_disclosure_write(db, current_user.id, org_id)
    _enforce_rate_limit(current_user.id)

    req = body or SubmitDisclosureRequest()
    snapshot = await submit_disclosure_snapshot(
        db,
        org_id=org_id,
        snapshot_id=snapshot_id,
        actor_user_id=current_user.id,
        confirm=req.confirm,
        expected_version=req.expected_version,
        request_id=request_id,
    )
    detail = await get_disclosure_detail_dto(db, snapshot, actor_kind=NGO_ADMIN)
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}


# ---------------------------------------------------------------------------
# Publication Moderator Routes
# ---------------------------------------------------------------------------

@router.get("/moderation/disclosures")
async def list_moderation_disclosures(
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status: str | None = Query(default=None),
    organization_id: UUID | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await require_platform_role(db, current_user.id, PUBLICATION_MODERATOR)
    await set_moderation_rls(db, str(current_user.id))

    if status is not None and status not in (ALL_DISCLOSURE_STATUSES - {"draft"}):
        raise validation_error(
            [{"field": "status", "code": "INVALID_STATUS", "message": "Invalid moderation status filter."}]
        )

    items, total, queue_counts = await get_moderator_queue(
        db,
        status_filter=status,
        organization_id=organization_id,
        search=search,
        page=page,
        page_size=page_size,
    )
    set_private_no_store_headers(response)
    return {
        "data": [item.model_dump() for item in items],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": math.ceil(total / page_size) if total > 0 else 0,
            "counts_by_status": queue_counts,
        },
        "request_id": request_id,
    }


@router.get("/moderation/disclosures/{snapshot_id}")
async def get_moderation_disclosure_detail(
    snapshot_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await require_platform_role(db, current_user.id, PUBLICATION_MODERATOR)
    await set_moderation_rls(db, str(current_user.id))

    snapshot = (
        await db.execute(
            select(PublicSnapshot).where(
                PublicSnapshot.id == snapshot_id,
                PublicSnapshot.status != "draft",
            )
        )
    ).scalar_one_or_none()
    if snapshot is None:
        raise not_found("Disclosure snapshot")

    detail = await get_disclosure_detail_dto(
        db, snapshot, actor_kind=PUBLICATION_MODERATOR
    )
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}


@router.post("/moderation/disclosures/{snapshot_id}/approve")
async def approve_moderation_disclosure(
    snapshot_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: ModeratorApproveRequest | None = None,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await require_platform_role(db, current_user.id, PUBLICATION_MODERATOR)
    _enforce_rate_limit(current_user.id)
    await set_moderation_rls(db, str(current_user.id))

    req = body or ModeratorApproveRequest()
    approved = await approve_and_publish_snapshot(
        db,
        snapshot_id=snapshot_id,
        actor_user_id=current_user.id,
        expected_version=req.expected_version,
        confirm=req.confirm,
        request_id=request_id,
    )
    await set_moderation_rls(db, str(current_user.id))
    detail = await get_disclosure_detail_dto(
        db, approved, actor_kind=PUBLICATION_MODERATOR
    )
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}


@router.post("/moderation/disclosures/{snapshot_id}/return")
async def return_moderation_disclosure(
    snapshot_id: UUID,
    body: ModeratorReasonRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await require_platform_role(db, current_user.id, PUBLICATION_MODERATOR)
    _enforce_rate_limit(current_user.id)
    await set_moderation_rls(db, str(current_user.id))

    returned = await return_submitted_snapshot(
        db,
        snapshot_id=snapshot_id,
        actor_user_id=current_user.id,
        reason=body.reason,
        expected_version=body.expected_version,
        request_id=request_id,
    )
    await set_moderation_rls(db, str(current_user.id))
    detail = await get_disclosure_detail_dto(
        db, returned, actor_kind=PUBLICATION_MODERATOR
    )
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}


@router.post("/moderation/disclosures/{snapshot_id}/retract")
async def retract_moderation_disclosure(
    snapshot_id: UUID,
    body: ModeratorReasonRequest,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    await require_platform_role(db, current_user.id, PUBLICATION_MODERATOR)
    _enforce_rate_limit(current_user.id)
    await set_moderation_rls(db, str(current_user.id))

    retracted = await retract_published_snapshot(
        db,
        snapshot_id=snapshot_id,
        actor_user_id=current_user.id,
        reason=body.reason,
        expected_version=body.expected_version,
        confirm=body.confirm,
        request_id=request_id,
    )
    await set_moderation_rls(db, str(current_user.id))
    detail = await get_disclosure_detail_dto(
        db, retracted, actor_kind=PUBLICATION_MODERATOR
    )
    set_private_no_store_headers(response)
    return {"data": detail.model_dump(), "request_id": request_id}
