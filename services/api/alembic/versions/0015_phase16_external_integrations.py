"""Phase 16 — External Government Integrations, Provenance, Webhooks & Notification Outbox.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-02
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015"
down_revision: str = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Extend source_records and public_snapshot_items constraints for API_RETRIEVED & NOT_APPLICABLE
    op.drop_constraint("source_record_status_check", "source_records", type_="check")
    op.create_check_constraint(
        "source_record_status_check",
        "source_records",
        "source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
        "'EXTERNAL_SOURCE_OBSERVED', 'API_RETRIEVED', 'NOT_ASSESSED', 'NOT_APPLICABLE')",
    )

    # 2. integration_providers (platform catalog & circuit state; zero secrets stored)
    op.create_table(
        "integration_providers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(160), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("official_portal_url", sa.Text(), nullable=False),
        sa.Column("discovery_classification", sa.String(60), nullable=False),
        sa.Column("integration_mode", sa.String(40), nullable=False),
        sa.Column("auth_type", sa.String(40), nullable=False),
        sa.Column("secret_ref_name", sa.String(128), nullable=True),
        sa.Column("allowed_hosts", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("base_url", sa.Text(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("allow_in_production", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("timeout_ms", sa.Integer(), nullable=False, server_default="5000"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("rate_limit_per_min", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("terms_approved", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("privacy_approved", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("decision_ref", sa.String(32), nullable=True),
        sa.Column("circuit_state", sa.String(20), nullable=False, server_default="closed"),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("circuit_opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_health_status", sa.String(40), nullable=True),
        sa.Column("last_health_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(provider_key)) > 0", name="integration_provider_key_nonblank"),
        sa.CheckConstraint("timeout_ms >= 200 AND timeout_ms <= 30000", name="integration_timeout_range"),
        sa.CheckConstraint("max_retries >= 0 AND max_retries <= 5", name="integration_retries_range"),
        sa.CheckConstraint("rate_limit_per_min >= 1 AND rate_limit_per_min <= 600", name="integration_rate_limit_range"),
        sa.CheckConstraint("circuit_state IN ('closed', 'open', 'half_open')", name="integration_circuit_state_check"),
        sa.CheckConstraint(
            "discovery_classification IN ('NO_PUBLIC_API', 'DOCUMENTATION_PENDING', 'ACCESS_PENDING', "
            "'GOVERNMENT_APPROVAL_REQUIRED', 'API_KEY_REQUIRED', 'SYNTHETIC_CONTRACT_ONLY', "
            "'LOCAL_DEV_ENABLED', 'REQUIREMENT_NOT_APPROVED', 'SANDBOX_AUTHORIZED', 'PRODUCTION_AUTHORIZED')",
            name="integration_discovery_classification_check",
        ),
    )

    # 3. organization_external_references (org-scoped external IDs & consent tracking)
    op.create_table(
        "organization_external_references",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("integration_providers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False),
        sa.Column("external_identifier", sa.String(128), nullable=False),
        sa.Column("external_entity_name", sa.String(255), nullable=True),
        sa.Column("registration_type", sa.String(64), nullable=True),
        sa.Column("consent_status", sa.String(30), nullable=False, server_default="pending_consent"),
        sa.Column("consent_granted_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("consent_granted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("authorization_status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("match_confidence_status", sa.String(40), nullable=False, server_default="unmatched"),
        sa.Column("linked_source_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "id", name="org_ext_refs_org_id_uq"),
        sa.UniqueConstraint("organization_id", "provider_key", "external_identifier", name="org_ext_refs_unique_id"),
        sa.CheckConstraint("length(trim(external_identifier)) > 0", name="org_ext_ref_id_nonblank"),
        sa.CheckConstraint(
            "consent_status IN ('not_required', 'pending_consent', 'consented', 'revoked')",
            name="org_ext_ref_consent_check",
        ),
        sa.CheckConstraint(
            "authorization_status IN ('pending', 'authorized', 'suspended', 'revoked')",
            name="org_ext_ref_auth_status_check",
        ),
        sa.CheckConstraint(
            "match_confidence_status IN ('exact_id_match', 'candidate_name_state_match', 'ambiguous_conflict', 'unmatched', 'manual_verified')",
            name="org_ext_ref_match_status_check",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "linked_source_record_id"],
            ["source_records.organization_id", "source_records.id"],
            name="org_ext_refs_org_source_fk",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("org_ext_refs_org_prov_idx", "organization_external_references", ["organization_id", "provider_key"])

    # 4. integration_sync_runs
    op.create_table(
        "integration_sync_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("integration_providers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False),
        sa.Column("operation", sa.String(60), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("trigger_type", sa.String(30), nullable=False),
        sa.Column("triggered_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("request_endpoint_masked", sa.Text(), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("records_received", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_persisted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("discrepancies_detected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cursor_token", sa.String(255), nullable=True),
        sa.Column("response_sha256", sa.CHAR(64), nullable=True),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("safe_error_message", sa.Text(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider_key", "idempotency_key", name="sync_runs_provider_idempotency_uq"),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'succeeded', 'failed', 'blocked_by_policy', 'circuit_open', 'retrying')",
            name="sync_runs_status_check",
        ),
        sa.CheckConstraint(
            "operation IN ('verify_org', 'fetch_grants', 'fetch_financial_observations', 'fetch_document', 'health_check', 'webhook_ingest', 'manual_reconcile')",
            name="sync_runs_operation_check",
        ),
    )
    op.create_index("sync_runs_org_created_idx", "integration_sync_runs", ["organization_id", "created_at"])

    # 5. external_source_observations
    op.create_table(
        "external_source_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("integration_providers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False),
        sa.Column("sync_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("integration_sync_runs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("grant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("external_record_id", sa.String(128), nullable=False),
        sa.Column("record_kind", sa.String(50), nullable=False),
        sa.Column("source_status", sa.String(40), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("observed_amount_inr", sa.Numeric(18, 2), nullable=True),
        sa.Column("internal_amount_inr", sa.Numeric(18, 2), nullable=True),
        sa.Column("variance_amount_inr", sa.Numeric(18, 2), nullable=True),
        sa.Column("reconciliation_status", sa.String(40), nullable=False),
        sa.Column("external_entity_name", sa.String(255), nullable=True),
        sa.Column("external_period_start", sa.Date(), nullable=True),
        sa.Column("external_period_end", sa.Date(), nullable=True),
        sa.Column("external_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload_sha256", sa.CHAR(64), nullable=False),
        sa.Column("safe_summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("human_review_status", sa.String(30), nullable=False, server_default="pending_review"),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("superseded_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("external_source_observations.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
            "'EXTERNAL_SOURCE_OBSERVED', 'API_RETRIEVED', 'NOT_ASSESSED', 'NOT_APPLICABLE')",
            name="ext_obs_source_status_check",
        ),
        sa.CheckConstraint(
            "record_kind IN ('organization_profile', 'fcra_status', 'grant_award', 'disbursement_observation', 'document_notice')",
            name="ext_obs_record_kind_check",
        ),
        sa.CheckConstraint(
            "reconciliation_status IN ('matched', 'amount_mismatch', 'unrecorded_in_ledger', 'missing_in_external', 'needs_human_review', 'informational_only')",
            name="ext_obs_reconciliation_status_check",
        ),
        sa.CheckConstraint(
            "human_review_status IN ('pending_review', 'acknowledged', 'disputed', 'reconciled', 'not_required')",
            name="ext_obs_human_review_status_check",
        ),
        sa.CheckConstraint("length(payload_sha256) = 64", name="ext_obs_sha256_len"),
        sa.ForeignKeyConstraint(
            ["organization_id", "source_record_id"],
            ["source_records.organization_id", "source_records.id"],
            name="ext_obs_org_source_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="ext_obs_org_grant_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="ext_obs_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ext_obs_org_prov_idx", "external_source_observations", ["organization_id", "provider_key", "created_at"])

    # 6. integration_webhook_events
    op.create_table(
        "integration_webhook_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False),
        sa.Column("delivery_id", sa.String(128), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("direction", sa.String(20), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("signature_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("timestamp_header", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload_sha256", sa.CHAR(64), nullable=False),
        sa.Column("processing_status", sa.String(30), nullable=False),
        sa.Column("safe_summary", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("provider_key", "direction", "delivery_id", name="webhook_events_delivery_uq"),
        sa.CheckConstraint("direction IN ('inbound', 'outbound')", name="webhook_direction_check"),
        sa.CheckConstraint(
            "processing_status IN ('accepted', 'rejected_signature', 'rejected_replay', 'rejected_policy', 'processed', 'failed')",
            name="webhook_processing_status_check",
        ),
    )

    # 7. notification_outbox
    op.create_table(
        "notification_outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("channel", sa.String(30), nullable=False),
        sa.Column("recipient_masked", sa.String(255), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False, unique=True),
        sa.Column("payload_summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "channel IN ('email_local_capture', 'email_smtp', 'sms_disabled')",
            name="notification_channel_check",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'captured_local', 'sent', 'failed', 'blocked_disabled')",
            name="notification_status_check",
        ),
    )
    op.create_index("notification_outbox_org_created_idx", "notification_outbox", ["organization_id", "created_at"])

    # 8. Strict Row-Level Security (fail-closed)
    for strict_org_table in ("organization_external_references", "external_source_observations"):
        op.execute(f"ALTER TABLE {strict_org_table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {strict_org_table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY {strict_org_table}_org_isolation ON {strict_org_table}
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

    for admin_or_org_table in ("integration_sync_runs", "integration_webhook_events", "notification_outbox"):
        op.execute(f"ALTER TABLE {admin_or_org_table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {admin_or_org_table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY {admin_or_org_table}_isolation ON {admin_or_org_table}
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

    # 9. Least-privilege grants for trustsetu_app (no DELETE/TRUNCATE on integration audit/state)
    op.execute("""
        DO $$
        BEGIN
          REVOKE ALL ON integration_providers, organization_external_references, integration_sync_runs,
                        external_source_observations, integration_webhook_events, notification_outbox FROM PUBLIC;
          GRANT SELECT, INSERT, UPDATE ON integration_providers, organization_external_references,
                integration_sync_runs, external_source_observations, integration_webhook_events,
                notification_outbox TO trustsetu_app;
          REVOKE DELETE, TRUNCATE ON integration_providers, organization_external_references,
                 integration_sync_runs, external_source_observations, integration_webhook_events,
                 notification_outbox FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    for tbl in ("notification_outbox", "integration_webhook_events", "integration_sync_runs"):
        op.execute(f"DROP POLICY IF EXISTS {tbl}_isolation ON {tbl}")
        op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY")
    for tbl in ("external_source_observations", "organization_external_references"):
        op.execute(f"DROP POLICY IF EXISTS {tbl}_org_isolation ON {tbl}")
        op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY")

    op.drop_index("notification_outbox_org_created_idx", "notification_outbox")
    op.drop_table("notification_outbox")
    op.drop_table("integration_webhook_events")
    op.drop_index("ext_obs_org_prov_idx", "external_source_observations")
    op.drop_table("external_source_observations")
    op.drop_index("sync_runs_org_created_idx", "integration_sync_runs")
    op.drop_table("integration_sync_runs")
    op.drop_index("org_ext_refs_org_prov_idx", "organization_external_references")
    op.drop_table("organization_external_references")
    op.drop_table("integration_providers")

    op.drop_constraint("source_record_status_check", "source_records", type_="check")
    op.create_check_constraint(
        "source_record_status_check",
        "source_records",
        "source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
        "'EXTERNAL_SOURCE_OBSERVED', 'NOT_ASSESSED')",
    )
