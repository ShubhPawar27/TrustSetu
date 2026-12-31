"""Phase 12 — Controlled Disclosure and Moderation hardening.

Adds:
  - source_records_org_id_uq UNIQUE(organization_id, id) for scoped snapshot item FKs
  - public_snapshots.version, moderation_reason, retracted_by
  - public_snapshots_org_id_uq, reporting-period & lifecycle consistency checks
  - public_snapshot_items scoped FKs to public_snapshots & source_records, item_type allowlist, INR currency check
  - Database immutability triggers on public_snapshots & public_snapshot_items
  - Dual-mode PostgreSQL RLS on public_snapshots & public_snapshot_items
  - REVOKE DELETE ON public_snapshots FROM trustsetu_app
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -------------------------------------------------------------------------
    # 1. Source record org-id uniqueness for composite scoped FK
    # -------------------------------------------------------------------------
    op.create_unique_constraint(
        "source_records_org_id_uq", "source_records", ["organization_id", "id"]
    )

    # -------------------------------------------------------------------------
    # 2. public_snapshots hardening
    # -------------------------------------------------------------------------
    op.add_column(
        "public_snapshots",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "public_snapshots",
        sa.Column("moderation_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "public_snapshots",
        sa.Column(
            "retracted_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_unique_constraint(
        "public_snapshots_org_id_uq", "public_snapshots", ["organization_id", "id"]
    )
    op.create_check_constraint(
        "snapshot_lock_version_min", "public_snapshots", "version >= 1"
    )
    op.create_check_constraint(
        "snapshot_reporting_period_check",
        "public_snapshots",
        "reporting_period_end IS NULL OR reporting_period_start IS NULL "
        "OR reporting_period_end >= reporting_period_start",
    )
    op.create_check_constraint(
        "snapshot_public_fields_nonblank",
        "public_snapshots",
        "length(trim(public_name)) > 0 AND length(trim(public_state)) > 0 "
        "AND length(trim(public_district)) > 0 AND length(trim(public_sector)) > 0",
    )
    op.create_check_constraint(
        "snapshot_submission_consistency",
        "public_snapshots",
        "status != 'submitted' OR submitted_at IS NOT NULL",
    )
    op.create_check_constraint(
        "snapshot_publication_consistency",
        "public_snapshots",
        "status NOT IN ('published', 'superseded', 'retracted') "
        "OR (approved_at IS NOT NULL AND published_at IS NOT NULL)",
    )
    op.create_check_constraint(
        "snapshot_retraction_consistency",
        "public_snapshots",
        "status != 'retracted' OR retracted_at IS NOT NULL",
    )
    op.create_index(
        "public_snapshots_status_submitted_idx",
        "public_snapshots",
        ["status", "submitted_at"],
    )
    op.create_index(
        "public_snapshots_org_updated_idx",
        "public_snapshots",
        ["organization_id", "version_number"],
    )

    # -------------------------------------------------------------------------
    # 3. public_snapshot_items scoped FKs & allowlist constraints
    # -------------------------------------------------------------------------
    op.create_foreign_key(
        "public_snapshot_items_org_snapshot_fk",
        "public_snapshot_items",
        "public_snapshots",
        ["organization_id", "snapshot_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "public_snapshot_items_org_source_fk",
        "public_snapshot_items",
        "source_records",
        ["organization_id", "source_record_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "snapshot_item_type_check",
        "public_snapshot_items",
        "item_type IN ('funding_award', 'funding_receipt', 'expenditure_total', "
        "'expenditure_category', 'project_summary', 'registration_reference', "
        "'fcra_reference', 'disclosure_availability', 'transparency_indicator')",
    )
    op.create_check_constraint(
        "snapshot_item_currency_inr",
        "public_snapshot_items",
        "amount_value IS NULL OR currency = 'INR'",
    )
    op.create_check_constraint(
        "snapshot_item_amount_nonneg",
        "public_snapshot_items",
        "amount_value IS NULL OR amount_value >= 0",
    )
    op.create_check_constraint(
        "snapshot_item_label_nonblank",
        "public_snapshot_items",
        "length(trim(label)) > 0 AND length(trim(public_source_name)) > 0",
    )

    # -------------------------------------------------------------------------
    # 4. PostgreSQL Immutability Triggers on published/historical snapshots
    # -------------------------------------------------------------------------
    op.execute("""
        CREATE OR REPLACE FUNCTION enforce_public_snapshot_immutability()
        RETURNS TRIGGER AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.status IN ('submitted', 'published', 'superseded', 'retracted') THEN
                    RAISE EXCEPTION 'Cannot delete % disclosure snapshot %', OLD.status, OLD.id;
                END IF;
                RETURN OLD;
            END IF;

            IF OLD.status IN ('superseded', 'retracted') THEN
                RAISE EXCEPTION 'Snapshot % is finalized (%) and cannot be modified', OLD.id, OLD.status;
            END IF;

            IF OLD.status = 'published' THEN
                IF NEW.organization_id IS DISTINCT FROM OLD.organization_id
                   OR NEW.version_number IS DISTINCT FROM OLD.version_number
                   OR NEW.public_name IS DISTINCT FROM OLD.public_name
                   OR NEW.public_state IS DISTINCT FROM OLD.public_state
                   OR NEW.public_district IS DISTINCT FROM OLD.public_district
                   OR NEW.public_sector IS DISTINCT FROM OLD.public_sector
                   OR NEW.public_description IS DISTINCT FROM OLD.public_description
                   OR NEW.reporting_period_start IS DISTINCT FROM OLD.reporting_period_start
                   OR NEW.reporting_period_end IS DISTINCT FROM OLD.reporting_period_end
                   OR NEW.submitted_by IS DISTINCT FROM OLD.submitted_by
                   OR NEW.submitted_at IS DISTINCT FROM OLD.submitted_at
                   OR NEW.approved_by IS DISTINCT FROM OLD.approved_by
                   OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
                   OR NEW.published_at IS DISTINCT FROM OLD.published_at
                   OR NEW.status NOT IN ('superseded', 'retracted') THEN
                    RAISE EXCEPTION 'Published snapshot % content is immutable; only supersession or retraction is permitted', OLD.id;
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    op.execute("""
        CREATE TRIGGER trg_public_snapshots_immutability
        BEFORE UPDATE OR DELETE ON public_snapshots
        FOR EACH ROW
        EXECUTE FUNCTION enforce_public_snapshot_immutability();
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION enforce_public_snapshot_item_immutability()
        RETURNS TRIGGER AS $$
        DECLARE
            parent_status VARCHAR(30);
            target_snapshot_id UUID;
        BEGIN
            IF TG_OP = 'INSERT' THEN
                target_snapshot_id := NEW.snapshot_id;
            ELSE
                target_snapshot_id := OLD.snapshot_id;
            END IF;

            SELECT status INTO parent_status
            FROM public_snapshots
            WHERE id = target_snapshot_id;

            IF parent_status IS NULL OR parent_status NOT IN ('draft', 'returned') THEN
                RAISE EXCEPTION 'Cannot mutate items for disclosure snapshot % in status %', target_snapshot_id, parent_status;
            END IF;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    op.execute("""
        CREATE TRIGGER trg_public_snapshot_items_immutability
        BEFORE INSERT OR UPDATE OR DELETE ON public_snapshot_items
        FOR EACH ROW
        EXECUTE FUNCTION enforce_public_snapshot_item_immutability();
    """)

    # -------------------------------------------------------------------------
    # 5. Dual-mode PostgreSQL RLS for public_snapshots & public_snapshot_items
    # -------------------------------------------------------------------------
    op.execute("ALTER TABLE public_snapshots ENABLE ROW LEVEL SECURITY")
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
        WITH CHECK (
            (
                NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
                AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            OR (
                NULLIF(current_setting('app.current_org_id', true), '') IS NULL
                AND current_setting('app.current_role_scope', true) = 'moderation'
                AND status IN ('submitted', 'returned', 'published', 'superseded', 'retracted')
            )
        )
    """)

    op.execute("ALTER TABLE public_snapshot_items ENABLE ROW LEVEL SECURITY")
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
        WITH CHECK (
            NULLIF(current_setting('app.current_org_id', true), '') IS NOT NULL
            AND organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    # -------------------------------------------------------------------------
    # 6. Least-privilege role hardening for trustsetu_app
    # -------------------------------------------------------------------------
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT, UPDATE ON public_snapshots TO trustsetu_app;
          REVOKE DELETE ON public_snapshots FROM trustsetu_app;
          GRANT SELECT, INSERT, UPDATE, DELETE ON public_snapshot_items TO trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS public_snapshot_items_isolation ON public_snapshot_items")
    op.execute("ALTER TABLE public_snapshot_items DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS public_snapshots_isolation ON public_snapshots")
    op.execute("ALTER TABLE public_snapshots DISABLE ROW LEVEL SECURITY")

    op.execute("DROP TRIGGER IF EXISTS trg_public_snapshot_items_immutability ON public_snapshot_items")
    op.execute("DROP FUNCTION IF EXISTS enforce_public_snapshot_item_immutability()")
    op.execute("DROP TRIGGER IF EXISTS trg_public_snapshots_immutability ON public_snapshots")
    op.execute("DROP FUNCTION IF EXISTS enforce_public_snapshot_immutability()")

    op.drop_constraint("snapshot_item_label_nonblank", "public_snapshot_items", type_="check")
    op.drop_constraint("snapshot_item_amount_nonneg", "public_snapshot_items", type_="check")
    op.drop_constraint("snapshot_item_currency_inr", "public_snapshot_items", type_="check")
    op.drop_constraint("snapshot_item_type_check", "public_snapshot_items", type_="check")
    op.drop_constraint("public_snapshot_items_org_source_fk", "public_snapshot_items", type_="foreignkey")
    op.drop_constraint("public_snapshot_items_org_snapshot_fk", "public_snapshot_items", type_="foreignkey")

    op.drop_index("public_snapshots_org_updated_idx", "public_snapshots")
    op.drop_index("public_snapshots_status_submitted_idx", "public_snapshots")
    op.drop_constraint("snapshot_retraction_consistency", "public_snapshots", type_="check")
    op.drop_constraint("snapshot_publication_consistency", "public_snapshots", type_="check")
    op.drop_constraint("snapshot_submission_consistency", "public_snapshots", type_="check")
    op.drop_constraint("snapshot_public_fields_nonblank", "public_snapshots", type_="check")
    op.drop_constraint("snapshot_reporting_period_check", "public_snapshots", type_="check")
    op.drop_constraint("snapshot_lock_version_min", "public_snapshots", type_="check")
    op.drop_constraint("public_snapshots_org_id_uq", "public_snapshots", type_="unique")
    op.drop_column("public_snapshots", "retracted_by")
    op.drop_column("public_snapshots", "moderation_reason")
    op.drop_column("public_snapshots", "version")

    op.drop_constraint("source_records_org_id_uq", "source_records", type_="unique")
