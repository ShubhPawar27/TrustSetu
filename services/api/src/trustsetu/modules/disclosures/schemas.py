"""
Pydantic Schemas for Controlled Disclosure & Moderation — TrustSetu360 × JANVISHWAS (Phase 12).
Strict deny-by-default schemas rejecting extra fields (extra="forbid").
"""
from __future__ import annotations

from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AllowedItemTypeLiteral = Literal[
    "funding_award",
    "funding_receipt",
    "expenditure_total",
    "expenditure_category",
    "project_summary",
    "registration_reference",
    "fcra_reference",
    "disclosure_availability",
    "transparency_indicator",
]

AllowedSourceStatusLiteral = Literal[
    "NGO_SUBMITTED",
    "REVIEWED_FOR_CONSISTENCY",
    "EXTERNAL_SOURCE_OBSERVED",
    "NOT_ASSESSED",
    "NOT_APPLICABLE",
]


class CreateDisclosureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_name: str | None = Field(default=None, min_length=1, max_length=255)
    public_state: str | None = Field(default=None, min_length=1, max_length=100)
    public_district: str | None = Field(default=None, min_length=1, max_length=100)
    public_sector: str | None = Field(default=None, min_length=1, max_length=100)
    public_description: str | None = Field(default=None, max_length=2000)
    reporting_period_start: date | None = None
    reporting_period_end: date | None = None
    financial_year: str | None = Field(default=None, max_length=20)
    funding_category: str | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def check_period(self) -> CreateDisclosureRequest:
        if (
            self.reporting_period_start is not None
            and self.reporting_period_end is not None
            and self.reporting_period_end < self.reporting_period_start
        ):
            raise ValueError("reporting_period_end must be on or after reporting_period_start.")
        return self


class UpdateDisclosureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_name: str | None = Field(default=None, min_length=1, max_length=255)
    public_state: str | None = Field(default=None, min_length=1, max_length=100)
    public_district: str | None = Field(default=None, min_length=1, max_length=100)
    public_sector: str | None = Field(default=None, min_length=1, max_length=100)
    public_description: str | None = Field(default=None, max_length=2000)
    reporting_period_start: date | None = None
    reporting_period_end: date | None = None
    financial_year: str | None = Field(default=None, max_length=20)
    funding_category: str | None = Field(default=None, max_length=50)
    expected_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def check_period(self) -> UpdateDisclosureRequest:
        if (
            self.reporting_period_start is not None
            and self.reporting_period_end is not None
            and self.reporting_period_end < self.reporting_period_start
        ):
            raise ValueError("reporting_period_end must be on or after reporting_period_start.")
        return self


class CreateDisclosureItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_type: AllowedItemTypeLiteral
    label: str = Field(..., min_length=1, max_length=255)
    amount_value: str | None = None
    text_value: str | None = Field(default=None, max_length=2000)
    currency: str | None = Field(default=None, max_length=3)
    source_record_id: UUID
    public_source_name: str | None = Field(default=None, min_length=1, max_length=255)
    public_source_status: AllowedSourceStatusLiteral | None = None
    public_source_url: str | None = Field(default=None, max_length=1000)

    @field_validator("label")
    @classmethod
    def clean_label(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Item label must not be blank.")
        return cleaned

    @model_validator(mode="after")
    def check_value_xor(self) -> CreateDisclosureItemRequest:
        has_amt = self.amount_value is not None and self.amount_value.strip() != ""
        has_txt = self.text_value is not None and self.text_value.strip() != ""
        if has_amt == has_txt:
            raise ValueError("Exactly one of amount_value or text_value must be provided.")
        return self


class UpdateDisclosureItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_type: AllowedItemTypeLiteral | None = None
    label: str | None = Field(default=None, min_length=1, max_length=255)
    amount_value: str | None = None
    text_value: str | None = Field(default=None, max_length=2000)
    currency: str | None = Field(default=None, max_length=3)
    source_record_id: UUID | None = None
    public_source_name: str | None = Field(default=None, min_length=1, max_length=255)
    public_source_status: AllowedSourceStatusLiteral | None = None
    public_source_url: str | None = Field(default=None, max_length=1000)


class SubmitDisclosureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool = Field(default=True)
    expected_version: int | None = Field(default=None, ge=1)


class ModeratorApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool = Field(default=True)
    expected_version: int | None = Field(default=None, ge=1)


class ModeratorReasonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=2000)
    confirm: bool = Field(default=True)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("A nonblank written reason is required.")
        return cleaned


class DisclosureItemDto(BaseModel):
    id: str
    organization_id: str
    snapshot_id: str
    item_type: str
    label: str
    amount_value: str | None = None
    text_value: str | None = None
    currency: str | None = None
    source_record_id: str
    public_source_name: str
    public_source_status: str
    public_source_date: str
    public_source_url: str | None = None
    created_at: str


class DisclosureListItemDto(BaseModel):
    id: str
    organization_id: str
    organization_name: str
    version_number: int
    version: int
    status: str
    public_name: str
    public_state: str
    public_district: str
    public_sector: str
    reporting_period_start: str | None = None
    reporting_period_end: str | None = None
    item_count: int = 0
    source_completeness_summary: dict[str, int] = Field(default_factory=dict)
    moderation_reason: str | None = None
    submitted_at: str | None = None
    approved_at: str | None = None
    published_at: str | None = None
    retracted_at: str | None = None
    created_at: str
    updated_at: str


class DisclosureDetailDto(DisclosureListItemDto):
    public_description: str | None = None
    submitted_by: str | None = None
    approved_by: str | None = None
    retracted_by: str | None = None
    items: list[DisclosureItemDto] = Field(default_factory=list)
    public_preview: dict[str, Any] = Field(default_factory=dict)
    privacy_checks: list[dict[str, Any]] = Field(default_factory=list)
    current_published_comparison: dict[str, Any] | None = None
    available_actions: list[str] = Field(default_factory=list)
