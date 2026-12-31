"""
Integration Service Layer: Catalog Governance, Reference Registration, Health Check,
Observation Review, and Signed Webhook Ingestion.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import Settings
from trustsetu.core.errors import AppError, duplicate_resource, not_found, validation_error
from trustsetu.models.integrations import (
    ExternalSourceObservation,
    IntegrationProvider,
    IntegrationSyncRun,
    IntegrationWebhookEvent,
    NotificationOutbox,
    OrganizationExternalReference,
)
from trustsetu.modules.integrations.clients.http_client import (
    record_circuit_failure,
    record_circuit_success,
)
from trustsetu.modules.integrations.monitoring.telemetry import get_integration_telemetry
from trustsetu.modules.integrations.policies.engine import (
    evaluate_provider_execution,
    raise_for_policy_block,
)
from trustsetu.modules.integrations.provenance.service import (
    check_external_identifier_format,
    create_provenance_source_record,
)
from trustsetu.modules.integrations.providers.adapters import resolve_adapter_for_provider
from trustsetu.modules.integrations.providers.registry import ensure_default_provider_catalog
from trustsetu.modules.integrations.security.ssrf import validate_outbound_url
from trustsetu.modules.integrations.security.webhooks import verify_webhook_signature


def _money_str(v: Decimal | None) -> str | None:
    if v is None:
        return None
    return f"{v.quantize(Decimal('0.01')):.2f}"


def serialize_provider(p: IntegrationProvider) -> dict[str, Any]:
    return {
        "id": p.id,
        "provider_key": p.provider_key,
        "display_name": p.display_name,
        "category": p.category,
        "official_portal_url": p.official_portal_url,
        "discovery_classification": p.discovery_classification,
        "integration_mode": p.integration_mode,
        "auth_type": p.auth_type,
        "has_secret_ref": bool(p.secret_ref_name),
        "secret_ref_name": p.secret_ref_name,
        "allowed_hosts": list(p.allowed_hosts or []),
        "base_url": p.base_url,
        "is_enabled": p.is_enabled,
        "allow_in_production": p.allow_in_production,
        "is_synthetic": p.is_synthetic,
        "timeout_ms": p.timeout_ms,
        "max_retries": p.max_retries,
        "rate_limit_per_min": p.rate_limit_per_min,
        "terms_approved": p.terms_approved,
        "privacy_approved": p.privacy_approved,
        "decision_ref": p.decision_ref,
        "circuit_state": p.circuit_state,
        "consecutive_failures": p.consecutive_failures,
        "circuit_opened_at": p.circuit_opened_at,
        "last_health_status": p.last_health_status,
        "last_health_checked_at": p.last_health_checked_at,
        "notes": p.notes,
    }


def serialize_org_reference(ref: OrganizationExternalReference) -> dict[str, Any]:
    _, advisory = check_external_identifier_format(ref.provider_key, ref.external_identifier)
    return {
        "id": ref.id,
        "organization_id": ref.organization_id,
        "provider_key": ref.provider_key,
        "external_identifier": ref.external_identifier,
        "external_entity_name": ref.external_entity_name,
        "registration_type": ref.registration_type,
        "consent_status": ref.consent_status,
        "consent_granted_at": ref.consent_granted_at,
        "authorization_status": ref.authorization_status,
        "match_confidence_status": ref.match_confidence_status,
        "linked_source_record_id": ref.linked_source_record_id,
        "last_synced_at": ref.last_synced_at,
        "format_advisory": advisory,
        "notes": ref.notes,
        "created_at": ref.created_at,
        "updated_at": ref.updated_at,
    }


def serialize_sync_run(run: IntegrationSyncRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "organization_id": run.organization_id,
        "provider_key": run.provider_key,
        "operation": run.operation,
        "idempotency_key": run.idempotency_key,
        "trigger_type": run.trigger_type,
        "status": run.status,
        "request_endpoint_masked": run.request_endpoint_masked,
        "http_status": run.http_status,
        "records_received": run.records_received,
        "records_persisted": run.records_persisted,
        "discrepancies_detected": run.discrepancies_detected,
        "cursor_token": run.cursor_token,
        "response_sha256": run.response_sha256,
        "error_code": run.error_code,
        "safe_error_message": run.safe_error_message,
        "latency_ms": run.latency_ms,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
    }


def serialize_observation(obs: ExternalSourceObservation) -> dict[str, Any]:
    return {
        "id": obs.id,
        "organization_id": obs.organization_id,
        "provider_key": obs.provider_key,
        "sync_run_id": obs.sync_run_id,
        "source_record_id": obs.source_record_id,
        "grant_id": obs.grant_id,
        "document_version_id": obs.document_version_id,
        "external_record_id": obs.external_record_id,
        "record_kind": obs.record_kind,
        "source_status": obs.source_status,
        "is_synthetic": obs.is_synthetic,
        "observed_amount_inr": _money_str(obs.observed_amount_inr),
        "internal_amount_inr": _money_str(obs.internal_amount_inr),
        "variance_amount_inr": _money_str(obs.variance_amount_inr),
        "reconciliation_status": obs.reconciliation_status,
        "external_entity_name": obs.external_entity_name,
        "external_period_start": obs.external_period_start,
        "external_period_end": obs.external_period_end,
        "external_observed_at": obs.external_observed_at,
        "payload_sha256": obs.payload_sha256,
        "safe_summary": dict(obs.safe_summary_json or {}),
        "human_review_status": obs.human_review_status,
        "reviewed_at": obs.reviewed_at,
        "review_notes": obs.review_notes,
        "superseded_by_id": obs.superseded_by_id,
        "created_at": obs.created_at,
    }


def serialize_notification(n: NotificationOutbox) -> dict[str, Any]:
    return {
        "id": n.id,
        "organization_id": n.organization_id,
        "channel": n.channel,
        "recipient_masked": n.recipient_masked,
        "subject": n.subject,
        "event_type": n.event_type,
        "idempotency_key": n.idempotency_key,
        "payload_summary": n.payload_summary,
        "status": n.status,
        "attempts": n.attempts,
        "error_message": n.error_message,
        "created_at": n.created_at,
        "dispatched_at": n.dispatched_at,
        "read_at": n.read_at,
        "acknowledged_by": n.acknowledged_by,
    }


async def admin_update_provider(
    db: AsyncSession,
    *,
    provider_key: str,
    actor_user_id: UUID,
    settings: Settings,
    is_enabled: bool | None = None,
    base_url: str | None = None,
    timeout_ms: int | None = None,
    max_retries: int | None = None,
    rate_limit_per_min: int | None = None,
    reset_circuit: bool = False,
    notes: str | None = None,
    request_id: str | None = None,
) -> IntegrationProvider:
    await ensure_default_provider_catalog(db)
    provider = (
        await db.execute(
            select(IntegrationProvider)
            .where(IntegrationProvider.provider_key == provider_key)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if provider is None:
        raise not_found("Integration provider not found.")

    if is_enabled is True:
        if provider.is_synthetic and settings.APP_ENV == "production":
            raise AppError(
                status_code=403,
                code="SYNTHETIC_BLOCKED_IN_PRODUCTION",
                message="Synthetic provider cannot be enabled in production.",
            )
        if not provider.is_synthetic and not (
            settings.EXTERNAL_INTEGRATIONS_ENABLED and provider.terms_approved and provider.privacy_approved
        ):
            raise AppError(
                status_code=403,
                code=f"INTEGRATION_{provider.discovery_classification}",
                message=(
                    f"Cannot enable '{provider.display_name}': live government API access is blocked "
                    "pending PRD Decision D-16, terms approval, and DPDP privacy authorization."
                ),
            )

    if base_url is not None:
        stripped_url = base_url.strip()
        if stripped_url:
            validate_outbound_url(
                stripped_url,
                allowed_hosts=list(provider.allowed_hosts or []),
                allow_synthetic_loopback=provider.is_synthetic,
                app_env=settings.APP_ENV,
                resolve_dns=not provider.is_synthetic,
            )
            provider.base_url = stripped_url
        else:
            provider.base_url = None

    now = datetime.now(UTC)
    if is_enabled is not None:
        provider.is_enabled = is_enabled
    if timeout_ms is not None:
        provider.timeout_ms = timeout_ms
    if max_retries is not None:
        provider.max_retries = max_retries
    if rate_limit_per_min is not None:
        provider.rate_limit_per_min = rate_limit_per_min
    if reset_circuit:
        provider.circuit_state = "closed"
        provider.consecutive_failures = 0
        provider.circuit_opened_at = None
        provider.last_health_status = "circuit_reset"
    if notes is not None:
        provider.notes = notes.strip() or None
    provider.updated_by = actor_user_id
    provider.updated_at = now

    await record_audit_event(
        db,
        event_type="integration_provider_updated",
        entity_type="integration_provider",
        entity_id=provider.id,
        actor_user_id=actor_user_id,
        change_summary={
            "provider_key": provider.provider_key,
            "is_enabled": provider.is_enabled,
            "circuit_state": provider.circuit_state,
        },
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(provider)
    return provider


async def admin_check_provider_health(
    db: AsyncSession,
    *,
    provider_key: str,
    actor_user_id: UUID,
    settings: Settings,
    request_id: str | None = None,
) -> tuple[IntegrationProvider, bool, int, str]:
    await ensure_default_provider_catalog(db)
    provider = (
        await db.execute(
            select(IntegrationProvider)
            .where(IntegrationProvider.provider_key == provider_key)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if provider is None:
        raise not_found("Integration provider not found.")

    now = datetime.now(UTC)
    policy = evaluate_provider_execution(
        provider=provider,
        settings=settings,
        target_url=provider.base_url,
        require_org_ref=False,
        now=now,
    )
    if not policy.allowed:
        raise_for_policy_block(policy)

    adapter = resolve_adapter_for_provider(provider)
    try:
        healthy, latency_ms, detail = await adapter.health_check(provider=provider, settings=settings)
        if healthy:
            record_circuit_success(provider, now)
        else:
            record_circuit_failure(provider, settings=settings, now=now, health_label="health_failed")
    except AppError as exc:
        record_circuit_failure(provider, settings=settings, now=now, health_label=exc.code[:40])
        await db.commit()
        raise

    await record_audit_event(
        db,
        event_type="integration_provider_health_checked",
        entity_type="integration_provider",
        entity_id=provider.id,
        actor_user_id=actor_user_id,
        change_summary={"provider_key": provider.provider_key, "healthy": healthy, "detail": detail},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(provider)
    return provider, healthy, latency_ms, detail


async def register_org_external_reference(
    db: AsyncSession,
    *,
    organization_id: UUID,
    provider_key: str,
    external_identifier: str,
    external_entity_name: str | None,
    registration_type: str | None,
    grant_consent: bool,
    notes: str | None,
    actor_user_id: UUID,
    request_id: str | None = None,
) -> OrganizationExternalReference:
    await ensure_default_provider_catalog(db)
    provider = (
        await db.execute(select(IntegrationProvider).where(IntegrationProvider.provider_key == provider_key))
    ).scalar_one_or_none()
    if provider is None:
        raise validation_error([{"field": "provider_key", "code": "UNKNOWN_PROVIDER", "message": "Unknown integration provider."}])

    dup = (
        await db.execute(
            select(OrganizationExternalReference).where(
                OrganizationExternalReference.organization_id == organization_id,
                OrganizationExternalReference.provider_key == provider_key,
                OrganizationExternalReference.external_identifier == external_identifier,
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise duplicate_resource("External identifier is already registered for this organization and provider.")

    now = datetime.now(UTC)
    _, advisory = check_external_identifier_format(provider_key, external_identifier)
    consent_status = (
        "consented"
        if grant_consent
        else ("not_required" if provider.integration_mode in {"manual_reference", "synthetic_mock"} else "pending_consent")
    )

    src_rec = create_provenance_source_record(
        organization_id=organization_id,
        source_type=f"NGO_REF_{provider.provider_key.upper()}"[:60],
        source_name=f"{provider.display_name} Reference {external_identifier}",
        source_url=provider.official_portal_url if provider.official_portal_url.startswith("https://") else None,
        source_status="NGO_SUBMITTED",
        observed_at=now,
        reporting_period_start=None,
        reporting_period_end=None,
        notes=notes or advisory or "NGO-submitted external portal reference.",
        recorded_by=actor_user_id,
        now=now,
    )
    db.add(src_rec)
    await db.flush()

    ref = OrganizationExternalReference(
        id=uuid.uuid4(),
        organization_id=organization_id,
        provider_id=provider.id,
        provider_key=provider.provider_key,
        external_identifier=external_identifier,
        external_entity_name=external_entity_name,
        registration_type=registration_type or provider.provider_key,
        consent_status=consent_status,
        consent_granted_by=actor_user_id if grant_consent else None,
        consent_granted_at=now if grant_consent else None,
        authorization_status="authorized" if consent_status in {"consented", "not_required"} else "pending",
        match_confidence_status="unmatched",
        linked_source_record_id=src_rec.id,
        notes=notes,
        created_by=actor_user_id,
        updated_by=actor_user_id,
        created_at=now,
        updated_at=now,
    )
    db.add(ref)
    await db.flush()
    await record_audit_event(
        db,
        event_type="org_external_reference_registered",
        entity_type="organization_external_reference",
        entity_id=ref.id,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        change_summary={"provider_key": provider.provider_key, "consent_status": consent_status},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(ref)
    return ref


async def review_external_observation(
    db: AsyncSession,
    *,
    organization_id: UUID,
    observation_id: UUID,
    human_review_status: str,
    review_notes: str,
    actor_user_id: UUID,
    request_id: str | None = None,
) -> ExternalSourceObservation:
    obs = (
        await db.execute(
            select(ExternalSourceObservation)
            .where(
                ExternalSourceObservation.id == observation_id,
                ExternalSourceObservation.organization_id == organization_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if obs is None:
        raise not_found("External observation not found.")

    now = datetime.now(UTC)
    obs.human_review_status = human_review_status
    obs.reviewed_by = actor_user_id
    obs.reviewed_at = now
    obs.review_notes = review_notes.strip()

    await record_audit_event(
        db,
        event_type="external_observation_reviewed",
        entity_type="external_source_observation",
        entity_id=obs.id,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        change_summary={"human_review_status": human_review_status},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(obs)
    return obs


async def process_inbound_webhook(
    db: AsyncSession,
    *,
    provider_key: str,
    delivery_id: str,
    event_type: str,
    signature_header: str | None,
    timestamp_iso: str | None,
    raw_body: bytes,
    settings: Settings,
    organization_id: UUID | None = None,
    request_id: str | None = None,
) -> IntegrationWebhookEvent:
    await ensure_default_provider_catalog(db)
    provider = (
        await db.execute(select(IntegrationProvider).where(IntegrationProvider.provider_key == provider_key))
    ).scalar_one_or_none()
    if provider is None:
        raise not_found("Integration provider not found.")

    now = datetime.now(UTC)
    body_hash = hashlib.sha256(raw_body).hexdigest()

    valid_sig, sig_err, parsed_ts = verify_webhook_signature(
        secret=settings.INTEGRATION_WEBHOOK_SIGNING_SECRET,
        signature_header=signature_header,
        timestamp_iso=timestamp_iso,
        raw_body=raw_body,
        now=now,
    )
    if not valid_sig:
        rejected_ev = IntegrationWebhookEvent(
            id=uuid.uuid4(),
            provider_key=provider_key,
            # Do not reserve caller-supplied delivery_id on unauthenticated/bad signatures
            delivery_id=f"rejected-sig-{uuid.uuid4()}",
            organization_id=organization_id,
            direction="inbound",
            event_type=event_type[:100],
            signature_verified=False,
            timestamp_header=parsed_ts or now,
            payload_sha256=body_hash,
            processing_status="rejected_signature",
            safe_summary=f"Rejected webhook ({sig_err}); claimed_delivery={delivery_id[:64]}",
            received_at=now,
            processed_at=now,
        )
        db.add(rejected_ev)
        await db.flush()
        get_integration_telemetry().record_webhook(provider_key=provider_key, status="rejected_signature")
        await db.commit()
        raise AppError(
            status_code=401,
            code=sig_err or "INVALID_WEBHOOK_SIGNATURE",
            message="Webhook signature or timestamp verification failed.",
        )

    existing = (
        await db.execute(
            select(IntegrationWebhookEvent).where(
                IntegrationWebhookEvent.provider_key == provider_key,
                IntegrationWebhookEvent.direction == "inbound",
                IntegrationWebhookEvent.delivery_id == delivery_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        get_integration_telemetry().record_webhook(provider_key=provider_key, status="rejected_replay")
        raise AppError(
            status_code=409,
            code="WEBHOOK_REPLAY_DETECTED",
            message="Duplicate webhook delivery ID rejected by replay guard.",
        )

    if provider.is_synthetic and settings.APP_ENV == "production":
        raise AppError(
            status_code=403,
            code="SYNTHETIC_BLOCKED_IN_PRODUCTION",
            message="Synthetic webhook ingestion is blocked in production.",
        )
    if not provider.is_synthetic and not settings.EXTERNAL_INTEGRATIONS_ENABLED:
        raise AppError(
            status_code=403,
            code="EXTERNAL_INTEGRATIONS_DISABLED",
            message="Non-synthetic inbound webhooks are disabled pending D-16.",
        )

    try:
        parsed_json = json.loads(raw_body.decode("utf-8"))
        summary = f"Keys: {','.join(sorted(str(k) for k in parsed_json)[:10])}" if isinstance(parsed_json, dict) else "Non-object payload"
    except (UnicodeDecodeError, json.JSONDecodeError):
        summary = "Invalid JSON"

    ev = IntegrationWebhookEvent(
        id=uuid.uuid4(),
        provider_key=provider_key,
        delivery_id=delivery_id[:128],
        organization_id=organization_id,
        direction="inbound",
        event_type=event_type[:100],
        signature_verified=True,
        timestamp_header=parsed_ts or now,
        payload_sha256=body_hash,
        processing_status="processed",
        safe_summary=summary[:500],
        received_at=now,
        processed_at=now,
    )
    db.add(ev)
    await db.flush()
    get_integration_telemetry().record_webhook(provider_key=provider_key, status="processed")
    await record_audit_event(
        db,
        event_type="integration_webhook_processed",
        entity_type="integration_webhook_event",
        entity_id=ev.id,
        organization_id=organization_id,
        change_summary={"provider_key": provider_key, "event_type": event_type, "delivery_id": delivery_id},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(ev)
    return ev


async def list_notifications_scoped(
    db: AsyncSession,
    *,
    organization_id: UUID | None,
    status_filter: str | None,
    unread_only: bool,
    page: int,
    page_size: int,
) -> tuple[list[NotificationOutbox], int, int]:
    """List persisted NotificationOutbox entries scoped by RLS (org or admin)."""
    base = select(NotificationOutbox)
    if organization_id is not None:
        base = base.where(NotificationOutbox.organization_id == organization_id)
    if status_filter:
        base = base.where(NotificationOutbox.status == status_filter)
    if unread_only:
        base = base.where(NotificationOutbox.read_at.is_(None))

    total = int((await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one())

    unread_base = select(func.count(NotificationOutbox.id)).where(NotificationOutbox.read_at.is_(None))
    if organization_id is not None:
        unread_base = unread_base.where(NotificationOutbox.organization_id == organization_id)
    unread_total = int((await db.execute(unread_base)).scalar_one())

    rows = list(
        (
            await db.execute(
                base.order_by(NotificationOutbox.created_at.desc(), NotificationOutbox.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars().all()
    )
    return rows, total, unread_total


async def mark_org_notification_read(
    db: AsyncSession,
    *,
    organization_id: UUID,
    notification_id: UUID,
    actor_user_id: UUID,
    request_id: str | None = None,
) -> NotificationOutbox:
    """Mark an organization notification as read idempotently under tenant RLS."""
    row = (
        await db.execute(
            select(NotificationOutbox)
            .where(
                NotificationOutbox.id == notification_id,
                NotificationOutbox.organization_id == organization_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise not_found("Notification")

    if row.read_at is None:
        now = datetime.now(tz=UTC)
        row.read_at = now
        row.acknowledged_by = actor_user_id
        db.add(row)
        await record_audit_event(
            db,
            event_type="notification.read",
            entity_type="notification_outbox",
            entity_id=row.id,
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            change_summary={"event_type": row.event_type, "status": row.status},
            request_id=request_id,
        )
        await db.commit()
        await db.refresh(row)
    return row


async def retry_admin_notification(
    db: AsyncSession,
    *,
    notification_id: UUID,
    actor_user_id: UUID,
    settings: Settings,
    request_id: str | None = None,
) -> NotificationOutbox:
    """Retry a queued/failed/blocked outbox notification without fabricating external delivery."""
    row = (
        await db.execute(
            select(NotificationOutbox)
            .where(NotificationOutbox.id == notification_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise not_found("Notification")

    if row.status == "sent":
        raise AppError(
            status_code=409,
            code="STATE_CONFLICT",
            message="Notification was already sent.",
        )

    now = datetime.now(tz=UTC)
    row.attempts = row.attempts + 1

    if row.channel == "sms_disabled" or not settings.NOTIFICATION_SMS_ENABLED and row.channel == "sms_disabled":
        row.status = "blocked_disabled"
        row.error_message = "SMS gateway remains disabled (no DLT/vendor approval)."
    elif row.channel == "email_smtp":
        mode = settings.NOTIFICATION_EMAIL_MODE
        if mode == "disabled" or (mode == "smtp" and not settings.NOTIFICATION_SMTP_HOST.strip()):
            row.status = "blocked_disabled"
            row.error_message = "Email dispatch is disabled or SMTP host is unconfigured."
        elif mode == "local_capture":
            row.status = "captured_local"
            row.error_message = None
            row.dispatched_at = now
        else:
            row.status = "queued"
            row.error_message = None
    else:
        # email_local_capture
        mode = settings.NOTIFICATION_EMAIL_MODE
        if mode == "disabled":
            row.status = "blocked_disabled"
            row.error_message = "Email dispatch is disabled."
        elif mode == "local_capture":
            row.status = "captured_local"
            row.error_message = None
            row.dispatched_at = now
        elif settings.NOTIFICATION_SMTP_HOST.strip():
            row.channel = "email_smtp"
            row.status = "queued"
            row.error_message = None
        else:
            row.status = "blocked_disabled"
            row.error_message = "SMTP host is unconfigured."

    db.add(row)
    get_integration_telemetry().record_notification(channel=row.channel, status=row.status)
    await record_audit_event(
        db,
        event_type="notification.retried",
        entity_type="notification_outbox",
        entity_id=row.id,
        actor_user_id=actor_user_id,
        organization_id=row.organization_id,
        change_summary={"channel": row.channel, "status": row.status, "attempts": row.attempts},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(row)
    return row
