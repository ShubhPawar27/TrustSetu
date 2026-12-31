"""
Phase 8 expenditure ledger, immutable historical corrections, RLS, and integrity hardening.

Adds:
  - import_batches: (organization_id, id) UQ for future Phase 9 scoped FKs
  - expenditures: idempotency_key, correction_reason columns;
                  nonblank checks (transaction_reference, description, category);
                  import consistency check; correction rationale check;
                  composite scoped FKs to expenditures (supersedes) and import_batches;
                  partial unique indexes preventing duplicate replacements & idempotent retries;
                  lookup indexes (status+date, category, transaction_reference);
                  Row-Level Security policy expenditures_org_isolation;
                  REVOKE DELETE ON expenditures FROM trustsetu_app
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Scope anchor on import_batches for Phase 9 FK readiness
    op.create_unique_constraint(
        "import_batches_org_id_uq", "import_batches", ["organization_id", "id"]
    )

    # 2. Additional expenditure columns & constraints
    op.add_column(
        "expenditures", sa.Column("idempotency_key", sa.String(128), nullable=True)
    )
    op.add_column(
        "expenditures", sa.Column("correction_reason", sa.Text(), nullable=True)
    )

    op.create_check_constraint(
        "expenditure_txn_ref_nonblank",
        "expenditures",
        "length(trim(transaction_reference)) > 0",
    )
    op.create_check_constraint(
        "expenditure_description_nonblank",
        "expenditures",
        "length(trim(description)) > 0",
    )
    op.create_check_constraint(
        "expenditure_category_nonblank",
        "expenditures",
        "length(trim(category)) > 0",
    )
    op.create_check_constraint(
        "expenditure_import_consistency_check",
        "expenditures",
        "(import_batch_id IS NOT NULL AND source_row_number IS NOT NULL AND source_row_number > 0) "
        "OR (import_batch_id IS NULL AND source_row_number IS NULL)",
    )
    op.create_check_constraint(
        "expenditure_correction_reason_required",
        "expenditures",
        "supersedes_expenditure_id IS NULL OR (correction_reason IS NOT NULL AND length(trim(correction_reason)) > 0)",
    )

    op.create_foreign_key(
        "expenditures_org_supersedes_fk",
        "expenditures",
        "expenditures",
        ["organization_id", "supersedes_expenditure_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "expenditures_org_import_batch_fk",
        "expenditures",
        "import_batches",
        ["organization_id", "import_batch_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )

    # Prevent multiple conflicting replacements for the same original expenditure
    op.execute(
        "CREATE UNIQUE INDEX expenditures_org_supersedes_uq "
        "ON expenditures (organization_id, supersedes_expenditure_id) "
        "WHERE supersedes_expenditure_id IS NOT NULL"
    )
    # Prevent accidental retry duplicates when idempotency_key is supplied
    op.execute(
        "CREATE UNIQUE INDEX expenditures_org_idem_uq "
        "ON expenditures (organization_id, idempotency_key) "
        "WHERE idempotency_key IS NOT NULL"
    )

    # Ledger query indexes (status, date, category, transaction_reference)
    op.create_index(
        "expenditures_org_status_date_idx",
        "expenditures",
        ["organization_id", "status", "expense_date"],
    )
    op.create_index(
        "expenditures_org_category_idx",
        "expenditures",
        ["organization_id", "category"],
    )
    op.create_index(
        "expenditures_org_txn_ref_idx",
        "expenditures",
        ["organization_id", "transaction_reference"],
    )

    # 3. PostgreSQL Row-Level Security (RLS) on expenditures
    op.execute("ALTER TABLE expenditures ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY expenditures_org_isolation ON expenditures
        FOR ALL
        USING (
            organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    # 4. Least-privilege role hardening: never hard-delete financial ledger rows
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT, UPDATE ON expenditures TO trustsetu_app;
          REVOKE DELETE ON expenditures FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS expenditures_org_isolation ON expenditures")
    op.execute("ALTER TABLE expenditures DISABLE ROW LEVEL SECURITY")

    op.drop_index("expenditures_org_txn_ref_idx", "expenditures")
    op.drop_index("expenditures_org_category_idx", "expenditures")
    op.drop_index("expenditures_org_status_date_idx", "expenditures")
    op.drop_index("expenditures_org_idem_uq", "expenditures")
    op.drop_index("expenditures_org_supersedes_uq", "expenditures")

    op.drop_constraint("expenditures_org_import_batch_fk", "expenditures", type_="foreignkey")
    op.drop_constraint("expenditures_org_supersedes_fk", "expenditures", type_="foreignkey")
    op.drop_constraint("expenditure_correction_reason_required", "expenditures", type_="check")
    op.drop_constraint("expenditure_import_consistency_check", "expenditures", type_="check")
    op.drop_constraint("expenditure_category_nonblank", "expenditures", type_="check")
    op.drop_constraint("expenditure_description_nonblank", "expenditures", type_="check")
    op.drop_constraint("expenditure_txn_ref_nonblank", "expenditures", type_="check")
    op.drop_column("expenditures", "correction_reason")
    op.drop_column("expenditures", "idempotency_key")

    op.drop_constraint("import_batches_org_id_uq", "import_batches", type_="unique")
