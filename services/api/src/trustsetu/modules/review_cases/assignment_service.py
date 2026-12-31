"""
Review Case Creation & Authorized Reviewer Assignment Service — TrustSetu360 × JANVISHWAS.

Handles:
1. Idempotent creation of exactly one ReviewCase per eligible completed GrantTrace finding.
2. Authorized reviewer assignment & reassignment (Platform Admin per D-05), enforcing
   active ReviewerAssignment scope coverage (organization / grant / project) and recording
   both immutable 'assigned' ReviewEvents and append-only AuditEvents.
"""
from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import set_rls_context
from trustsetu.core.errors import access_denied, not_found, state_conflict, validation_error
from trustsetu.models.identity import User
from trustsetu.models.review_publication import ReviewCase, ReviewEvent
from trustsetu.modules.review_cases.permissions import (
    assignment_covers_scope,
    get_finding_scope_requirements,
    get_reviewer_active_assignments,
)
from trustsetu.modules.review_cases.state_machine import TERMINAL_STATUSES

logger = logging.getLogger(__name__)


async def create_case_for_finding(
    db: AsyncSession,
    *,
    finding_id: UUID,
    actor_user_id: UUID,
    request_id: str,
    expected_org_id: UUID | None = None,
    assigned_reviewer_user_id: UUID | None = None,
) -> tuple[ReviewCase, bool]:
    """
    Create one ReviewCase for a completed GrantTrace finding, or return existing (idempotent).
    Returns (ReviewCase, created_new: bool).
    """
    finding, rule_run, scope_info = await get_finding_scope_requirements(
        db, finding_id, expected_org_id=expected_org_id
    )
    org_id = scope_info.organization_id
    await set_rls_context(db, str(actor_user_id), str(org_id))

    if rule_run.status != "completed":
        raise state_conflict(
            f"Cannot open a review case because reconciliation run status is '{rule_run.status}'."
        )

    existing = (
        await db.execute(
            select(ReviewCase).where(
                ReviewCase.organization_id == org_id,
                ReviewCase.finding_id == finding_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing, False

    # Validate optional initial reviewer assignment
    if assigned_reviewer_user_id is not None:
        reviewer_user = (
            await db.execute(
                select(User).where(User.id == assigned_reviewer_user_id, User.status == "active")
            )
        ).scalar_one_or_none()
        if reviewer_user is None:
            raise not_found("Active reviewer user")
        assignments = await get_reviewer_active_assignments(
            db, assigned_reviewer_user_id, organization_id=org_id
        )
        if not assignment_covers_scope(assignments, scope_info):
            raise access_denied(
                "Target reviewer does not hold an active assignment covering this finding's scope."
            )

    now = datetime.now(tz=UTC)
    review_case = ReviewCase(
        id=uuid.uuid4(),
        organization_id=org_id,
        finding_id=finding.id,
        assigned_reviewer_user_id=assigned_reviewer_user_id,
        status="new",
        version=1,
        created_at=now,
        updated_at=now,
        closed_at=None,
    )
    db.add(review_case)

    try:
        await db.flush()
        if assigned_reviewer_user_id is not None:
            db.add(
                ReviewEvent(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    review_case_id=review_case.id,
                    actor_user_id=actor_user_id,
                    event_type="assigned",
                    previous_status=None,
                    new_status="new",
                    message="Assigned to scoped reviewer upon case creation.",
                    created_at=now,
                )
            )
        await record_audit_event(
            db,
            event_type="review_case.created",
            entity_type="review_case",
            entity_id=review_case.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "finding_id": str(finding.id),
                "rule_code": finding.rule_code,
                "assigned_reviewer_user_id": (
                    str(assigned_reviewer_user_id) if assigned_reviewer_user_id else None
                ),
                "status": "new",
            },
            request_id=request_id,
        )
        await db.commit()
        return review_case, True
    except IntegrityError:
        # Concurrent idempotent race on UNIQUE(finding_id)
        await db.rollback()
        await set_rls_context(db, str(actor_user_id), str(org_id))
        race_winner = (
            await db.execute(
                select(ReviewCase).where(
                    ReviewCase.organization_id == org_id,
                    ReviewCase.finding_id == finding_id,
                )
            )
        ).scalar_one_or_none()
        if race_winner is not None:
            return race_winner, False
        raise


async def assign_reviewer_to_case(
    db: AsyncSession,
    *,
    case_id: UUID,
    reviewer_user_id: UUID,
    actor_user_id: UUID,
    request_id: str,
    note: str | None = None,
) -> ReviewCase:
    """
    Assign or reassign an active, scope-verified reviewer to a ReviewCase.
    Locked with SELECT ... FOR UPDATE; appends immutable 'assigned' ReviewEvent + AuditEvent.
    """
    review_case = (
        await db.execute(
            select(ReviewCase).where(ReviewCase.id == case_id).with_for_update()
        )
    ).scalar_one_or_none()
    if review_case is None:
        raise not_found("Review case")

    org_id = review_case.organization_id
    await set_rls_context(db, str(actor_user_id), str(org_id))

    if review_case.status in TERMINAL_STATUSES:
        raise state_conflict(
            f"Cannot reassign a case in terminal state '{review_case.status}'."
        )

    reviewer_user = (
        await db.execute(
            select(User).where(User.id == reviewer_user_id, User.status == "active")
        )
    ).scalar_one_or_none()
    if reviewer_user is None:
        raise validation_error(
            [
                {
                    "field": "reviewer_user_id",
                    "code": "INVALID_REVIEWER",
                    "message": "Target reviewer user does not exist or is disabled.",
                }
            ]
        )

    _, _, scope_info = await get_finding_scope_requirements(
        db, review_case.finding_id, expected_org_id=org_id
    )
    assignments = await get_reviewer_active_assignments(
        db, reviewer_user_id, organization_id=org_id
    )
    if not assignment_covers_scope(assignments, scope_info):
        raise access_denied(
            "Reviewer does not hold an active assignment covering the organization, grant, "
            "and supporting project scope of this finding."
        )

    previous_reviewer_id = review_case.assigned_reviewer_user_id
    now = datetime.now(tz=UTC)
    review_case.assigned_reviewer_user_id = reviewer_user_id
    review_case.updated_at = now
    review_case.version = review_case.version + 1

    action_kind = "review_case.reassigned" if previous_reviewer_id else "review_case.assigned"
    event_msg = note or (
        f"Reassigned to {reviewer_user.display_name}."
        if previous_reviewer_id
        else f"Assigned to {reviewer_user.display_name}."
    )

    db.add(
        ReviewEvent(
            id=uuid.uuid4(),
            organization_id=org_id,
            review_case_id=review_case.id,
            actor_user_id=actor_user_id,
            event_type="assigned",
            previous_status=review_case.status,
            new_status=review_case.status,
            message=event_msg,
            created_at=now,
        )
    )

    await record_audit_event(
        db,
        event_type=action_kind,
        entity_type="review_case",
        entity_id=review_case.id,
        actor_user_id=actor_user_id,
        organization_id=org_id,
        change_summary={
            "previous_reviewer_user_id": (
                str(previous_reviewer_id) if previous_reviewer_id else None
            ),
            "assigned_reviewer_user_id": str(reviewer_user_id),
            "status": review_case.status,
            "version": review_case.version,
        },
        request_id=request_id,
    )
    await db.commit()
    return review_case
