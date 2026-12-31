"""
Phase 6 financial domain enhancements, composite scoped FKs, and PostgreSQL RLS.

Adds:
  - projects: objectives, operational_area, status, nonblank checks, (organization_id, id) UQ
  - grants: sanction_reference, reporting_period, status, nonblank checks,
            (organization_id, id) UQ, partial unique sanction_reference per org
  - funding_receipts: funding_source_reference, idempotency_key,
                      partial unique idempotency per grant, composite scoped FK to grants
  - budget_allocations: effective_date, notes, (organization_id, id) UQ,
                        unique revision per org+grant+project+category+revision_number,
                        composite scoped FKs to grants, projects, and self-supersede
  - expenditures: composite scoped FKs to grants and projects
  - Row-Level Security (RLS) policies on projects, grants, funding_receipts, budget_allocations
  - Least-privilege role grants/revocations for trustsetu_app (no DELETE on financial history/audit)
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -----------------------------------------------------------------------
    # 1. projects enhancements
    # -----------------------------------------------------------------------
    op.add_column("projects", sa.Column("operational_area", sa.String(255), nullable=True))
    op.add_column("projects", sa.Column("objectives", sa.Text(), nullable=True))
    op.add_column(
        "projects",
        sa.Column("status", sa.String(30), nullable=False, server_default="planned"),
    )
    op.create_unique_constraint("projects_org_id_uq", "projects", ["organization_id", "id"])
    op.create_check_constraint(
        "project_name_nonblank", "projects", "length(trim(name)) > 0"
    )
    op.create_check_constraint(
        "project_sector_nonblank", "projects", "length(trim(sector)) > 0"
    )
    op.create_check_constraint(
        "project_status_check",
        "projects",
        "status IN ('planned', 'active', 'completed', 'suspended', 'closed')",
    )
    op.create_index("projects_org_status_idx", "projects", ["organization_id", "status"])

    # -----------------------------------------------------------------------
    # 2. grants enhancements
    # -----------------------------------------------------------------------
    op.add_column("grants", sa.Column("sanction_reference", sa.String(128), nullable=True))
    op.add_column("grants", sa.Column("reporting_period", sa.String(60), nullable=True))
    op.add_column(
        "grants",
        sa.Column("status", sa.String(30), nullable=False, server_default="active"),
    )
    op.create_unique_constraint("grants_org_id_uq", "grants", ["organization_id", "id"])
    op.create_check_constraint(
        "grant_name_nonblank", "grants", "length(trim(grant_name)) > 0"
    )
    op.create_check_constraint(
        "grant_funding_source_nonblank", "grants", "length(trim(funding_source)) > 0"
    )
    op.create_check_constraint(
        "grant_status_check",
        "grants",
        "status IN ('draft', 'active', 'completed', 'closed')",
    )
    op.execute(
        "CREATE UNIQUE INDEX grants_org_sanction_ref_uq "
        "ON grants (organization_id, lower(sanction_reference)) "
        "WHERE sanction_reference IS NOT NULL AND length(trim(sanction_reference)) > 0"
    )
    op.create_index("grants_org_status_idx", "grants", ["organization_id", "status"])

    # -----------------------------------------------------------------------
    # 3. funding_receipts enhancements + scoped FK + idempotency
    # -----------------------------------------------------------------------
    op.add_column(
        "funding_receipts", sa.Column("funding_source_reference", sa.String(120), nullable=True)
    )
    op.add_column(
        "funding_receipts", sa.Column("idempotency_key", sa.String(128), nullable=True)
    )
    op.execute(
        "CREATE UNIQUE INDEX funding_receipts_org_grant_idem_uq "
        "ON funding_receipts (organization_id, grant_id, idempotency_key) "
        "WHERE idempotency_key IS NOT NULL"
    )
    op.create_foreign_key(
        "funding_receipts_org_grant_fk",
        "funding_receipts",
        "grants",
        ["organization_id", "grant_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )

    # -----------------------------------------------------------------------
    # 4. budget_allocations enhancements + scoped FKs + revision uniqueness
    # -----------------------------------------------------------------------
    op.add_column(
        "budget_allocations",
        sa.Column(
            "effective_date",
            sa.Date(),
            nullable=False,
            server_default=sa.text("CURRENT_DATE"),
        ),
    )
    op.add_column("budget_allocations", sa.Column("notes", sa.Text(), nullable=True))
    op.create_unique_constraint(
        "budget_allocations_org_id_uq", "budget_allocations", ["organization_id", "id"]
    )
    op.create_unique_constraint(
        "budget_allocations_revision_uq",
        "budget_allocations",
        ["organization_id", "grant_id", "project_id", "category", "revision_number"],
    )
    op.create_check_constraint(
        "allocation_category_nonblank", "budget_allocations", "length(trim(category)) > 0"
    )
    op.create_check_constraint(
        "allocation_no_self_supersede",
        "budget_allocations",
        "supersedes_allocation_id IS NULL OR supersedes_allocation_id != id",
    )
    op.create_foreign_key(
        "budget_allocations_org_grant_fk",
        "budget_allocations",
        "grants",
        ["organization_id", "grant_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "budget_allocations_org_project_fk",
        "budget_allocations",
        "projects",
        ["organization_id", "project_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "budget_allocations_org_supersedes_fk",
        "budget_allocations",
        "budget_allocations",
        ["organization_id", "supersedes_allocation_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "budget_allocations_org_grant_current_idx",
        "budget_allocations",
        ["organization_id", "grant_id", "is_current"],
    )
    op.create_index(
        "budget_allocations_org_project_current_idx",
        "budget_allocations",
        ["organization_id", "project_id", "is_current"],
    )

    # -----------------------------------------------------------------------
    # 5. expenditures composite scoped FKs
    # -----------------------------------------------------------------------
    op.create_foreign_key(
        "expenditures_org_grant_fk",
        "expenditures",
        "grants",
        ["organization_id", "grant_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "expenditures_org_project_fk",
        "expenditures",
        "projects",
        ["organization_id", "project_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )

    # -----------------------------------------------------------------------
    # 6. PostgreSQL Row-Level Security (RLS) on Phase 6 financial tables
    # -----------------------------------------------------------------------
    for tbl in ("projects", "grants", "funding_receipts", "budget_allocations"):
        op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY {tbl}_org_isolation ON {tbl}
            FOR ALL
            USING (
                organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            WITH CHECK (
                organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
        """)

    # -----------------------------------------------------------------------
    # 7. Least-privilege role hardening for trustsetu_app
    # -----------------------------------------------------------------------
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO trustsetu_app;
          REVOKE DELETE ON audit_events, review_events, funding_receipts, budget_allocations FROM trustsetu_app;
          REVOKE UPDATE ON audit_events, review_events FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    for tbl in ("budget_allocations", "funding_receipts", "grants", "projects"):
        op.execute(f"DROP POLICY IF EXISTS {tbl}_org_isolation ON {tbl}")
        op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY")

    op.drop_constraint("expenditures_org_project_fk", "expenditures", type_="foreignkey")
    op.drop_constraint("expenditures_org_grant_fk", "expenditures", type_="foreignkey")

    op.drop_index("budget_allocations_org_project_current_idx", "budget_allocations")
    op.drop_index("budget_allocations_org_grant_current_idx", "budget_allocations")
    op.drop_constraint("budget_allocations_org_supersedes_fk", "budget_allocations", type_="foreignkey")
    op.drop_constraint("budget_allocations_org_project_fk", "budget_allocations", type_="foreignkey")
    op.drop_constraint("budget_allocations_org_grant_fk", "budget_allocations", type_="foreignkey")
    op.drop_constraint("allocation_no_self_supersede", "budget_allocations", type_="check")
    op.drop_constraint("allocation_category_nonblank", "budget_allocations", type_="check")
    op.drop_constraint("budget_allocations_revision_uq", "budget_allocations", type_="unique")
    op.drop_constraint("budget_allocations_org_id_uq", "budget_allocations", type_="unique")
    op.drop_column("budget_allocations", "notes")
    op.drop_column("budget_allocations", "effective_date")

    op.drop_constraint("funding_receipts_org_grant_fk", "funding_receipts", type_="foreignkey")
    op.drop_index("funding_receipts_org_grant_idem_uq", "funding_receipts")
    op.drop_column("funding_receipts", "idempotency_key")
    op.drop_column("funding_receipts", "funding_source_reference")

    op.drop_index("grants_org_status_idx", "grants")
    op.drop_index("grants_org_sanction_ref_uq", "grants")
    op.drop_constraint("grant_status_check", "grants", type_="check")
    op.drop_constraint("grant_funding_source_nonblank", "grants", type_="check")
    op.drop_constraint("grant_name_nonblank", "grants", type_="check")
    op.drop_constraint("grants_org_id_uq", "grants", type_="unique")
    op.drop_column("grants", "status")
    op.drop_column("grants", "reporting_period")
    op.drop_column("grants", "sanction_reference")

    op.drop_index("projects_org_status_idx", "projects")
    op.drop_constraint("project_status_check", "projects", type_="check")
    op.drop_constraint("project_sector_nonblank", "projects", type_="check")
    op.drop_constraint("project_name_nonblank", "projects", type_="check")
    op.drop_constraint("projects_org_id_uq", "projects", type_="unique")
    op.drop_column("projects", "status")
    op.drop_column("projects", "objectives")
    op.drop_column("projects", "operational_area")
