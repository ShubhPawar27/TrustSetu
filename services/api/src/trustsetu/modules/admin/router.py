"""
Platform administration router — TrustSetu360 × JANVISHWAS.

Routes:
  GET    /admin/users                            — list users (Platform Admin)
  POST   /admin/users                            — provision user account (Platform Admin)
  GET    /admin/users/{user_id}                  — safe profile (Platform Admin)
  PATCH  /admin/users/{user_id}/status           — activate/disable (Platform Admin)
  POST   /admin/users/{user_id}/platform-roles   — assign platform role
  DELETE /admin/users/{user_id}/platform-roles/{assignment_id} — revoke platform role
  GET    /admin/reviewer-assignments             — list reviewer assignments (Platform Admin)
  POST   /admin/reviewer-assignments             — create reviewer assignment (Platform Admin)
  DELETE /admin/reviewer-assignments/{assignment_id} — revoke reviewer assignment

Security:
- All endpoints require PLATFORM_ADMIN role.
- PLATFORM_ADMIN cannot read private NGO financial data.
- Password provisioning: temporary token stored server-side; NOT returned in API body.
- Audit all admin actions.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import get_db, set_integration_admin_rls_context
from trustsetu.core.errors import AppError, duplicate_resource, not_found, state_conflict
from trustsetu.core.permissions import PLATFORM_ADMIN, PUBLICATION_MODERATOR, require_platform_role
from trustsetu.core.security import generate_secure_token, hash_password
from trustsetu.models.identity import (
    Organization,
    OrganizationMembership,
    PlatformRole,
    ReviewerAssignment,
    User,
)
from trustsetu.models.ingestion import DataSource
from trustsetu.models.integrations import IntegrationProvider, NotificationOutbox
from trustsetu.models.review_publication import AuditEvent, PublicSnapshot, ReviewCase
from trustsetu.modules.auth.router import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["Platform administration"])

ALLOWED_PLATFORM_ROLES = {PLATFORM_ADMIN, PUBLICATION_MODERATOR}
ALLOWED_REVIEWER_SCOPES = {"organization", "grant", "project"}


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ProvisionUserRequest(BaseModel):
    email: EmailStr
    display_name: str
    initial_password: str | None = None  # Optional; random generated if omitted

    @field_validator("display_name")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("display_name must not be blank.")
        return v.strip()


class UpdateUserStatusRequest(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        if v not in ("active", "disabled"):
            raise ValueError("status must be 'active' or 'disabled'.")
        return v


class AssignPlatformRoleRequest(BaseModel):
    role: str

    @field_validator("role")
    @classmethod
    def _valid_role(cls, v: str) -> str:
        if v not in ALLOWED_PLATFORM_ROLES:
            raise ValueError(f"role must be one of: {', '.join(sorted(ALLOWED_PLATFORM_ROLES))}")
        return v


class CreateReviewerAssignmentRequest(BaseModel):
    reviewer_user_id: str
    organization_id: str
    scope_type: str
    grant_id: str | None = None
    project_id: str | None = None

    @field_validator("scope_type")
    @classmethod
    def _valid_scope(cls, v: str) -> str:
        if v not in ALLOWED_REVIEWER_SCOPES:
            raise ValueError(f"scope_type must be one of: {', '.join(sorted(ALLOWED_REVIEWER_SCOPES))}")
        return v


def _safe_user_response(user: User) -> dict[str, Any]:
    """Sanitized user dict — no password hash."""
    return {
        "id": str(user.id),
        "email": str(user.email),
        "display_name": user.display_name,
        "status": user.status,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat(),
        "updated_at": user.updated_at.isoformat(),
    }


def _platform_role_response(pr: PlatformRole) -> dict[str, Any]:
    return {
        "id": str(pr.id),
        "user_id": str(pr.user_id),
        "role": pr.role,
        "assigned_by": str(pr.assigned_by) if pr.assigned_by else None,
        "assigned_at": pr.assigned_at.isoformat(),
        "revoked_at": pr.revoked_at.isoformat() if pr.revoked_at else None,
    }


def _reviewer_assignment_response(ra: ReviewerAssignment) -> dict[str, Any]:
    return {
        "id": str(ra.id),
        "reviewer_user_id": str(ra.reviewer_user_id),
        "organization_id": str(ra.organization_id),
        "scope_type": ra.scope_type,
        "grant_id": str(ra.grant_id) if ra.grant_id else None,
        "project_id": str(ra.project_id) if ra.project_id else None,
        "assigned_by": str(ra.assigned_by),
        "created_at": ra.created_at.isoformat(),
        "revoked_at": ra.revoked_at.isoformat() if ra.revoked_at else None,
    }


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

@router.get("/users", status_code=200)
async def list_users(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List all users. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = result.scalars().all()
    return {
        "data": [_safe_user_response(u) for u in users],
        "count": len(users),
        "request_id": request_id,
    }


@router.post("/users", status_code=201)
async def provision_user(
    body: ProvisionUserRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Provision a new user account. Platform Admin only.
    No open registration — all accounts are admin-provisioned.
    If initial_password is omitted, a secure random password is generated.
    The temporary password is NOT returned in the response body — it must be
    communicated out-of-band (email in production).
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    # Check for duplicate email
    existing = await db.execute(
        select(User).where(User.email == body.email.lower())
    )
    if existing.scalar_one_or_none():
        raise duplicate_resource("A user with this email address already exists.")

    # Generate or hash password — not returned in response
    plaintext_password = body.initial_password if body.initial_password else generate_secure_token(16)
    password_hash = hash_password(plaintext_password)

    now = datetime.now(tz=UTC)
    user = User(
        email=str(body.email).lower(),
        display_name=body.display_name,
        password_hash=password_hash,
        status="active",
        failed_login_attempts=0,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    await db.flush()

    await record_audit_event(
        db,
        event_type="user.provisioned",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=current_user.id,
        change_summary={"email": str(body.email), "display_name": body.display_name},
        request_id=request_id,
    )
    await db.commit()

    logger.info(
        "User provisioned",
        extra={"user_id": str(user.id), "actor": str(current_user.id), "request_id": request_id},
    )
    # Note: plaintext_password NOT in response. In production, email it.
    return {"data": _safe_user_response(user), "request_id": request_id}


@router.get("/users/{user_id}", status_code=200)
async def get_user(
    user_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get safe user profile. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise not_found("User")

    # Include platform roles
    roles_result = await db.execute(
        select(PlatformRole).where(PlatformRole.user_id == user_id)
        .order_by(PlatformRole.assigned_at.desc())
    )
    platform_roles = [_platform_role_response(pr) for pr in roles_result.scalars().all()]

    # Include org memberships (summary only)
    mems_result = await db.execute(
        select(OrganizationMembership, Organization)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(OrganizationMembership.user_id == user_id)
        .order_by(OrganizationMembership.created_at.desc())
    )
    memberships = [
        {
            "id": str(m.id),
            "organization_id": str(m.organization_id),
            "organization_name": org.name,
            "role": m.role,
            "invitation_status": m.invitation_status,
            "revoked_at": m.revoked_at.isoformat() if m.revoked_at else None,
        }
        for m, org in mems_result.all()
    ]

    return {
        "data": {
            **_safe_user_response(user),
            "platform_roles": platform_roles,
            "organization_memberships": memberships,
        },
        "request_id": request_id,
    }


@router.patch("/users/{user_id}/status", status_code=200)
async def update_user_status(
    user_id: UUID,
    body: UpdateUserStatusRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Activate or disable a user account. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise not_found("User")

    # Prevent Platform Admin from disabling own account
    if user.id == current_user.id and body.status == "disabled":
        raise state_conflict("You cannot disable your own account.")

    old_status = user.status
    user.status = body.status
    user.updated_at = datetime.now(tz=UTC)
    db.add(user)

    await record_audit_event(
        db,
        event_type="user.status_changed",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=current_user.id,
        change_summary={"from": old_status, "to": body.status},
        request_id=request_id,
    )
    await db.commit()

    logger.info(
        "User status changed",
        extra={"user_id": str(user_id), "status": body.status, "request_id": request_id},
    )
    return {"data": _safe_user_response(user), "request_id": request_id}


# ---------------------------------------------------------------------------
# Platform roles
# ---------------------------------------------------------------------------

@router.post("/users/{user_id}/platform-roles", status_code=201)
async def assign_platform_role(
    user_id: UUID,
    body: AssignPlatformRoleRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Assign a platform role to a user. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise not_found("User")

    # Check for existing active role
    existing = await db.execute(
        select(PlatformRole).where(
            PlatformRole.user_id == user_id,
            PlatformRole.role == body.role,
            PlatformRole.revoked_at.is_(None),
        )
    )
    if existing.scalar_one_or_none():
        raise duplicate_resource(f"User already has an active {body.role} role.")

    now = datetime.now(tz=UTC)
    platform_role = PlatformRole(
        user_id=user_id,
        role=body.role,
        assigned_by=current_user.id,
        assigned_at=now,
    )
    db.add(platform_role)
    await db.flush()

    await record_audit_event(
        db,
        event_type="role.assigned",
        entity_type="platform_role",
        entity_id=platform_role.id,
        actor_user_id=current_user.id,
        change_summary={"user_id": str(user_id), "role": body.role},
        request_id=request_id,
    )
    await db.commit()

    logger.info(
        "Platform role assigned",
        extra={"user_id": str(user_id), "role": body.role, "request_id": request_id},
    )
    return {"data": _platform_role_response(platform_role), "request_id": request_id}


@router.delete("/users/{user_id}/platform-roles/{role_id}", status_code=200)
async def revoke_platform_role(
    user_id: UUID,
    role_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Revoke a platform role assignment. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    result = await db.execute(
        select(PlatformRole).where(
            PlatformRole.id == role_id,
            PlatformRole.user_id == user_id,
            PlatformRole.revoked_at.is_(None),
        )
    )
    platform_role = result.scalar_one_or_none()
    if platform_role is None:
        raise not_found("Platform role assignment")

    # Prevent self-revoking the last PLATFORM_ADMIN
    if platform_role.role == PLATFORM_ADMIN and platform_role.user_id == current_user.id:
        admin_count_result = await db.execute(
            select(PlatformRole).where(
                PlatformRole.role == PLATFORM_ADMIN,
                PlatformRole.revoked_at.is_(None),
            )
        )
        admins = admin_count_result.scalars().all()
        if len(admins) <= 1:
            raise state_conflict("Cannot revoke the last PLATFORM_ADMIN role.")

    now = datetime.now(tz=UTC)
    platform_role.revoked_at = now
    db.add(platform_role)

    await record_audit_event(
        db,
        event_type="role.revoked",
        entity_type="platform_role",
        entity_id=platform_role.id,
        actor_user_id=current_user.id,
        change_summary={"user_id": str(user_id), "role": platform_role.role},
        request_id=request_id,
    )
    await db.commit()

    return {"message": "Platform role revoked.", "request_id": request_id}


# ---------------------------------------------------------------------------
# Reviewer assignments
# ---------------------------------------------------------------------------

@router.get("/reviewer-assignments", status_code=200)
async def list_reviewer_assignments(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List all reviewer assignments. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    result = await db.execute(
        select(ReviewerAssignment)
        .order_by(ReviewerAssignment.created_at.desc())
    )
    assignments = result.scalars().all()
    return {
        "data": [_reviewer_assignment_response(ra) for ra in assignments],
        "count": len(assignments),
        "request_id": request_id,
    }


@router.post("/reviewer-assignments", status_code=201)
async def create_reviewer_assignment(
    body: CreateReviewerAssignmentRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Create a reviewer assignment. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    try:
        reviewer_uuid = UUID(body.reviewer_user_id)
        org_uuid = UUID(body.organization_id)
        grant_uuid = UUID(body.grant_id) if body.grant_id else None
        project_uuid = UUID(body.project_id) if body.project_id else None
    except ValueError as exc:
        raise AppError(status_code=400, code="INVALID_INPUT", message="One or more UUIDs are invalid.") from exc

    # Validate scope consistency
    if body.scope_type == "grant" and grant_uuid is None:
        raise AppError(status_code=400, code="INVALID_INPUT", message="grant_id required for grant scope.")
    if body.scope_type == "project" and project_uuid is None:
        raise AppError(status_code=400, code="INVALID_INPUT", message="project_id required for project scope.")
    if body.scope_type == "organization" and (grant_uuid or project_uuid):
        raise AppError(status_code=400, code="INVALID_INPUT", message="grant_id and project_id must be null for organization scope.")

    # Verify reviewer user exists
    reviewer_result = await db.execute(select(User).where(User.id == reviewer_uuid))
    if reviewer_result.scalar_one_or_none() is None:
        raise not_found("Reviewer user")

    # Verify org exists
    org_result = await db.execute(select(Organization).where(Organization.id == org_uuid))
    if org_result.scalar_one_or_none() is None:
        raise not_found("Organization")

    # Check for duplicate active assignment
    dup_check = await db.execute(
        select(ReviewerAssignment).where(
            ReviewerAssignment.reviewer_user_id == reviewer_uuid,
            ReviewerAssignment.organization_id == org_uuid,
            ReviewerAssignment.scope_type == body.scope_type,
            ReviewerAssignment.grant_id == grant_uuid,
            ReviewerAssignment.project_id == project_uuid,
            ReviewerAssignment.revoked_at.is_(None),
        )
    )
    if dup_check.scalar_one_or_none():
        raise duplicate_resource("An identical active reviewer assignment already exists.")

    now = datetime.now(tz=UTC)
    assignment = ReviewerAssignment(
        reviewer_user_id=reviewer_uuid,
        organization_id=org_uuid,
        scope_type=body.scope_type,
        grant_id=grant_uuid,
        project_id=project_uuid,
        assigned_by=current_user.id,
        created_at=now,
    )
    db.add(assignment)
    await db.flush()

    await record_audit_event(
        db,
        event_type="reviewer.assigned",
        entity_type="reviewer_assignment",
        entity_id=assignment.id,
        actor_user_id=current_user.id,
        organization_id=org_uuid,
        change_summary={
            "reviewer_user_id": str(reviewer_uuid),
            "scope_type": body.scope_type,
            "grant_id": str(grant_uuid) if grant_uuid else None,
            "project_id": str(project_uuid) if project_uuid else None,
        },
        request_id=request_id,
    )
    await db.commit()

    logger.info(
        "Reviewer assignment created",
        extra={"assignment_id": str(assignment.id), "request_id": request_id},
    )
    return {"data": _reviewer_assignment_response(assignment), "request_id": request_id}


@router.delete("/reviewer-assignments/{assignment_id}", status_code=200)
async def revoke_reviewer_assignment(
    assignment_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Revoke a reviewer assignment. Platform Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    result = await db.execute(
        select(ReviewerAssignment).where(
            ReviewerAssignment.id == assignment_id,
            ReviewerAssignment.revoked_at.is_(None),
        )
    )
    assignment = result.scalar_one_or_none()
    if assignment is None:
        raise not_found("Reviewer assignment")

    assignment.revoked_at = datetime.now(tz=UTC)
    db.add(assignment)

    await record_audit_event(
        db,
        event_type="reviewer.revoked",
        entity_type="reviewer_assignment",
        entity_id=assignment.id,
        actor_user_id=current_user.id,
        organization_id=assignment.organization_id,
        change_summary={"reviewer_user_id": str(assignment.reviewer_user_id)},
        request_id=request_id,
    )
    await db.commit()

    return {"message": "Reviewer assignment revoked.", "request_id": request_id}


@router.get("/metrics", status_code=200)
async def get_platform_metrics(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return non-sensitive operational metrics. Platform Admin only."""
    from trustsetu.core.observability import get_operational_metrics

    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)
    return {
        "data": get_operational_metrics().snapshot(),
        "request_id": request_id,
    }


@router.get("/summary", status_code=200)
async def get_platform_admin_summary(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return non-financial PostgreSQL governance overview for Platform Admin.

    Strictly excludes private NGO financial balances, drafts, ledger amounts,
    evidence storage keys, and internal reviewer notes (SECURITY.md §3).
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)
    await set_integration_admin_rls_context(db, str(current_user.id))

    user_rows = (await db.execute(select(User.status, func.count(User.id)).group_by(User.status))).all()
    user_counts = {str(s): int(c) for s, c in user_rows}

    org_rows = (
        await db.execute(
            select(Organization.environment_scope, func.count(Organization.id)).group_by(
                Organization.environment_scope
            )
        )
    ).all()
    org_counts = {str(s): int(c) for s, c in org_rows}

    active_assignments = int(
        (
            await db.execute(
                select(func.count(ReviewerAssignment.id)).where(
                    ReviewerAssignment.revoked_at.is_(None)
                )
            )
        ).scalar_one()
    )

    case_rows = (
        await db.execute(
            select(ReviewCase.status, func.count(ReviewCase.id)).group_by(ReviewCase.status)
        )
    ).all()
    case_counts = {str(s): int(c) for s, c in case_rows}

    published_disclosures = int(
        (
            await db.execute(
                select(func.count(PublicSnapshot.id)).where(PublicSnapshot.status == "published")
            )
        ).scalar_one()
    )

    ds_rows = (
        await db.execute(
            select(DataSource.status, func.count(DataSource.id)).group_by(DataSource.status)
        )
    ).all()
    ds_counts = {str(s): int(c) for s, c in ds_rows}

    prov_rows = (
        await db.execute(
            select(
                IntegrationProvider.discovery_classification, func.count(IntegrationProvider.id)
            ).group_by(IntegrationProvider.discovery_classification)
        )
    ).all()
    prov_counts = {str(s): int(c) for s, c in prov_rows}

    notif_rows = (
        await db.execute(
            select(NotificationOutbox.status, func.count(NotificationOutbox.id)).group_by(
                NotificationOutbox.status
            )
        )
    ).all()
    notif_counts = {str(s): int(c) for s, c in notif_rows}

    gov_entity_types = (
        "user",
        "platform_role",
        "organization",
        "organization_membership",
        "reviewer_assignment",
        "ml_model_version",
        "integration_provider",
    )
    audit_rows = (
        await db.execute(
            select(
                AuditEvent.id,
                AuditEvent.event_type,
                AuditEvent.entity_type,
                AuditEvent.request_id,
                AuditEvent.created_at,
            )
            .where(AuditEvent.entity_type.in_(gov_entity_types))
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id.asc())
            .limit(10)
        )
    ).all()

    return {
        "data": {
            "users": {
                "total": sum(user_counts.values()),
                "active": user_counts.get("active", 0),
                "disabled": user_counts.get("disabled", 0),
            },
            "organizations": {
                "total": sum(org_counts.values()),
                "real_world": org_counts.get("real_world", 0),
                "synthetic_demo": org_counts.get("synthetic_demo", 0),
            },
            "reviewer_assignments": {"active": active_assignments},
            "review_cases": {
                "total": sum(case_counts.values()),
                "open": case_counts.get("new", 0) + case_counts.get("under_review", 0),
                "clarification_requested": case_counts.get("clarification_requested", 0),
                "escalated": case_counts.get("escalated", 0),
                "closed": case_counts.get("resolved", 0) + case_counts.get("unsubstantiated", 0),
            },
            "public_disclosures": {"published": published_disclosures},
            "data_sources": {
                "total": sum(ds_counts.values()),
                "active": ds_counts.get("active", 0),
                "by_status": ds_counts,
            },
            "integration_providers": {
                "total": sum(prov_counts.values()),
                "by_classification": prov_counts,
            },
            "notifications": {
                "total": sum(notif_counts.values()),
                "by_status": notif_counts,
            },
            "recent_governance_events": [
                {
                    "id": str(r[0]),
                    "event_type": r[1],
                    "entity_type": r[2],
                    "request_id": r[3],
                    "created_at": r[4].isoformat(),
                }
                for r in audit_rows
            ],
        },
        "request_id": request_id,
    }
