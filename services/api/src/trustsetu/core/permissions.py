"""
Server-side permission checking.

Security contract:
- ALL authorization decisions are made here, not in the frontend.
- UI role checks are presentation only.
- An identifier alone does not grant access.
- Revoked memberships and disabled accounts are always rejected.
- Cross-organization access is always denied.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.errors import access_denied, auth_required

if TYPE_CHECKING:
    from trustsetu.models.identity import OrganizationMembership, PlatformRole, ReviewerAssignment, User

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Platform roles
# ---------------------------------------------------------------------------

PLATFORM_ADMIN = "PLATFORM_ADMIN"
PUBLICATION_MODERATOR = "PUBLICATION_MODERATOR"

# Organization roles
NGO_ADMIN = "NGO_ADMIN"
NGO_FINANCE = "NGO_FINANCE"


# ---------------------------------------------------------------------------
# Permission guards — raise AppError if check fails
# ---------------------------------------------------------------------------

async def require_authenticated(current_user: "User | None") -> "User":
    """Raise 401 if not authenticated."""
    if current_user is None:
        raise auth_required()
    if current_user.status != "active":
        raise auth_required()
    return current_user


async def require_active_ngo_member(
    db: AsyncSession,
    user_id: UUID,
    organization_id: UUID,
    allowed_roles: list[str],
) -> "OrganizationMembership":
    """
    Verify that the user has an active, non-revoked membership in the specified
    organization with one of the allowed roles.
    Raises 403 if the check fails.
    Never reveals the existence of an organization to unauthorized users (use 404 there).
    """
    from trustsetu.models.identity import OrganizationMembership

    stmt = (
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.role.in_(allowed_roles),
            OrganizationMembership.revoked_at.is_(None),
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    membership = result.scalar_one_or_none()
    if membership is None:
        raise access_denied()
    return membership


async def require_platform_role(
    db: AsyncSession,
    user_id: UUID,
    role: str,
) -> "PlatformRole":
    """Verify user has an active (non-revoked) platform role."""
    from trustsetu.models.identity import PlatformRole

    stmt = (
        select(PlatformRole)
        .where(
            PlatformRole.user_id == user_id,
            PlatformRole.role == role,
            PlatformRole.revoked_at.is_(None),
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    pr = result.scalar_one_or_none()
    if pr is None:
        raise access_denied()
    return pr


async def require_active_reviewer_scope(
    db: AsyncSession,
    reviewer_user_id: UUID,
    organization_id: UUID,
    grant_id: UUID | None = None,
    project_id: UUID | None = None,
) -> "ReviewerAssignment":
    """
    Verify that the reviewer has an active, non-revoked assignment that covers
    the requested organization (and optionally grant/project).
    A reviewer with organization scope can access any grant/project within it.
    Raises 403 if the assignment does not exist or was revoked.
    """
    from trustsetu.models.identity import ReviewerAssignment

    stmt = (
        select(ReviewerAssignment)
        .where(
            ReviewerAssignment.reviewer_user_id == reviewer_user_id,
            ReviewerAssignment.organization_id == organization_id,
            ReviewerAssignment.revoked_at.is_(None),
        )
    )
    result = await db.execute(stmt)
    assignments = result.scalars().all()

    if not assignments:
        raise access_denied("No active reviewer assignment for this organization.")

    for assignment in assignments:
        # Organization-wide scope covers everything
        if assignment.scope_type == "organization":
            return assignment
        # Grant-specific scope
        if assignment.scope_type == "grant" and grant_id and assignment.grant_id == grant_id:
            return assignment
        # Project-specific scope
        if assignment.scope_type == "project" and project_id and assignment.project_id == project_id:
            return assignment

    raise access_denied("Your reviewer assignment does not cover this resource.")


def verify_same_organization(resource_org_id: UUID, request_org_id: UUID) -> None:
    """
    Guard cross-organization access. Must be called before any FK-joining
    operation that could allow cross-NGO data access.
    """
    if resource_org_id != request_org_id:
        raise access_denied("Cross-organization access is not permitted.")
