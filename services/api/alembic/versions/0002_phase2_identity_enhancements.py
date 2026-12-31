"""
Phase 2 identity enhancements.

Adds to users:
  - failed_login_attempts  INTEGER  DEFAULT 0
  - locked_until           TIMESTAMPTZ NULL
  - last_login_at          TIMESTAMPTZ NULL
  - password_reset_token   TEXT UNIQUE NULL
  - password_reset_expires TIMESTAMPTZ NULL

Adds to organization_memberships:
  - invited_by             UUID FK->users NULL
  - invitation_token       TEXT UNIQUE NULL
  - invitation_expires_at  TIMESTAMPTZ NULL
  - invitation_status      VARCHAR(20) DEFAULT 'active'
    CHECK invitation_status IN ('pending','active','expired','revoked')

Additional indexes:
  - users(email)                              (already unique but adds named index)
  - organization_memberships(organization_id, revoked_at)
  - organization_memberships(invitation_token)
  - reviewer_assignments(reviewer_user_id, revoked_at)
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -----------------------------------------------------------------------
    # users — brute-force protection + password reset
    # -----------------------------------------------------------------------
    op.add_column(
        "users",
        sa.Column(
            "failed_login_attempts",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "users",
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("password_reset_token", sa.Text(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("password_reset_expires", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_unique_constraint(
        "users_password_reset_token_uq", "users", ["password_reset_token"]
    )

    # -----------------------------------------------------------------------
    # organization_memberships — invitation flow
    # -----------------------------------------------------------------------
    op.add_column(
        "organization_memberships",
        sa.Column(
            "invited_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.add_column(
        "organization_memberships",
        sa.Column("invitation_token", sa.Text(), nullable=True),
    )
    op.add_column(
        "organization_memberships",
        sa.Column(
            "invitation_expires_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    op.add_column(
        "organization_memberships",
        sa.Column(
            "invitation_status",
            sa.String(20),
            nullable=False,
            server_default="active",
        ),
    )
    op.create_unique_constraint(
        "org_membership_invitation_token_uq",
        "organization_memberships",
        ["invitation_token"],
    )
    op.create_check_constraint(
        "org_membership_invitation_status_check",
        "organization_memberships",
        "invitation_status IN ('pending', 'active', 'expired', 'revoked')",
    )

    # -----------------------------------------------------------------------
    # Additional indexes for query patterns
    # -----------------------------------------------------------------------
    op.create_index(
        "ix_org_memberships_org_revoked",
        "organization_memberships",
        ["organization_id", "revoked_at"],
    )
    op.create_index(
        "ix_org_memberships_invitation_token",
        "organization_memberships",
        ["invitation_token"],
        unique=True,
        postgresql_where=sa.text("invitation_token IS NOT NULL"),
    )
    op.create_index(
        "ix_reviewer_assignments_reviewer_revoked",
        "reviewer_assignments",
        ["reviewer_user_id", "revoked_at"],
    )
    op.create_index(
        "ix_users_email",
        "users",
        ["email"],
        unique=True,
    )
    op.create_index(
        "ix_audit_events_entity",
        "audit_events",
        ["entity_type", "entity_id"],
    )
    op.create_index(
        "ix_audit_events_actor",
        "audit_events",
        ["actor_user_id"],
    )
    op.create_index(
        "ix_audit_events_org",
        "audit_events",
        ["organization_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_events_org", "audit_events")
    op.drop_index("ix_audit_events_actor", "audit_events")
    op.drop_index("ix_audit_events_entity", "audit_events")
    op.drop_index("ix_users_email", "users")
    op.drop_index("ix_reviewer_assignments_reviewer_revoked", "reviewer_assignments")
    op.drop_index("ix_org_memberships_invitation_token", "organization_memberships")
    op.drop_index("ix_org_memberships_org_revoked", "organization_memberships")
    op.drop_constraint(
        "org_membership_invitation_status_check", "organization_memberships", type_="check"
    )
    op.drop_constraint(
        "org_membership_invitation_token_uq", "organization_memberships", type_="unique"
    )
    op.drop_column("organization_memberships", "invitation_status")
    op.drop_column("organization_memberships", "invitation_expires_at")
    op.drop_column("organization_memberships", "invitation_token")
    op.drop_column("organization_memberships", "invited_by")
    op.drop_constraint("users_password_reset_token_uq", "users", type_="unique")
    op.drop_column("users", "password_reset_expires")
    op.drop_column("users", "password_reset_token")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")
