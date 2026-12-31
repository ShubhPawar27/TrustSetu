"""Canonical typed API contracts for external integrations."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ProviderCatalogSeed(BaseModel):
    provider_key: str
    display_name: str
    category: str
    official_portal_url: str
    discovery_classification: str
    integration_mode: str
    auth_type: str
    secret_ref_name: str | None = None
    allowed_hosts: list[str] = Field(default_factory=list)
    base_url: str | None = None
    is_enabled: bool = False
    allow_in_production: bool = False
    is_synthetic: bool = False
    timeout_ms: int = 5000
    max_retries: int = 1
    rate_limit_per_min: int = 30
    terms_approved: bool = False
    privacy_approved: bool = False
    decision_ref: str | None = "D-16"
    notes: str | None = None


class ExternalOrgProfileContract(BaseModel):
    external_record_id: str = Field(min_length=1, max_length=128)
    external_identifier: str = Field(min_length=1, max_length=128)
    legal_name: str = Field(min_length=1, max_length=255)
    registration_type: str | None = Field(default=None, max_length=64)
    registration_status: str = Field(default="observed", max_length=64)
    state: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    fcra_status: str | None = Field(default=None, max_length=64)
    observed_at: datetime
    source_url: str | None = None
    is_synthetic: bool = False


class ExternalGrantContract(BaseModel):
    external_record_id: str = Field(min_length=1, max_length=128)
    grant_reference: str = Field(min_length=1, max_length=128)
    grant_title: str = Field(min_length=1, max_length=255)
    funder_name: str = Field(min_length=1, max_length=255)
    approved_amount_inr: Decimal = Field(ge=Decimal("0.00"))
    period_start: date | None = None
    period_end: date | None = None
    observed_at: datetime
    source_url: str | None = None
    is_synthetic: bool = False

    @field_validator("approved_amount_inr")
    @classmethod
    def _quantize_money(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class ExternalFinancialObservationContract(BaseModel):
    external_record_id: str = Field(min_length=1, max_length=128)
    grant_reference: str | None = Field(default=None, max_length=128)
    record_kind: Literal["grant_award", "disbursement_observation"] = "disbursement_observation"
    observed_amount_inr: Decimal = Field(ge=Decimal("0.00"))
    tranche_reference: str | None = Field(default=None, max_length=128)
    period_start: date | None = None
    period_end: date | None = None
    observed_at: datetime
    source_url: str | None = None
    is_synthetic: bool = False

    @field_validator("observed_amount_inr")
    @classmethod
    def _quantize_obs(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class ExternalDocumentNoticeContract(BaseModel):
    external_record_id: str = Field(min_length=1, max_length=128)
    document_title: str = Field(min_length=1, max_length=255)
    document_type: Literal["registration", "grant_agreement", "report", "other"] = "report"
    mime_type: Literal["application/pdf", "image/jpeg", "image/png"] = "application/pdf"
    expected_sha256: str | None = None
    download_url: str
    observed_at: datetime
    is_synthetic: bool = False


class AdapterSyncPayload(BaseModel):
    records_received: int = 0
    cursor_token: str | None = None
    response_sha256: str
    http_status: int | None = None
    latency_ms: int | None = None
    org_profiles: list[ExternalOrgProfileContract] = Field(default_factory=list)
    grants: list[ExternalGrantContract] = Field(default_factory=list)
    financial_observations: list[ExternalFinancialObservationContract] = Field(default_factory=list)
    document_notices: list[ExternalDocumentNoticeContract] = Field(default_factory=list)
