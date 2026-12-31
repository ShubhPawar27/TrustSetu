"""Phase 17 — Real-World Data Sources, Multi-Format Ingestion Staging,
Registrations, Addresses, Schemes, Agencies, Installments, Expanded GrantTrace Rules,
and Environment Isolation (`real_world` vs `synthetic_demo`).

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-04
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Reference & master tables (funding_agencies, government_schemes, donors, data_sources)
    op.create_table(
        "funding_agencies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("agency_type", sa.String(40), nullable=False),
        sa.Column("country_code", sa.CHAR(2), nullable=False, server_default="IN"),
        sa.Column("external_identifier", sa.String(128), nullable=True),
        sa.Column("website_url", sa.Text(), nullable=True),
        sa.Column("license_info", sa.String(255), nullable=True),
        sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="funding_agency_name_nonblank"),
        sa.CheckConstraint(
            "agency_type IN ('indian_government', 'csr_corporate', 'international_multilateral', "
            "'international_ngo', 'domestic_foundation', 'other')",
            name="funding_agency_type_check",
        ),
        sa.CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="funding_agency_env_check"),
    )

    op.create_table(
        "government_schemes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("scheme_code", sa.String(80), nullable=True),
        sa.Column("scheme_name", sa.String(255), nullable=False),
        sa.Column("ministry_or_department", sa.String(255), nullable=True),
        sa.Column("agency_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("funding_agencies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sector", sa.String(120), nullable=True),
        sa.Column("financial_year", sa.String(20), nullable=True),
        sa.Column("official_url", sa.Text(), nullable=True),
        sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(scheme_name)) > 0", name="gov_scheme_name_nonblank"),
        sa.CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="gov_scheme_env_check"),
    )

    op.create_table(
        "donors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("donor_type", sa.String(40), nullable=False),
        sa.Column("country_code", sa.CHAR(2), nullable=False, server_default="IN"),
        sa.Column("registration_or_cin", sa.String(128), nullable=True),
        sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="donor_name_nonblank"),
        sa.CheckConstraint(
            "donor_type IN ('government', 'corporate_csr', 'international_donor', 'foundation', 'individual', 'other')",
            name="donor_type_check",
        ),
        sa.CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="donor_env_check"),
    )

    op.create_table(
        "data_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("source_key", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(180), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("official_url", sa.Text(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("license_name", sa.String(160), nullable=True),
        sa.Column("auth_requirement", sa.String(160), nullable=True),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("supported_formats", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("rate_limit_notes", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('indian_government', 'international_open_data', 'manual_import', 'synthetic')",
            name="data_source_category_check",
        ),
        sa.CheckConstraint(
            "status IN ('PUBLIC_DATA_AVAILABLE', 'API_KEY_REQUIRED', 'GOVERNMENT_APPROVAL_REQUIRED', "
            "'ACCESS_PENDING', 'NO_PUBLIC_API', 'MANUAL_IMPORT_AVAILABLE', 'SYNTHETIC_CONTRACT_ONLY')",
            name="data_source_status_check",
        ),
        sa.CheckConstraint(
            "data_origin IN ('OFFICIAL_PUBLIC', 'AUTHORIZED_GOVERNMENT', 'INTERNATIONAL_PUBLIC', "
            "'NGO_SUBMITTED', 'THIRD_PARTY_PUBLIC', 'SYNTHETIC_DEMO')",
            name="data_source_origin_check",
        ),
    )

    # 2. Extend organizations
    op.add_column("organizations", sa.Column("darpan_id", sa.String(64), nullable=True))
    op.add_column("organizations", sa.Column("registration_number", sa.String(128), nullable=True))
    op.add_column("organizations", sa.Column("registration_type", sa.String(80), nullable=True))
    op.add_column("organizations", sa.Column("registration_date", sa.Date(), nullable=True))
    op.add_column("organizations", sa.Column("fcra_status", sa.String(40), nullable=True))
    op.add_column("organizations", sa.Column("fcra_registration_number", sa.String(80), nullable=True))
    op.add_column("organizations", sa.Column("address_line", sa.Text(), nullable=True))
    op.add_column("organizations", sa.Column("pincode", sa.String(16), nullable=True))
    op.add_column(
        "organizations",
        sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"),
    )
    op.add_column("organizations", sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        "org_environment_scope_check",
        "organizations",
        "environment_scope IN ('real_world', 'synthetic_demo')",
    )
    op.create_check_constraint(
        "org_fcra_status_check",
        "organizations",
        "fcra_status IS NULL OR fcra_status IN ('active', 'expired', 'prior_permission', 'cancelled', 'not_applicable', 'verification_pending')",
    )

    # 3. organization_registrations & organization_addresses
    op.create_table(
        "organization_registrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("registration_authority", sa.String(120), nullable=False),
        sa.Column("registration_type", sa.String(80), nullable=False),
        sa.Column("registration_number", sa.String(128), nullable=False),
        sa.Column("registration_date", sa.Date(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("status", sa.String(40), nullable=False, server_default="verification_pending"),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("source_records.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "registration_type", "registration_number", name="org_reg_unique"),
        sa.CheckConstraint(
            "status IN ('active', 'expired', 'pending', 'verification_pending', 'cancelled')",
            name="org_reg_status_check",
        ),
    )

    op.create_table(
        "organization_addresses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("address_type", sa.String(40), nullable=False, server_default="registered"),
        sa.Column("address_line", sa.Text(), nullable=True),
        sa.Column("city", sa.String(120), nullable=True),
        sa.Column("district", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("pincode", sa.String(16), nullable=True),
        sa.Column("country_code", sa.CHAR(2), nullable=False, server_default="IN"),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "address_type IN ('registered', 'operational', 'correspondence')",
            name="org_addr_type_check",
        ),
    )

    # 4. Extend grants, grant_installments, funding_receipts, expenditures
    op.drop_constraint("grant_currency_inr", "grants", type_="check")
    op.create_check_constraint(
        "grant_currency_iso_check",
        "grants",
        "length(currency) = 3 AND currency ~ '^[A-Z]{3}$'",
    )
    op.add_column("grants", sa.Column("financial_year", sa.String(20), nullable=True))
    op.add_column(
        "grants",
        sa.Column("funding_category", sa.String(40), nullable=False, server_default="indian_gov_grant"),
    )
    op.add_column("grants", sa.Column("funding_agency_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("funding_agencies.id", ondelete="SET NULL"), nullable=True))
    op.add_column("grants", sa.Column("scheme_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("government_schemes.id", ondelete="SET NULL"), nullable=True))
    op.add_column("grants", sa.Column("donor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("donors.id", ondelete="SET NULL"), nullable=True))
    op.add_column("grants", sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("grants", sa.Column("sanctioned_amount", sa.Numeric(18, 2), nullable=True))
    op.add_column("grants", sa.Column("released_amount", sa.Numeric(18, 2), nullable=True))
    op.add_column("grants", sa.Column("opening_balance", sa.Numeric(18, 2), nullable=False, server_default="0.00"))
    op.add_column("grants", sa.Column("refunds_amount", sa.Numeric(18, 2), nullable=False, server_default="0.00"))
    op.add_column("grants", sa.Column("other_inflows", sa.Numeric(18, 2), nullable=False, server_default="0.00"))
    op.add_column("grants", sa.Column("other_outflows", sa.Numeric(18, 2), nullable=False, server_default="0.00"))
    op.add_column("grants", sa.Column("inr_conversion_rate", sa.Numeric(18, 6), nullable=True))
    op.add_column("grants", sa.Column("grant_conditions", sa.Text(), nullable=True))
    op.add_column("grants", sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"))
    op.add_column("grants", sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_check_constraint(
        "grant_funding_category_check",
        "grants",
        "funding_category IN ('indian_gov_grant', 'csr', 'international_development', 'domestic_philanthropy', 'other')",
    )
    op.create_check_constraint(
        "grant_env_scope_check",
        "grants",
        "environment_scope IN ('real_world', 'synthetic_demo')",
    )

    op.create_table(
        "grant_installments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("installment_number", sa.Integer(), nullable=False),
        sa.Column("tranche_reference", sa.String(120), nullable=True),
        sa.Column("financial_year", sa.String(20), nullable=True),
        sa.Column("sanctioned_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("released_amount", sa.Numeric(18, 2), nullable=True),
        sa.Column("release_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.CHAR(3), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(30), nullable=False, server_default="planned"),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("source_records.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "grant_id", "installment_number", name="grant_installment_num_uq"),
        sa.CheckConstraint("installment_number >= 1", name="grant_installment_num_min"),
        sa.CheckConstraint("sanctioned_amount >= 0", name="grant_installment_sanctioned_nonneg"),
        sa.CheckConstraint("released_amount IS NULL OR released_amount >= 0", name="grant_installment_released_nonneg"),
        sa.CheckConstraint("status IN ('planned', 'released', 'received', 'cancelled')", name="grant_installment_status_check"),
        sa.ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="grant_installments_org_grant_fk",
            ondelete="RESTRICT",
        ),
    )

    op.add_column("funding_receipts", sa.Column("currency", sa.CHAR(3), nullable=False, server_default="INR"))
    op.add_column("funding_receipts", sa.Column("financial_year", sa.String(20), nullable=True))
    op.add_column("funding_receipts", sa.Column("data_origin", sa.String(40), nullable=False, server_default="NGO_SUBMITTED"))
    op.add_column("funding_receipts", sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("funding_receipts", sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"))

    op.drop_constraint("expenditure_currency_inr", "expenditures", type_="check")
    op.create_check_constraint(
        "expenditure_currency_iso_check",
        "expenditures",
        "length(currency) = 3 AND currency ~ '^[A-Z]{3}$'",
    )
    op.add_column("expenditures", sa.Column("financial_year", sa.String(20), nullable=True))
    op.add_column("expenditures", sa.Column("payment_method", sa.String(50), nullable=True))
    op.add_column("expenditures", sa.Column("budget_category", sa.String(100), nullable=True))
    op.add_column("expenditures", sa.Column("data_origin", sa.String(40), nullable=False, server_default="NGO_SUBMITTED"))
    op.add_column("expenditures", sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("expenditures", sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"))
    op.create_check_constraint(
        "expenditure_env_scope_check",
        "expenditures",
        "environment_scope IN ('real_world', 'synthetic_demo')",
    )

    # 5. Extend documents & source_records
    op.drop_constraint("document_type_check", "documents", type_="check")
    op.create_check_constraint(
        "document_type_check",
        "documents",
        "document_type IN ('registration', 'invoice', 'voucher', 'receipt', 'grant_agreement', "
        "'sanction_letter', 'utilization_certificate', 'audited_financials', 'progress_report', "
        "'annual_report', 'bank_statement', 'project_evidence', 'report', 'other')",
    )
    op.add_column("documents", sa.Column("is_synthetic_demo", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("documents", sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"))
    op.create_check_constraint(
        "document_env_scope_check",
        "documents",
        "environment_scope IN ('real_world', 'synthetic_demo')",
    )

    op.add_column("source_records", sa.Column("dataset_identifier", sa.String(160), nullable=True))
    op.add_column("source_records", sa.Column("external_record_id", sa.String(160), nullable=True))
    op.add_column("source_records", sa.Column("publication_date", sa.Date(), nullable=True))
    op.add_column("source_records", sa.Column("import_batch_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("source_records", sa.Column("file_checksum", sa.CHAR(64), nullable=True))
    op.add_column(
        "source_records",
        sa.Column("transformation_history", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
    )
    op.add_column("source_records", sa.Column("license_info", sa.String(255), nullable=True))
    op.add_column("source_records", sa.Column("data_origin", sa.String(40), nullable=False, server_default="NGO_SUBMITTED"))
    op.add_column("source_records", sa.Column("human_review_status", sa.String(30), nullable=False, server_default="unreviewed"))
    op.add_column("source_records", sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"))

    # 6. Multi-format Ingestion Staging tables
    op.create_table(
        "ingestion_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_key", sa.String(64), nullable=False),
        sa.Column("ingest_format", sa.String(30), nullable=False),
        sa.Column("target_entity", sa.String(50), nullable=False),
        sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("idempotency_key", sa.String(160), nullable=False, unique=True),
        sa.Column("original_filename", sa.String(255), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("file_sha256", sa.CHAR(64), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="staged"),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("committed_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_report", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("preview_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "ingest_format IN ('rest_api', 'csv', 'xlsx', 'json', 'xml', 'pdf', 'manual')",
            name="ingestion_batch_format_check",
        ),
        sa.CheckConstraint(
            "status IN ('previewed', 'staged', 'committed', 'rolled_back', 'failed')",
            name="ingestion_batch_status_check",
        ),
        sa.CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="ingestion_batch_env_check"),
        sa.CheckConstraint(
            "data_origin IN ('OFFICIAL_PUBLIC', 'AUTHORIZED_GOVERNMENT', 'INTERNATIONAL_PUBLIC', "
            "'NGO_SUBMITTED', 'THIRD_PARTY_PUBLIC', 'SYNTHETIC_DEMO')",
            name="ingestion_batch_origin_check",
        ),
    )

    op.create_table(
        "raw_ingestion_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ingestion_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("record_index", sa.Integer(), nullable=False),
        sa.Column("external_record_id", sa.String(160), nullable=True),
        sa.Column("payload_sha256", sa.CHAR(64), nullable=False),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("normalized_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("validation_status", sa.String(20), nullable=False, server_default="valid"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("target_entity_type", sa.String(50), nullable=True),
        sa.Column("target_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("batch_id", "record_index", name="raw_ingestion_batch_idx_uq"),
        sa.CheckConstraint(
            "validation_status IN ('valid', 'duplicate', 'invalid', 'committed', 'rolled_back')",
            name="raw_ingestion_val_status_check",
        ),
    )
    op.create_index("raw_ingestion_batch_status_idx", "raw_ingestion_records", ["batch_id", "validation_status"])

    # 7. Extend findings, review_cases, public_snapshots + view
    op.drop_constraint("finding_rule_code_check", "findings", type_="check")
    op.create_check_constraint(
        "finding_rule_code_check",
        "findings",
        "rule_code IN ('RULE-01', 'RULE-02', 'RULE-03', 'RULE-04', 'RULE-05', "
        "'RULE-06', 'RULE-07', 'RULE-08', 'RULE-09', 'RULE-10')",
    )
    op.add_column("findings", sa.Column("severity", sa.String(20), nullable=False, server_default="medium"))
    op.add_column("findings", sa.Column("data_completeness", sa.String(30), nullable=False, server_default="complete"))
    op.create_check_constraint("finding_severity_check", "findings", "severity IN ('low', 'medium', 'high', 'critical')")
    op.create_check_constraint(
        "finding_completeness_check",
        "findings",
        "data_completeness IN ('complete', 'partial', 'insufficient_data')",
    )

    op.add_column("review_cases", sa.Column("review_deadline", sa.Date(), nullable=True))
    op.add_column("review_cases", sa.Column("reviewer_decision", sa.String(40), nullable=True))

    op.add_column("public_snapshots", sa.Column("environment_scope", sa.String(20), nullable=False, server_default="real_world"))
    op.add_column("public_snapshots", sa.Column("financial_year", sa.String(20), nullable=True))
    op.add_column("public_snapshots", sa.Column("funding_category", sa.String(40), nullable=True))
    op.add_column("public_snapshots", sa.Column("data_origin", sa.String(40), nullable=False, server_default="NGO_SUBMITTED"))

    op.execute("""
        CREATE OR REPLACE VIEW v_janvishwas_published_ngos
        WITH (security_invoker = true) AS
        SELECT
            ps.id AS snapshot_id,
            ps.organization_id,
            ps.version_number,
            ps.public_name,
            ps.public_state,
            ps.public_district,
            ps.public_sector,
            ps.public_description,
            ps.reporting_period_start,
            ps.reporting_period_end,
            ps.published_at,
            ps.environment_scope,
            ps.financial_year,
            ps.funding_category,
            ps.data_origin
        FROM public_snapshots ps
        WHERE ps.status = 'published'
    """)

    # 8. Strict Row-Level Security & least-privilege grants
    for org_tbl in ("organization_registrations", "organization_addresses", "grant_installments"):
        op.execute(f"ALTER TABLE {org_tbl} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {org_tbl} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY {org_tbl}_org_isolation ON {org_tbl}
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

    for batch_tbl in ("ingestion_batches", "raw_ingestion_records"):
        op.execute(f"ALTER TABLE {batch_tbl} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {batch_tbl} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY {batch_tbl}_isolation ON {batch_tbl}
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

    op.execute("""
        DO $$
        BEGIN
          REVOKE ALL ON funding_agencies, government_schemes, donors, data_sources,
                        organization_registrations, organization_addresses,
                        grant_installments, ingestion_batches, raw_ingestion_records FROM PUBLIC;
          GRANT SELECT, INSERT, UPDATE ON funding_agencies, government_schemes, donors, data_sources,
                organization_registrations, organization_addresses,
                grant_installments, ingestion_batches, raw_ingestion_records TO trustsetu_app;
          REVOKE DELETE, TRUNCATE ON funding_agencies, government_schemes, donors, data_sources,
                 organization_registrations, organization_addresses,
                 grant_installments, ingestion_batches, raw_ingestion_records FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("""
        CREATE OR REPLACE VIEW v_janvishwas_published_ngos
        WITH (security_invoker = true) AS
        SELECT
            ps.id AS snapshot_id,
            ps.organization_id,
            ps.version_number,
            ps.public_name,
            ps.public_state,
            ps.public_district,
            ps.public_sector,
            ps.public_description,
            ps.reporting_period_start,
            ps.reporting_period_end,
            ps.published_at
        FROM public_snapshots ps
        WHERE ps.status = 'published'
    """)
    for tbl in ("raw_ingestion_records", "ingestion_batches"):
        op.execute(f"DROP POLICY IF EXISTS {tbl}_isolation ON {tbl}")
        op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY")
    for tbl in ("grant_installments", "organization_addresses", "organization_registrations"):
        op.execute(f"DROP POLICY IF EXISTS {tbl}_org_isolation ON {tbl}")
        op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY")

    op.drop_column("public_snapshots", "data_origin")
    op.drop_column("public_snapshots", "funding_category")
    op.drop_column("public_snapshots", "financial_year")
    op.drop_column("public_snapshots", "environment_scope")
    op.drop_column("review_cases", "reviewer_decision")
    op.drop_column("review_cases", "review_deadline")
    op.drop_constraint("finding_completeness_check", "findings", type_="check")
    op.drop_constraint("finding_severity_check", "findings", type_="check")
    op.drop_column("findings", "data_completeness")
    op.drop_column("findings", "severity")
    op.drop_constraint("finding_rule_code_check", "findings", type_="check")
    op.create_check_constraint(
        "finding_rule_code_check",
        "findings",
        "rule_code IN ('RULE-01', 'RULE-02', 'RULE-03', 'RULE-04', 'RULE-05', 'RULE-06')",
    )

    op.drop_index("raw_ingestion_batch_status_idx", "raw_ingestion_records")
    op.drop_table("raw_ingestion_records")
    op.drop_table("ingestion_batches")

    for col in (
        "environment_scope", "human_review_status", "data_origin", "license_info",
        "transformation_history", "file_checksum", "import_batch_id",
        "publication_date", "external_record_id", "dataset_identifier",
    ):
        op.drop_column("source_records", col)

    op.drop_constraint("document_env_scope_check", "documents", type_="check")
    op.drop_column("documents", "environment_scope")
    op.drop_column("documents", "is_synthetic_demo")
    op.drop_constraint("document_type_check", "documents", type_="check")
    op.create_check_constraint(
        "document_type_check",
        "documents",
        "document_type IN ('registration', 'invoice', 'voucher', 'grant_agreement', 'project_evidence', 'report', 'other')",
    )

    op.drop_constraint("expenditure_env_scope_check", "expenditures", type_="check")
    for col in ("environment_scope", "source_record_id", "data_origin", "budget_category", "payment_method", "financial_year"):
        op.drop_column("expenditures", col)
    op.drop_constraint("expenditure_currency_iso_check", "expenditures", type_="check")
    op.create_check_constraint("expenditure_currency_inr", "expenditures", "currency = 'INR'")

    for col in ("environment_scope", "source_record_id", "data_origin", "financial_year", "currency"):
        op.drop_column("funding_receipts", col)

    op.drop_table("grant_installments")
    op.drop_constraint("grant_env_scope_check", "grants", type_="check")
    op.drop_constraint("grant_funding_category_check", "grants", type_="check")
    for col in (
        "source_record_id", "environment_scope", "grant_conditions", "inr_conversion_rate",
        "other_outflows", "other_inflows", "refunds_amount", "opening_balance",
        "released_amount", "sanctioned_amount", "project_id", "donor_id",
        "scheme_id", "funding_agency_id", "funding_category", "financial_year",
    ):
        op.drop_column("grants", col)
    op.drop_constraint("grant_currency_iso_check", "grants", type_="check")
    op.create_check_constraint("grant_currency_inr", "grants", "currency = 'INR'")

    op.drop_table("organization_addresses")
    op.drop_table("organization_registrations")
    op.drop_constraint("org_fcra_status_check", "organizations", type_="check")
    op.drop_constraint("org_environment_scope_check", "organizations", type_="check")
    for col in (
        "last_verified_at", "environment_scope", "pincode", "address_line",
        "fcra_registration_number", "fcra_status", "registration_date",
        "registration_type", "registration_number", "darpan_id",
    ):
        op.drop_column("organizations", col)

    op.drop_table("data_sources")
    op.drop_table("donors")
    op.drop_table("government_schemes")
    op.drop_table("funding_agencies")
