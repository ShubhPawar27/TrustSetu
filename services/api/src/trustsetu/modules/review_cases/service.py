"""
Transactional Workflow Service for Reviewer Cases & NGO Clarification — TrustSetu360 × JANVISHWAS (Phase 11).

Guarantees:
- Explicit server-side state machine validation + terminal immutability
- Row-level pessimistic lock (SELECT ... FOR UPDATE) + optional optimistic version lock
- Re-verification of active scoped ReviewerAssignment / NGO authorization on every mutation
- Atomic commit across review_cases state update, append-only review_events,
  optional case EvidenceLink, and append-only audit_events
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import set_rls_context
from trustsetu.core.errors import not_found, state_conflict, validation_error
from trustsetu.models.evidence import DocumentVersion, EvidenceLink
from trustsetu.models.review_publication import ReviewCase, ReviewEvent
from trustsetu.modules.review_cases.permissions import authorize_reviewer_case_access
from trustsetu.modules.review_cases.state_machine import validate_transition


async def _validate_optional_doc_version(
    db: AsyncSession,
    *,
    org_id: UUID,
    document_version_id: UUID,
) -> DocumentVersion:
    ver = (
        await db.execute(
            select(DocumentVersion).where(
                DocumentVersion.organization_id == org_id,
                DocumentVersion.id == document_version_id,
            )
        )
    ).scalar_one_or_none()
    if ver is None:
        raise not_found("Document version")

    if ver.processing_status in ("quarantined", "failed") or ver.scan_status == "infected":
        raise validation_error(
            [
                {
                    "field": "document_version_id",
                    "code": "INVALID_DOCUMENT_STATUS",
                    "message": "Quarantined, infected, or failed document versions cannot be attached to a review event.",
                }
            ]
        )
    return ver


async def execute_reviewer_action(
    db: AsyncSession,
    *,
    case_id: UUID,
    actor_user_id: UUID,
    action: str,
    message: str | None,
    document_version_id: UUID | None,
    expected_version: int | None,
    request_id: str,
) -> ReviewCase:
    """
    Execute an authorized scoped-reviewer transition or institutional note on a ReviewCase.
    """
    review_case, _, _, _ = await authorize_reviewer_case_access(
        db, actor_user_id, case_id, for_update=True
    )
    org_id = review_case.organization_id
    await set_rls_context(db, str(actor_user_id), str(org_id))

    if expected_version is not None and review_case.version != expected_version:
        raise state_conflict(
            f"Review case has been modified concurrently (expected version {expected_version}, "
            f"current version {review_case.version}). Please refresh and retry."
        )

    spec, next_status, cleaned_msg = validate_transition(
        current_status=review_case.status,
        action=action,
        actor_kind="REVIEWER",
        message=message,
    )

    if document_version_id is not None:
        await _validate_optional_doc_version(
            db, org_id=org_id, document_version_id=document_version_id
        )

    now = datetime.now(tz=UTC)
    previous_status = review_case.status

    try:
        review_case.status = next_status
        review_case.updated_at = now
        review_case.version = review_case.version + 1
        if spec.is_terminal:
            review_case.closed_at = now

        event = ReviewEvent(
            id=uuid.uuid4(),
            organization_id=org_id,
            review_case_id=review_case.id,
            actor_user_id=actor_user_id,
            event_type=spec.event_type,
            previous_status=previous_status,
            new_status=next_status,
            message=cleaned_msg,
            document_version_id=document_version_id,
            parent_event_id=None,
            created_at=now,
        )
        db.add(event)

        await record_audit_event(
            db,
            event_type=spec.audit_event_type,
            entity_type="review_case",
            entity_id=review_case.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "action": action,
                "previous_status": previous_status,
                "new_status": next_status,
                "version": review_case.version,
                "has_document_version": document_version_id is not None,
            },
            request_id=request_id,
        )
        if action in ("request_clarification", "resolve", "mark_unsubstantiated", "escalate"):
            from trustsetu.modules.integrations.notifications.service import (
                record_workflow_notification,
            )

            await record_workflow_notification(
                db,
                organization_id=org_id,
                event_type="review_case_updated",
                subject=f"Review case status updated to {next_status}",
                payload_summary=f"Institutional review action '{action}' moved case to '{next_status}'.",
                idempotency_key=f"review-action:{review_case.id}:v{review_case.version}",
                created_by=actor_user_id,
            )
        await db.flush()
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return review_case


async def submit_ngo_response(
    db: AsyncSession,
    *,
    org_id: UUID,
    case_id: UUID,
    actor_user_id: UUID,
    message: str,
    document_version_id: UUID | None,
    clarification_event_id: UUID | None,
    expected_version: int | None,
    request_id: str,
) -> ReviewCase:
    """
    Submit an NGO clarification response when case status is 'clarification_requested'.
    Links attached document_version_id to the case and anchors parent_event_id to the
    clarification_requested event.
    """
    await set_rls_context(db, str(actor_user_id), str(org_id))

    review_case = (
        await db.execute(
            select(ReviewCase)
            .where(
                ReviewCase.id == case_id,
                ReviewCase.organization_id == org_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if review_case is None:
        raise not_found("Review case")

    if expected_version is not None and review_case.version != expected_version:
        raise state_conflict(
            f"Review case has been modified concurrently (expected version {expected_version}, "
            f"current version {review_case.version}). Please refresh and retry."
        )

    spec, next_status, cleaned_msg = validate_transition(
        current_status=review_case.status,
        action="submit_ngo_response",
        actor_kind="NGO",
        message=message,
    )

    if clarification_event_id is not None:
        parent_event = (
            await db.execute(
                select(ReviewEvent).where(
                    ReviewEvent.id == clarification_event_id,
                    ReviewEvent.review_case_id == case_id,
                    ReviewEvent.organization_id == org_id,
                    ReviewEvent.event_type == "clarification_requested",
                )
            )
        ).scalar_one_or_none()
        if parent_event is None:
            raise validation_error(
                [
                    {
                        "field": "clarification_event_id",
                        "code": "INVALID_PARENT_EVENT",
                        "message": "Specified clarification request event was not found for this review case.",
                    }
                ]
            )
    else:
        parent_event = (
            await db.execute(
                select(ReviewEvent)
                .where(
                    ReviewEvent.review_case_id == case_id,
                    ReviewEvent.organization_id == org_id,
                    ReviewEvent.event_type == "clarification_requested",
                )
                .order_by(ReviewEvent.created_at.desc(), ReviewEvent.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    if document_version_id is not None:
        await _validate_optional_doc_version(
            db, org_id=org_id, document_version_id=document_version_id
        )

    now = datetime.now(tz=UTC)
    previous_status = review_case.status

    try:
        review_case.status = next_status
        review_case.updated_at = now
        review_case.version = review_case.version + 1

        if document_version_id is not None:
            existing_link = (
                await db.execute(
                    select(EvidenceLink.id).where(
                        EvidenceLink.organization_id == org_id,
                        EvidenceLink.review_case_id == review_case.id,
                        EvidenceLink.document_version_id == document_version_id,
                    )
                )
            ).scalar_one_or_none()
            if existing_link is None:
                db.add(
                    EvidenceLink(
                        id=uuid.uuid4(),
                        organization_id=org_id,
                        document_version_id=document_version_id,
                        review_case_id=review_case.id,
                        linked_by=actor_user_id,
                        created_at=now,
                    )
                )

        db.add(
            ReviewEvent(
                id=uuid.uuid4(),
                organization_id=org_id,
                review_case_id=review_case.id,
                actor_user_id=actor_user_id,
                event_type=spec.event_type,
                previous_status=previous_status,
                new_status=next_status,
                message=cleaned_msg,
                document_version_id=document_version_id,
                parent_event_id=parent_event.id if parent_event else None,
                created_at=now,
            )
        )

        await record_audit_event(
            db,
            event_type=spec.audit_event_type,
            entity_type="review_case",
            entity_id=review_case.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "previous_status": previous_status,
                "new_status": next_status,
                "version": review_case.version,
                "has_document_version": document_version_id is not None,
                "parent_event_id": str(parent_event.id) if parent_event else None,
            },
            request_id=request_id,
        )
        await db.flush()
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return review_case
