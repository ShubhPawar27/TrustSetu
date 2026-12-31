"""
ml/contracts/schemas.py — TrustSetu360 ML Data Contracts (Phase 15.1)

Pydantic v2 canonical record schemas for all ML dataset types.
These schemas define the data contract between generators, preprocessors,
feature engineering and evaluation modules.

Security: is_synthetic MUST be True for all data in this package.
Financial: monetary values use Decimal for exact precision.
"""
from __future__ import annotations

import hashlib
from decimal import Decimal
from datetime import date, datetime
from typing import Optional, Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class SyntheticRecord(BaseModel):
    """Base for all synthetic ML records. Enforces synthetic labelling."""

    is_synthetic: bool = Field(default=True, description="MUST be True for all ML package records")
    dataset_version: str = Field(description="Dataset version string, e.g. '15.1.0'")
    source_provenance: str = Field(description="Generator class + seed reference")

    @field_validator("is_synthetic")
    @classmethod
    def must_be_synthetic(cls, v: bool) -> bool:
        if not v:
            raise ValueError("All records in the ML package MUST be synthetic (is_synthetic=True)")
        return v


# ---------------------------------------------------------------------------
# Core domain records
# ---------------------------------------------------------------------------

class OrganizationRecord(SyntheticRecord):
    """Synthetic NGO organization record."""

    org_id: str = Field(description="UUID as string")
    name: str
    registration_number: str = Field(description="Fictional registration number; never a real gov ID")
    sector: str  # e.g. education, health, livelihood
    state: str
    district: str
    founded_year: int
    is_active: bool
    created_at: datetime

    @field_validator("org_id")
    @classmethod
    def valid_uuid(cls, v: str) -> str:
        UUID(v)  # raises ValueError if not valid UUID
        return v


class ProjectRecord(SyntheticRecord):
    """Synthetic project record."""

    project_id: str
    org_id: str
    name: str
    description: str
    sector: str
    start_date: date
    end_date: Optional[date] = None
    status: str  # active | completed | cancelled
    created_at: datetime


class GrantRecord(SyntheticRecord):
    """Synthetic grant record."""

    grant_id: str
    project_id: str
    org_id: str
    funder_name: str
    award_amount: Decimal = Field(description="Total award in INR, NUMERIC(18,2)")
    currency: str = Field(default="INR")
    start_date: date
    end_date: date
    status: str  # active | completed | terminated
    created_at: datetime

    @field_validator("award_amount")
    @classmethod
    def positive_amount(cls, v: Decimal) -> Decimal:
        if v <= Decimal("0"):
            raise ValueError("award_amount must be positive")
        return v

    @field_validator("currency")
    @classmethod
    def inr_only(cls, v: str) -> str:
        if v != "INR":
            raise ValueError("MVP currency is INR only")
        return v


class FundingReceiptRecord(SyntheticRecord):
    """Synthetic funding receipt (tranche received)."""

    receipt_id: str
    grant_id: str
    org_id: str
    received_amount: Decimal
    currency: str = Field(default="INR")
    receipt_date: date
    reference: str
    created_at: datetime

    @field_validator("received_amount")
    @classmethod
    def positive_amount(cls, v: Decimal) -> Decimal:
        if v <= Decimal("0"):
            raise ValueError("received_amount must be positive")
        return v


class BudgetAllocationRecord(SyntheticRecord):
    """Synthetic budget allocation record."""

    allocation_id: str
    grant_id: str
    org_id: str
    category: str  # salaries | equipment | travel | programme | admin | other
    allocated_amount: Decimal
    currency: str = Field(default="INR")
    period_start: date
    period_end: date
    version: int = Field(default=1, description="Allocation revision version")
    created_at: datetime


class ExpenditureRecord(SyntheticRecord):
    """Synthetic expenditure record."""

    expenditure_id: str
    grant_id: str
    project_id: str
    org_id: str
    allocation_id: Optional[str] = None
    category: str
    amount: Decimal
    currency: str = Field(default="INR")
    expenditure_date: date
    description: str
    invoice_reference: Optional[str] = None
    status: str = Field(default="posted")  # posted | superseded
    superseded_by: Optional[str] = None
    created_at: datetime

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        allowed = {"posted", "superseded"}
        if v not in allowed:
            raise ValueError(f"status must be one of {allowed}")
        return v


class DocumentRecord(SyntheticRecord):
    """Synthetic document version record."""

    doc_id: str
    org_id: str
    expenditure_id: Optional[str] = None
    file_name: str
    doc_type: str  # invoice | payment_voucher | grant_agreement | project_report
    mime_type: str
    size_bytes: int
    sha256: str
    page_count: int
    upload_date: date
    storage_key: str = Field(description="Synthetic storage key; never a real MinIO path")
    created_at: datetime

    @field_validator("sha256")
    @classmethod
    def valid_sha256(cls, v: str) -> str:
        if len(v) != 64 or not all(c in "0123456789abcdef" for c in v.lower()):
            raise ValueError("sha256 must be a 64-char hex string")
        return v.lower()


class DocumentAnnotation(SyntheticRecord):
    """Ground-truth field annotation for a synthetic document."""

    doc_id: str
    doc_type: str
    invoice_number: Optional[str] = None
    invoice_date: Optional[date] = None
    vendor_name: Optional[str] = None
    amount: Optional[Decimal] = None
    currency: Optional[str] = None
    transaction_reference: Optional[str] = None
    page_number: int = Field(default=1)
    bounding_boxes: Optional[dict[str, Any]] = Field(
        default=None,
        description="Field bounding box dict or None for scanned/unavailable"
    )
    expected_text: Optional[str] = None
    template_family: str = Field(description="Template variant that generated this doc")
    scan_quality: Optional[str] = Field(
        default=None, description="native_pdf | simulated_scan_good | simulated_scan_poor"
    )
    sha256: str = Field(description="SHA-256 of source document file")
    annotated_at: datetime


class ReconciliationFindingRecord(SyntheticRecord):
    """Synthetic GrantTrace finding for evaluation dataset construction."""

    finding_id: str
    grant_id: str
    org_id: str
    rule_code: str  # e.g. UNDISBURSED_AWARD, OVERSPEND_ALLOCATION
    rule_version: str
    severity: str  # info | warning | critical
    observed_value: Optional[Decimal] = None
    expected_value: Optional[Decimal] = None
    delta: Optional[Decimal] = None
    calculation_operands: dict[str, Any] = Field(
        description="Exact operand dict: award, received, spent, etc."
    )
    finding_date: date
    status: str = Field(default="open")  # open | resolved | closed
    injected_anomaly: bool = Field(
        default=False, description="True if this finding was deliberately injected"
    )
    anomaly_scenario: Optional[str] = None


class PublicSnapshotRecord(SyntheticRecord):
    """Synthetic public disclosure snapshot for AskJANVISHWAS corpus."""

    snapshot_id: str
    org_id: str
    org_name: str
    sector: str
    state: str
    reporting_period_start: date
    reporting_period_end: date
    publication_date: date
    status: str  # published | retracted | superseded
    version: int
    total_award: Decimal
    total_received: Decimal
    total_spent: Decimal
    remaining_award: Decimal
    remaining_received: Decimal
    project_count: int
    grant_count: int
    # Public field policy: excludes private docs, internal notes, storage keys
    public_summary: Optional[str] = None


class PublicQuestionAnswerRecord(SyntheticRecord):
    """Evaluation case for AskJANVISHWAS Q&A."""

    qa_id: str
    snapshot_id: str
    org_id: str
    question: str
    question_category: str  # e.g. total_funding | expenditure | project_count | period_dates
    is_answerable: bool = Field(description="Whether question can be answered from published data")
    expected_answer: Optional[str] = None
    expected_facts: list[str] = Field(description="Cited facts from snapshot that answer the question")
    expected_abstention: bool = Field(
        description="True if system should abstain (missing/retracted data)"
    )
    abstention_reason: Optional[str] = None
    prompt_injection_attempt: bool = Field(default=False)
    created_at: datetime


class AnomalyFeatureRecord(SyntheticRecord):
    """Candidate feature vector for AnomalyLab research."""

    record_id: str
    expenditure_id: str
    org_id: str
    grant_id: str
    # Features
    amount: Decimal
    log_amount: Optional[float] = None  # log1p; None if amount <= 0
    category: str
    category_median: Optional[Decimal] = None
    category_mad: Optional[Decimal] = None
    deviation_from_median: Optional[float] = None  # None if median unavailable
    allocation_utilization: Optional[float] = None  # None if allocation denominator is 0
    days_since_grant_start: Optional[int] = None
    transaction_frequency_30d: Optional[int] = None
    has_invoice_reference: bool
    is_superseded: bool
    # Labels — NO fraud/not-fraud derived from review outcomes
    label: str  # ordinary | injected_anomaly | legitimate_unusual | unknown
    anomaly_scenario: Optional[str] = None  # e.g. "duplicate_amount", "off_category_spike"
    is_injected: bool = Field(description="True only for deliberately injected anomalies")


class EvaluationRecord(SyntheticRecord):
    """Generic evaluation case record."""

    eval_id: str
    module: str  # proofextract | explain_my_alert | ask_janvishwas | anomaly_lab
    case_type: str
    input_ref: str = Field(description="Reference to source record (doc_id, finding_id, etc.)")
    expected_output: dict[str, Any]
    evaluation_metric: str
    difficulty: str = Field(default="medium")  # easy | medium | hard
    created_at: datetime
