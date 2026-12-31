"""
Idempotent, Concurrency-Safe Integration Synchronization Coordinator.

Pipeline:
1. Lock organization external reference (`FOR UPDATE`) to prevent race conditions.
2. Evaluate fail-closed Integration Policy Engine (D-16, consent, circuit breaker, rate limit, SSRF).
3. Deduplicate by `(provider_key, idempotency_key)` before hitting external transport.
4. Call bounded adapter & strictly validate parsed JSON/decimal response.
5. Perform deterministic org matching and GrantTrace financial comparison (read-only on ledger).
6. Optionally download & verify external PDF/image bytes via MinIO (`API_RETRIEVED` provenance).
7. Persist immutable `SourceRecord` + `ExternalSourceObservation` (superseding prior observations cleanly)
   + `IntegrationSyncRun` + audit event + failure notification if tripped.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, date, datetime
from datetime import time as dt_time
from decimal import Decimal
from uuid import UUID

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import Settings
from trustsetu.core.errors import AppError, not_found
from trustsetu.core.object_storage import build_object_key, get_object_storage
from trustsetu.models.evidence import Document, DocumentVersion
from trustsetu.models.finance import FundingReceipt, Grant
from trustsetu.models.identity import Organization
from trustsetu.models.integrations import (
    ExternalSourceObservation,
    IntegrationProvider,
    IntegrationSyncRun,
    OrganizationExternalReference,
)
from trustsetu.modules.integrations.authentication.secrets import mask_url_credentials
from trustsetu.modules.integrations.clients.http_client import (
    bounded_http_get,
    record_circuit_failure,
    record_circuit_success,
)
from trustsetu.modules.integrations.matching.reconciler import (
    compare_external_grant_or_disbursement,
    match_external_organization,
)
from trustsetu.modules.integrations.monitoring.telemetry import get_integration_telemetry
from trustsetu.modules.integrations.notifications.service import enqueue_and_dispatch_notification
from trustsetu.modules.integrations.policies.engine import (
    evaluate_provider_execution,
    raise_for_policy_block,
)
from trustsetu.modules.integrations.provenance.service import create_provenance_source_record
from trustsetu.modules.integrations.providers.adapters import resolve_adapter_for_provider
from trustsetu.modules.integrations.validation.external_validator import (
    sanitize_external_summary_dict,
    validate_external_document_bytes,
)


def _date_to_utc_start(d: date | None) -> datetime | None:
    if d is None:
        return None
    return datetime.combine(d, dt_time.min, tzinfo=UTC)


def _date_to_utc_end(d: date | None) -> datetime | None:
    if d is None:
        return None
    return datetime.combine(d, dt_time.max, tzinfo=UTC)


async def _supersede_prior_observations(
    db: AsyncSession,
    *,
    organization_id: UUID,
    provider_key: str,
    external_record_id: str,
    new_observation_id: UUID,
) -> None:
    prior_rows = (
        await db.execute(
            select(ExternalSourceObservation).where(
                ExternalSourceObservation.organization_id == organization_id,
                ExternalSourceObservation.provider_key == provider_key,
                ExternalSourceObservation.external_record_id == external_record_id,
                ExternalSourceObservation.superseded_by_id.is_(None),
                ExternalSourceObservation.id != new_observation_id,
            )
        )
    ).scalars().all()
    for p in prior_rows:
        p.superseded_by_id = new_observation_id


async def execute_provider_sync(
    db: AsyncSession,
    *,
    organization_id: UUID,
    provider_key: str,
    operation: str,
    idempotency_key: str,
    actor_user_id: UUID,
    settings: Settings,
    request_id: str | None = None,
    cursor_token: str | None = None,
    trigger_type: str = "manual",
    transport: httpx.AsyncBaseTransport | None = None,
) -> IntegrationSyncRun:
    """Execute a policy-enforced, idempotent synchronization run for one organization."""
    existing_run = (
        await db.execute(
            select(IntegrationSyncRun).where(
                IntegrationSyncRun.provider_key == provider_key,
                IntegrationSyncRun.idempotency_key == idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing_run is not None:
        if existing_run.organization_id != organization_id:
            raise AppError(
                status_code=409,
                code="IDEMPOTENCY_KEY_CONFLICT",
                message="Idempotency key already belongs to another organization.",
            )
        return existing_run

    provider = (
        await db.execute(
            select(IntegrationProvider)
            .where(IntegrationProvider.provider_key == provider_key)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if provider is None:
        raise not_found("Integration provider not found.")

    org = (await db.execute(select(Organization).where(Organization.id == organization_id))).scalar_one_or_none()
    if org is None:
        raise not_found("Organization not found.")

    org_ref = (
        await db.execute(
            select(OrganizationExternalReference)
            .where(
                OrganizationExternalReference.organization_id == organization_id,
                OrganizationExternalReference.provider_key == provider_key,
            )
            .order_by(OrganizationExternalReference.created_at.desc())
            .with_for_update()
            .limit(1)
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    policy_res = evaluate_provider_execution(
        provider=provider,
        settings=settings,
        target_url=provider.base_url,
        org_reference=org_ref,
        require_org_ref=True,
        now=now,
    )
    if policy_res.circuit_transitioned_to == "half_open":
        provider.circuit_state = "half_open"

    if not policy_res.allowed:
        blocked_status = "circuit_open" if policy_res.block_code == "CIRCUIT_BREAKER_OPEN" else "blocked_by_policy"
        blocked_run = IntegrationSyncRun(
            id=uuid.uuid4(),
            organization_id=organization_id,
            provider_id=provider.id,
            provider_key=provider.provider_key,
            operation=operation,
            idempotency_key=idempotency_key,
            trigger_type=trigger_type,
            triggered_by=actor_user_id,
            status=blocked_status,
            request_endpoint_masked=mask_url_credentials(provider.base_url),
            error_code=policy_res.block_code,
            safe_error_message=policy_res.block_reason,
            started_at=now,
            finished_at=now,
            created_at=now,
        )
        db.add(blocked_run)
        await db.flush()
        get_integration_telemetry().record_sync(
            provider_key=provider.provider_key,
            operation=operation,
            status=blocked_status,
            latency_ms=0,
        )
        await record_audit_event(
            db,
            event_type="integration_sync_blocked",
            entity_type="integration_sync_run",
            entity_id=blocked_run.id,
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            change_summary={
                "provider_key": provider.provider_key,
                "operation": operation,
                "error_code": policy_res.block_code,
            },
            request_id=request_id,
        )
        await db.commit()
        raise_for_policy_block(policy_res)

    assert org_ref is not None
    sync_run = IntegrationSyncRun(
        id=uuid.uuid4(),
        organization_id=organization_id,
        provider_id=provider.id,
        provider_key=provider.provider_key,
        operation=operation,
        idempotency_key=idempotency_key,
        trigger_type=trigger_type,
        triggered_by=actor_user_id,
        status="running",
        request_endpoint_masked=mask_url_credentials(provider.base_url),
        cursor_token=cursor_token,
        started_at=now,
        created_at=now,
    )
    db.add(sync_run)
    await db.flush()

    adapter = resolve_adapter_for_provider(provider)
    try:
        payload = await adapter.fetch_sync_payload(
            provider=provider,
            org_ref=org_ref,
            operation=operation,
            settings=settings,
            cursor_token=cursor_token,
            transport=transport,
        )
    except AppError as exc:
        finished = datetime.now(UTC)
        record_circuit_failure(provider, settings=settings, now=finished, health_label=exc.code[:40])
        sync_run.status = "failed"
        sync_run.error_code = exc.code[:64]
        sync_run.safe_error_message = exc.message[:500]
        sync_run.finished_at = finished
        get_integration_telemetry().record_sync(
            provider_key=provider.provider_key,
            operation=operation,
            status="failed",
            latency_ms=None,
        )
        await enqueue_and_dispatch_notification(
            db,
            settings=settings,
            channel_type="email",
            recipient=org.contact_email or "admin@trustsetu360.local",
            subject=f"Integration sync notice: {provider.display_name}",
            event_type="integration_sync_failed",
            payload_summary=f"Sync {operation} for provider {provider.provider_key} failed with code {exc.code}.",
            idempotency_key=f"sync-fail:{sync_run.id}",
            organization_id=organization_id,
            created_by=actor_user_id,
        )
        await record_audit_event(
            db,
            event_type="integration_sync_failed",
            entity_type="integration_sync_run",
            entity_id=sync_run.id,
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            change_summary={"provider_key": provider.provider_key, "error_code": exc.code},
            request_id=request_id,
        )
        await db.commit()
        raise

    # Fetch internal authoritative grants & receipt sums (strictly read-only!)
    internal_grants = list(
        (await db.execute(select(Grant).where(Grant.organization_id == organization_id))).scalars().all()
    )
    receipt_rows = (
        await db.execute(
            select(FundingReceipt.grant_id, func.coalesce(func.sum(FundingReceipt.amount), 0))
            .where(FundingReceipt.organization_id == organization_id)
            .group_by(FundingReceipt.grant_id)
        )
    ).all()
    posted_receipt_totals: dict[str, Decimal] = {
        str(gid): Decimal(str(total)).quantize(Decimal("0.01"))
        for gid, total in receipt_rows
    }

    persisted_count = 0
    discrepancy_count = 0
    finished = datetime.now(UTC)

    # 1. Process organization profile observations
    for prof in payload.org_profiles:
        match_res = match_external_organization(
            internal_org=org,
            known_external_identifiers={org_ref.external_identifier},
            external_identifier=prof.external_identifier,
            external_legal_name=prof.legal_name,
            external_state=prof.state,
        )
        org_ref.match_confidence_status = match_res.confidence_status
        org_ref.external_entity_name = prof.legal_name[:255]
        org_ref.last_synced_at = finished
        org_ref.updated_at = finished

        src_rec = create_provenance_source_record(
            organization_id=organization_id,
            source_type=f"API_{provider.provider_key.upper()}"[:60],
            source_name=f"{provider.display_name} ({prof.external_identifier})",
            source_url=prof.source_url,
            source_status="API_RETRIEVED",
            observed_at=prof.observed_at,
            reporting_period_start=None,
            reporting_period_end=None,
            notes=f"{'[SYNTHETIC] ' if prof.is_synthetic else ''}{match_res.reason}",
            recorded_by=actor_user_id,
            now=finished,
        )
        db.add(src_rec)
        await db.flush()

        org_ref.linked_source_record_id = src_rec.id
        reconcil_status = "needs_human_review" if match_res.confidence_status == "ambiguous_conflict" else "informational_only"
        if reconcil_status == "needs_human_review":
            discrepancy_count += 1

        obs = ExternalSourceObservation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            provider_id=provider.id,
            provider_key=provider.provider_key,
            sync_run_id=sync_run.id,
            source_record_id=src_rec.id,
            external_record_id=prof.external_record_id,
            record_kind="organization_profile",
            source_status="API_RETRIEVED",
            is_synthetic=prof.is_synthetic or provider.is_synthetic,
            reconciliation_status=reconcil_status,
            external_entity_name=prof.legal_name,
            external_observed_at=prof.observed_at,
            payload_sha256=payload.response_sha256,
            safe_summary_json=sanitize_external_summary_dict({
                "external_identifier": prof.external_identifier,
                "legal_name": prof.legal_name,
                "registration_status": prof.registration_status,
                "match_confidence": match_res.confidence_status,
                "match_reason": match_res.reason,
                "is_synthetic": prof.is_synthetic or provider.is_synthetic,
            }),
            human_review_status="pending_review" if reconcil_status == "needs_human_review" else "not_required",
            created_at=finished,
        )
        db.add(obs)
        await db.flush()
        await _supersede_prior_observations(
            db,
            organization_id=organization_id,
            provider_key=provider.provider_key,
            external_record_id=prof.external_record_id,
            new_observation_id=obs.id,
        )
        persisted_count += 1

    # 2. Process grant awards (never overwrite grants!)
    for gr in payload.grants:
        comp = compare_external_grant_or_disbursement(
            record_kind="grant_award",
            grant_reference=gr.grant_reference,
            observed_amount_inr=gr.approved_amount_inr,
            internal_grants=internal_grants,
            posted_receipt_totals_by_grant=posted_receipt_totals,
        )
        if comp.reconciliation_status != "matched":
            discrepancy_count += 1

        src_rec = create_provenance_source_record(
            organization_id=organization_id,
            source_type=f"API_{provider.provider_key.upper()}"[:60],
            source_name=f"{provider.display_name} Grant {gr.grant_reference}",
            source_url=gr.source_url,
            source_status="API_RETRIEVED",
            observed_at=gr.observed_at,
            reporting_period_start=_date_to_utc_start(gr.period_start),
            reporting_period_end=_date_to_utc_end(gr.period_end),
            notes=f"{'[SYNTHETIC] ' if gr.is_synthetic else ''}{comp.discrepancy_note}",
            recorded_by=actor_user_id,
            now=finished,
        )
        db.add(src_rec)
        await db.flush()

        obs = ExternalSourceObservation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            provider_id=provider.id,
            provider_key=provider.provider_key,
            sync_run_id=sync_run.id,
            source_record_id=src_rec.id,
            grant_id=UUID(comp.matched_grant_id) if comp.matched_grant_id else None,
            external_record_id=gr.external_record_id,
            record_kind="grant_award",
            source_status="API_RETRIEVED",
            is_synthetic=gr.is_synthetic or provider.is_synthetic,
            observed_amount_inr=gr.approved_amount_inr,
            internal_amount_inr=comp.internal_amount_inr,
            variance_amount_inr=comp.variance_amount_inr,
            reconciliation_status=comp.reconciliation_status,
            external_entity_name=gr.funder_name,
            external_period_start=gr.period_start,
            external_period_end=gr.period_end,
            external_observed_at=gr.observed_at,
            payload_sha256=payload.response_sha256,
            safe_summary_json=sanitize_external_summary_dict({
                "grant_reference": gr.grant_reference,
                "grant_title": gr.grant_title,
                "funder_name": gr.funder_name,
                "discrepancy_note": comp.discrepancy_note,
                "is_synthetic": gr.is_synthetic or provider.is_synthetic,
            }),
            human_review_status="pending_review" if comp.reconciliation_status != "matched" else "reconciled",
            created_at=finished,
        )
        db.add(obs)
        await db.flush()
        await _supersede_prior_observations(
            db,
            organization_id=organization_id,
            provider_key=provider.provider_key,
            external_record_id=gr.external_record_id,
            new_observation_id=obs.id,
        )
        persisted_count += 1

    # 3. Process financial disbursement observations (never overwrite receipts/expenditures!)
    for fin in payload.financial_observations:
        comp = compare_external_grant_or_disbursement(
            record_kind=fin.record_kind,
            grant_reference=fin.grant_reference,
            observed_amount_inr=fin.observed_amount_inr,
            internal_grants=internal_grants,
            posted_receipt_totals_by_grant=posted_receipt_totals,
        )
        if comp.reconciliation_status != "matched":
            discrepancy_count += 1

        src_rec = create_provenance_source_record(
            organization_id=organization_id,
            source_type=f"API_{provider.provider_key.upper()}"[:60],
            source_name=f"{provider.display_name} Financial Observation {fin.tranche_reference or fin.external_record_id}",
            source_url=fin.source_url,
            source_status="API_RETRIEVED",
            observed_at=fin.observed_at,
            reporting_period_start=_date_to_utc_start(fin.period_start),
            reporting_period_end=_date_to_utc_end(fin.period_end),
            notes=f"{'[SYNTHETIC] ' if fin.is_synthetic else ''}{comp.discrepancy_note}",
            recorded_by=actor_user_id,
            now=finished,
        )
        db.add(src_rec)
        await db.flush()

        obs = ExternalSourceObservation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            provider_id=provider.id,
            provider_key=provider.provider_key,
            sync_run_id=sync_run.id,
            source_record_id=src_rec.id,
            grant_id=UUID(comp.matched_grant_id) if comp.matched_grant_id else None,
            external_record_id=fin.external_record_id,
            record_kind=fin.record_kind,
            source_status="API_RETRIEVED",
            is_synthetic=fin.is_synthetic or provider.is_synthetic,
            observed_amount_inr=fin.observed_amount_inr,
            internal_amount_inr=comp.internal_amount_inr,
            variance_amount_inr=comp.variance_amount_inr,
            reconciliation_status=comp.reconciliation_status,
            external_period_start=fin.period_start,
            external_period_end=fin.period_end,
            external_observed_at=fin.observed_at,
            payload_sha256=payload.response_sha256,
            safe_summary_json=sanitize_external_summary_dict({
                "grant_reference": fin.grant_reference,
                "tranche_reference": fin.tranche_reference,
                "discrepancy_note": comp.discrepancy_note,
                "is_synthetic": fin.is_synthetic or provider.is_synthetic,
            }),
            human_review_status="pending_review" if comp.reconciliation_status != "matched" else "reconciled",
            created_at=finished,
        )
        db.add(obs)
        await db.flush()
        await _supersede_prior_observations(
            db,
            organization_id=organization_id,
            provider_key=provider.provider_key,
            external_record_id=fin.external_record_id,
            new_observation_id=obs.id,
        )
        persisted_count += 1

    # 4. Process verified document notices -> private MinIO Document + DocumentVersion + SourceRecord
    storage = get_object_storage()
    for doc_notice in payload.document_notices:
        doc_resp = await bounded_http_get(
            url=doc_notice.download_url,
            provider=provider,
            settings=settings,
            transport=transport,
        )
        verified_sha = validate_external_document_bytes(
            content=doc_resp.body_bytes,
            declared_mime_type=doc_notice.mime_type,
            expected_sha256=doc_notice.expected_sha256,
            max_bytes=settings.MAX_UPLOAD_SIZE_BYTES,
        )
        doc_id = uuid.uuid4()
        ver_id = uuid.uuid4()
        storage_key = build_object_key(organization_id, doc_id, 1)
        storage.put_bytes(
            storage_key=storage_key,
            data=doc_resp.body_bytes,
            content_type=doc_notice.mime_type,
            sha256_checksum=verified_sha,
        )
        try:
            doc_row = Document(
                id=doc_id,
                organization_id=organization_id,
                title=doc_notice.document_title[:255],
                document_type=doc_notice.document_type,
                created_by=actor_user_id,
                created_at=finished,
            )
            db.add(doc_row)
            await db.flush()
            ext_suffix = ".pdf" if doc_notice.mime_type == "application/pdf" else ".png"
            doc_ver = DocumentVersion(
                id=ver_id,
                document_id=doc_id,
                organization_id=organization_id,
                version_number=1,
                storage_key=storage_key,
                original_filename=f"external_{doc_notice.external_record_id[:40]}{ext_suffix}",
                mime_type=doc_notice.mime_type,
                size_bytes=len(doc_resp.body_bytes),
                sha256_checksum=verified_sha,
                processing_status="ready",
                scan_status="not_scanned",
                uploaded_by=actor_user_id,
                uploaded_at=finished,
            )
            db.add(doc_ver)
            await db.flush()
        except Exception:
            storage.delete_object_safe(storage_key)
            raise

        src_rec = create_provenance_source_record(
            organization_id=organization_id,
            source_type=f"API_{provider.provider_key.upper()}"[:60],
            source_name=f"{provider.display_name} Document ({doc_notice.document_title})",
            source_url=None,
            document_version_id=ver_id,
            source_status="API_RETRIEVED",
            observed_at=doc_notice.observed_at,
            reporting_period_start=None,
            reporting_period_end=None,
            notes=f"{'[SYNTHETIC] ' if doc_notice.is_synthetic else ''}SHA-256 verified ({verified_sha[:12]}...)",
            recorded_by=actor_user_id,
            now=finished,
        )
        db.add(src_rec)
        await db.flush()

        obs = ExternalSourceObservation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            provider_id=provider.id,
            provider_key=provider.provider_key,
            sync_run_id=sync_run.id,
            source_record_id=src_rec.id,
            document_version_id=ver_id,
            external_record_id=doc_notice.external_record_id,
            record_kind="document_notice",
            source_status="API_RETRIEVED",
            is_synthetic=doc_notice.is_synthetic or provider.is_synthetic,
            reconciliation_status="informational_only",
            external_entity_name=doc_notice.document_title,
            external_observed_at=doc_notice.observed_at,
            payload_sha256=hashlib.sha256(verified_sha.encode("utf-8")).hexdigest(),
            safe_summary_json=sanitize_external_summary_dict({
                "document_title": doc_notice.document_title,
                "sha256_checksum": verified_sha,
                "is_synthetic": doc_notice.is_synthetic or provider.is_synthetic,
            }),
            human_review_status="pending_review",
            created_at=finished,
        )
        db.add(obs)
        await db.flush()
        persisted_count += 1

    record_circuit_success(provider, finished)
    sync_run.status = "succeeded"
    sync_run.http_status = payload.http_status
    sync_run.latency_ms = payload.latency_ms
    sync_run.records_received = payload.records_received
    sync_run.records_persisted = persisted_count
    sync_run.discrepancies_detected = discrepancy_count
    sync_run.cursor_token = payload.cursor_token
    sync_run.response_sha256 = payload.response_sha256
    sync_run.finished_at = finished

    get_integration_telemetry().record_sync(
        provider_key=provider.provider_key,
        operation=operation,
        status="succeeded",
        latency_ms=payload.latency_ms,
    )
    await record_audit_event(
        db,
        event_type="integration_sync_succeeded",
        entity_type="integration_sync_run",
        entity_id=sync_run.id,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        change_summary={
            "provider_key": provider.provider_key,
            "operation": operation,
            "records_persisted": persisted_count,
            "discrepancies_detected": discrepancy_count,
        },
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(sync_run)
    return sync_run
