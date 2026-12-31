"""
AskJANVISHWAS Public Transparency Q&A Service (Phase 15.4, AI_API.md §6).

Enforces:
- Governance gate (production blocked while D-20 remains pending).
- Dedicated sliding-window per-IP rate limiting (default 30/min, 429 + Retry-After).
- Strict `published`-only read scope with post-generation live DB revalidation right
  before delivery (prevents race windows with concurrent snapshot retraction).
- Data-minimized audit logging (no raw question text or private fields ever logged).
- `Cache-Control: no-store` for interactive AI Q&A responses.
"""
from __future__ import annotations

import logging
import math
import time
from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError, not_found, validation_error
from trustsetu.models.review_publication import PublicSnapshot
from trustsetu.modules.ai_governance.policy import assert_capability_allowed
from trustsetu.modules.ai_governance.telemetry import get_ai_telemetry
from trustsetu.modules.askjanvishwas.index_manager import get_askjanvishwas_index_manager
from trustsetu.modules.askjanvishwas.schemas import (
    AskQuestionRequest,
    PublicAssistantQuestionRequest,
)
from trustsetu.modules.disclosures.cache_invalidation import set_private_no_store_headers
from trustsetu.modules.disclosures.repository import set_public_rls
from trustsetu.modules.janvishwas.public_projection import assert_no_private_fields
from trustsetu.modules.janvishwas.repository import get_published_snapshot_and_items
from trustsetu.modules.janvishwas.service import resolve_client_ip

logger = logging.getLogger(__name__)

_ASK_WINDOW_SECONDS = 60.0
_ASK_RATE_TIMESTAMPS: dict[str, list[float]] = defaultdict(list)


def reset_ask_rate_limiter() -> None:
    """Clear AskJANVISHWAS per-IP rate limiter buckets (used in tests)."""
    _ASK_RATE_TIMESTAMPS.clear()


def _enforce_ask_rate_limit(request: Request) -> None:
    settings = get_settings()
    limit = settings.ASKJANVISHWAS_RATE_LIMIT_PER_MIN
    client_ip = resolve_client_ip(request)
    now = time.monotonic()
    cutoff = now - _ASK_WINDOW_SECONDS
    recent = [ts for ts in _ASK_RATE_TIMESTAMPS[client_ip] if ts > cutoff]
    if len(recent) >= limit:
        _ASK_RATE_TIMESTAMPS[client_ip] = recent
        oldest = min(recent) if recent else now
        retry_after = max(1, math.ceil(_ASK_WINDOW_SECONDS - (now - oldest)))
        raise AppError(
            status_code=429,
            code="RATE_LIMITED",
            message="Public assistant request limit reached. Please pause before asking another question.",
            headers={"Retry-After": str(retry_after)},
        )
    recent.append(now)
    _ASK_RATE_TIMESTAMPS[client_ip] = recent


def _assert_feature_enabled() -> None:
    assert_capability_allowed(
        "askjanvishwas_structured",
        data_classification="public_published",
        settings_override=get_settings(),
    )


def _map_api_status(answerability_status: str) -> str:
    if answerability_status == "answered":
        return "answered"
    if answerability_status == "unsupported":
        return "unsupported_question"
    return "insufficient_evidence"


async def _verify_live_published_org(db: AsyncSession, organization_id: UUID) -> PublicSnapshot | None:
    await set_public_rls(db)
    return (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == organization_id,
                PublicSnapshot.status == "published",
            )
            .limit(1)
        )
    ).scalar_one_or_none()


async def _run_ask_pipeline(
    db: AsyncSession,
    *,
    request: Request,
    response: Response,
    question: str,
    organization_id: UUID | None,
    reporting_period: str | None,
    conversation_id: str | None,
    language: str | None,
    use_optional_llm: bool,
    request_id: str,
) -> dict[str, Any]:
    _assert_feature_enabled()
    _enforce_ask_rate_limit(request)

    settings = get_settings()
    cleaned_q = question.strip()
    if not cleaned_q or len(cleaned_q) > settings.ASKJANVISHWAS_MAX_QUERY_LENGTH:
        raise validation_error(
            [
                {
                    "field": "question",
                    "code": "INVALID_LENGTH",
                    "message": f"Question must be between 2 and {settings.ASKJANVISHWAS_MAX_QUERY_LENGTH} characters.",
                }
            ]
        )

    if reporting_period:
        cleaned_q = f"{cleaned_q} ({reporting_period.strip()})"

    # Pinned NGO route: strictly verify published status (404 if draft/retracted/missing)
    pinned_snapshot: PublicSnapshot | None = None
    if organization_id is not None:
        pinned_snapshot, _ = await get_published_snapshot_and_items(db, organization_id)
        if pinned_snapshot is None:
            set_private_no_store_headers(response)
            raise not_found("Published NGO Disclosure")

    manager = get_askjanvishwas_index_manager()
    engine = await manager.get_engine(db)

    llm_allowed = bool(
        use_optional_llm
        and settings.ASKJANVISHWAS_LLM_ENABLED
        and (settings.APP_ENV != "production" or settings.ASKJANVISHWAS_ALLOW_LLM_IN_PRODUCTION)
    )

    t0 = time.perf_counter()
    ml_resp = engine.answer_question(
        cleaned_q,
        organization_id=str(organization_id) if organization_id else None,
        conversation_id=conversation_id,
        language_hint=language,
        llm_enabled=llm_allowed,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Authoritative live DB revalidation right before returning (concurrent retraction check)
    resolved_org = ml_resp.resolved_public_organization
    target_org_uuid: UUID | None = organization_id
    if target_org_uuid is None and resolved_org is not None:
        target_org_uuid = UUID(resolved_org.organization_id)

    live_snap: PublicSnapshot | None = None
    if target_org_uuid is not None:
        live_snap = await _verify_live_published_org(db, target_org_uuid)
        if live_snap is None:
            manager.invalidate_organization(target_org_uuid)
            set_private_no_store_headers(response)
            if organization_id is not None:
                raise not_found("Published NGO Disclosure")
            # Discovery query resolved an org retracted mid-request -> fail closed safely
            return {
                "status": "insufficient_evidence",
                "answerability_status": "temporarily_unavailable",
                "answer": "This organization's public disclosure was retracted or updated during your request. Please retry or browse the NGO directory.",
                "organization_id": None,
                "resolved_public_organization": None,
                "clarification_choices": [],
                "snapshot_version": None,
                "reporting_period": None,
                "published_at": None,
                "publication_timestamp": None,
                "sources": [],
                "citations": [],
                "financial_facts": [],
                "intent": ml_resp.intent,
                "language": ml_resp.language,
                "generation_method": "deterministic_fallback",
                "provider_name": "deterministic",
                "model_version": None,
                "prompt_version": None,
                "limitations": ["Snapshot was invalidated concurrently."],
                "suggested_follow_up_questions": ["Browse published NGOs in the directory."],
                "disclaimer": ml_resp.disclaimer,
                "conversation_id": ml_resp.conversation_id,
            }

    rp_obj = None
    if resolved_org is not None:
        rp_obj = {
            "start_date": resolved_org.reporting_period_start,
            "end_date": resolved_org.reporting_period_end,
            "label": ml_resp.reporting_period or "Reporting period not specified",
        }
    elif pinned_snapshot is not None:
        rp_obj = {
            "start_date": pinned_snapshot.reporting_period_start.isoformat()
            if pinned_snapshot.reporting_period_start
            else None,
            "end_date": pinned_snapshot.reporting_period_end.isoformat()
            if pinned_snapshot.reporting_period_end
            else None,
            "label": ml_resp.reporting_period or "Reporting period not specified",
        }

    citations_dump = [c.model_dump() for c in ml_resp.citations]
    payload: dict[str, Any] = {
        "status": _map_api_status(ml_resp.answerability_status),
        "answerability_status": ml_resp.answerability_status,
        "answer": ml_resp.answer,
        "organization_id": resolved_org.organization_id if resolved_org else (str(organization_id) if organization_id else None),
        "resolved_public_organization": resolved_org.model_dump() if resolved_org else None,
        "clarification_choices": [c.model_dump() for c in ml_resp.clarification_choices],
        "snapshot_version": (
            resolved_org.snapshot_version
            if resolved_org
            else (live_snap.version_number if live_snap else None)
        ),
        "reporting_period": rp_obj,
        "published_at": ml_resp.publication_timestamp,
        "publication_timestamp": ml_resp.publication_timestamp,
        "sources": citations_dump,
        "citations": citations_dump,
        "financial_facts": [f.model_dump() for f in ml_resp.financial_facts],
        "intent": ml_resp.intent,
        "language": ml_resp.language,
        "generation_method": ml_resp.generation_method,
        "provider_name": ml_resp.provider_name,
        "model_version": ml_resp.model_version,
        "prompt_version": ml_resp.prompt_version,
        "limitations": ml_resp.limitations,
        "suggested_follow_up_questions": ml_resp.suggested_follow_up_questions,
        "disclaimer": ml_resp.disclaimer,
        "conversation_id": ml_resp.conversation_id,
    }
    assert_no_private_fields(payload)
    set_private_no_store_headers(response)
    get_ai_telemetry().record_execution(
        capability="askjanvishwas",
        model_version=str(ml_resp.model_version or "hybrid_rrf_15.4"),
        status=str(ml_resp.answerability_status),
        latency_ms=latency_ms,
        abstained=ml_resp.answerability_status != "answered",
    )

    # Data-minimized structured operational log (no raw citizen question logged)
    logger.info(
        "askjanvishwas.answered",
        extra={
            "request_id": request_id,
            "intent": ml_resp.intent,
            "status": ml_resp.answerability_status,
            "language": ml_resp.language,
            "generation_method": ml_resp.generation_method,
            "latency_ms": latency_ms,
        },
    )
    return payload


async def ask_about_ngo(
    db: AsyncSession,
    *,
    organization_id: UUID,
    body: AskQuestionRequest,
    request: Request,
    response: Response,
    request_id: str,
) -> dict[str, Any]:
    return await _run_ask_pipeline(
        db,
        request=request,
        response=response,
        question=body.question,
        organization_id=organization_id,
        reporting_period=body.reporting_period,
        conversation_id=body.conversation_id,
        language=body.language,
        use_optional_llm=body.use_optional_llm,
        request_id=request_id,
    )


async def ask_public_assistant(
    db: AsyncSession,
    *,
    body: PublicAssistantQuestionRequest,
    request: Request,
    response: Response,
    request_id: str,
) -> dict[str, Any]:
    return await _run_ask_pipeline(
        db,
        request=request,
        response=response,
        question=body.question,
        organization_id=body.organization_id,
        reporting_period=body.reporting_period,
        conversation_id=body.conversation_id,
        language=body.language,
        use_optional_llm=body.use_optional_llm,
        request_id=request_id,
    )
