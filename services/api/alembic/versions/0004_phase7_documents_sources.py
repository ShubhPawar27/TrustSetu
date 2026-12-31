"""
Phase 7 private documents, immutable versions, evidence links, and source provenance hardening.

Adds:
  - documents: (organization_id, id) UQ, document_title_nonblank check
  - document_versions: processing_status, scan_status, scanned_at columns;
                       (organization_id, id) UQ, storage_key UQ,
                       document_checksum_length, document_checksum_hex,
                       document_mime_type_check, document_filename_nonblank,
                       document_processing_status_check, document_scan_status_check,
                       composite scoped FK to documents (organization_id, id),
                       composite lookup indexes
  - funding_receipts, expenditures, review_cases: (organization_id, id) UQ for scoped FKs
  - evidence_links: composite scoped FKs for document_versions and all 5 entity targets,
                    partial unique indexes preventing duplicate links per target,
                    lookup indexes by target
  - source_records: notes column, nonblank source_type/source_name checks,
                    reporting period check, composite scoped FK to document_versions
  - Row-Level Security (RLS) policies on documents, document_versions, evidence_links, source_records
  - Least-privilege role grants/revocations for trustsetu_app (no DELETE on evidence/provenance)
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -----------------------------------------------------------------------
    # 1. Composite (organization_id, id) UQ on evidence link target tables
    # -----------------------------------------------------------------------
    op.create_unique_constraint(
        "funding_receipts_org_id_uq", "funding_receipts", ["organization_id", "id"]
    )
    op.create_unique_constraint(
        "expenditures_org_id_uq", "expenditures", ["organization_id", "id"]
    )
    op.create_unique_constraint(
        "review_cases_org_id_uq", "review_cases", ["organization_id", "id"]
    )

    # -----------------------------------------------------------------------
    # 2. documents hardening
    # -----------------------------------------------------------------------
    op.create_unique_constraint("documents_org_id_uq", "documents", ["organization_id", "id"])
    op.create_check_constraint(
        "document_title_nonblank", "documents", "length(trim(title)) > 0"
    )

    # -----------------------------------------------------------------------
    # 3. document_versions columns, constraints, scoped FK & indexes
    # -----------------------------------------------------------------------
    op.add_column(
        "document_versions",
        sa.Column("processing_status", sa.String(30), nullable=False, server_default="ready"),
    )
    op.add_column(
        "document_versions",
        sa.Column("scan_status", sa.String(30), nullable=False, server_default="not_scanned"),
    )
    op.add_column(
        "document_versions",
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_unique_constraint(
        "document_versions_org_id_uq", "document_versions", ["organization_id", "id"]
    )
    op.create_unique_constraint(
        "document_storage_key_uq", "document_versions", ["storage_key"]
    )
    op.create_check_constraint(
        "document_checksum_length", "document_versions", "length(sha256_checksum) = 64"
    )
    op.create_check_constraint(
        "document_checksum_hex", "document_versions", "sha256_checksum ~ '^[0-9a-f]{64}$'"
    )
    op.create_check_constraint(
        "document_mime_type_check",
        "document_versions",
        "mime_type IN ('application/pdf', 'image/jpeg', 'image/png')",
    )
    op.create_check_constraint(
        "document_filename_nonblank",
        "document_versions",
        "length(trim(original_filename)) > 0",
    )
    op.create_check_constraint(
        "document_processing_status_check",
        "document_versions",
        "processing_status IN ('uploaded', 'scanning', 'ready', 'quarantined', 'failed')",
    )
    op.create_check_constraint(
        "document_scan_status_check",
        "document_versions",
        "scan_status IN ('pending', 'clean', 'infected', 'scan_failed', 'not_scanned')",
    )
    op.create_foreign_key(
        "document_versions_org_doc_fk",
        "document_versions",
        "documents",
        ["organization_id", "document_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "document_versions_org_doc_ver_idx",
        "document_versions",
        ["organization_id", "document_id", "version_number"],
    )
    op.create_index(
        "document_versions_org_sha256_idx",
        "document_versions",
        ["organization_id", "sha256_checksum"],
    )

    # -----------------------------------------------------------------------
    # 4. evidence_links scoped FKs, duplicate prevention & target indexes
    # -----------------------------------------------------------------------
    op.create_foreign_key(
        "evidence_links_org_doc_ver_fk",
        "evidence_links",
        "document_versions",
        ["organization_id", "document_version_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "evidence_links_org_grant_fk",
        "evidence_links",
        "grants",
        ["organization_id", "grant_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "evidence_links_org_receipt_fk",
        "evidence_links",
        "funding_receipts",
        ["organization_id", "funding_receipt_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "evidence_links_org_project_fk",
        "evidence_links",
        "projects",
        ["organization_id", "project_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "evidence_links_org_expenditure_fk",
        "evidence_links",
        "expenditures",
        ["organization_id", "expenditure_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "evidence_links_org_review_case_fk",
        "evidence_links",
        "review_cases",
        ["organization_id", "review_case_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )

    # Prevent duplicate links from same document_version to same entity
    for suffix, col in (
        ("grant", "grant_id"),
        ("receipt", "funding_receipt_id"),
        ("project", "project_id"),
        ("exp", "expenditure_id"),
        ("rc", "review_case_id"),
    ):
        op.execute(
            f"CREATE UNIQUE INDEX evidence_links_ver_{suffix}_uq "
            f"ON evidence_links (organization_id, document_version_id, {col}) "
            f"WHERE {col} IS NOT NULL"
        )
        op.execute(
            f"CREATE INDEX evidence_links_org_{suffix}_idx "
            f"ON evidence_links (organization_id, {col}) "
            f"WHERE {col} IS NOT NULL"
        )

    # -----------------------------------------------------------------------
    # 5. source_records notes, checks, scoped FK & index
    # -----------------------------------------------------------------------
    op.add_column("source_records", sa.Column("notes", sa.Text(), nullable=True))
    op.create_check_constraint(
        "source_type_nonblank", "source_records", "length(trim(source_type)) > 0"
    )
    op.create_check_constraint(
        "source_name_nonblank", "source_records", "length(trim(source_name)) > 0"
    )
    op.create_check_constraint(
        "source_reporting_period_check",
        "source_records",
        "reporting_period_end IS NULL OR reporting_period_start IS NULL "
        "OR reporting_period_end >= reporting_period_start",
    )
    op.create_foreign_key(
        "source_records_org_doc_ver_fk",
        "source_records",
        "document_versions",
        ["organization_id", "document_version_id"],
        ["organization_id", "id"],
        ondelete="RESTRICT",
    )
    op.execute(
        "CREATE INDEX source_records_org_doc_ver_idx "
        "ON source_records (organization_id, document_version_id) "
        "WHERE document_version_id IS NOT NULL"
    )

    # -----------------------------------------------------------------------
    # 6. PostgreSQL Row-Level Security (RLS) on Phase 7 tables
    # -----------------------------------------------------------------------
    for tbl in ("documents", "document_versions", "evidence_links", "source_records"):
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
          GRANT SELECT, INSERT, UPDATE ON documents, document_versions, evidence_links, source_records TO trustsetu_app;
          REVOKE DELETE ON documents, document_versions, evidence_links, source_records FROM trustsetu_app;
          REVOKE UPDATE ON document_versions, evidence_links, source_records FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    for tbl in ("source_records", "evidence_links", "document_versions", "documents"):
        op.execute(f"DROP POLICY IF EXISTS {tbl}_org_isolation ON {tbl}")
        op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY")

    op.drop_index("source_records_org_doc_ver_idx", "source_records")
    op.drop_constraint("source_records_org_doc_ver_fk", "source_records", type_="foreignkey")
    op.drop_constraint("source_reporting_period_check", "source_records", type_="check")
    op.drop_constraint("source_name_nonblank", "source_records", type_="check")
    op.drop_constraint("source_type_nonblank", "source_records", type_="check")
    op.drop_column("source_records", "notes")

    for suffix in ("rc", "exp", "project", "receipt", "grant"):
        op.drop_index(f"evidence_links_org_{suffix}_idx", "evidence_links")
        op.drop_index(f"evidence_links_ver_{suffix}_uq", "evidence_links")

    op.drop_constraint("evidence_links_org_review_case_fk", "evidence_links", type_="foreignkey")
    op.drop_constraint("evidence_links_org_expenditure_fk", "evidence_links", type_="foreignkey")
    op.drop_constraint("evidence_links_org_project_fk", "evidence_links", type_="foreignkey")
    op.drop_constraint("evidence_links_org_receipt_fk", "evidence_links", type_="foreignkey")
    op.drop_constraint("evidence_links_org_grant_fk", "evidence_links", type_="foreignkey")
    op.drop_constraint("evidence_links_org_doc_ver_fk", "evidence_links", type_="foreignkey")

    op.drop_index("document_versions_org_sha256_idx", "document_versions")
    op.drop_index("document_versions_org_doc_ver_idx", "document_versions")
    op.drop_constraint("document_versions_org_doc_fk", "document_versions", type_="foreignkey")
    op.drop_constraint("document_scan_status_check", "document_versions", type_="check")
    op.drop_constraint("document_processing_status_check", "document_versions", type_="check")
    op.drop_constraint("document_filename_nonblank", "document_versions", type_="check")
    op.drop_constraint("document_mime_type_check", "document_versions", type_="check")
    op.drop_constraint("document_checksum_hex", "document_versions", type_="check")
    op.drop_constraint("document_checksum_length", "document_versions", type_="check")
    op.drop_constraint("document_storage_key_uq", "document_versions", type_="unique")
    op.drop_constraint("document_versions_org_id_uq", "document_versions", type_="unique")
    op.drop_column("document_versions", "scanned_at")
    op.drop_column("document_versions", "scan_status")
    op.drop_column("document_versions", "processing_status")

    op.drop_constraint("document_title_nonblank", "documents", type_="check")
    op.drop_constraint("documents_org_id_uq", "documents", type_="unique")

    op.drop_constraint("review_cases_org_id_uq", "review_cases", type_="unique")
    op.drop_constraint("expenditures_org_id_uq", "expenditures", type_="unique")
    op.drop_constraint("funding_receipts_org_id_uq", "funding_receipts", type_="unique")
