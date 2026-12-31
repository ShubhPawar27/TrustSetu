"""
Pydantic DTOs for Phase 15.2 ProofExtract API endpoints (AI_API.md §4 + review workflows).
Security: Never exposes private MinIO storage_key or internal DB secrets.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InitiateExtractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preprocess_profile: Literal["raw", "light_normalize", "contrast_deskew", "binarize_clean"] | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)
    force_reprocess: bool = False


class FieldReviewItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_name: str = Field(min_length=1, max_length=60)
    action: Literal["accept", "correct", "reject", "mark_unavailable"]
    corrected_value: str | None = Field(default=None, max_length=500)
    rationale: str | None = Field(default=None, max_length=500)


class ReviewExtractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["save_edits", "confirm", "reject_extraction"] = "save_edits"
    field_actions: list[FieldReviewItem] = Field(default_factory=list)
    rationale: str | None = Field(default=None, max_length=500)


class CreateDraftFromExtractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grant_id: UUID
    project_id: UUID
    transaction_reference: str = Field(min_length=1, max_length=120)
    invoice_reference: str | None = Field(default=None, max_length=120)
    expense_date: date
    category: str = Field(min_length=1, max_length=100)
    amount: str = Field(min_length=1, max_length=32)
    currency: str = "INR"
    description: str = Field(min_length=1, max_length=2000)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("currency")
    @classmethod
    def _inr_only(cls, v: str) -> str:
        if v.strip().upper() != "INR":
            raise ValueError("Currency must be INR.")
        return "INR"


class ExtractionCorrectionDto(BaseModel):
    id: UUID
    field_name: str
    action: str
    original_value: str | None
    corrected_value: str | None
    rationale: str | None
    actor_id: UUID
    created_at: datetime


class DocumentExtractionDto(BaseModel):
    id: UUID
    organization_id: UUID
    document_id: UUID
    document_version_id: UUID
    input_sha256: str
    status: str
    committed: bool = False
    engine_name: str | None = None
    engine_version: str | None = None
    model_version: str | None = None
    pipeline_version: str
    preprocessing_profile: str
    extracted_fields: list[dict[str, Any]]
    reviewed_fields: dict[str, Any] | None = None
    arithmetic_consistency: dict[str, Any] | None = None
    abstention_reasons: list[str]
    warnings: list[str]
    page_classifications: list[dict[str, Any]]
    raw_text_preview: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    requested_by: UUID
    confirmed_by: UUID | None = None
    confirmed_at: datetime | None = None
    prefilled_expenditure_id: UUID | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    reused: bool = False
    limitations: list[str] = Field(
        default_factory=lambda: [
            "AI-assisted suggestion only; document upload and OCR do not verify authenticity.",
            "Original extraction output is immutable; human confirmation and posted ledger workflow remain mandatory.",
        ]
    )
    corrections: list[ExtractionCorrectionDto] = Field(default_factory=list)
