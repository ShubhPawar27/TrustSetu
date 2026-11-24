"""
Audit event helpers — append-only event recording.

Security contract:
- Audit events are never modified or deleted by application code.
- Raw secrets, passwords, storage keys and sensitive document content are
  never stored in audit event payloads.
- Sanitize change_summary before recording.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Fields that must NEVER appear in audit event payloads
_FORBIDDEN_FIELDS = frozenset({
    "password",
    "password_hash",
    "storage_key",
    "session_secret",
    "csrf_key",
    "api_key",
    "access_key",
    "secret_key",
})


def _sanitize_payload(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    """Remove any sensitive fields from an audit payload."""
    if payload is None:
        return None
    return {
        k: "[REDACTED]" if k.lower() in _FORBIDDEN_FIELDS else v
        for k, v in payload.items()
    }


async def record_audit_event(
    db: AsyncSession,
    *,
    event_type: str,
    entity_type: str,
    entity_id: UUID,
    actor_user_id: UUID | None = None,
    organization_id: UUID | None = None,
    change_summary: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> None:
    """
    Append an audit event within the current transaction.
    The caller must commit the transaction; this function does not commit.
    """
    from trustsetu.models.audit import AuditEvent

    sanitized = _sanitize_payload(change_summary)

    event = AuditEvent(
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        change_summary=sanitized,
        request_id=request_id,
        created_at=datetime.now(tz=timezone.utc),
    )
    db.add(event)
    logger.info(
        "Audit event recorded",
        extra={
            "event_type": event_type,
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "actor": str(actor_user_id) if actor_user_id else "system",
        },
    )
