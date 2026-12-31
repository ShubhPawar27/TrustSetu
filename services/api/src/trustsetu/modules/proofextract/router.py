"""
FastAPI router for Phase 15.2 ProofExtract document intelligence endpoints (AI_API.md §4).

Routes (mounted under /api/v1):
  POST /organizations/{org_id}/documents/{document_id}/versions/{version_id}/extractions
  GET  /organizations/{org_id}/documents/{document_id}/versions/{version_id}/extractions
  GET  /organizations/{org_id}/extractions/{extraction_id}
  POST /organizations/{org_id}/extractions/{extraction_id}/review
  POST /organizations/{org_id}/extractions/{extraction_id}/create-expenditure-draft

Security contract:
- Requires authenticated active user; anonymous returns 401.
- Write/initiate/review/draft operations require active NGO_ADMIN or NGO_FINANCE membership
  in the path organization_id (`authorize_org_financial_write`), denying reviewers with 403
  and cross-tenant actors with 404.
- Read operations require `authorize_org_financial_read` (scoped reviewers allowed only when assigned).
- Fails closed (503 DEPENDENCY_UNAVAILABLE) unless explicitly enabled in non-production synthetic mode.
"""
from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import access_denied
from trustsetu.core.permissions import (
    authorize_org_financial_read,
    authorize_org_financial_write,
    require_authenticated,
)
from trustsetu.models.identity import User
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.proofextract.schemas import (
    CreateDraftFromExtractionRequest,
    InitiateExtractionRequest,
    ReviewExtractionRequest,
)
from trustsetu.modules.proofextract.service import (
    create_expenditure_draft_from_extraction,
    get_extraction_detail,
    initiate_extraction,
    list_version_extractions,
    review_extraction,
)

router = APIRouter(tags=["ProofExtract Document AI (Gated)"])


def _envelope(data: Any, request: Request) -> dict[str, Any]:
    return {
        "data": data,
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions")
async def start_document_extraction(
    organization_id: UUID,
    document_id: UUID,
    version_id: UUID,
    request: Request,
    payload: InitiateExtractionRequest | None = None,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_write(db, user.id, organization_id)
    await set_rls_context(db, str(user.id), str(organization_id))
    dto = await initiate_extraction(
        db,
        organization_id=organization_id,
        document_id=document_id,
        version_id=version_id,
        actor_id=user.id,
        payload=payload or InitiateExtractionRequest(),
    )
    return _envelope(dto.model_dump(mode="json"), request)


@router.get("/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions")
async def list_document_version_extractions(
    organization_id: UUID,
    document_id: UUID,
    version_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    _, role, assignments = await authorize_org_financial_read(db, user.id, organization_id)
    await set_rls_context(db, str(user.id), str(organization_id))
    if role == "REVIEWER":
        from trustsetu.modules.documents.router import _version_is_in_reviewer_scope

        if not await _version_is_in_reviewer_scope(
            db, organization_id, version_id, assignments, reviewer_user_id=user.id
        ):
            raise access_denied("Your reviewer assignment does not cover this document version.")
    items = await list_version_extractions(db, organization_id, document_id, version_id)
    return _envelope([i.model_dump(mode="json") for i in items], request)


@router.get("/organizations/{organization_id}/extractions/{extraction_id}")
async def get_document_extraction(
    organization_id: UUID,
    extraction_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    _, role, assignments = await authorize_org_financial_read(db, user.id, organization_id)
    await set_rls_context(db, str(user.id), str(organization_id))
    dto = await get_extraction_detail(db, organization_id, extraction_id)
    if role == "REVIEWER":
        from trustsetu.modules.documents.router import _version_is_in_reviewer_scope

        if not await _version_is_in_reviewer_scope(
            db, organization_id, UUID(str(dto.document_version_id)), assignments, reviewer_user_id=user.id
        ):
            raise access_denied("Your reviewer assignment does not cover this document extraction.")
    return _envelope(dto.model_dump(mode="json"), request)


@router.post("/organizations/{organization_id}/extractions/{extraction_id}/review")
async def submit_extraction_review(
    organization_id: UUID,
    extraction_id: UUID,
    payload: ReviewExtractionRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_write(db, user.id, organization_id)
    await set_rls_context(db, str(user.id), str(organization_id))
    dto = await review_extraction(db, organization_id, extraction_id, user.id, payload)
    return _envelope(dto.model_dump(mode="json"), request)


@router.post("/organizations/{organization_id}/extractions/{extraction_id}/create-expenditure-draft")
async def create_draft_expenditure_from_extraction(
    organization_id: UUID,
    extraction_id: UUID,
    payload: CreateDraftFromExtractionRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_write(db, user.id, organization_id)
    await set_rls_context(db, str(user.id), str(organization_id))
    res = await create_expenditure_draft_from_extraction(db, organization_id, extraction_id, user.id, payload)
    return _envelope(res, request)
