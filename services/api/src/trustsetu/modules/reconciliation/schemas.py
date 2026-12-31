"""
Pydantic DTOs for the GrantTrace reconciliation API — TrustSetu360 × JANVISHWAS.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FindingRecordDto(BaseModel):
    id: str
    record_role: str  # 'subject' | 'comparison' | 'supporting'
    expenditure_id: str | None = None
    funding_receipt_id: str | None = None
    budget_allocation_id: str | None = None
    document_version_id: str | None = None
    record_detail: dict[str, Any] | None = None


class FindingDto(BaseModel):
    id: str
    rule_run_id: str
    organization_id: str
    grant_id: str | None = None
    finding_fingerprint: str
    rule_code: str
    rule_version: str
    summary: str
    observed_amount: str | None = None   # INR decimal string or None
    expected_amount: str | None = None
    difference_amount: str | None = None
    calculation_details: dict[str, Any] = Field(default_factory=dict)
    severity: str = "medium"
    data_completeness: str = "complete"
    created_at: str
    finding_records_count: int = 0
    review_case_id: str | None = None
    review_case_status: str | None = None


class FindingDetailDto(FindingDto):
    finding_records: list[FindingRecordDto] = Field(default_factory=list)


class ReconciliationRunDto(BaseModel):
    id: str
    organization_id: str
    grant_id: str
    ruleset_version: str
    input_fingerprint: str
    status: str  # 'running' | 'completed' | 'failed'
    initiated_by: str | None = None
    started_at: str
    completed_at: str | None = None
    finding_count: int = 0
    findings_by_rule: dict[str, int] = Field(default_factory=dict)
    is_stale: bool = False
    reused: bool = False
    financial_summary: dict[str, Any] | None = None


class GrantReconciliationSummaryDto(BaseModel):
    grant_id: str
    latest_run_id: str | None = None
    latest_run_status: str | None = None
    ruleset_version: str | None = None
    completed_at: str | None = None
    started_at: str | None = None
    finding_count: int = 0
    findings_by_rule: dict[str, int] = Field(default_factory=dict)
    is_stale: bool = False


class InitiateReconciliationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reporting_period_start: date | None = Field(
        default=None,
        description="Optional override reporting period start (ISO date). Defaults to grant period.",
    )
    reporting_period_end: date | None = Field(
        default=None,
        description="Optional override reporting period end (ISO date). Defaults to grant period.",
    )
    evidence_required_above_amount: str | None = Field(
        default=None,
        description="Optional RULE-04 threshold (INR decimal string). Only posted expenditures strictly above this amount require evidence.",
    )
    required_evidence_categories: list[str] | None = Field(
        default=None,
        description="Optional RULE-04 list of expenditure categories requiring linked evidence.",
    )

    @field_validator("reporting_period_end")
    @classmethod
    def end_after_start(cls, v: date | None, info: Any) -> date | None:
        start = info.data.get("reporting_period_start")
        if v is not None and start is not None and v < start:
            raise ValueError("reporting_period_end must be on or after reporting_period_start.")
        return v

    @field_validator("evidence_required_above_amount")
    @classmethod
    def valid_threshold(cls, v: str | None) -> str | None:
        if v is None:
            return None
        from trustsetu.modules.accounting.calculations import parse_api_money
        dec = parse_api_money(v, allow_zero=True)
        return f"{dec:.2f}"


class ReportedBalanceDto(BaseModel):
    id: str
    organization_id: str
    grant_id: str
    balance_type: str
    reported_amount: str  # INR decimal string
    reporting_period_start: str | None = None
    reporting_period_end: str | None = None
    source_description: str | None = None
    created_by: str | None = None
    created_at: str


class CreateReportedBalanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    balance_type: str = Field(
        description="One of: remaining_award, remaining_received_funds, recognized_expenditure, funds_received, undisbursed_award"
    )
    reported_amount: str = Field(description="INR amount as decimal string (e.g. '440000.00')")
    reporting_period_start: date | None = None
    reporting_period_end: date | None = None
    source_description: str | None = Field(default=None, max_length=500)

    @field_validator("balance_type")
    @classmethod
    def valid_balance_type(cls, v: str) -> str:
        allowed = {
            "remaining_award",
            "remaining_received_funds",
            "recognized_expenditure",
            "funds_received",
            "undisbursed_award",
        }
        if v not in allowed:
            raise ValueError(f"balance_type must be one of: {', '.join(sorted(allowed))}")
        return v

    @field_validator("reported_amount")
    @classmethod
    def valid_amount(cls, v: str) -> str:
        from trustsetu.modules.accounting.calculations import parse_api_money
        dec = parse_api_money(v, allow_zero=True)
        return f"{dec:.2f}"

    @field_validator("reporting_period_end")
    @classmethod
    def end_after_start(cls, v: date | None, info: Any) -> date | None:
        start = info.data.get("reporting_period_start")
        if v is not None and start is not None and v < start:
            raise ValueError("reporting_period_end must be on or after reporting_period_start.")
        return v
