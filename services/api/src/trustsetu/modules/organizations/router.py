"""
Organizations and memberships router — TrustSetu360 × JANVISHWAS.

Routes:
  POST   /organizations                          — create NGO (Platform Admin)
  GET    /organizations                          — list orgs accessible to user
  GET    /organizations/{org_id}                 — private org profile
  PATCH  /organizations/{org_id}                 — update profile (NGO Admin)
  GET    /organizations/{org_id}/members         — list members (NGO Admin)
  POST   /organizations/{org_id}/members         — invite/assign member (NGO Admin)
  DELETE /organizations/{org_id}/members/{mid}   — revoke membership (NGO Admin)

Security:
- Platform Admin creates organizations and provisions first NGO_ADMIN.
- NGO Admin manages members within own org only.
- Cross-tenant access denied; org existence concealed with 404 for unauthorized users.
- Last NGO_ADMIN cannot be revoked.
- NGO member cannot escalate to PLATFORM_ADMIN.
- All mutations recorded in audit_events.
"""

from __future__ import annotations

import logging
import math
from datetime import UTC, date, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import (
    AppError,
    access_denied,
    duplicate_resource,
    not_found,
    state_conflict,
)
from trustsetu.core.permissions import (
    NGO_ADMIN,
    NGO_FINANCE,
    PLATFORM_ADMIN,
    active_membership_filters,
    authorize_org_financial_read,
    require_active_ngo_member,
    require_platform_role,
)
from trustsetu.models.evidence import Document, SourceRecord
from trustsetu.models.finance import Project
from trustsetu.models.identity import (
    Organization,
    OrganizationMembership,
    PlatformRole,
    ReviewerAssignment,
    User,
)
from trustsetu.models.ingestion import OrganizationAddress, OrganizationRegistration
from trustsetu.models.review_publication import AuditEvent
from trustsetu.modules.accounting.calculations import get_organization_financial_summary
from trustsetu.modules.auth.router import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Organizations and memberships"])

INVITATION_TTL_HOURS = 72
ALLOWED_ORG_ROLES = {NGO_ADMIN, NGO_FINANCE}


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class CreateOrganizationRequest(BaseModel):
    name: str
    organization_type: str
    state: str
    district: str
    sector: str
    registration_reference: str | None = None
    description: str | None = None
    contact_email: EmailStr | None = None
    # First NGO admin — required when Platform Admin creates org
    admin_user_id: str  # UUID of an existing user to assign as first NGO_ADMIN

    @field_validator("name", "state", "district", "sector", "organization_type")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field must not be blank.")
        return v.strip()


class UpdateOrganizationRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    contact_email: EmailStr | None = None
    state: str | None = None
    district: str | None = None
    sector: str | None = None
    registration_reference: str | None = None
    darpan_id: str | None = None
    registration_number: str | None = None
    registration_type: str | None = None
    registration_date: date | None = None
    fcra_status: str | None = None
    fcra_registration_number: str | None = None
    address_line: str | None = None
    pincode: str | None = None


class InviteMemberRequest(BaseModel):
    user_id: str  # UUID of existing user
    role: str

    @field_validator("role")
    @classmethod
    def _valid_role(cls, v: str) -> str:
        if v not in ALLOWED_ORG_ROLES:
            raise ValueError(f"Role must be one of: {', '.join(sorted(ALLOWED_ORG_ROLES))}")
        return v


def _org_response(org: Organization) -> dict[str, Any]:
    return {
        "id": str(org.id),
        "name": org.name,
        "organization_type": org.organization_type,
        "registration_reference": org.registration_reference,
        "darpan_id": org.darpan_id,
        "registration_number": org.registration_number,
        "registration_type": org.registration_type,
        "registration_date": org.registration_date.isoformat() if org.registration_date else None,
        "fcra_status": org.fcra_status,
        "fcra_registration_number": org.fcra_registration_number,
        "address_line": org.address_line,
        "pincode": org.pincode,
        "environment_scope": org.environment_scope,
        "last_verified_at": org.last_verified_at.isoformat() if org.last_verified_at else None,
        "state": org.state,
        "district": org.district,
        "sector": org.sector,
        "description": org.description,
        "contact_email": org.contact_email,
        "profile_status": org.profile_status,
        "created_at": org.created_at.isoformat(),
    }


def _membership_response(m: OrganizationMembership, user: User | None = None) -> dict[str, Any]:
    r = {
        "id": str(m.id),
        "organization_id": str(m.organization_id),
        "user_id": str(m.user_id),
        "role": m.role,
        "invitation_status": m.invitation_status,
        "created_at": m.created_at.isoformat(),
        "revoked_at": m.revoked_at.isoformat() if m.revoked_at else None,
    }
    if user:
        r["user_email"] = str(user.email)
        r["user_display_name"] = user.display_name
    return r


# ---------------------------------------------------------------------------
# Routes — Organizations
# ---------------------------------------------------------------------------

@router.post("/organizations", status_code=201)
async def create_organization(
    body: CreateOrganizationRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Create a new NGO organization and assign the first NGO_ADMIN.
    Only Platform Admins may create organizations (no open self-registration).
    The admin_user_id must be an existing active user.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    # Authorization: Platform Admin only
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)

    # Resolve admin user
    try:
        admin_uuid = UUID(body.admin_user_id)
    except ValueError as exc:
        raise AppError(status_code=400, code="INVALID_INPUT", message="admin_user_id is not a valid UUID.") from exc

    admin_result = await db.execute(select(User).where(User.id == admin_uuid))
    admin_user = admin_result.scalar_one_or_none()
    if admin_user is None or admin_user.status != "active":
        raise AppError(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message="The specified admin user was not found or is not active.",
        )

    # Check for duplicate org name (case-insensitive guard at app layer; DB UNIQUE is authoritative)
    dup_result = await db.execute(
        select(Organization).where(func.lower(Organization.name) == body.name.lower())
    )
    if dup_result.scalar_one_or_none():
        raise duplicate_resource("An organization with this name already exists.")

    now = datetime.now(tz=UTC)
    org = Organization(
        name=body.name,
        organization_type=body.organization_type,
        registration_reference=body.registration_reference,
        state=body.state,
        district=body.district,
        sector=body.sector,
        description=body.description,
        contact_email=str(body.contact_email) if body.contact_email else None,
        profile_status="draft",
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(org)
    await db.flush()  # get org.id

    membership = OrganizationMembership(
        organization_id=org.id,
        user_id=admin_uuid,
        role=NGO_ADMIN,
        assigned_by=current_user.id,
        invitation_status="active",
        created_at=now,
    )
    db.add(membership)
    await db.flush()

    await record_audit_event(
        db,
        event_type="org.created",
        entity_type="organization",
        entity_id=org.id,
        actor_user_id=current_user.id,
        organization_id=org.id,
        change_summary={"name": org.name, "admin_user_id": str(admin_uuid)},
        request_id=request_id,
    )
    await record_audit_event(
        db,
        event_type="member.assigned",
        entity_type="organization_membership",
        entity_id=membership.id,
        actor_user_id=current_user.id,
        organization_id=org.id,
        change_summary={"user_id": str(admin_uuid), "role": NGO_ADMIN},
        request_id=request_id,
    )
    await db.commit()

    logger.info("Organization created", extra={"org_id": str(org.id), "request_id": request_id})
    return {"data": _org_response(org), "request_id": request_id}


@router.get("/organizations", status_code=200)
async def list_organizations(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    environment_scope: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=200),
) -> dict[str, Any]:
    """
    List organizations accessible to the current user.
    Platform Admin sees all; NGO members see active org memberships; Reviewers see assigned orgs.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    pa_check = await db.execute(
        select(PlatformRole).where(
            PlatformRole.user_id == current_user.id,
            PlatformRole.role == PLATFORM_ADMIN,
            PlatformRole.revoked_at.is_(None),
        )
    )
    is_platform_admin = pa_check.scalar_one_or_none() is not None

    if is_platform_admin:
        stmt = select(Organization)
    else:
        mem_org_ids = select(OrganizationMembership.organization_id).where(
            OrganizationMembership.user_id == current_user.id,
            *active_membership_filters(),
        )
        rev_org_ids = select(ReviewerAssignment.organization_id).where(
            ReviewerAssignment.reviewer_user_id == current_user.id,
            ReviewerAssignment.revoked_at.is_(None),
        )
        stmt = select(Organization).where(
            Organization.id.in_(mem_org_ids) | Organization.id.in_(rev_org_ids)
        )

    if environment_scope in ("real_world", "synthetic_demo"):
        stmt = stmt.where(Organization.environment_scope == environment_scope)
    if search and search.strip():
        escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(Organization.name.ilike(f"%{escaped}%", escape="\\"))

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    orgs_result = await db.execute(
        stmt.order_by(Organization.name).offset((page - 1) * page_size).limit(page_size)
    )
    orgs = orgs_result.scalars().all()

    return {
        "data": [_org_response(o) for o in orgs],
        "count": len(orgs),
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": math.ceil(total / page_size) if total > 0 else 0,
        },
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}", status_code=200)
async def get_organization(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Return private org profile. Accessible to active NGO members, assigned Reviewers, or Platform Admin.
    Returns 404 for unauthorized users to conceal org existence.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    org_result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = org_result.scalar_one_or_none()
    if org is None:
        raise not_found("Organization")

    pa_check = await db.execute(
        select(PlatformRole).where(
            PlatformRole.user_id == current_user.id,
            PlatformRole.role == PLATFORM_ADMIN,
            PlatformRole.revoked_at.is_(None),
        )
    )
    is_platform_admin = pa_check.scalar_one_or_none() is not None

    if not is_platform_admin:
        mem_check = await db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == current_user.id,
                *active_membership_filters(),
            )
        )
        rev_check = await db.execute(
            select(ReviewerAssignment).where(
                ReviewerAssignment.organization_id == org_id,
                ReviewerAssignment.reviewer_user_id == current_user.id,
                ReviewerAssignment.revoked_at.is_(None),
            )
        )
        if mem_check.scalar_one_or_none() is None and rev_check.scalar_one_or_none() is None:
            raise not_found("Organization")

    return {"data": _org_response(org), "request_id": request_id}


@router.get("/organizations/{org_id}/profile-summary", status_code=200)
async def get_organization_profile_summary(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return enriched profile metrics, registrations, addresses, projects, documents & provenance."""
    request_id = getattr(request.state, "request_id", "unknown")
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if org is None:
        raise not_found("Organization")

    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied(
            "Organization-wide profile financial summary requires an organization-scoped reviewer assignment."
        )
    await set_rls_context(db, str(current_user.id), str(org_id))

    regs = (
        await db.execute(
            select(OrganizationRegistration)
            .where(OrganizationRegistration.organization_id == org_id)
            .order_by(OrganizationRegistration.created_at)
        )
    ).scalars().all()
    addrs = (
        await db.execute(
            select(OrganizationAddress)
            .where(OrganizationAddress.organization_id == org_id)
            .order_by(OrganizationAddress.is_primary.desc(), OrganizationAddress.created_at)
        )
    ).scalars().all()

    active_projects = int(
        (
            await db.execute(
                select(func.count(Project.id)).where(
                    Project.organization_id == org_id, Project.status == "active"
                )
            )
        ).scalar_one()
    )
    completed_projects = int(
        (
            await db.execute(
                select(func.count(Project.id)).where(
                    Project.organization_id == org_id, Project.status == "completed"
                )
            )
        ).scalar_one()
    )
    docs_count = int(
        (
            await db.execute(
                select(func.count(Document.id)).where(Document.organization_id == org_id)
            )
        ).scalar_one()
    )
    sources_count = int(
        (
            await db.execute(
                select(func.count(SourceRecord.id)).where(SourceRecord.organization_id == org_id)
            )
        ).scalar_one()
    )
    fin = await get_organization_financial_summary(db, org_id)

    return {
        "data": {
            "organization": _org_response(org),
            "registrations": [
                {
                    "id": str(r.id),
                    "registration_authority": r.registration_authority,
                    "registration_type": r.registration_type,
                    "registration_number": r.registration_number,
                    "registration_date": r.registration_date.isoformat() if r.registration_date else None,
                    "valid_until": r.valid_until.isoformat() if r.valid_until else None,
                    "status": r.status,
                }
                for r in regs
            ],
            "addresses": [
                {
                    "id": str(a.id),
                    "address_type": a.address_type,
                    "address_line": a.address_line,
                    "city": a.city,
                    "district": a.district,
                    "state": a.state,
                    "pincode": a.pincode,
                    "country_code": a.country_code,
                    "is_primary": a.is_primary,
                }
                for a in addrs
            ],
            "counts": {
                "active_projects": active_projects,
                "completed_projects": completed_projects,
                "evidence_documents": docs_count,
                "source_provenance": sources_count,
            },
            "funding_overview": fin,
        },
        "request_id": request_id,
    }


@router.patch("/organizations/{org_id}", status_code=200)
async def update_organization(
    org_id: UUID,
    body: UpdateOrganizationRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Update editable org fields. Only NGO_ADMIN of the same org.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    org_result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = org_result.scalar_one_or_none()
    if org is None:
        raise not_found("Organization")

    await require_active_ngo_member(db, current_user.id, org_id, [NGO_ADMIN])

    changes: dict[str, Any] = {}
    now = datetime.now(tz=UTC)

    if body.name is not None:
        name = body.name.strip()
        if name:
            changes["name"] = {"from": org.name, "to": name}
            org.name = name
    if body.description is not None:
        changes["description"] = True
        org.description = body.description
    if body.contact_email is not None:
        changes["contact_email"] = True
        org.contact_email = str(body.contact_email)
    if body.district is not None:
        changes["district"] = {"from": org.district, "to": body.district}
        org.district = body.district
    if body.sector is not None:
        changes["sector"] = {"from": org.sector, "to": body.sector}
        org.sector = body.sector
    if body.registration_reference is not None:
        changes["registration_reference"] = True
        org.registration_reference = body.registration_reference
    if body.state is not None and body.state.strip():
        changes["state"] = {"from": org.state, "to": body.state.strip()}
        org.state = body.state.strip()
    if body.darpan_id is not None:
        changes["darpan_id"] = True
        org.darpan_id = body.darpan_id.strip() or None
    if body.registration_number is not None:
        changes["registration_number"] = True
        org.registration_number = body.registration_number.strip() or None
    if body.registration_type is not None:
        changes["registration_type"] = True
        org.registration_type = body.registration_type.strip() or None
    if body.registration_date is not None:
        changes["registration_date"] = True
        org.registration_date = body.registration_date
    if body.fcra_status is not None:
        changes["fcra_status"] = body.fcra_status
        org.fcra_status = body.fcra_status or None
    if body.fcra_registration_number is not None:
        changes["fcra_registration_number"] = True
        org.fcra_registration_number = body.fcra_registration_number.strip() or None
    if body.address_line is not None:
        changes["address_line"] = True
        org.address_line = body.address_line.strip() or None
    if body.pincode is not None:
        changes["pincode"] = True
        org.pincode = body.pincode.strip() or None

    org.updated_at = now
    db.add(org)

    await record_audit_event(
        db,
        event_type="org.updated",
        entity_type="organization",
        entity_id=org.id,
        actor_user_id=current_user.id,
        organization_id=org.id,
        change_summary=changes,
        request_id=request_id,
    )
    await db.commit()

    return {"data": _org_response(org), "request_id": request_id}


# ---------------------------------------------------------------------------
# Routes — Memberships
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/members", status_code=200)
async def list_members(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List active (non-revoked) members of an organization. NGO Admin only."""
    request_id = getattr(request.state, "request_id", "unknown")

    org_result = await db.execute(select(Organization).where(Organization.id == org_id))
    if org_result.scalar_one_or_none() is None:
        raise not_found("Organization")

    await require_active_ngo_member(db, current_user.id, org_id, [NGO_ADMIN])

    result = await db.execute(
        select(OrganizationMembership, User)
        .join(User, User.id == OrganizationMembership.user_id)
        .where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.revoked_at.is_(None),
        )
        .order_by(OrganizationMembership.created_at)
    )
    rows = result.all()

    return {
        "data": [_membership_response(m, u) for m, u in rows],
        "count": len(rows),
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/members", status_code=201)
async def invite_member(
    org_id: UUID,
    body: InviteMemberRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Assign an existing user to this organization with the specified role.
    Only NGO_ADMIN can add members; they cannot assign PLATFORM_ADMIN.
    Prevents duplicate active memberships.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    org_result = await db.execute(select(Organization).where(Organization.id == org_id))
    if org_result.scalar_one_or_none() is None:
        raise not_found("Organization")

    await require_active_ngo_member(db, current_user.id, org_id, [NGO_ADMIN])

    try:
        member_uuid = UUID(body.user_id)
    except ValueError as exc:
        raise AppError(status_code=400, code="INVALID_INPUT", message="user_id is not a valid UUID.") from exc

    # Verify user exists and is active
    user_result = await db.execute(select(User).where(User.id == member_uuid))
    target_user = user_result.scalar_one_or_none()
    if target_user is None or target_user.status != "active":
        raise not_found("User")

    # Check for existing active membership
    existing = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == member_uuid,
            OrganizationMembership.revoked_at.is_(None),
        )
    )
    if existing.scalar_one_or_none():
        raise duplicate_resource("This user already has an active membership in this organization.")

    now = datetime.now(tz=UTC)
    membership = OrganizationMembership(
        organization_id=org_id,
        user_id=member_uuid,
        role=body.role,
        assigned_by=current_user.id,
        invited_by=current_user.id,
        invitation_status="active",
        created_at=now,
    )
    db.add(membership)
    await db.flush()

    await record_audit_event(
        db,
        event_type="member.invited",
        entity_type="organization_membership",
        entity_id=membership.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={"user_id": str(member_uuid), "role": body.role},
        request_id=request_id,
    )
    await db.commit()

    logger.info(
        "Member added to org",
        extra={"org_id": str(org_id), "user_id": str(member_uuid), "request_id": request_id},
    )
    return {"data": _membership_response(membership, target_user), "request_id": request_id}


@router.delete("/organizations/{org_id}/members/{membership_id}", status_code=200)
async def revoke_membership(
    org_id: UUID,
    membership_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Revoke an organization membership.
    Only NGO_ADMIN can revoke; cannot revoke the last NGO_ADMIN.
    Self-revocation of the last NGO_ADMIN is also prevented.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    org_result = await db.execute(select(Organization).where(Organization.id == org_id))
    if org_result.scalar_one_or_none() is None:
        raise not_found("Organization")

    await require_active_ngo_member(db, current_user.id, org_id, [NGO_ADMIN])

    mem_result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.id == membership_id,
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.revoked_at.is_(None),
        )
    )
    membership = mem_result.scalar_one_or_none()
    if membership is None:
        raise not_found("Membership")

    # Prevent last-admin deletion
    if membership.role == NGO_ADMIN:
        admin_count_result = await db.execute(
            select(func.count(OrganizationMembership.id)).where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.role == NGO_ADMIN,
                OrganizationMembership.revoked_at.is_(None),
            )
        )
        admin_count = admin_count_result.scalar_one()
        if admin_count <= 1:
            raise state_conflict(
                "Cannot revoke the last NGO Administrator. Assign another admin first."
            )

    now = datetime.now(tz=UTC)
    membership.revoked_at = now
    membership.invitation_status = "revoked"
    db.add(membership)

    await record_audit_event(
        db,
        event_type="member.revoked",
        entity_type="organization_membership",
        entity_id=membership.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={"user_id": str(membership.user_id), "role": membership.role},
        request_id=request_id,
    )
    await db.commit()

    logger.info(
        "Membership revoked",
        extra={
            "org_id": str(org_id),
            "membership_id": str(membership_id),
            "request_id": request_id,
        },
    )
    return {"message": "Membership revoked.", "request_id": request_id}


@router.get("/organizations/{org_id}/financial-summary", status_code=200)
async def get_org_financial_summary(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    reporting_period: str | None = Query(default=None, max_length=60),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
) -> dict[str, Any]:
    """
    Return deterministic organization-wide financial overview across projects,
    grants, funding receipts, and current budget allocations.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)

    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied(
            "Organization-wide financial summary requires an organization-scoped reviewer assignment."
        )

    await set_rls_context(db, str(current_user.id), str(org_id))

    summary = await get_organization_financial_summary(
        db,
        org_id,
        reporting_period=reporting_period.strip() if reporting_period else None,
        start_date=start_date,
        end_date=end_date,
    )
    return {"data": summary, "request_id": request_id}


@router.get("/organizations/{org_id}/audit-events", status_code=200)
async def list_org_audit_events(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    entity_type: str | None = Query(default=None, max_length=60),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """
    List sanitized append-only audit events for the authorized organization.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)

    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied(
            "Organization audit log requires an organization-scoped assignment."
        )

    base = (
        select(AuditEvent, User.display_name)
        .outerjoin(User, User.id == AuditEvent.actor_user_id)
        .where(AuditEvent.organization_id == org_id)
    )
    if entity_type and entity_type.strip():
        base = base.where(AuditEvent.entity_type == entity_type.strip())

    count_query = select(func.count(AuditEvent.id)).where(AuditEvent.organization_id == org_id)
    if entity_type and entity_type.strip():
        count_query = count_query.where(AuditEvent.entity_type == entity_type.strip())

    total = int((await db.execute(count_query)).scalar_one())
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    rows = (
        await db.execute(
            base.order_by(AuditEvent.created_at.desc(), AuditEvent.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    data = [
        {
            "id": str(ev.id),
            "organization_id": str(ev.organization_id) if ev.organization_id else None,
            "actor_user_id": str(ev.actor_user_id) if ev.actor_user_id else None,
            "actor_display_name": actor_name,
            "event_type": ev.event_type,
            "entity_type": ev.entity_type,
            "entity_id": str(ev.entity_id),
            "change_summary": ev.change_summary,
            "request_id": ev.request_id,
            "created_at": ev.created_at.isoformat(),
        }
        for ev, actor_name in rows
    ]

    return {
        "data": data,
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/compliance-readiness", status_code=200)
async def get_organization_compliance_readiness(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return PostgreSQL-backed NGO evidence and readiness checklist (non-legal summary)."""
    from trustsetu.modules.organizations.compliance_readiness import build_org_compliance_readiness

    request_id = getattr(request.state, "request_id", "unknown")
    org, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied(
            "Organization-wide readiness checklist requires an organization-scoped reviewer assignment."
        )
    await set_rls_context(db, str(current_user.id), str(org_id))

    data = await build_org_compliance_readiness(db, org=org, settings=get_settings())
    return {"data": data, "request_id": request_id}
