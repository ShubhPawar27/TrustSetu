"""Phase 15.2 — ProofExtract document extractions and append-only human correction history.

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-27
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: str = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "document_extractions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("input_sha256", sa.CHAR(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=True),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("engine_name", sa.String(80), nullable=True),
        sa.Column("engine_version", sa.String(40), nullable=True),
        sa.Column("model_version", sa.String(80), nullable=True),
        sa.Column("pipeline_version", sa.String(40), nullable=False),
        sa.Column("preprocessing_profile", sa.String(40), nullable=False, server_default="contrast_deskew"),
        sa.Column("extracted_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("reviewed_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("arithmetic_consistency", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("abstention_reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("page_classifications", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("raw_text_preview", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(60), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("confirmed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("prefilled_expenditure_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "id", name="document_extractions_org_id_uq"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'suggested', 'needs_manual_review', "
            "'unsupported_document', 'failed', 'confirmed', 'rejected')",
            name="document_extraction_status_check",
        ),
        sa.CheckConstraint(
            "length(input_sha256) = 64 AND input_sha256 ~ '^[0-9a-f]{64}$'",
            name="document_extraction_sha256_check",
        ),
        sa.CheckConstraint(
            "length(trim(pipeline_version)) > 0",
            name="document_extraction_pipeline_ver_nonblank",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_id"],
            ["documents.organization_id", "documents.id"],
            name="document_extractions_org_doc_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="document_extractions_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "prefilled_expenditure_id"],
            ["expenditures.organization_id", "expenditures.id"],
            name="document_extractions_org_exp_fk",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "document_extractions_org_ver_idx",
        "document_extractions",
        ["organization_id", "document_version_id", "created_at"],
    )

    op.create_table(
        "document_extraction_corrections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("extraction_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_name", sa.String(60), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("original_value", sa.Text(), nullable=True),
        sa.Column("corrected_value", sa.Text(), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('accept', 'correct', 'reject', 'mark_unavailable', 'confirm', 'reject_extraction')",
            name="doc_extraction_correction_action_check",
        ),
        sa.CheckConstraint(
            "length(trim(field_name)) > 0",
            name="doc_extraction_correction_field_nonblank",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "extraction_id"],
            ["document_extractions.organization_id", "document_extractions.id"],
            name="doc_extraction_corrections_org_ext_fk",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "doc_extraction_corrections_ext_idx",
        "document_extraction_corrections",
        ["organization_id", "extraction_id", "created_at"],
    )

    # Row-Level Security (same-organization isolation)
    op.execute("ALTER TABLE document_extractions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY document_extractions_org_isolation ON document_extractions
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

    op.execute("ALTER TABLE document_extraction_corrections ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY doc_extraction_corrections_org_isolation ON document_extraction_corrections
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

    # Least-privilege role hardening for trustsetu_app
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT, UPDATE ON document_extractions TO trustsetu_app;
          REVOKE DELETE ON document_extractions FROM trustsetu_app;
          GRANT SELECT, INSERT ON document_extraction_corrections TO trustsetu_app;
          REVOKE UPDATE, DELETE ON document_extraction_corrections FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS doc_extraction_corrections_org_isolation ON document_extraction_corrections")
    op.execute("ALTER TABLE document_extraction_corrections DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS document_extractions_org_isolation ON document_extractions")
    op.execute("ALTER TABLE document_extractions DISABLE ROW LEVEL SECURITY")

    op.drop_index("doc_extraction_corrections_ext_idx", "document_extraction_corrections")
    op.drop_table("document_extraction_corrections")
    op.drop_index("document_extractions_org_ver_idx", "document_extractions")
    op.drop_table("document_extractions")
