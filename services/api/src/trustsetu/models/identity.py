"""
ORM models for identity and access control tables.
Tables: users, platform_roles, organizations, organization_memberships, reviewer_assignments

Design rules:
- All UUIDs generated server-side.
- Soft deletes via revoked_at (never hard delete membership/assignment history).
- status field on users: 'active' | 'disabled'.
- RLS context set via transaction-local session variables.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from trustsetu.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)  # CITEXT in migration
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        server_default="active",
    )
    # Phase 2: brute-force protection
    failed_login_attempts: Mapped[int] = mapped_column(
        nullable=False, default=0, server_default="0"
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Phase 2: password reset
    password_reset_token: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    password_reset_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('active', 'disabled')", name="users_status_check"),
        CheckConstraint("length(trim(email)) > 0", name="users_email_nonblank"),
        CheckConstraint("length(trim(display_name)) > 0", name="users_display_name_nonblank"),
    )


class PlatformRole(Base):
    __tablename__ = "platform_roles"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "role IN ('PLATFORM_ADMIN', 'PUBLICATION_MODERATOR')",
            name="platform_roles_role_check",
        ),
        # Partial unique: at most one active assignment per user+role
        UniqueConstraint("user_id", "role", name="platform_roles_active_uq"),
    )


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    organization_type: Mapped[str] = mapped_column(String(100), nullable=False)
    registration_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    darpan_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    registration_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    registration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    fcra_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    fcra_registration_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    address_line: Mapped[str | None] = mapped_column(Text, nullable=True)
    pincode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    sector: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(254), nullable=True)  # CITEXT in migration
    profile_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default="draft"
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("profile_status IN ('draft', 'submitted')", name="org_profile_status_check"),
        CheckConstraint("length(trim(name)) > 0", name="org_name_nonblank"),
        CheckConstraint("length(trim(state)) > 0", name="org_state_nonblank"),
        CheckConstraint(
            "environment_scope IN ('real_world', 'synthetic_demo')",
            name="org_environment_scope_check",
        ),
        CheckConstraint(
            "fcra_status IS NULL OR fcra_status IN ('active', 'expired', 'prior_permission', 'cancelled', 'not_applicable', 'verification_pending')",
            name="org_fcra_status_check",
        ),
    )


class OrganizationMembership(Base):
    __tablename__ = "organization_memberships"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    # Phase 2: invitation flow
    invited_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    invitation_token: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    invitation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invitation_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "role IN ('NGO_ADMIN', 'NGO_FINANCE')",
            name="org_membership_role_check",
        ),
        CheckConstraint(
            "invitation_status IN ('pending', 'active', 'expired', 'revoked')",
            name="org_membership_invitation_status_check",
        ),
    )


class ReviewerAssignment(Base):
    __tablename__ = "reviewer_assignments"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    scope_type: Mapped[str] = mapped_column(String(20), nullable=False)
    grant_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    assigned_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "scope_type IN ('organization', 'grant', 'project')",
            name="reviewer_scope_type_check",
        ),
        CheckConstraint(
            "(scope_type = 'grant' AND grant_id IS NOT NULL AND project_id IS NULL) OR "
            "(scope_type = 'project' AND project_id IS NOT NULL AND grant_id IS NULL) OR "
            "(scope_type = 'organization' AND grant_id IS NULL AND project_id IS NULL)",
            name="reviewer_scope_consistency_check",
        ),
    )
