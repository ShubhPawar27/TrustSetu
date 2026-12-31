"""Phase 17.1 — Multi-Currency FX Provenance, Versioned IATI Financial Adjustments,
Source Semantic Distinctions, and Defense-in-Depth Synthetic Isolation RLS.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-04
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0019"
down_revision: str = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Ingestion batch mapping versioning
    op.add_column(
        "ingestion_batches",
        sa.Column("mapping_version", sa.String(20), nullable=False, server_default="1.0.0"),
    )

    # 2. Grant FX provenance & accurate instrument classification
    op.add_column("grants", sa.Column("fx_rate_source", sa.String(160), nullable=True))
    op.add_column("grants", sa.Column("fx_rate_effective_date", sa.Date(), nullable=True))
    op.add_column("grants", sa.Column("fx_conversion_direction", sa.String(30), nullable=True))
    op.add_column("grants", sa.Column("fx_rounding_policy", sa.String(30), nullable=True))
    op.add_column("grants", sa.Column("converted_inr_award_amount", sa.Numeric(18, 2), nullable=True))

    op.drop_constraint("grant_funding_category_check", "grants", type_="check")
    op.create_check_constraint(
        "grant_funding_category_check",
        "grants",
        "funding_category IN ('indian_gov_grant', 'csr', 'international_development', "
        "'international_grant', 'multilateral_loan_credit', 'domestic_philanthropy', 'other')",
    )

    # 3. Signed External Financial Adjustments (lossless IATI type_code + negative sign lineage)
    op.create_table(
        "external_financial_adjustments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "source_record_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("source_records.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "import_batch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ingestion_batches.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("iati_transaction_type", sa.String(10), nullable=False),
        sa.Column("semantic_category", sa.String(50), nullable=False),
        sa.Column("signed_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("transaction_date", sa.Date(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("mapping_version", sa.String(20), nullable=False, server_default="2.0.0"),
        sa.Column("is_superseded", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("supersedes_adjustment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("audit_note", sa.Text(), nullable=True),
        sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "semantic_category IN ('commitment_reduction', 'returned_disbursement', "
            "'expenditure_adjustment', 'cash_refund', 'decommitment', 'other_financial_correction')",
            name="ext_fin_adj_semantic_check",
        ),
        sa.CheckConstraint("length(currency) = 3 AND currency ~ '^[A-Z]{3}$'", name="ext_fin_adj_currency_check"),
        sa.CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="ext_fin_adj_env_check"),
        sa.ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="ext_fin_adj_org_grant_fk",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ext_fin_adj_grant_idx", "external_financial_adjustments", ["organization_id", "grant_id"])

    op.execute("ALTER TABLE external_financial_adjustments ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE external_financial_adjustments FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY external_financial_adjustments_org_isolation ON external_financial_adjustments
        FOR ALL
        USING (
            current_setting('app.integration_admin_mode', true) = 'true'
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
        )
        WITH CHECK (
            current_setting('app.integration_admin_mode', true) = 'true'
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
        )
    """)

    # 4. Harden public_snapshots & public_snapshot_items RLS so public reads strictly
    # fail-closed against synthetic_demo data directly at PostgreSQL policy boundary.
    op.execute("DROP POLICY IF EXISTS public_snapshots_isolation ON public_snapshots")
    op.execute("""
        CREATE POLICY public_snapshots_isolation ON public_snapshots
        FOR ALL
        USING (
            (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND current_setting('app.current_role_scope', true) = 'moderation'
                AND status IN ('submitted', 'returned', 'published', 'superseded', 'retracted')
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND status = 'published'
                AND environment_scope = 'real_world'
            )
        )
        WITH CHECK (
            NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
            AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    op.execute("DROP POLICY IF EXISTS public_snapshot_items_isolation ON public_snapshot_items")
    op.execute("""
        CREATE POLICY public_snapshot_items_isolation ON public_snapshot_items
        FOR ALL
        USING (
            (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND EXISTS (
                    SELECT 1 FROM public_snapshots ps
                    WHERE ps.id = public_snapshot_items.snapshot_id
                      AND (
                          (ps.status = 'published' AND ps.environment_scope = 'real_world')
                          OR (
                              current_setting('app.current_role_scope', true) = 'moderation'
                              AND ps.status IN ('submitted', 'returned', 'published', 'superseded', 'retracted')
                          )
                      )
                )
            )
        )
        WITH CHECK (
            NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
            AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    op.execute("""
        DO $$
        BEGIN
          REVOKE ALL ON external_financial_adjustments FROM PUBLIC;
          GRANT SELECT, INSERT, UPDATE ON external_financial_adjustments TO trustsetu_app;
          REVOKE DELETE, TRUNCATE ON external_financial_adjustments FROM trustsetu_app;
          REVOKE DELETE, TRUNCATE ON grants, projects, funding_receipts, budget_allocations FROM trustsetu_app;
          GRANT UPDATE (human_review_status, notes) ON source_records TO trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS public_snapshot_items_isolation ON public_snapshot_items")
    op.execute("""
        CREATE POLICY public_snapshot_items_isolation ON public_snapshot_items
        FOR ALL
        USING (
            (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND EXISTS (
                    SELECT 1 FROM public_snapshots ps
                    WHERE ps.id = public_snapshot_items.snapshot_id
                      AND (
                          ps.status = 'published'
                          OR (
                              current_setting('app.current_role_scope', true) = 'moderation'
                              AND ps.status IN ('submitted', 'returned', 'published', 'superseded', 'retracted')
                          )
                      )
                )
            )
        )
    """)
    op.execute("DROP POLICY IF EXISTS public_snapshots_isolation ON public_snapshots")
    op.execute("""
        CREATE POLICY public_snapshots_isolation ON public_snapshots
        FOR ALL
        USING (
            (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND current_setting('app.current_role_scope', true) = 'moderation'
                AND status IN ('submitted', 'returned', 'published', 'superseded', 'retracted')
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND status = 'published'
            )
        )
    """)

    op.execute("DROP POLICY IF EXISTS external_financial_adjustments_org_isolation ON external_financial_adjustments")
    op.execute("ALTER TABLE external_financial_adjustments DISABLE ROW LEVEL SECURITY")
    op.drop_index("ext_fin_adj_grant_idx", "external_financial_adjustments")
    op.drop_table("external_financial_adjustments")

    op.drop_constraint("grant_funding_category_check", "grants", type_="check")
    op.execute(
        "UPDATE grants SET funding_category = 'international_development' "
        "WHERE funding_category IN ('multilateral_loan_credit', 'international_grant')"
    )
    op.create_check_constraint(
        "grant_funding_category_check",
        "grants",
        "funding_category IN ('indian_gov_grant', 'csr', 'international_development', 'domestic_philanthropy', 'other')",
    )
    for col in (
        "converted_inr_award_amount",
        "fx_rounding_policy",
        "fx_conversion_direction",
        "fx_rate_effective_date",
        "fx_rate_source",
    ):
        op.drop_column("grants", col)

    op.drop_column("ingestion_batches", "mapping_version")
