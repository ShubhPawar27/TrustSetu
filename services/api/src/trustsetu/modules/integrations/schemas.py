"""Pydantic DTOs and Request Schemas for Phase 16 External Integrations."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ProviderDto(BaseModel):
    id: UUID
    provider_key: str
    display_name: str
    category: str
    official_portal_url: str
    discovery_classification: str
    integration_mode: str
    auth_type: str
    has_secret_ref: bool
    secret_ref_name: str | None
    allowed_hosts: list[str]
    base_url: str | None
    is_enabled: bool
    allow_in_production: bool
    is_synthetic: bool
    timeout_ms: int
    max_retries: int
    rate_limit_per_min: int
    terms_approved: bool
    privacy_approved: bool
    decision_ref: str | None
    circuit_state: str
    consecutive_failures: int
    circuit_opened_at: datetime | None
    last_health_status: str | None
    last_health_checked_at: datetime | None
    notes: str | None


class UpdateProviderRequest(BaseModel):
    is_enabled: bool | None = None
    base_url: str | None = Field(default=None, max_length=500)
    timeout_ms: int | None = Field(default=None, ge=200, le=30000)
    max_retries: int | None = Field(default=None, ge=0, le=5)
    rate_limit_per_min: int | None = Field(default=None, ge=1, le=600)
    reset_circuit: bool = False
    notes: str | None = Field(default=None, max_length=1000)


class CreateOrgExternalReferenceRequest(BaseModel):
    provider_key: str = Field(min_length=2, max_length=64)
    external_identifier: str = Field(min_length=2, max_length=128)
    external_entity_name: str | None = Field(default=None, max_length=255)
    registration_type: str | None = Field(default=None, max_length=64)
    grant_consent: bool = False
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("provider_key", "external_identifier")
    @classmethod
    def _strip_nonblank(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Value must not be blank.")
        return s


class UpdateOrgConsentRequest(BaseModel):
    consent_status: Literal["consented", "revoked"]


class TriggerSyncRequest(BaseModel):
    provider_key: str = Field(min_length=2, max_length=64)
    operation: Literal[
        "verify_org",
        "fetch_grants",
        "fetch_financial_observations",
        "fetch_document",
    ]
    idempotency_key: str = Field(min_length=4, max_length=128)
    cursor_token: str | None = Field(default=None, max_length=255)


class ReviewExternalObservationRequest(BaseModel):
    human_review_status: Literal["acknowledged", "disputed", "reconciled"]
    review_notes: str = Field(min_length=3, max_length=1000)


class DispatchNotificationRequest(BaseModel):
    channel_type: Literal["email", "sms"] = "email"
    recipient: str = Field(min_length=3, max_length=254)
    subject: str = Field(min_length=3, max_length=255)
    event_type: str = Field(min_length=3, max_length=80)
    payload_summary: str = Field(min_length=3, max_length=500)
    idempotency_key: str = Field(min_length=4, max_length=128)


class OrgExternalReferenceDto(BaseModel):
    id: UUID
    organization_id: UUID
    provider_key: str
    external_identifier: str
    external_entity_name: str | None
    registration_type: str | None
    consent_status: str
    consent_granted_at: datetime | None
    authorization_status: str
    match_confidence_status: str
    linked_source_record_id: UUID | None
    last_synced_at: datetime | None
    format_advisory: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class IntegrationSyncRunDto(BaseModel):
    id: UUID
    organization_id: UUID | None
    provider_key: str
    operation: str
    idempotency_key: str
    trigger_type: str
    status: str
    request_endpoint_masked: str | None
    http_status: int | None
    records_received: int
    records_persisted: int
    discrepancies_detected: int
    cursor_token: str | None
    response_sha256: str | None
    error_code: str | None
    safe_error_message: str | None
    latency_ms: int | None
    started_at: datetime
    finished_at: datetime | None


class ExternalObservationDto(BaseModel):
    id: UUID
    organization_id: UUID
    provider_key: str
    sync_run_id: UUID
    source_record_id: UUID
    grant_id: UUID | None
    document_version_id: UUID | None
    external_record_id: str
    record_kind: str
    source_status: str
    is_synthetic: bool
    observed_amount_inr: str | None
    internal_amount_inr: str | None
    variance_amount_inr: str | None
    reconciliation_status: str
    external_entity_name: str | None
    external_period_start: date | None
    external_period_end: date | None
    external_observed_at: datetime
    payload_sha256: str
    safe_summary: dict[str, object]
    human_review_status: str
    reviewed_at: datetime | None
    review_notes: str | None
    superseded_by_id: UUID | None
    created_at: datetime
