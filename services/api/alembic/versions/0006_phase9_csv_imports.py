"""
Phase 9 CSV expenditure imports hardening, RLS, and least-privilege constraints.

Adds to import_batches:
  - storage_key unique constraint (import_batches_storage_key_uq)
  - Non-negative valid_rows / invalid_rows checks + total_rows = valid_rows + invalid_rows consistency
  - SHA-256 hex format check, filename nonblank check, idempotency_key nonblank check
  - Committed invariant check (committed requires committed_at != NULL, invalid_rows = 0)
  - Organization/status and organization/file_sha256 lookup indexes
  - Row-Level Security policy import_batches_org_isolation
  - Least-privilege role grants/revocations for trustsetu_app (no DELETE on import_batches)
"""

from __future__ import annotations

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "import_batches_storage_key_uq", "import_batches", ["storage_key"]
    )
    op.create_check_constraint(
        "import_batch_valid_rows_nonneg",
        "import_batches",
        "valid_rows IS NULL OR valid_rows >= 0",
    )
    op.create_check_constraint(
        "import_batch_invalid_rows_nonneg",
        "import_batches",
        "invalid_rows IS NULL OR invalid_rows >= 0",
    )
    op.create_check_constraint(
        "import_batch_row_counts_consistent",
        "import_batches",
        "(total_rows IS NULL AND valid_rows IS NULL AND invalid_rows IS NULL) "
        "OR (total_rows IS NOT NULL AND valid_rows IS NOT NULL AND invalid_rows IS NOT NULL "
        "AND total_rows = valid_rows + invalid_rows)",
    )
    op.create_check_constraint(
        "import_batch_sha256_check",
        "import_batches",
        "length(file_sha256) = 64 AND file_sha256 ~ '^[0-9a-f]{64}$'",
    )
    op.create_check_constraint(
        "import_batch_filename_nonblank",
        "import_batches",
        "length(trim(original_filename)) > 0",
    )
    op.create_check_constraint(
        "import_batch_idem_nonblank",
        "import_batches",
        "length(trim(idempotency_key)) > 0",
    )
    op.create_check_constraint(
        "import_batch_committed_check",
        "import_batches",
        "(status = 'committed' AND committed_at IS NOT NULL AND invalid_rows = 0 "
        "AND valid_rows IS NOT NULL AND total_rows IS NOT NULL) "
        "OR (status != 'committed' AND committed_at IS NULL)",
    )

    op.create_index(
        "import_batches_org_status_idx",
        "import_batches",
        ["organization_id", "status", "created_at"],
    )
    op.create_index(
        "import_batches_org_sha256_idx",
        "import_batches",
        ["organization_id", "file_sha256"],
    )

    # Row-Level Security on import_batches
    op.execute("ALTER TABLE import_batches ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY import_batches_org_isolation ON import_batches
        FOR ALL
        USING (
            organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
        )
    """)

    # Least-privilege role hardening: never hard-delete import batch provenance
    op.execute("""
        DO $$
        BEGIN
          GRANT SELECT, INSERT, UPDATE ON import_batches TO trustsetu_app;
          REVOKE DELETE ON import_batches FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS import_batches_org_isolation ON import_batches")
    op.execute("ALTER TABLE import_batches DISABLE ROW LEVEL SECURITY")

    op.drop_index("import_batches_org_sha256_idx", "import_batches")
    op.drop_index("import_batches_org_status_idx", "import_batches")

    op.drop_constraint("import_batch_committed_check", "import_batches", type_="check")
    op.drop_constraint("import_batch_idem_nonblank", "import_batches", type_="check")
    op.drop_constraint("import_batch_filename_nonblank", "import_batches", type_="check")
    op.drop_constraint("import_batch_sha256_check", "import_batches", type_="check")
    op.drop_constraint("import_batch_row_counts_consistent", "import_batches", type_="check")
    op.drop_constraint("import_batch_invalid_rows_nonneg", "import_batches", type_="check")
    op.drop_constraint("import_batch_valid_rows_nonneg", "import_batches", type_="check")
    op.drop_constraint("import_batches_storage_key_uq", "import_batches", type_="unique")
