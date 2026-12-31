"""
Typed Pydantic DTOs for Phase 15.3 ExplainMyAlert API (AI_API.md §5 & Step 5/26).
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class GenerateExplanationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: Literal["en", "hi", "mr"] = "en"
    force_regenerate: bool = False
    use_optional_llm: bool = False


class ExplainValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error_code: str = Field(..., min_length=2, max_length=60)
    message: str = Field(..., min_length=1, max_length=1000)
    field_name: str | None = Field(default=None, max_length=80)
    source_row_number: int | None = Field(default=None, ge=1)


class ExplanationVersionMetaDto(BaseModel):
    id: str
    finding_id: str
    organization_id: str
    version_number: int
    context_fingerprint: str
    rule_code: str
    rule_version: str
    ruleset_version: str
    template_version: str
    prompt_version: str | None = None
    language: str
    generation_method: str
    provider_name: str
    model_version: str | None = None
    validation_status: str
    fallback_reason: str | None = None
    is_stale_at_generation: bool
    created_at: str


class FindingExplanationDto(BaseModel):
    id: str
    explanation_id: str
    finding_id: str
    organization_id: str
    grant_id: str
    version_number: int
    context_fingerprint: str
    rule_code: str
    rule_version: str
    ruleset_version: str
    generation_method: str
    explanation_version: str
    template_version: str
    prompt_version: str | None = None
    language: str
    summary: str
    reason_for_finding: str
    financial_calculation: dict[str, Any]
    supporting_records: list[dict[str, Any]]
    evidence_references: list[dict[str, Any]]
    source_references: list[dict[str, Any]]
    limitations: list[str]
    suggested_review_questions: list[str]
    citation_ids_used: list[str]
    evaluation_timestamp: str
    is_stale: bool
    is_stale_at_generation: bool
    stale_warning: str | None = None
    current_financial_note: str | None = None
    validation_status: str
    fallback_reason: str | None = None
    provider_name: str
    model_version: str | None = None
    disclaimer: str
    reused: bool = False
    created_at: str


class InvalidInputExplanationDto(BaseModel):
    rule_code: str
    error_code: str
    field_name: str | None = None
    source_row_number: int | None = None
    summary: str
    reason_for_rejection: str
    remediation_steps: list[str]
    disclaimer: str
