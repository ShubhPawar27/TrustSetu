"""Phase 15.7 — Approved P1 Project Milestones & Progress Tracking (PRD US-17 / FR-05.6).

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-01
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: str = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_milestones",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("planned_date", sa.Date(), nullable=False),
        sa.Column("actual_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="planned"),
        sa.Column("progress_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress_source_status", sa.String(40), nullable=False, server_default="NGO_SUBMITTED"),
        sa.Column("evidence_document_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("responsible_actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(title)) > 0", name="milestone_title_nonblank"),
        sa.CheckConstraint("progress_percent >= 0 AND progress_percent <= 100", name="milestone_progress_range"),
        sa.CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'delayed', 'cancelled')",
            name="milestone_status_check",
        ),
        sa.CheckConstraint(
            "progress_source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', 'NOT_ASSESSED')",
            name="milestone_source_status_check",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "project_id"],
            ["projects.organization_id", "projects.id"],
            name="project_milestones_org_project_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "evidence_document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="project_milestones_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "project_milestones_org_proj_idx",
        "project_milestones",
        ["organization_id", "project_id", "planned_date"],
    )

    op.execute("ALTER TABLE project_milestones ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE project_milestones FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY project_milestones_org_isolation ON project_milestones
        FOR ALL
        USING (
            NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
            AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
        WITH CHECK (
            NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
            AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    op.execute("""
        DO $$
        BEGIN
          REVOKE ALL ON project_milestones FROM PUBLIC;
          GRANT SELECT, INSERT, UPDATE ON project_milestones TO trustsetu_app;
          REVOKE DELETE, TRUNCATE ON project_milestones FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS project_milestones_org_isolation ON project_milestones")
    op.execute("ALTER TABLE project_milestones DISABLE ROW LEVEL SECURITY")
    op.drop_index("project_milestones_org_proj_idx", "project_milestones")
    op.drop_table("project_milestones")
