"""
ORM models for Phase 16 — External Integrations, Provenance, Webhooks, and Notification Outbox.
Tables:
  - integration_providers
  - organization_external_references
  - integration_sync_runs
  - external_source_observations
  - integration_webhook_events
  - notification_outbox

Security contract:
- NEVER store raw API keys, OAuth client secrets, or webhook signing secrets in the database.
  Only `secret_ref_name` (e.g. "ENV:EXT_DATA_GOV_API_KEY") is persisted.
- External observations NEVER overwrite authoritative grants, funding_receipts, or expenditures.
- Cross-organization isolation enforced at both service layer and PostgreSQL RLS.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from trustsetu.core.database import Base

DISCOVERY_CLASSIFICATIONS = frozenset({
    "NO_PUBLIC_API",
    "DOCUMENTATION_PENDING",
    "ACCESS_PENDING",
    "GOVERNMENT_APPROVAL_REQUIRED",
    "API_KEY_REQUIRED",
    "SYNTHETIC_CONTRACT_ONLY",
    "LOCAL_DEV_ENABLED",
    "REQUIREMENT_NOT_APPROVED",
    "SANDBOX_AUTHORIZED",
    "PRODUCTION_AUTHORIZED",
})


class IntegrationProvider(Base):
    __tablename__ = "integration_providers"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    official_portal_url: Mapped[str] = mapped_column(Text, nullable=False)
    discovery_classification: Mapped[str] = mapped_column(String(60), nullable=False)
    integration_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    auth_type: Mapped[str] = mapped_column(String(40), nullable=False)
    secret_ref_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    allowed_hosts: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    allow_in_production: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    timeout_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=5000, server_default="5000")
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    rate_limit_per_min: Mapped[int] = mapped_column(Integer, nullable=False, default=30, server_default="30")
    terms_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    privacy_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    decision_ref: Mapped[str | None] = mapped_column(String(32), nullable=True)
    circuit_state: Mapped[str] = mapped_column(String(20), nullable=False, default="closed", server_default="closed")
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    circuit_opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_health_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_health_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(provider_key)) > 0", name="integration_provider_key_nonblank"),
        CheckConstraint("timeout_ms >= 200 AND timeout_ms <= 30000", name="integration_timeout_range"),
        CheckConstraint("max_retries >= 0 AND max_retries <= 5", name="integration_retries_range"),
        CheckConstraint("rate_limit_per_min >= 1 AND rate_limit_per_min <= 600", name="integration_rate_limit_range"),
        CheckConstraint("circuit_state IN ('closed', 'open', 'half_open')", name="integration_circuit_state_check"),
        CheckConstraint(
            "discovery_classification IN ('NO_PUBLIC_API', 'DOCUMENTATION_PENDING', 'ACCESS_PENDING', "
            "'GOVERNMENT_APPROVAL_REQUIRED', 'API_KEY_REQUIRED', 'SYNTHETIC_CONTRACT_ONLY', "
            "'LOCAL_DEV_ENABLED', 'REQUIREMENT_NOT_APPROVED', 'SANDBOX_AUTHORIZED', 'PRODUCTION_AUTHORIZED')",
            name="integration_discovery_classification_check",
        ),
    )


class OrganizationExternalReference(Base):
    __tablename__ = "organization_external_references"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("integration_providers.id", ondelete="RESTRICT"), nullable=False
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    external_identifier: Mapped[str] = mapped_column(String(128), nullable=False)
    external_entity_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    registration_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    consent_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_consent", server_default="pending_consent")
    consent_granted_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    consent_granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    authorization_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", server_default="pending")
    match_confidence_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unmatched", server_default="unmatched")
    linked_source_record_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    updated_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="org_ext_refs_org_id_uq"),
        UniqueConstraint("organization_id", "provider_key", "external_identifier", name="org_ext_refs_unique_id"),
        CheckConstraint("length(trim(external_identifier)) > 0", name="org_ext_ref_id_nonblank"),
        CheckConstraint(
            "consent_status IN ('not_required', 'pending_consent', 'consented', 'revoked')",
            name="org_ext_ref_consent_check",
        ),
        CheckConstraint(
            "authorization_status IN ('pending', 'authorized', 'suspended', 'revoked')",
            name="org_ext_ref_auth_status_check",
        ),
        CheckConstraint(
            "match_confidence_status IN ('exact_id_match', 'candidate_name_state_match', 'ambiguous_conflict', 'unmatched', 'manual_verified')",
            name="org_ext_ref_match_status_check",
        ),
        ForeignKeyConstraint(
            ["organization_id", "linked_source_record_id"],
            ["source_records.organization_id", "source_records.id"],
            name="org_ext_refs_org_source_fk",
            ondelete="RESTRICT",
        ),
    )


class IntegrationSyncRun(Base):
    __tablename__ = "integration_sync_runs"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("integration_providers.id", ondelete="RESTRICT"), nullable=False
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(60), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(30), nullable=False)
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    request_endpoint_masked: Mapped[str | None] = mapped_column(Text, nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    records_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    records_persisted: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    discrepancies_detected: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    cursor_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    response_sha256: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    safe_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("provider_key", "idempotency_key", name="sync_runs_provider_idempotency_uq"),
        CheckConstraint(
            "status IN ('pending', 'running', 'succeeded', 'failed', 'blocked_by_policy', 'circuit_open', 'retrying')",
            name="sync_runs_status_check",
        ),
        CheckConstraint(
            "operation IN ('verify_org', 'fetch_grants', 'fetch_financial_observations', 'fetch_document', 'health_check', 'webhook_ingest', 'manual_reconcile')",
            name="sync_runs_operation_check",
        ),
    )


class ExternalSourceObservation(Base):
    __tablename__ = "external_source_observations"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("integration_providers.id", ondelete="RESTRICT"), nullable=False
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    sync_run_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("integration_sync_runs.id", ondelete="RESTRICT"), nullable=False
    )
    source_record_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    grant_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    external_record_id: Mapped[str] = mapped_column(String(128), nullable=False)
    record_kind: Mapped[str] = mapped_column(String(50), nullable=False)
    source_status: Mapped[str] = mapped_column(String(40), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    observed_amount_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    internal_amount_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    variance_amount_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    reconciliation_status: Mapped[str] = mapped_column(String(40), nullable=False)
    external_entity_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    external_period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    external_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    external_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    safe_summary_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    human_review_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending_review", server_default="pending_review"
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    superseded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("external_source_observations.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
            "'EXTERNAL_SOURCE_OBSERVED', 'API_RETRIEVED', 'NOT_ASSESSED', 'NOT_APPLICABLE')",
            name="ext_obs_source_status_check",
        ),
        CheckConstraint(
            "record_kind IN ('organization_profile', 'fcra_status', 'grant_award', 'disbursement_observation', 'document_notice')",
            name="ext_obs_record_kind_check",
        ),
        CheckConstraint(
            "reconciliation_status IN ('matched', 'amount_mismatch', 'unrecorded_in_ledger', 'missing_in_external', 'needs_human_review', 'informational_only')",
            name="ext_obs_reconciliation_status_check",
        ),
        CheckConstraint(
            "human_review_status IN ('pending_review', 'acknowledged', 'disputed', 'reconciled', 'not_required')",
            name="ext_obs_human_review_status_check",
        ),
        CheckConstraint("length(payload_sha256) = 64", name="ext_obs_sha256_len"),
        ForeignKeyConstraint(
            ["organization_id", "source_record_id"],
            ["source_records.organization_id", "source_records.id"],
            name="ext_obs_org_source_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="ext_obs_org_grant_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="ext_obs_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
    )


class IntegrationWebhookEvent(Base):
    __tablename__ = "integration_webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    delivery_id: Mapped[str] = mapped_column(String(128), nullable=False)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    direction: Mapped[str] = mapped_column(String(20), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    signature_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    timestamp_header: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(30), nullable=False)
    safe_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("provider_key", "direction", "delivery_id", name="webhook_events_delivery_uq"),
        CheckConstraint("direction IN ('inbound', 'outbound')", name="webhook_direction_check"),
        CheckConstraint(
            "processing_status IN ('accepted', 'rejected_signature', 'rejected_replay', 'rejected_policy', 'processed', 'failed')",
            name="webhook_processing_status_check",
        ),
    )


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    channel: Mapped[str] = mapped_column(String(30), nullable=False)
    recipient_masked: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    payload_summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "channel IN ('email_local_capture', 'email_smtp', 'sms_disabled')",
            name="notification_channel_check",
        ),
        CheckConstraint(
            "status IN ('queued', 'captured_local', 'sent', 'failed', 'blocked_disabled')",
            name="notification_status_check",
        ),
    )
