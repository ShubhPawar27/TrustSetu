"""Phase 10 — GrantTrace deterministic reconciliation: reported_balances, constraints, indexes, RLS.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-25

Notes:
- rule_runs, findings, finding_records already exist from initial migration (0001).
- This migration adds:
    1. reported_balances table (minimal NGO-submitted balance table for RULE-05).
    2. Unique org-scoped constraints & duplicate-link prevention index.
    3. Query-derived indexes on reconciliation tables.
    4. Row-Level Security policies matching app.current_org_id on all 4 reconciliation tables.
    5. Least-privilege role grants and REVOKE DELETE on reconciliation tables for trustsetu_app.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -------------------------------------------------------------------------
    # 1. reported_balances — minimal table for RULE-05 balance mismatch checks
    # -------------------------------------------------------------------------
    op.create_table(
        "reported_balances",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "grant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("grants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("balance_type", sa.String(60), nullable=False),
        sa.Column("reported_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("reporting_period_start", sa.Date, nullable=True),
        sa.Column("reporting_period_end", sa.Date, nullable=True),
        sa.Column("source_description", sa.Text, nullable=True),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "balance_type IN ('remaining_award', 'remaining_received_funds', 'recognized_expenditure', 'funds_received', 'undisbursed_award')",
            name="reported_balance_type_check",
        ),
        sa.CheckConstraint("reported_amount >= 0", name="reported_balance_non_negative"),
        sa.CheckConstraint(
            "reporting_period_end IS NULL OR reporting_period_start IS NULL OR reporting_period_end >= reporting_period_start",
            name="reported_balance_period_check",
        ),
        sa.UniqueConstraint("organization_id", "id", name="reported_balances_org_id_uq"),
        sa.ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="reported_balances_org_grant_fk",
            ondelete="RESTRICT",
        ),
    )

    # -------------------------------------------------------------------------
    # 2. Additional constraints & deduplication indexes on existing tables
    # -------------------------------------------------------------------------
    op.create_unique_constraint("rule_runs_org_id_uq", "rule_runs", ["organization_id", "id"])
    op.create_unique_constraint("findings_org_id_uq", "findings", ["organization_id", "id"])

    op.execute(
        "CREATE UNIQUE INDEX finding_records_unique_target_uq "
        "ON finding_records ("
        "  finding_id, record_role, "
        "  COALESCE(expenditure_id, '00000000-0000-0000-0000-000000000000'::uuid), "
        "  COALESCE(funding_receipt_id, '00000000-0000-0000-0000-000000000000'::uuid), "
        "  COALESCE(budget_allocation_id, '00000000-0000-0000-0000-000000000000'::uuid), "
        "  COALESCE(document_version_id, '00000000-0000-0000-0000-000000000000'::uuid)"
        ")"
    )

    # -------------------------------------------------------------------------
    # 3. Query-derived indexes
    # -------------------------------------------------------------------------
    op.create_index(
        "ix_rule_runs_org_grant_status",
        "rule_runs",
        ["organization_id", "grant_id", "status"],
    )
    op.create_index(
        "ix_rule_runs_org_fingerprint",
        "rule_runs",
        ["organization_id", "grant_id", "input_fingerprint"],
    )
    op.create_index(
        "ix_findings_rule_run_rule_code",
        "findings",
        ["rule_run_id", "rule_code"],
    )
    op.create_index(
        "ix_finding_records_finding_id",
        "finding_records",
        ["finding_id"],
    )
    op.create_index(
        "ix_finding_records_expenditure_id",
        "finding_records",
        ["expenditure_id"],
        postgresql_where=sa.text("expenditure_id IS NOT NULL"),
    )
    op.create_index(
        "ix_reported_balances_org_grant",
        "reported_balances",
        ["organization_id", "grant_id"],
    )

    # -------------------------------------------------------------------------
    # 4. PostgreSQL Row-Level Security (RLS) matching app.current_org_id
    # -------------------------------------------------------------------------
    for table in ("rule_runs", "findings", "finding_records", "reported_balances"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY {table}_org_isolation ON {table}
            FOR ALL
            USING (
                organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
            WITH CHECK (
                organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
            )
        """)

    # -------------------------------------------------------------------------
    # 5. Least-privilege role grants / immutability hardening
    # -------------------------------------------------------------------------
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT, UPDATE ON reported_balances TO trustsetu_app;
          GRANT SELECT, INSERT, UPDATE ON rule_runs, findings, finding_records TO trustsetu_app;
          REVOKE DELETE ON rule_runs FROM trustsetu_app;
          REVOKE DELETE ON findings FROM trustsetu_app;
          REVOKE DELETE ON finding_records FROM trustsetu_app;
          REVOKE DELETE ON reported_balances FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    for table in ("reported_balances", "finding_records", "findings", "rule_runs"):
        op.execute(f"DROP POLICY IF EXISTS {table}_org_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_reported_balances_org_grant", "reported_balances")
    op.drop_index("ix_finding_records_expenditure_id", "finding_records")
    op.drop_index("ix_finding_records_finding_id", "finding_records")
    op.drop_index("ix_findings_rule_run_rule_code", "findings")
    op.drop_index("ix_rule_runs_org_fingerprint", "rule_runs")
    op.drop_index("ix_rule_runs_org_grant_status", "rule_runs")
    op.execute("DROP INDEX IF EXISTS finding_records_unique_target_uq")

    op.drop_constraint("findings_org_id_uq", "findings", type_="unique")
    op.drop_constraint("rule_runs_org_id_uq", "rule_runs", type_="unique")
    op.drop_table("reported_balances")
