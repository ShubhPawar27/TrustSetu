"""
ProofExtract backend service layer (Phase 15.2).

Enforces:
- Production is blocked while D-17/D-18 remain pending in the decision register.
- Synthetic development extraction requires PROOFEXTRACT_ENABLED=True.
- Server-side org membership & financial write authorization.
- Scan safety guard (quarantined/infected documents denied).
- Private MinIO retrieval + SHA-256 verification before passing bytes to isolated worker.
- Idempotent reuse of completed extractions on unchanged (document_version_id, sha256, pipeline_version).
- Immutable preservation of extracted_fields; append-only DocumentExtractionCorrection audit.
- Human-confirmed draft expenditure prefill ONLY (status='draft' + EvidenceLink, NEVER 'posted').
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError, not_found, state_conflict, validation_error
from trustsetu.core.object_storage import get_object_storage
from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink
from trustsetu.models.finance import Expenditure, Grant, Project
from trustsetu.models.proofextract import DocumentExtraction, DocumentExtractionCorrection
from trustsetu.modules.accounting.calculations import format_money_str, parse_api_money
from trustsetu.modules.ai_governance.policy import assert_capability_allowed
from trustsetu.modules.ai_governance.telemetry import get_ai_telemetry
from trustsetu.modules.proofextract.schemas import (
    CreateDraftFromExtractionRequest,
    DocumentExtractionDto,
    ExtractionCorrectionDto,
    InitiateExtractionRequest,
    ReviewExtractionRequest,
)
from trustsetu.modules.proofextract.worker_adapter import (
    ProofExtractWorkerError,
    run_isolated_proofextract_worker,
)

logger = logging.getLogger(__name__)
PIPELINE_VERSION = "15.2.0"

# Sliding-window extraction rate limiter per (organization_id)
_EXTRACT_WINDOW_SECONDS = 600.0
_EXTRACT_TIMESTAMPS: dict[UUID, list[float]] = defaultdict(list)


def reset_extraction_rate_limiter() -> None:
    _EXTRACT_TIMESTAMPS.clear()


def _enforce_rate_limit(organization_id: UUID) -> None:
    import time
    settings = get_settings()
    now = time.monotonic()
    cutoff = now - _EXTRACT_WINDOW_SECONDS
    recent = [ts for ts in _EXTRACT_TIMESTAMPS[organization_id] if ts > cutoff]
    if len(recent) >= settings.PROOFEXTRACT_MAX_REQUESTS_PER_10_MIN:
        _EXTRACT_TIMESTAMPS[organization_id] = recent
        raise AppError(
            status_code=429,
            code="RATE_LIMIT_EXCEEDED",
            message="Too many ProofExtract requests for this organization. Please try again later.",
        )
    recent.append(now)
    _EXTRACT_TIMESTAMPS[organization_id] = recent


def assert_proofextract_enabled() -> None:
    """Fail closed via centralized capability-policy service unless ProofExtract is explicitly permitted."""
    assert_capability_allowed(
        "proofextract_native_pdf",
        data_classification="synthetic",
        settings_override=get_settings(),
    )


def _to_dto(
    ext: DocumentExtraction,
    corrections: list[DocumentExtractionCorrection] | None = None,
    reused: bool = False,
) -> DocumentExtractionDto:
    return DocumentExtractionDto(
        id=ext.id,
        organization_id=ext.organization_id,
        document_id=ext.document_id,
        document_version_id=ext.document_version_id,
        input_sha256=ext.input_sha256,
        status=ext.status,
        committed=False,
        engine_name=ext.engine_name,
        engine_version=ext.engine_version,
        model_version=ext.model_version,
        pipeline_version=ext.pipeline_version,
        preprocessing_profile=ext.preprocessing_profile,
        extracted_fields=ext.extracted_fields or [],
        reviewed_fields=ext.reviewed_fields,
        arithmetic_consistency=ext.arithmetic_consistency,
        abstention_reasons=ext.abstention_reasons or [],
        warnings=ext.warnings or [],
        page_classifications=ext.page_classifications or [],
        raw_text_preview=ext.raw_text_preview,
        error_code=ext.error_code,
        error_message=ext.error_message,
        requested_by=ext.requested_by,
        confirmed_by=ext.confirmed_by,
        confirmed_at=ext.confirmed_at,
        prefilled_expenditure_id=ext.prefilled_expenditure_id,
        started_at=ext.started_at,
        completed_at=ext.completed_at,
        created_at=ext.created_at,
        updated_at=ext.updated_at,
        reused=reused,
        corrections=[
            ExtractionCorrectionDto(
                id=c.id,
                field_name=c.field_name,
                action=c.action,
                original_value=c.original_value,
                corrected_value=c.corrected_value,
                rationale=c.rationale,
                actor_id=c.actor_id,
                created_at=c.created_at,
            )
            for c in (corrections or [])
        ],
    )


async def initiate_extraction(
    db: AsyncSession,
    organization_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor_id: UUID,
    payload: InitiateExtractionRequest,
) -> DocumentExtractionDto:
    """Validate gate, verify private document version, run isolated worker, and persist."""
    assert_proofextract_enabled()
    _enforce_rate_limit(organization_id)
    settings = get_settings()
    profile = payload.preprocess_profile or settings.PROOFEXTRACT_PREPROCESS_PROFILE

    doc = (
        await db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise not_found("Document")

    ver = (
        await db.execute(
            select(DocumentVersion).where(
                DocumentVersion.id == version_id,
                DocumentVersion.document_id == document_id,
                DocumentVersion.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if ver is None:
        raise not_found("Document version")

    if ver.processing_status == "quarantined" or ver.scan_status == "infected":
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Quarantined or infected document versions cannot be processed.",
        )
    if get_settings().MALWARE_SCAN_POLICY == "clamav_required" and ver.scan_status != "clean":
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="Document version has not passed required malware screening and cannot enter OCR/AI workflows.",
        )

    # Idempotent reuse on unchanged (document_version_id, sha256, pipeline_version, profile)
    if not payload.force_reprocess:
        existing = (
            await db.execute(
                select(DocumentExtraction)
                .where(
                    DocumentExtraction.organization_id == organization_id,
                    DocumentExtraction.document_version_id == version_id,
                    DocumentExtraction.input_sha256 == ver.sha256_checksum,
                    DocumentExtraction.pipeline_version == PIPELINE_VERSION,
                    DocumentExtraction.preprocessing_profile == profile,
                    DocumentExtraction.status.in_(("suggested", "needs_manual_review", "confirmed")),
                )
                .order_by(DocumentExtraction.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing is not None:
            corrs = (
                await db.execute(
                    select(DocumentExtractionCorrection)
                    .where(
                        DocumentExtractionCorrection.organization_id == organization_id,
                        DocumentExtractionCorrection.extraction_id == existing.id,
                    )
                    .order_by(DocumentExtractionCorrection.created_at.asc())
                )
            ).scalars().all()
            return _to_dto(existing, list(corrs), reused=True)

    # Acquire private bytes from MinIO / storage via private storage_key (never exposed)
    storage = get_object_storage()
    try:
        raw_bytes = await asyncio.to_thread(storage.get_bytes, ver.storage_key)
    except Exception as exc:
        logger.warning("ProofExtract storage retrieval failed for org=%s ver=%s", organization_id, version_id)
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="Private document object is temporarily unavailable.",
        ) from exc

    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha != ver.sha256_checksum:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Document integrity checksum mismatch; manual review required.",
        )

    now = datetime.now(UTC)
    ext = DocumentExtraction(
        id=uuid.uuid4(),
        organization_id=organization_id,
        document_id=document_id,
        document_version_id=version_id,
        input_sha256=ver.sha256_checksum,
        idempotency_key=payload.idempotency_key,
        status="running",
        pipeline_version=PIPELINE_VERSION,
        preprocessing_profile=profile,
        extracted_fields=[],
        abstention_reasons=[],
        warnings=[],
        page_classifications=[],
        requested_by=actor_id,
        started_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(ext)
    await db.flush()

    t_pe0 = time.perf_counter()
    try:
        worker_out = await asyncio.to_thread(
            run_isolated_proofextract_worker,
            raw_bytes,
            ver.original_filename,
            str(document_id),
            str(version_id),
            ver.sha256_checksum,
            profile,
            settings.OCR_TIMEOUT_SECONDS,
        )
    except ProofExtractWorkerError as exc:
        pe_ms = (time.perf_counter() - t_pe0) * 1000.0
        get_ai_telemetry().record_execution(
            capability="proofextract",
            model_version=PIPELINE_VERSION,
            status="failed",
            latency_ms=pe_ms,
            fallback_reason=exc.code,
        )
        fin = datetime.now(UTC)
        ext.status = "failed"
        ext.error_code = exc.code
        ext.error_message = exc.message
        ext.completed_at = fin
        ext.updated_at = fin
        await record_audit_event(
            db,
            event_type="proofextract.failed",
            entity_type="document_extraction",
            entity_id=ext.id,
            actor_user_id=actor_id,
            organization_id=organization_id,
            change_summary={"document_version_id": str(version_id), "error_code": exc.code},
        )
        await db.commit()
        return _to_dto(ext)

    pe_ms = (time.perf_counter() - t_pe0) * 1000.0
    fin = datetime.now(UTC)
    ocr_art = worker_out.get("ocr_artifact") or {}
    ext.status = worker_out.get("status", "needs_manual_review")
    ext.engine_name = ocr_art.get("engine_name") or "native_pdf"
    ext.engine_version = ocr_art.get("engine_version") or "15.2.0"
    ext.model_version = ocr_art.get("model_artifact_version") or "native_pdf"
    get_ai_telemetry().record_execution(
        capability="proofextract",
        model_version=str(ext.model_version),
        status=str(ext.status),
        latency_ms=pe_ms,
        abstained=ext.status in ("needs_manual_review", "unsupported_document"),
    )
    ext.extracted_fields = worker_out.get("fields", [])
    ext.arithmetic_consistency = worker_out.get("arithmetic_consistency")
    ext.abstention_reasons = worker_out.get("abstention_reasons", [])
    ext.warnings = worker_out.get("warnings", [])
    ext.page_classifications = worker_out.get("page_classifications", [])
    ext.raw_text_preview = worker_out.get("raw_text_preview")
    ext.completed_at = fin
    ext.updated_at = fin

    await record_audit_event(
        db,
        event_type="proofextract.completed",
        entity_type="document_extraction",
        entity_id=ext.id,
        actor_user_id=actor_id,
        organization_id=organization_id,
        change_summary={
            "document_version_id": str(version_id),
            "status": ext.status,
            "engine_name": ext.engine_name,
            "pipeline_version": ext.pipeline_version,
        },
    )
    await db.commit()
    return _to_dto(ext)


async def list_version_extractions(
    db: AsyncSession,
    organization_id: UUID,
    document_id: UUID,
    version_id: UUID,
) -> list[DocumentExtractionDto]:
    ver = (
        await db.execute(
            select(DocumentVersion).where(
                DocumentVersion.id == version_id,
                DocumentVersion.document_id == document_id,
                DocumentVersion.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if ver is None:
        raise not_found("Document version")

    rows = (
        await db.execute(
            select(DocumentExtraction)
            .where(
                DocumentExtraction.organization_id == organization_id,
                DocumentExtraction.document_version_id == version_id,
            )
            .order_by(DocumentExtraction.created_at.desc())
        )
    ).scalars().all()
    return [_to_dto(r) for r in rows]


async def get_extraction_detail(
    db: AsyncSession,
    organization_id: UUID,
    extraction_id: UUID,
) -> DocumentExtractionDto:
    ext = (
        await db.execute(
            select(DocumentExtraction).where(
                DocumentExtraction.id == extraction_id,
                DocumentExtraction.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if ext is None:
        raise not_found("Document extraction")

    corrs = (
        await db.execute(
            select(DocumentExtractionCorrection)
            .where(
                DocumentExtractionCorrection.organization_id == organization_id,
                DocumentExtractionCorrection.extraction_id == extraction_id,
            )
            .order_by(DocumentExtractionCorrection.created_at.asc())
        )
    ).scalars().all()
    return _to_dto(ext, list(corrs))


async def review_extraction(
    db: AsyncSession,
    organization_id: UUID,
    extraction_id: UUID,
    actor_id: UUID,
    payload: ReviewExtractionRequest,
) -> DocumentExtractionDto:
    """
    Record human field actions & confirm/reject decisions without mutating
    the original immutable `extracted_fields` column.
    """
    ext = (
        await db.execute(
            select(DocumentExtraction)
            .where(
                DocumentExtraction.id == extraction_id,
                DocumentExtraction.organization_id == organization_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if ext is None:
        raise not_found("Document extraction")

    if ext.status in ("failed", "unsupported_document"):
        raise state_conflict("Failed or unsupported extractions cannot be confirmed.")
    if ext.prefilled_expenditure_id is not None and payload.decision == "reject_extraction":
        raise state_conflict("Cannot reject an extraction already linked to a drafted expenditure.")

    now = datetime.now(UTC)
    orig_map = {f.get("field_name"): f.get("normalized_value") for f in (ext.extracted_fields or [])}
    reviewed = dict(ext.reviewed_fields or {})

    for item in payload.field_actions:
        orig_val = orig_map.get(item.field_name)
        new_val = (
            None if item.action in ("reject", "mark_unavailable")
            else (item.corrected_value if item.action == "correct" else orig_val)
        )
        reviewed[item.field_name] = {
            "action": item.action,
            "value": new_val,
            "original_value": orig_val,
            "reviewed_by": str(actor_id),
            "reviewed_at": now.isoformat(),
        }
        db.add(
            DocumentExtractionCorrection(
                id=uuid.uuid4(),
                organization_id=organization_id,
                extraction_id=ext.id,
                field_name=item.field_name,
                action=item.action,
                original_value=orig_val,
                corrected_value=new_val,
                rationale=item.rationale,
                actor_id=actor_id,
                created_at=now,
            )
        )

    ext.reviewed_fields = reviewed
    ext.updated_at = now

    if payload.decision == "confirm":
        ext.status = "confirmed"
        ext.confirmed_by = actor_id
        ext.confirmed_at = now
        db.add(
            DocumentExtractionCorrection(
                id=uuid.uuid4(),
                organization_id=organization_id,
                extraction_id=ext.id,
                field_name="__overall__",
                action="confirm",
                original_value=None,
                corrected_value="confirmed",
                rationale=payload.rationale,
                actor_id=actor_id,
                created_at=now,
            )
        )
    elif payload.decision == "reject_extraction":
        ext.status = "rejected"
        db.add(
            DocumentExtractionCorrection(
                id=uuid.uuid4(),
                organization_id=organization_id,
                extraction_id=ext.id,
                field_name="__overall__",
                action="reject_extraction",
                original_value=None,
                corrected_value="rejected",
                rationale=payload.rationale,
                actor_id=actor_id,
                created_at=now,
            )
        )

    await record_audit_event(
        db,
        event_type=f"proofextract.{payload.decision}",
        entity_type="document_extraction",
        entity_id=ext.id,
        actor_user_id=actor_id,
        organization_id=organization_id,
        change_summary={"field_actions_count": len(payload.field_actions), "new_status": ext.status},
    )
    await db.commit()
    return await get_extraction_detail(db, organization_id, extraction_id)


async def create_expenditure_draft_from_extraction(
    db: AsyncSession,
    organization_id: UUID,
    extraction_id: UUID,
    actor_id: UUID,
    payload: CreateDraftFromExtractionRequest,
) -> dict[str, Any]:
    """
    Step 27: Create ONLY an unposted `status='draft'` expenditure from a human-confirmed
    extraction, automatically linking the immutable source document_version_id as EvidenceLink.
    Never creates `posted` records directly.
    """
    assert_proofextract_enabled()
    ext = (
        await db.execute(
            select(DocumentExtraction)
            .where(
                DocumentExtraction.id == extraction_id,
                DocumentExtraction.organization_id == organization_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if ext is None:
        raise not_found("Document extraction")
    if ext.status != "confirmed":
        raise state_conflict("Extraction must be explicitly confirmed by a human before creating an expenditure draft.")
    if ext.prefilled_expenditure_id is not None:
        raise state_conflict("An expenditure draft has already been created from this extraction.")

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == payload.grant_id, Grant.organization_id == organization_id)
        )
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    project = (
        await db.execute(
            select(Project).where(Project.id == payload.project_id, Project.organization_id == organization_id)
        )
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    try:
        amt = parse_api_money(payload.amount, allow_zero=False)
    except ValueError as exc:
        raise validation_error([{"field": "amount", "code": "INVALID_AMOUNT", "message": str(exc)}]) from exc

    now = datetime.now(UTC)
    exp = Expenditure(
        id=uuid.uuid4(),
        organization_id=organization_id,
        grant_id=payload.grant_id,
        project_id=payload.project_id,
        transaction_reference=payload.transaction_reference.strip(),
        invoice_reference=payload.invoice_reference.strip() if payload.invoice_reference else None,
        expense_date=payload.expense_date,
        description=payload.description.strip(),
        category=payload.category.strip(),
        amount=amt,
        currency="INR",
        status="draft",  # MANDATORY: never auto-post from AI suggestions
        idempotency_key=payload.idempotency_key,
        created_by=actor_id,
        created_at=now,
        updated_at=now,
    )
    db.add(exp)
    await db.flush()

    link = EvidenceLink(
        id=uuid.uuid4(),
        organization_id=organization_id,
        document_version_id=ext.document_version_id,
        expenditure_id=exp.id,
        linked_by=actor_id,
        created_at=now,
    )
    db.add(link)

    ext.prefilled_expenditure_id = exp.id
    ext.updated_at = now

    await record_audit_event(
        db,
        event_type="proofextract.draft_expenditure_created",
        entity_type="expenditure",
        entity_id=exp.id,
        actor_user_id=actor_id,
        organization_id=organization_id,
        change_summary={
            "extraction_id": str(ext.id),
            "document_version_id": str(ext.document_version_id),
            "amount": format_money_str(amt),
            "status": "draft",
        },
    )
    await db.commit()

    return {
        "expenditure_id": str(exp.id),
        "organization_id": str(organization_id),
        "extraction_id": str(ext.id),
        "document_version_id": str(ext.document_version_id),
        "status": "draft",
        "amount": format_money_str(amt),
        "currency": "INR",
        "evidence_link_id": str(link.id),
    }
