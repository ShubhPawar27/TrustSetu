"""
Pydantic request/response schemas for Reviewer Cases & Clarification — TrustSetu360 × JANVISHWAS.
"""
from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateReviewCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: UUID | None = None
    finding_id: UUID
    assigned_reviewer_user_id: UUID | None = None


class AssignReviewCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_user_id: UUID
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("note")
    @classmethod
    def clean_note(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class ReviewerCaseActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal[
        "start_review",
        "request_clarification",
        "resolve",
        "mark_unsubstantiated",
        "escalate",
        "add_note",
    ]
    message: str | None = Field(default=None, max_length=4000)
    document_version_id: UUID | None = None
    expected_version: int | None = Field(
        default=None,
        ge=1,
        description="Optional optimistic concurrency check against review_cases.version.",
    )

    @field_validator("message")
    @classmethod
    def clean_message(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class NgoCaseResponseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=4000)
    document_version_id: UUID | None = None
    clarification_event_id: UUID | None = Field(
        default=None,
        description="Optional parent clarification_requested event ID; defaults to the latest pending clarification.",
    )
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("message")
    @classmethod
    def nonblank_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Response message must not be blank.")
        return cleaned


class ReviewEventDto(BaseModel):
    id: str
    organization_id: str
    review_case_id: str
    actor_user_id: str
    actor_display_name: str | None = None
    actor_role_label: str | None = None
    event_type: str
    previous_status: str | None = None
    new_status: str | None = None
    message: str | None = None
    document_version_id: str | None = None
    document_id: str | None = None
    document_title: str | None = None
    document_filename: str | None = None
    document_processing_status: str | None = None
    parent_event_id: str | None = None
    created_at: str


class ReviewCaseListItemDto(BaseModel):
    id: str
    organization_id: str
    organization_name: str
    finding_id: str
    rule_run_id: str
    grant_id: str
    grant_name: str
    project_ids: list[str] = Field(default_factory=list)
    rule_code: str
    rule_version: str
    ruleset_version: str
    finding_summary: str
    observed_amount: str | None = None
    expected_amount: str | None = None
    difference_amount: str | None = None
    assigned_reviewer_user_id: str | None = None
    assigned_reviewer_name: str | None = None
    status: str
    version: int
    clarification_rounds: int = 0
    latest_clarification_message: str | None = None
    latest_clarification_at: str | None = None
    created_at: str
    updated_at: str
    closed_at: str | None = None


class ReviewCaseDetailDto(ReviewCaseListItemDto):
    reconciliation_started_at: str
    reconciliation_completed_at: str | None = None
    input_fingerprint: str
    finding_fingerprint: str
    calculation_details: dict[str, Any] = Field(default_factory=dict)
    supporting_records: list[dict[str, Any]] = Field(default_factory=list)
    case_evidence_links: list[dict[str, Any]] = Field(default_factory=list)
    source_observations: list[dict[str, Any]] = Field(default_factory=list)
    events: list[ReviewEventDto] = Field(default_factory=list)
    available_actions: list[str] = Field(default_factory=list)
    disclaimer: str = "This finding is a review candidate and does not establish fraud or misconduct."


class ReviewQueueWorkloadDto(BaseModel):
    total_assigned: int = 0
    counts_by_status: dict[str, int] = Field(default_factory=dict)
    recent_events: list[ReviewEventDto] = Field(default_factory=list)
    assigned_organizations_count: int = 0
    total_grants_under_review: int = 0
    open_findings_count: int = 0
    missing_evidence_count: int = 0
    data_completeness_pct: int | None = None
    upcoming_deadlines_count: int = 0
    assigned_organizations: list[dict[str, Any]] = Field(default_factory=list)
