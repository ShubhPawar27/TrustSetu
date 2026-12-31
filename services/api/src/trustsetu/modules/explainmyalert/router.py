"""
FastAPI router for Phase 15.3 ExplainMyAlert endpoints (AI_API.md §5 & Step 26).

Routes (mounted under /api/v1):
  GET  /organizations/{organization_id}/findings/{finding_id}/explanation
  POST /organizations/{organization_id}/findings/{finding_id}/explanation
  GET  /organizations/{organization_id}/findings/{finding_id}/explanation/versions
  POST /organizations/{organization_id}/inputs/explain-validation

Security contract:
- Anonymous callers receive 401 AUTH_REQUIRED.
- Cross-tenant callers, Platform Admin, and Publication Moderators receive 404.
- Reviewers are strictly verified at BOTH org and grant scope (`authorize_org_financial_read`).
- RLS transaction context (`set_rls_context`) set before every DB query.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.permissions import authorize_org_financial_read, require_authenticated
from trustsetu.models.identity import User
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.explainmyalert.schemas import (
    ExplainValidationRequest,
    GenerateExplanationRequest,
)
from trustsetu.modules.explainmyalert.service import (
    build_validation_explanation,
    get_or_generate_finding_explanation,
    list_finding_explanation_versions,
    load_finding_scope,
)

router = APIRouter(tags=["ExplainMyAlert Grounded Explanations"])


def _envelope(data: Any, request: Request) -> dict[str, Any]:
    return {
        "data": data,
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


async def _authorize_finding_access(
    db: AsyncSession,
    user: User,
    organization_id: UUID,
    finding_id: UUID,
) -> None:
    _, role, _ = await authorize_org_financial_read(db, user.id, organization_id)
    await set_rls_context(db, str(user.id), str(organization_id))
    _, _, grant = await load_finding_scope(db, organization_id, finding_id)
    if role == "REVIEWER":
        await authorize_org_financial_read(db, user.id, organization_id, grant_id=grant.id)


@router.get("/organizations/{organization_id}/findings/{finding_id}/explanation")
async def get_finding_explanation(
    organization_id: UUID,
    finding_id: UUID,
    request: Request,
    language: Literal["en", "hi", "mr"] = Query(default="en"),
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await _authorize_finding_access(db, user, organization_id, finding_id)
    dto = await get_or_generate_finding_explanation(
        db,
        organization_id=organization_id,
        finding_id=finding_id,
        actor_id=user.id,
        language=language,
    )
    return _envelope(dto.model_dump(mode="json"), request)


@router.post("/organizations/{organization_id}/findings/{finding_id}/explanation")
async def generate_finding_explanation(
    organization_id: UUID,
    finding_id: UUID,
    request: Request,
    payload: GenerateExplanationRequest | None = None,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await _authorize_finding_access(db, user, organization_id, finding_id)
    req = payload or GenerateExplanationRequest()
    dto = await get_or_generate_finding_explanation(
        db,
        organization_id=organization_id,
        finding_id=finding_id,
        actor_id=user.id,
        language=req.language,
        force_regenerate=req.force_regenerate,
        use_optional_llm=req.use_optional_llm,
    )
    return _envelope(dto.model_dump(mode="json"), request)


@router.get("/organizations/{organization_id}/findings/{finding_id}/explanation/versions")
async def list_finding_explanations_history(
    organization_id: UUID,
    finding_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await _authorize_finding_access(db, user, organization_id, finding_id)
    items = await list_finding_explanation_versions(
        db,
        organization_id=organization_id,
        finding_id=finding_id,
    )
    return _envelope([i.model_dump(mode="json") for i in items], request)


@router.post("/organizations/{organization_id}/inputs/explain-validation")
async def explain_input_validation_error(
    organization_id: UUID,
    payload: ExplainValidationRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_read(db, user.id, organization_id)
    await set_rls_context(db, str(user.id), str(organization_id))
    dto = build_validation_explanation(payload)
    return _envelope(dto.model_dump(mode="json"), request)
