"""Phase 15.3 — ExplainMyAlert immutable versioned finding explanations.

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-27
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: str = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "finding_explanations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("finding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("context_fingerprint", sa.CHAR(64), nullable=False),
        sa.Column("rule_code", sa.String(40), nullable=False),
        sa.Column("rule_version", sa.String(40), nullable=False),
        sa.Column("ruleset_version", sa.String(80), nullable=False),
        sa.Column("template_version", sa.String(40), nullable=False),
        sa.Column("prompt_version", sa.String(40), nullable=True),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("generation_method", sa.String(40), nullable=False),
        sa.Column("provider_name", sa.String(60), nullable=False, server_default="deterministic"),
        sa.Column("model_version", sa.String(80), nullable=True),
        sa.Column("validation_status", sa.String(40), nullable=False, server_default="passed"),
        sa.Column("fallback_reason", sa.String(200), nullable=True),
        sa.Column("is_stale_at_generation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("explanation_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("citation_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("finding_id", "version_number", name="finding_explanations_finding_ver_uq"),
        sa.CheckConstraint("version_number >= 1", name="finding_explanations_ver_positive"),
        sa.CheckConstraint("length(context_fingerprint) = 64", name="finding_explanations_ctx_fp_len"),
        sa.CheckConstraint(
            "generation_method IN ('deterministic_template', 'llm_enhanced_grounded', 'deterministic_fallback')",
            name="finding_explanations_method_check",
        ),
        sa.CheckConstraint(
            "validation_status IN ('passed', 'failed_fallback_applied', 'failed_rejected')",
            name="finding_explanations_validation_check",
        ),
        sa.CheckConstraint("language IN ('en', 'hi', 'mr')", name="finding_explanations_lang_check"),
        sa.ForeignKeyConstraint(
            ["organization_id", "finding_id"],
            ["findings.organization_id", "findings.id"],
            name="finding_explanations_org_finding_fk",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "finding_explanations_org_finding_idx",
        "finding_explanations",
        ["organization_id", "finding_id", "version_number"],
    )

    # Row-Level Security (same-organization isolation)
    op.execute("ALTER TABLE finding_explanations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE finding_explanations FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY finding_explanations_org_isolation ON finding_explanations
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

    # Append-only immutability for trustsetu_app (historical explanations never overwritten)
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT ON finding_explanations TO trustsetu_app;
          REVOKE UPDATE, DELETE ON finding_explanations FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS finding_explanations_org_isolation ON finding_explanations")
    op.execute("ALTER TABLE finding_explanations DISABLE ROW LEVEL SECURITY")
    op.drop_index("finding_explanations_org_finding_idx", "finding_explanations")
    op.drop_table("finding_explanations")
