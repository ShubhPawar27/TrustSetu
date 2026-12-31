"""
External Integrations, Governance, Source Reference, Observation, Webhook & Notification Router.

Security contract:
- `/admin/integrations/*`: STRICTLY PLATFORM_ADMIN only. Never returns private NGO financial rows.
- `/organizations/{org_id}/integrations/*`: Strict tenant + reviewer scope isolation via
  `authorize_org_financial_read` / `authorize_org_financial_write` and PostgreSQL RLS.
- Inbound webhook route `/admin/integrations/providers/{provider_key}/webhooks/inbound`
  authenticates via cryptographic HMAC-SHA256 signature + replay-window check (fail-closed).
"""
from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.database import (
    get_db,
    set_integration_admin_rls_context,
    set_rls_context,
)
from trustsetu.core.errors import access_denied, not_found
from trustsetu.core.permissions import (
    NGO_ADMIN,
    NGO_FINANCE,
    PLATFORM_ADMIN,
    authorize_org_financial_read,
    authorize_org_financial_write,
    require_authenticated,
    require_platform_role,
)
from trustsetu.models.identity import User
from trustsetu.models.integrations import (
    ExternalSourceObservation,
    IntegrationSyncRun,
    IntegrationWebhookEvent,
    NotificationOutbox,
    OrganizationExternalReference,
)
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.integrations.monitoring.telemetry import get_integration_telemetry
from trustsetu.modules.integrations.notifications.service import enqueue_and_dispatch_notification
from trustsetu.modules.integrations.providers.registry import ensure_default_provider_catalog
from trustsetu.modules.integrations.schemas import (
    CreateOrgExternalReferenceRequest,
    DispatchNotificationRequest,
    ReviewExternalObservationRequest,
    TriggerSyncRequest,
    UpdateOrgConsentRequest,
    UpdateProviderRequest,
)
from trustsetu.modules.integrations.service import (
    admin_check_provider_health,
    admin_update_provider,
    list_notifications_scoped,
    mark_org_notification_read,
    process_inbound_webhook,
    register_org_external_reference,
    retry_admin_notification,
    review_external_observation,
    serialize_notification,
    serialize_observation,
    serialize_org_reference,
    serialize_provider,
    serialize_sync_run,
)
from trustsetu.modules.integrations.synchronization.service import execute_provider_sync

router = APIRouter(tags=["External Integrations & Governance"])


# ===========================================================================
# Restricted Platform Admin Integration Operations (/api/v1/admin/integrations/*)
# ===========================================================================

@router.get("/admin/integrations/overview", status_code=200)
async def get_admin_integrations_overview(
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return provider discovery catalog, D-16 governance posture, and operational telemetry."""
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    await set_integration_admin_rls_context(db, str(user.id))

    settings = get_settings()
    providers = await ensure_default_provider_catalog(db)
    await db.commit()

    recent_runs = (
        await db.execute(
            select(IntegrationSyncRun).order_by(IntegrationSyncRun.created_at.desc()).limit(15)
        )
    ).scalars().all()
    recent_webhooks = (
        await db.execute(
            select(IntegrationWebhookEvent).order_by(IntegrationWebhookEvent.received_at.desc()).limit(15)
        )
    ).scalars().all()
    recent_notifications = (
        await db.execute(
            select(NotificationOutbox).order_by(NotificationOutbox.created_at.desc()).limit(15)
        )
    ).scalars().all()

    return {
        "data": {
            "environment": settings.APP_ENV,
            "governance_posture": {
                "d16_real_integrations_status": "Pending",
                "external_integrations_enabled": settings.EXTERNAL_INTEGRATIONS_ENABLED,
                "synthetic_integrations_enabled": (
                    settings.SYNTHETIC_INTEGRATIONS_ENABLED and settings.APP_ENV != "production"
                ),
                "notification_email_mode": settings.NOTIFICATION_EMAIL_MODE,
                "notification_sms_enabled": settings.NOTIFICATION_SMS_ENABLED,
                "production_government_integrations_go": False,
            },
            "providers": [serialize_provider(p) for p in providers],
            "recent_sync_runs": [serialize_sync_run(r) for r in recent_runs],
            "recent_webhook_events": [
                {
                    "id": w.id,
                    "provider_key": w.provider_key,
                    "delivery_id": w.delivery_id,
                    "direction": w.direction,
                    "event_type": w.event_type,
                    "signature_verified": w.signature_verified,
                    "processing_status": w.processing_status,
                    "received_at": w.received_at,
                }
                for w in recent_webhooks
            ],
            "recent_notifications": [serialize_notification(n) for n in recent_notifications],
            "telemetry": get_integration_telemetry().snapshot(),
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/admin/integrations/providers", status_code=200)
async def list_integration_providers(
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    providers = await ensure_default_provider_catalog(db)
    await db.commit()
    return {
        "data": [serialize_provider(p) for p in providers],
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.patch("/admin/integrations/providers/{provider_key}", status_code=200)
async def update_integration_provider(
    provider_key: str,
    body: UpdateProviderRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    provider = await admin_update_provider(
        db,
        provider_key=provider_key,
        actor_user_id=user.id,
        settings=get_settings(),
        is_enabled=body.is_enabled,
        base_url=body.base_url,
        timeout_ms=body.timeout_ms,
        max_retries=body.max_retries,
        rate_limit_per_min=body.rate_limit_per_min,
        reset_circuit=body.reset_circuit,
        notes=body.notes,
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    return {
        "data": serialize_provider(provider),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/admin/integrations/providers/{provider_key}/health-check", status_code=200)
async def check_integration_provider_health(
    provider_key: str,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    provider, healthy, latency_ms, detail = await admin_check_provider_health(
        db,
        provider_key=provider_key,
        actor_user_id=user.id,
        settings=get_settings(),
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    return {
        "data": {
            "provider": serialize_provider(provider),
            "healthy": healthy,
            "latency_ms": latency_ms,
            "detail": detail,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/admin/integrations/metrics", response_class=PlainTextResponse, status_code=200)
async def get_integration_prometheus_metrics(
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> str:
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    return get_integration_telemetry().render_prometheus_text()


@router.post("/admin/integrations/notifications/dispatch", status_code=201)
async def admin_dispatch_notification(
    body: DispatchNotificationRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    await set_integration_admin_rls_context(db, str(user.id))

    row = await enqueue_and_dispatch_notification(
        db,
        settings=get_settings(),
        channel_type=body.channel_type,
        recipient=body.recipient,
        subject=body.subject,
        event_type=body.event_type,
        payload_summary=body.payload_summary,
        idempotency_key=body.idempotency_key,
        created_by=user.id,
    )
    await db.commit()
    await db.refresh(row)
    return {
        "data": serialize_notification(row),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/admin/notifications", status_code=200)
async def admin_list_notifications(
    request: Request,
    status_filter: str | None = Query(default=None),
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    await set_integration_admin_rls_context(db, str(user.id))

    rows, total, unread_total = await list_notifications_scoped(
        db,
        organization_id=None,
        status_filter=status_filter,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )
    return {
        "data": [serialize_notification(n) for n in rows],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": math.ceil(total / page_size) if total else 0,
            "unread_count": unread_total,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/admin/integrations/notifications/{notification_id}/retry", status_code=200)
async def admin_retry_notification(
    notification_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    await set_integration_admin_rls_context(db, str(user.id))

    row = await retry_admin_notification(
        db,
        notification_id=notification_id,
        actor_user_id=user.id,
        settings=get_settings(),
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    return {
        "data": serialize_notification(row),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/admin/integrations/providers/{provider_key}/webhooks/inbound", status_code=200)
async def ingest_signed_webhook(
    provider_key: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_trustsetu_signature: str | None = Header(default=None),
    x_trustsetu_timestamp: str | None = Header(default=None),
    x_trustsetu_delivery_id: str | None = Header(default=None),
    x_trustsetu_event_type: str = Header(default="external_update"),
) -> dict[str, Any]:
    """HMAC-SHA256 authenticated inbound webhook receiver with replay protection."""
    await set_integration_admin_rls_context(db, "00000000-0000-0000-0000-000000000000")
    raw_body = await request.body()
    delivery_id = (x_trustsetu_delivery_id or "").strip() or "missing-delivery-id"
    ev = await process_inbound_webhook(
        db,
        provider_key=provider_key,
        delivery_id=delivery_id,
        event_type=x_trustsetu_event_type,
        signature_header=x_trustsetu_signature,
        timestamp_iso=x_trustsetu_timestamp,
        raw_body=raw_body,
        settings=get_settings(),
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    return {
        "data": {
            "id": ev.id,
            "provider_key": ev.provider_key,
            "delivery_id": ev.delivery_id,
            "processing_status": ev.processing_status,
            "signature_verified": ev.signature_verified,
            "received_at": ev.received_at,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


# ===========================================================================
# Tenant-Scoped NGO & Scoped Reviewer Integration Endpoints
# ===========================================================================

@router.get("/organizations/{org_id}/integrations/providers", status_code=200)
async def list_org_available_providers(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_read(db, user.id, org_id)
    providers = await ensure_default_provider_catalog(db)
    await db.commit()
    return {
        "data": [serialize_provider(p) for p in providers],
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/organizations/{org_id}/integrations/references", status_code=200)
async def list_org_external_references(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_read(db, user.id, org_id)
    await set_rls_context(db, str(user.id), str(org_id))

    refs = (
        await db.execute(
            select(OrganizationExternalReference)
            .where(OrganizationExternalReference.organization_id == org_id)
            .order_by(OrganizationExternalReference.created_at.desc())
        )
    ).scalars().all()
    return {
        "data": [serialize_org_reference(r) for r in refs],
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/organizations/{org_id}/integrations/references", status_code=201)
async def create_org_external_reference(
    org_id: UUID,
    body: CreateOrgExternalReferenceRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_write(db, user.id, org_id)
    await set_rls_context(db, str(user.id), str(org_id))

    ref = await register_org_external_reference(
        db,
        organization_id=org_id,
        provider_key=body.provider_key,
        external_identifier=body.external_identifier,
        external_entity_name=body.external_entity_name,
        registration_type=body.registration_type,
        grant_consent=body.grant_consent,
        notes=body.notes,
        actor_user_id=user.id,
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    return {
        "data": serialize_org_reference(ref),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.patch("/organizations/{org_id}/integrations/references/{ref_id}/consent", status_code=200)
async def update_org_external_consent(
    org_id: UUID,
    ref_id: UUID,
    body: UpdateOrgConsentRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_write(db, user.id, org_id)
    await set_rls_context(db, str(user.id), str(org_id))

    ref = (
        await db.execute(
            select(OrganizationExternalReference)
            .where(
                OrganizationExternalReference.id == ref_id,
                OrganizationExternalReference.organization_id == org_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if ref is None:
        raise not_found("External reference not found.")

    now = datetime.now(UTC)
    ref.consent_status = body.consent_status
    ref.consent_granted_by = user.id
    ref.consent_granted_at = now if body.consent_status == "consented" else ref.consent_granted_at
    ref.authorization_status = "authorized" if body.consent_status == "consented" else "revoked"
    ref.updated_by = user.id
    ref.updated_at = now
    await record_audit_event(
        db,
        event_type="org_external_consent_updated",
        entity_type="organization_external_reference",
        entity_id=ref.id,
        actor_user_id=user.id,
        organization_id=org_id,
        change_summary={"consent_status": body.consent_status},
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    await db.commit()
    await db.refresh(ref)
    return {
        "data": serialize_org_reference(ref),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/organizations/{org_id}/integrations/sync", status_code=200)
async def trigger_org_integration_sync(
    org_id: UUID,
    body: TriggerSyncRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    _, role, _ = await authorize_org_financial_read(db, user.id, org_id)
    if role not in (NGO_ADMIN, NGO_FINANCE, "REVIEWER"):
        raise access_denied()
    await set_rls_context(db, str(user.id), str(org_id))
    await ensure_default_provider_catalog(db)

    run = await execute_provider_sync(
        db,
        organization_id=org_id,
        provider_key=body.provider_key,
        operation=body.operation,
        idempotency_key=body.idempotency_key,
        actor_user_id=user.id,
        settings=get_settings(),
        request_id=getattr(request.state, "request_id", "unknown"),
        cursor_token=body.cursor_token,
    )
    return {
        "data": serialize_sync_run(run),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/organizations/{org_id}/integrations/sync-runs", status_code=200)
async def list_org_sync_runs(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    await authorize_org_financial_read(db, user.id, org_id)
    await set_rls_context(db, str(user.id), str(org_id))

    q = select(IntegrationSyncRun).where(IntegrationSyncRun.organization_id == org_id)
    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    rows = (
        await db.execute(
            q.order_by(IntegrationSyncRun.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return {
        "data": [serialize_sync_run(r) for r in rows],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": math.ceil(total / page_size) if total > 0 else 0,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/organizations/{org_id}/integrations/observations", status_code=200)
async def list_org_external_observations(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
    provider_key: str | None = Query(default=None, max_length=64),
    reconciliation_status: str | None = Query(default=None, max_length=40),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    _, role, assignments = await authorize_org_financial_read(db, user.id, org_id)
    await set_rls_context(db, str(user.id), str(org_id))

    q = select(ExternalSourceObservation).where(ExternalSourceObservation.organization_id == org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        from trustsetu.modules.documents.router import _resolve_reviewer_scopes

        _, rev_grants, _, _, _ = await _resolve_reviewer_scopes(db, org_id, assignments)
        if not rev_grants:
            return {
                "data": [],
                "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                "request_id": getattr(request.state, "request_id", "unknown"),
            }
        q = q.where(ExternalSourceObservation.grant_id.in_(rev_grants))
    if provider_key and provider_key.strip():
        q = q.where(ExternalSourceObservation.provider_key == provider_key.strip())
    if reconciliation_status and reconciliation_status.strip():
        q = q.where(ExternalSourceObservation.reconciliation_status == reconciliation_status.strip())

    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    rows = (
        await db.execute(
            q.order_by(ExternalSourceObservation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return {
        "data": [serialize_observation(o) for o in rows],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": math.ceil(total / page_size) if total > 0 else 0,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/organizations/{org_id}/integrations/observations/{observation_id}/review", status_code=200)
async def submit_observation_human_review(
    org_id: UUID,
    observation_id: UUID,
    body: ReviewExternalObservationRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await require_authenticated(current_user)
    _, role, assignments = await authorize_org_financial_read(db, user.id, org_id)
    if role not in (NGO_ADMIN, NGO_FINANCE, "REVIEWER"):
        raise access_denied()
    await set_rls_context(db, str(user.id), str(org_id))

    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        from trustsetu.modules.documents.router import _resolve_reviewer_scopes

        _, rev_grants, _, _, _ = await _resolve_reviewer_scopes(db, org_id, assignments)
        obs_row = (
            await db.execute(
                select(ExternalSourceObservation.id, ExternalSourceObservation.grant_id).where(
                    ExternalSourceObservation.id == observation_id,
                    ExternalSourceObservation.organization_id == org_id,
                )
            )
        ).first()
        if obs_row is None:
            raise not_found("External observation not found.")
        if obs_row[1] is None or obs_row[1] not in rev_grants:
            raise access_denied("Your reviewer assignment does not cover this external observation.")

    obs = await review_external_observation(
        db,
        organization_id=org_id,
        observation_id=observation_id,
        human_review_status=body.human_review_status,
        review_notes=body.review_notes,
        actor_user_id=user.id,
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    return {
        "data": serialize_observation(obs),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/organizations/{org_id}/notifications", status_code=200)
async def list_organization_notifications(
    org_id: UUID,
    request: Request,
    status_filter: str | None = Query(default=None),
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List persisted workflow notifications for this organization (NGO members only)."""
    user = await require_authenticated(current_user)
    _, role, _ = await authorize_org_financial_read(db, user.id, org_id)
    if role not in (NGO_ADMIN, NGO_FINANCE):
        raise access_denied("Organization notifications are restricted to active NGO members.")
    await set_rls_context(db, str(user.id), str(org_id))

    rows, total, unread_total = await list_notifications_scoped(
        db,
        organization_id=org_id,
        status_filter=status_filter,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )
    return {
        "data": [serialize_notification(n) for n in rows],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": math.ceil(total / page_size) if total else 0,
            "unread_count": unread_total,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/organizations/{org_id}/notifications/{notification_id}/read", status_code=200)
async def mark_organization_notification_read(
    org_id: UUID,
    notification_id: UUID,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Mark an organization workflow notification as read."""
    user = await require_authenticated(current_user)
    _, role, _ = await authorize_org_financial_read(db, user.id, org_id)
    if role not in (NGO_ADMIN, NGO_FINANCE):
        raise access_denied("Only active NGO members can acknowledge organization notifications.")
    await set_rls_context(db, str(user.id), str(org_id))

    row = await mark_org_notification_read(
        db,
        organization_id=org_id,
        notification_id=notification_id,
        actor_user_id=user.id,
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    return {
        "data": serialize_notification(row),
        "request_id": getattr(request.state, "request_id", "unknown"),
    }
