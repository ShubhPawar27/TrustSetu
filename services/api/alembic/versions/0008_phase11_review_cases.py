"""Phase 11 — Reviewer cases and clarification hardening, parent_event_id, optimistic locking version, RLS, and append-only grants.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-26

Notes:
- review_cases and review_events already exist from initial migration (0001),
  and review_cases_org_id_uq exists from 0004.
- This migration adds:
    1. review_cases.version (INTEGER >= 1) for optimistic concurrency checks.
    2. review_cases closed_at status invariant & composite scoped FK to findings.
    3. review_events.parent_event_id (for linking NGO responses to clarification requests)
       and composite scoped FKs to review_cases, document_versions, and parent review_events.
    4. review_events message requirement check & deterministic timeline index.
    5. Row-Level Security (RLS) on review_cases and review_events.
    6. Least-privilege role hardening for trustsetu_app (append-only review_events).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -------------------------------------------------------------------------
    # 1. review_cases enhancements
    # -------------------------------------------------------------------------
    op.add_column(
        "review_cases",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_check_constraint(
        "review_case_version_min", "review_cases", "version >= 1"
    )
    op.create_check_constraint(
        "review_case_closed_at_consistency",
        "review_cases",
        "(status IN ('resolved', 'unsubstantiated', 'escalated') AND closed_at IS NOT NULL) "
        "OR (status NOT IN ('resolved', 'unsubstantiated', 'escalated') AND closed_at IS NULL)",
    )
    op.create_foreign_key(
        "review_cases_org_finding_fk",
        "review_cases",
        "findings",
        ["organization_id", "finding_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )

    # -------------------------------------------------------------------------
    # 2. review_events enhancements & append-only integrity
    # -------------------------------------------------------------------------
    op.create_unique_constraint(
        "review_events_org_id_uq", "review_events", ["organization_id", "id"]
    )
    op.add_column(
        "review_events",
        sa.Column("parent_event_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "review_events_parent_event_fk",
        "review_events",
        "review_events",
        ["parent_event_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "review_events_org_parent_fk",
        "review_events",
        "review_events",
        ["organization_id", "parent_event_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "review_events_org_case_fk",
        "review_events",
        "review_cases",
        ["organization_id", "review_case_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "review_events_org_doc_ver_fk",
        "review_events",
        "document_versions",
        ["organization_id", "document_version_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "review_event_message_required_check",
        "review_events",
        "event_type IN ('assigned', 'review_started') "
        "OR (message IS NOT NULL AND length(trim(message)) > 0)",
    )

    op.create_index(
        "review_events_case_created_id_idx",
        "review_events",
        ["review_case_id", "created_at", "id"],
    )
    op.create_index(
        "review_events_parent_idx",
        "review_events",
        ["parent_event_id"],
        postgresql_where=sa.text("parent_event_id IS NOT NULL"),
    )

    # -------------------------------------------------------------------------
    # 3. PostgreSQL Row-Level Security (RLS)
    # -------------------------------------------------------------------------
    # Supports both explicit org context (app.current_org_id) and reviewer queue
    # context (app.current_user_id when app.current_org_id is unset).
    op.execute("ALTER TABLE review_cases ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY review_cases_org_isolation ON review_cases
        FOR ALL
        USING (
            (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND NULLIF(current_setting('app.current_user_id', true), '') IS NOT NULL
                AND assigned_reviewer_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
            )
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    op.execute("ALTER TABLE review_events ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY review_events_org_isolation ON review_events
        FOR ALL
        USING (
            (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND NULLIF(current_setting('app.current_user_id', true), '') IS NOT NULL
                AND EXISTS (
                    SELECT 1 FROM review_cases rc
                    WHERE rc.id = review_events.review_case_id
                      AND rc.assigned_reviewer_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                )
            )
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    # -------------------------------------------------------------------------
    # 4. Least-privilege role hardening (append-only review_events)
    # -------------------------------------------------------------------------
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT, UPDATE ON review_cases TO trustsetu_app;
          REVOKE DELETE ON review_cases FROM trustsetu_app;
          GRANT SELECT, INSERT ON review_events TO trustsetu_app;
          REVOKE UPDATE, DELETE ON review_events FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    for table in ("review_events", "review_cases"):
        op.execute(f"DROP POLICY IF EXISTS {table}_org_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("review_events_parent_idx", "review_events")
    op.drop_index("review_events_case_created_id_idx", "review_events")
    op.drop_constraint("review_event_message_required_check", "review_events", type_="check")
    op.drop_constraint("review_events_org_doc_ver_fk", "review_events", type_="foreignkey")
    op.drop_constraint("review_events_org_case_fk", "review_events", type_="foreignkey")
    op.drop_constraint("review_events_org_parent_fk", "review_events", type_="foreignkey")
    op.drop_constraint("review_events_parent_event_fk", "review_events", type_="foreignkey")
    op.drop_column("review_events", "parent_event_id")
    op.drop_constraint("review_events_org_id_uq", "review_events", type_="unique")

    op.drop_constraint("review_cases_org_finding_fk", "review_cases", type_="foreignkey")
    op.drop_constraint("review_case_closed_at_consistency", "review_cases", type_="check")
    op.drop_constraint("review_case_version_min", "review_cases", type_="check")
    op.drop_column("review_cases", "version")
