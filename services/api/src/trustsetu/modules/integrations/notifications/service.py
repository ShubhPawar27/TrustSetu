"""
Transactional Email Notification Outbox & Fail-Closed SMS Gate.

Rules:
- Supports `local_capture` in dev/testing for automated verification without external mail servers.
- `NOTIFICATION_SMS_ENABLED=False` strictly blocks SMS dispatch with `blocked_disabled` status.
- Never includes password-reset tokens, session secrets, private documents, or raw financial ledgers
  in `payload_summary` or `recipient_masked`.
- Enforces `idempotency_key` deduplication so retries never spam recipients.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import Settings
from trustsetu.models.integrations import NotificationOutbox
from trustsetu.modules.integrations.monitoring.telemetry import get_integration_telemetry
from trustsetu.modules.integrations.validation.external_validator import scrub_text_pii


def mask_recipient_address(raw: str) -> str:
    trimmed = raw.strip()
    if "@" in trimmed:
        local, domain = trimmed.split("@", 1)
        prefix = local[:2] if len(local) >= 2 else local[:1]
        return f"{prefix}***@{domain}"
    if len(trimmed) > 4:
        return f"***{trimmed[-4:]}"
    return "***"


async def enqueue_and_dispatch_notification(
    db: AsyncSession,
    *,
    settings: Settings,
    channel_type: str,
    recipient: str,
    subject: str,
    event_type: str,
    payload_summary: str,
    idempotency_key: str,
    organization_id: UUID | None = None,
    created_by: UUID | None = None,
) -> NotificationOutbox:
    """
    Persist and process a workflow notification idempotently.
    Returns existing outbox row if `idempotency_key` already exists.
    """
    existing = (
        await db.execute(
            select(NotificationOutbox).where(NotificationOutbox.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    now = datetime.now(UTC)
    safe_summary = scrub_text_pii(payload_summary) or ""
    masked = mask_recipient_address(recipient)

    if channel_type == "sms":
        row = NotificationOutbox(
            id=uuid.uuid4(),
            organization_id=organization_id,
            channel="sms_disabled",
            recipient_masked=masked,
            subject=subject[:255],
            event_type=event_type[:80],
            idempotency_key=idempotency_key[:128],
            payload_summary=safe_summary[:500],
            status="blocked_disabled",
            attempts=0,
            error_message="SMS gateway is disabled (no DLT/vendor approval).",
            created_by=created_by,
            created_at=now,
            dispatched_at=None,
        )
        db.add(row)
        await db.flush()
        get_integration_telemetry().record_notification(channel="sms_disabled", status="blocked_disabled")
        return row

    mode = settings.NOTIFICATION_EMAIL_MODE
    if mode == "disabled" or (mode == "smtp" and not settings.NOTIFICATION_SMTP_HOST.strip()):
        row = NotificationOutbox(
            id=uuid.uuid4(),
            organization_id=organization_id,
            channel="email_smtp" if mode == "smtp" else "email_local_capture",
            recipient_masked=masked,
            subject=subject[:255],
            event_type=event_type[:80],
            idempotency_key=idempotency_key[:128],
            payload_summary=safe_summary[:500],
            status="blocked_disabled",
            attempts=0,
            error_message="Email dispatch is disabled or SMTP host is unconfigured.",
            created_by=created_by,
            created_at=now,
            dispatched_at=None,
        )
        db.add(row)
        await db.flush()
        get_integration_telemetry().record_notification(channel=row.channel, status="blocked_disabled")
        return row

    # Local dev/test mail capture (never contacts external internet SMTP servers unless explicitly configured)
    status = "captured_local" if mode == "local_capture" else "queued"
    row = NotificationOutbox(
        id=uuid.uuid4(),
        organization_id=organization_id,
        channel="email_local_capture" if mode == "local_capture" else "email_smtp",
        recipient_masked=masked,
        subject=subject[:255],
        event_type=event_type[:80],
        idempotency_key=idempotency_key[:128],
        payload_summary=safe_summary[:500],
        status=status,
        attempts=1 if status == "captured_local" else 0,
        error_message=None,
        created_by=created_by,
        created_at=now,
        dispatched_at=now if status == "captured_local" else None,
    )
    db.add(row)
    await db.flush()
    get_integration_telemetry().record_notification(channel=row.channel, status=status)
    return row


async def record_workflow_notification(
    db: AsyncSession,
    *,
    organization_id: UUID,
    event_type: str,
    subject: str,
    payload_summary: str,
    idempotency_key: str,
    created_by: UUID | None = None,
) -> NotificationOutbox:
    """Emit a safe workflow notification into `notification_outbox` inside the caller transaction."""
    from trustsetu.core.config import get_settings
    from trustsetu.core.database import set_rls_context

    if created_by is not None:
        await set_rls_context(db, str(created_by), str(organization_id))
    return await enqueue_and_dispatch_notification(
        db,
        settings=get_settings(),
        channel_type="email",
        recipient=f"org-{str(organization_id)[:8]}@trustsetu360.local",
        subject=subject,
        event_type=event_type,
        payload_summary=payload_summary,
        idempotency_key=idempotency_key,
        organization_id=organization_id,
        created_by=created_by,
    )
