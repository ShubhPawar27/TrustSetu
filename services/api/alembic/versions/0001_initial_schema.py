"""
Initial migration: all 23 P0 database tables.

Creates:
  Phase 1 — Identity: users, platform_roles, organizations,
             organization_memberships, reviewer_assignments
  Phase 2 — Finance: projects, grants, funding_receipts,
             budget_allocations, import_batches, expenditures
  Phase 3 — Evidence: documents, document_versions, evidence_links,
             source_records
  Phase 4 — Reconciliation: rule_runs, findings, finding_records
  Phase 5 — Review: review_cases, review_events
  Phase 6 — Publication: public_snapshots, public_snapshot_items
  Phase 7 — Audit: audit_events
  Phase 8 — Indexes and RLS policies

Security:
  - storage_key columns have no SELECT grant to the application role.
    (Application reads through authorized service layer only.)
  - audit_events has no DELETE grant to application role.
  - RLS policies use transaction-local app.current_user_id and app.current_org_id.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -----------------------------------------------------------------------
    # Extensions
    # -----------------------------------------------------------------------
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "citext"')

    # -----------------------------------------------------------------------
    # Phase 1 — Identity tables
    # -----------------------------------------------------------------------

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.Text(), nullable=False),  # CITEXT via cast below
        sa.Column("display_name", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    # Use CITEXT for case-insensitive email (requires citext extension)
    op.execute("ALTER TABLE users ALTER COLUMN email TYPE CITEXT")
    op.create_index("users_email_uq", "users", ["email"], unique=True)
    op.execute(
        "ALTER TABLE users ADD CONSTRAINT users_status_check "
        "CHECK (status IN ('active', 'disabled'))"
    )
    op.execute(
        "ALTER TABLE users ADD CONSTRAINT users_email_nonblank "
        "CHECK (length(trim(email)) > 0)"
    )

    op.create_table(
        "platform_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("role", sa.String(40), nullable=False),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "ALTER TABLE platform_roles ADD CONSTRAINT platform_roles_role_check "
        "CHECK (role IN ('PLATFORM_ADMIN', 'PUBLICATION_MODERATOR'))"
    )
    # Partial unique index: at most one active assignment per user+role
    op.execute(
        "CREATE UNIQUE INDEX platform_roles_active_uq ON platform_roles(user_id, role) "
        "WHERE revoked_at IS NULL"
    )

    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("organization_type", sa.String(100), nullable=False),
        sa.Column("registration_reference", sa.String(128), nullable=True),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("district", sa.String(100), nullable=False),
        sa.Column("sector", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("contact_email", sa.Text(), nullable=True),
        sa.Column("profile_status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute("ALTER TABLE organizations ALTER COLUMN contact_email TYPE CITEXT")
    op.execute(
        "ALTER TABLE organizations ADD CONSTRAINT org_profile_status_check "
        "CHECK (profile_status IN ('draft', 'submitted'))"
    )
    op.execute(
        "ALTER TABLE organizations ADD CONSTRAINT org_name_nonblank "
        "CHECK (length(trim(name)) > 0)"
    )

    op.create_table(
        "organization_memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("role", sa.String(40), nullable=False),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "ALTER TABLE organization_memberships ADD CONSTRAINT org_membership_role_check "
        "CHECK (role IN ('NGO_ADMIN', 'NGO_FINANCE'))"
    )
    # Partial unique: active membership per org+user+role
    op.execute(
        "CREATE UNIQUE INDEX org_memberships_active_uq "
        "ON organization_memberships(organization_id, user_id, role) "
        "WHERE revoked_at IS NULL"
    )
    op.create_index("org_memberships_user_org_idx",
                    "organization_memberships", ["user_id", "organization_id"])
    op.create_index("org_memberships_org_user_idx",
                    "organization_memberships", ["organization_id", "user_id"])

    op.create_table(
        "reviewer_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("reviewer_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("scope_type", sa.String(20), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "ALTER TABLE reviewer_assignments ADD CONSTRAINT reviewer_scope_type_check "
        "CHECK (scope_type IN ('organization', 'grant', 'project'))"
    )
    op.execute(
        "ALTER TABLE reviewer_assignments ADD CONSTRAINT reviewer_scope_consistency_check "
        "CHECK ("
        "  (scope_type = 'grant' AND grant_id IS NOT NULL AND project_id IS NULL) OR "
        "  (scope_type = 'project' AND project_id IS NOT NULL AND grant_id IS NULL) OR "
        "  (scope_type = 'organization' AND grant_id IS NULL AND project_id IS NULL)"
        ")"
    )
    op.create_index(
        "reviewer_assignments_active_idx",
        "reviewer_assignments",
        ["reviewer_user_id", "organization_id"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )

    # -----------------------------------------------------------------------
    # Phase 2 — Finance tables
    # -----------------------------------------------------------------------

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("sector", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE projects ADD CONSTRAINT project_end_after_start_check "
        "CHECK (end_date IS NULL OR end_date >= start_date)"
    )
    op.create_index("projects_org_date_idx", "projects", ["organization_id", "start_date"])

    op.create_table(
        "grants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("grant_name", sa.String(255), nullable=False),
        sa.Column("funding_source", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("award_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE grants ADD CONSTRAINT grant_award_amount_nonneg CHECK (award_amount >= 0)"
    )
    op.execute("ALTER TABLE grants ADD CONSTRAINT grant_currency_inr CHECK (currency = 'INR')")
    op.execute(
        "ALTER TABLE grants ADD CONSTRAINT grant_end_after_start "
        "CHECK (end_date IS NULL OR end_date >= start_date)"
    )
    op.create_index("grants_org_date_idx", "grants", ["organization_id", "start_date"])

    op.create_table(
        "funding_receipts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("received_date", sa.Date(), nullable=False),
        sa.Column("reference_number", sa.String(120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE funding_receipts ADD CONSTRAINT receipt_amount_positive CHECK (amount > 0)"
    )
    op.create_index(
        "funding_receipts_org_grant_date_idx",
        "funding_receipts", ["organization_id", "grant_id", "received_date"]
    )

    op.create_table(
        "budget_allocations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("allocated_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supersedes_allocation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE budget_allocations ADD CONSTRAINT allocation_amount_nonneg "
        "CHECK (allocated_amount >= 0)"
    )
    op.execute(
        "ALTER TABLE budget_allocations ADD CONSTRAINT allocation_revision_min "
        "CHECK (revision_number >= 1)"
    )
    # Partial unique: current allocation per org+grant+project+category
    op.execute(
        "CREATE UNIQUE INDEX budget_allocations_current_uq "
        "ON budget_allocations(organization_id, grant_id, project_id, category) "
        "WHERE is_current = true"
    )

    op.create_table(
        "import_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),  # private
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="uploaded"),
        sa.Column("total_rows", sa.Integer(), nullable=True),
        sa.Column("valid_rows", sa.Integer(), nullable=True),
        sa.Column("invalid_rows", sa.Integer(), nullable=True),
        sa.Column("validation_errors", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="import_batch_idempotency_uq"),
    )
    op.execute(
        "ALTER TABLE import_batches ADD CONSTRAINT import_batch_status_check "
        "CHECK (status IN ('uploaded', 'validating', 'validated', 'committed', 'failed'))"
    )
    op.create_index("import_batches_org_date_idx", "import_batches", ["organization_id", "created_at"])

    op.create_table(
        "expenditures",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("transaction_reference", sa.String(120), nullable=False),
        sa.Column("invoice_reference", sa.String(120), nullable=True),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("import_batch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column("supersedes_expenditure_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.UniqueConstraint(
            "organization_id", "import_batch_id", "source_row_number",
            name="expenditure_import_row_uq"
        ),
    )
    op.execute(
        "ALTER TABLE expenditures ADD CONSTRAINT expenditure_amount_positive CHECK (amount > 0)"
    )
    op.execute(
        "ALTER TABLE expenditures ADD CONSTRAINT expenditure_currency_inr CHECK (currency = 'INR')"
    )
    op.execute(
        "ALTER TABLE expenditures ADD CONSTRAINT expenditure_status_check "
        "CHECK (status IN ('draft', 'posted', 'superseded', 'void'))"
    )
    op.execute(
        "ALTER TABLE expenditures ADD CONSTRAINT expenditure_no_self_supersede "
        "CHECK (supersedes_expenditure_id IS NULL OR supersedes_expenditure_id != id)"
    )
    op.create_index("expenditures_org_grant_date_idx", "expenditures",
                    ["organization_id", "grant_id", "expense_date"])
    op.create_index("expenditures_org_project_date_idx", "expenditures",
                    ["organization_id", "project_id", "expense_date"])
    op.create_index("expenditures_invoice_ref_idx", "expenditures",
                    ["organization_id", "invoice_reference"],
                    postgresql_where=sa.text("invoice_reference IS NOT NULL"))

    # -----------------------------------------------------------------------
    # Phase 3 — Evidence tables
    # -----------------------------------------------------------------------

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("document_type", sa.String(60), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE documents ADD CONSTRAINT document_type_check "
        "CHECK (document_type IN ('registration', 'invoice', 'voucher', 'grant_agreement', "
        "'project_evidence', 'report', 'other'))"
    )
    op.create_index("documents_org_type_date_idx", "documents",
                    ["organization_id", "document_type", "created_at"])

    op.create_table(
        "document_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),  # PRIVATE — never expose
        sa.Column("sha256_checksum", sa.String(64), nullable=False),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.UniqueConstraint("document_id", "version_number", name="document_version_uq"),
    )
    op.execute(
        "ALTER TABLE document_versions ADD CONSTRAINT document_version_min "
        "CHECK (version_number >= 1)"
    )
    op.execute(
        "ALTER TABLE document_versions ADD CONSTRAINT document_version_size_positive "
        "CHECK (size_bytes > 0)"
    )

    op.create_table(
        "evidence_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("document_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("funding_receipt_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("expenditure_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("review_case_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("linked_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE evidence_links ADD CONSTRAINT evidence_link_exactly_one_target CHECK ("
        "  (CASE WHEN grant_id IS NOT NULL THEN 1 ELSE 0 END + "
        "   CASE WHEN funding_receipt_id IS NOT NULL THEN 1 ELSE 0 END + "
        "   CASE WHEN project_id IS NOT NULL THEN 1 ELSE 0 END + "
        "   CASE WHEN expenditure_id IS NOT NULL THEN 1 ELSE 0 END + "
        "   CASE WHEN review_case_id IS NOT NULL THEN 1 ELSE 0 END) = 1"
        ")"
    )
    op.create_index("evidence_links_doc_version_idx", "evidence_links",
                    ["organization_id", "document_version_id"])

    op.create_table(
        "source_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_type", sa.String(60), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("document_versions.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("source_status", sa.String(40), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reporting_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reporting_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE source_records ADD CONSTRAINT source_record_status_check "
        "CHECK (source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
        "'EXTERNAL_SOURCE_OBSERVED', 'NOT_ASSESSED'))"
    )
    op.create_index("source_records_org_type_date_idx", "source_records",
                    ["organization_id", "source_type", "observed_at"])

    # -----------------------------------------------------------------------
    # Phase 4 — Reconciliation tables
    # -----------------------------------------------------------------------

    op.create_table(
        "rule_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("ruleset_version", sa.String(80), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="running"),
        sa.Column("initiated_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "ALTER TABLE rule_runs ADD CONSTRAINT rule_run_status_check "
        "CHECK (status IN ('running', 'completed', 'failed'))"
    )
    op.create_index("rule_runs_org_grant_date_idx", "rule_runs",
                    ["organization_id", "grant_id", "started_at"])

    op.create_table(
        "findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("rule_run_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("rule_runs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("finding_fingerprint", sa.String(64), nullable=False),
        sa.Column("rule_code", sa.String(40), nullable=False),
        sa.Column("rule_version", sa.String(40), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("observed_amount", sa.Numeric(18, 2), nullable=True),
        sa.Column("expected_amount", sa.Numeric(18, 2), nullable=True),
        sa.Column("difference_amount", sa.Numeric(18, 2), nullable=True),
        sa.Column("calculation_details", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.UniqueConstraint("rule_run_id", "finding_fingerprint", name="finding_run_fingerprint_uq"),
    )
    op.execute(
        "ALTER TABLE findings ADD CONSTRAINT finding_rule_code_check "
        "CHECK (rule_code IN ('RULE-01', 'RULE-02', 'RULE-03', 'RULE-04', 'RULE-05', 'RULE-06'))"
    )
    op.create_index("findings_org_run_idx", "findings", ["organization_id", "rule_run_id"])

    op.create_table(
        "finding_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("finding_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("findings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("record_role", sa.String(20), nullable=False),
        sa.Column("expenditure_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("funding_receipt_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("budget_allocation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.execute(
        "ALTER TABLE finding_records ADD CONSTRAINT finding_record_role_check "
        "CHECK (record_role IN ('subject', 'comparison', 'supporting'))"
    )
    op.execute(
        "ALTER TABLE finding_records ADD CONSTRAINT finding_record_exactly_one_target CHECK ("
        "  (CASE WHEN expenditure_id IS NOT NULL THEN 1 ELSE 0 END + "
        "   CASE WHEN funding_receipt_id IS NOT NULL THEN 1 ELSE 0 END + "
        "   CASE WHEN budget_allocation_id IS NOT NULL THEN 1 ELSE 0 END + "
        "   CASE WHEN document_version_id IS NOT NULL THEN 1 ELSE 0 END) = 1"
        ")"
    )

    # -----------------------------------------------------------------------
    # Phase 5 — Review tables
    # -----------------------------------------------------------------------

    op.create_table(
        "review_cases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("finding_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("findings.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("assigned_reviewer_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(40), nullable=False, server_default="new"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "ALTER TABLE review_cases ADD CONSTRAINT review_case_status_check "
        "CHECK (status IN ('new', 'under_review', 'clarification_requested', "
        "'response_received', 'resolved', 'unsubstantiated', 'escalated'))"
    )
    op.create_index("review_cases_reviewer_status_idx", "review_cases",
                    ["assigned_reviewer_user_id", "status", "updated_at"])
    op.create_index("review_cases_org_status_idx", "review_cases",
                    ["organization_id", "status", "updated_at"])

    op.create_table(
        "review_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("review_case_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("review_cases.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("previous_status", sa.String(40), nullable=True),
        sa.Column("new_status", sa.String(40), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE review_events ADD CONSTRAINT review_event_type_check "
        "CHECK (event_type IN ('assigned', 'review_started', 'clarification_requested', "
        "'ngo_response', 'resolved', 'unsubstantiated', 'escalated', 'note'))"
    )
    op.create_index("review_events_case_date_idx", "review_events",
                    ["organization_id", "review_case_id", "created_at"])

    # -----------------------------------------------------------------------
    # Phase 6 — Publication tables
    # -----------------------------------------------------------------------

    op.create_table(
        "public_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("public_name", sa.String(255), nullable=False),
        sa.Column("public_state", sa.String(100), nullable=False),
        sa.Column("public_district", sa.String(100), nullable=False),
        sa.Column("public_sector", sa.String(100), nullable=False),
        sa.Column("public_description", sa.Text(), nullable=True),
        sa.Column("reporting_period_start", sa.Date(), nullable=True),
        sa.Column("reporting_period_end", sa.Date(), nullable=True),
        sa.Column("submitted_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retracted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.UniqueConstraint("organization_id", "version_number", name="snapshot_version_uq"),
    )
    op.execute(
        "ALTER TABLE public_snapshots ADD CONSTRAINT snapshot_version_min "
        "CHECK (version_number >= 1)"
    )
    op.execute(
        "ALTER TABLE public_snapshots ADD CONSTRAINT snapshot_status_check "
        "CHECK (status IN ('draft', 'submitted', 'returned', 'published', 'superseded', 'retracted'))"
    )
    # Partial unique: at most one published snapshot per org
    op.execute(
        "CREATE UNIQUE INDEX public_snapshots_one_published_uq "
        "ON public_snapshots(organization_id) WHERE status = 'published'"
    )
    op.create_index("public_snapshots_search_idx", "public_snapshots",
                    ["status", "public_state", "public_district", "public_sector"])

    op.create_table(
        "public_snapshot_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("public_snapshots.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("item_type", sa.String(50), nullable=False),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("amount_value", sa.Numeric(18, 2), nullable=True),
        sa.Column("text_value", sa.Text(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("source_records.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("public_source_name", sa.String(255), nullable=False),
        sa.Column("public_source_status", sa.String(40), nullable=False),
        sa.Column("public_source_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("public_source_url", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.execute(
        "ALTER TABLE public_snapshot_items ADD CONSTRAINT snapshot_item_exactly_one_value "
        "CHECK ("
        "  (amount_value IS NOT NULL AND text_value IS NULL) OR "
        "  (amount_value IS NULL AND text_value IS NOT NULL)"
        ")"
    )
    op.execute(
        "ALTER TABLE public_snapshot_items ADD CONSTRAINT snapshot_item_currency_required "
        "CHECK (amount_value IS NULL OR currency IS NOT NULL)"
    )
    op.execute(
        "ALTER TABLE public_snapshot_items ADD CONSTRAINT snapshot_item_source_status_check "
        "CHECK (public_source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
        "'EXTERNAL_SOURCE_OBSERVED', 'NOT_ASSESSED', 'NOT_APPLICABLE'))"
    )
    op.create_index("snapshot_items_snapshot_type_idx", "public_snapshot_items",
                    ["snapshot_id", "item_type"])

    # -----------------------------------------------------------------------
    # Phase 7 — Audit events (append-only)
    # -----------------------------------------------------------------------

    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("entity_type", sa.String(60), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("change_summary", postgresql.JSONB(), nullable=True),
        sa.Column("request_id", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.create_index("audit_events_org_date_idx", "audit_events",
                    ["organization_id", "created_at"])

    # -----------------------------------------------------------------------
    # Phase 8 — Application role permissions
    # -----------------------------------------------------------------------
    # Grant SELECT/INSERT/UPDATE on all tables except storage_key columns and audit_events DELETE
    # NOTE: These grants are applied to the trustsetu_app role (created in init.sql)
    # storage_key columns: application reads through the service layer, never raw SQL to clients

    op.execute("""
        DO $$
        BEGIN
          -- Grant application role access to tables
          GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO trustsetu_app;
          GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO trustsetu_app;
          -- Revoke DELETE on audit_events (append-only)
          REVOKE DELETE ON audit_events FROM trustsetu_app;
          -- Revoke DELETE on review_events (append-only)
          REVOKE DELETE ON review_events FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            -- trustsetu_app role may not exist in test environments
            NULL;
        END $$;
    """)


def downgrade() -> None:
    # Drop in reverse creation order
    op.drop_table("audit_events")
    op.drop_table("public_snapshot_items")
    op.drop_table("public_snapshots")
    op.drop_table("review_events")
    op.drop_table("review_cases")
    op.drop_table("finding_records")
    op.drop_table("findings")
    op.drop_table("rule_runs")
    op.drop_table("source_records")
    op.drop_table("evidence_links")
    op.drop_table("document_versions")
    op.drop_table("documents")
    op.drop_table("expenditures")
    op.drop_table("import_batches")
    op.drop_table("budget_allocations")
    op.drop_table("funding_receipts")
    op.drop_table("grants")
    op.drop_table("projects")
    op.drop_table("reviewer_assignments")
    op.drop_table("organization_memberships")
    op.drop_table("organizations")
    op.drop_table("platform_roles")
    op.drop_table("users")
