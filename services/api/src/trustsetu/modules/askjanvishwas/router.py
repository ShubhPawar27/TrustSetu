"""
Public AskJANVISHWAS Transparency Assistant Router (Phase 15.4, AI_API.md §6).

Unauthenticated citizen endpoints grounded strictly in currently published
JANVISHWAS public disclosures with rate limiting and zero private leakage:
  POST   /api/v1/public/ngos/{organization_id}/questions
  POST   /api/v1/public/questions
  DELETE /api/v1/public/conversations/{conversation_id}
"""
from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db
from trustsetu.modules.askjanvishwas.index_manager import get_askjanvishwas_index_manager
from trustsetu.modules.askjanvishwas.schemas import (
    AskQuestionRequest,
    AskResponseEnvelope,
    PublicAssistantQuestionRequest,
)
from trustsetu.modules.askjanvishwas.service import (
    ask_about_ngo,
    ask_public_assistant,
)

router = APIRouter(tags=["JANVISHWAS Public Assistant (AskJANVISHWAS)"])


@router.post(
    "/public/ngos/{organization_id}/questions",
    response_model=AskResponseEnvelope,
)
async def ask_ngo_question_endpoint(
    organization_id: UUID,
    body: AskQuestionRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AskResponseEnvelope:
    """
    Ask a natural-language question grounded exclusively in a specific NGO's
    current published JANVISHWAS public disclosure snapshot (AI_API.md §6).
    """
    req_id = getattr(request.state, "request_id", "unknown")
    data = await ask_about_ngo(
        db,
        organization_id=organization_id,
        body=body,
        request=request,
        response=response,
        request_id=req_id,
    )
    return AskResponseEnvelope(data=data, request_id=req_id)


@router.post(
    "/public/questions",
    response_model=AskResponseEnvelope,
)
async def ask_public_assistant_endpoint(
    body: PublicAssistantQuestionRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AskResponseEnvelope:
    """
    Ask the cross-NGO AskJANVISHWAS public transparency assistant (supports NGO discovery,
    entity disambiguation, EN/HI/MR queries, and bounded multi-turn conversations).
    """
    req_id = getattr(request.state, "request_id", "unknown")
    data = await ask_public_assistant(
        db,
        body=body,
        request=request,
        response=response,
        request_id=req_id,
    )
    return AskResponseEnvelope(data=data, request_id=req_id)


@router.delete(
    "/public/conversations/{conversation_id}",
    response_model=AskResponseEnvelope,
)
async def clear_public_conversation_endpoint(
    conversation_id: str,
    request: Request,
) -> AskResponseEnvelope:
    """Clear an ephemeral citizen assistant conversation context."""
    req_id = getattr(request.state, "request_id", "unknown")
    cleared = get_askjanvishwas_index_manager().clear_conversation(conversation_id)
    return AskResponseEnvelope(
        data={"conversation_id": conversation_id, "cleared": cleared},
        request_id=req_id,
    )
