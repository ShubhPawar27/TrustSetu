"""
Typed Pydantic v2 contracts for ExplainMyAlert (Phase 15.3, Steps 4-5, 15, 24-25).

Reusable by Phase 15.4 AskJANVISHWAS for grounded citations, validation reports,
and fail-closed fallback semantics.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

EXPLANATION_SCHEMA_VERSION = "15.3.0"
EXPLANATION_DISCLAIMER = (
    "This explanation describes a rule-generated review candidate. "
    "It does not establish fraud, misconduct or regulatory non-compliance."
)

RuleCode = Literal["RULE-01", "RULE-02", "RULE-03", "RULE-04", "RULE-05", "RULE-06"]
GenerationMethod = Literal[
    "deterministic_template",
    "llm_enhanced_grounded",
    "deterministic_fallback",
]
ValidationStatus = Literal["passed", "failed_fallback_applied", "failed_rejected"]


class SupportingRecordRef(BaseModel):
    """Permission-scoped ledger or document record participating in a finding."""

    model_config = ConfigDict(extra="forbid")

    citation_id: str  # e.g. REF-01, REF-02
    record_role: Literal["subject", "comparison", "supporting"]
    record_type: Literal[
        "expenditure",
        "budget_allocation",
        "funding_receipt",
        "document_version",
        "reported_balance",
        "source_record",
        "grant_calculation",
    ]
    record_id: str
    transaction_reference: Optional[str] = None
    invoice_reference: Optional[str] = None
    category: Optional[str] = None
    record_date: Optional[str] = None
    amount_inr: Optional[str] = None  # Exact decimal string or None
    status: Optional[str] = None
    summary_label: str = ""
    navigate_path: Optional[str] = None  # App-relative route ONLY (no storage_key / presigned URL)


class EvidenceCitation(BaseModel):
    """Evidence & ProofExtract provenance reference without private object keys."""

    model_config = ConfigDict(extra="forbid")

    citation_id: str
    document_version_id: str
    document_id: Optional[str] = None
    document_title: Optional[str] = None
    original_filename: Optional[str] = None
    version_number: Optional[int] = None
    processing_status: Optional[str] = None  # ready | uploaded | scanning | quarantined | failed
    scan_status: Optional[str] = None
    sha256_prefix: Optional[str] = None
    proofextract_state: Optional[
        Literal[
            "not_run",
            "raw_ocr",
            "unconfirmed_candidate",
            "human_corrected",
            "human_confirmed",
            "blocked_or_unavailable",
        ]
    ] = None
    proofextract_extraction_id: Optional[str] = None
    proofextract_pipeline_version: Optional[str] = None
    proofextract_summary: Optional[str] = None


class SourceProvenanceRef(BaseModel):
    """Source observation provenance attached to the grant or evidence context."""

    model_config = ConfigDict(extra="forbid")

    citation_id: str
    source_record_id: Optional[str] = None
    source_name: str
    source_type: str
    source_status: str
    observation_date: Optional[str] = None


class CalculationOperand(BaseModel):
    """Single exact numeric or contextual operand used in a deterministic calculation."""

    model_config = ConfigDict(extra="forbid")

    name: str
    label: str
    value: Optional[str] = None  # Decimal string, ISO date string, or explicit None
    unit: Optional[str] = None   # e.g. "INR", "ISO_DATE", "COUNT"
    is_missing: bool = False


class FinancialCalculationBreakdown(BaseModel):
    """Exact financial calculation representation (Decimal strings only, no floats)."""

    model_config = ConfigDict(extra="forbid")

    currency: str = "INR"
    observed_amount: Optional[str] = None
    expected_amount: Optional[str] = None
    difference_amount: Optional[str] = None
    difference_sign_convention: Optional[str] = None
    formula: str
    operands: list[CalculationOperand] = Field(default_factory=list)


class ExplanationContext(BaseModel):
    """
    Immutable, reproducible, authorization-scoped context assembled before explanation generation.
    Treats all text inside supporting records as untrusted data.
    """

    model_config = ConfigDict(extra="forbid")

    context_version: str = EXPLANATION_SCHEMA_VERSION
    finding_id: str
    organization_id: str
    grant_id: str
    grant_name: Optional[str] = None
    project_ids: list[str] = Field(default_factory=list)
    rule_code: RuleCode
    rule_version: str
    ruleset_version: str
    reconciliation_run_id: str
    evaluation_timestamp: str
    reporting_period_start: Optional[str] = None
    reporting_period_end: Optional[str] = None
    project_period_start: Optional[str] = None
    project_period_end: Optional[str] = None
    input_fingerprint: str
    finding_fingerprint: str
    historical_summary: str
    calculation: FinancialCalculationBreakdown
    raw_calculation_details: dict[str, Any] = Field(default_factory=dict)
    supporting_records: list[SupportingRecordRef] = Field(default_factory=list)
    evidence_references: list[EvidenceCitation] = Field(default_factory=list)
    source_references: list[SourceProvenanceRef] = Field(default_factory=list)
    known_limitations: list[str] = Field(default_factory=list)
    is_stale: bool = False
    stale_reason: Optional[str] = None
    current_financial_note: Optional[str] = None
    evidence_store_unavailable: bool = False
    evidence_requirement_configured: bool = False
    allowed_citation_ids: list[str] = Field(default_factory=list)
    context_fingerprint: str = ""

    def compute_context_fingerprint(self) -> str:
        payload = self.model_dump(exclude={"context_fingerprint"})
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class StructuredExplanation(BaseModel):
    """Authoritative output contract returned by ExplainMyAlert API & ML package."""

    model_config = ConfigDict(extra="forbid")

    explanation_id: str
    finding_id: str
    organization_id: str
    rule_code: RuleCode
    rule_version: str
    ruleset_version: str
    generation_method: GenerationMethod
    explanation_version: str = EXPLANATION_SCHEMA_VERSION
    template_version: str
    prompt_version: Optional[str] = None
    language: str = "en"
    summary: str
    reason_for_finding: str
    financial_calculation: FinancialCalculationBreakdown
    supporting_records: list[SupportingRecordRef] = Field(default_factory=list)
    evidence_references: list[EvidenceCitation] = Field(default_factory=list)
    source_references: list[SourceProvenanceRef] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    suggested_review_questions: list[str] = Field(default_factory=list)
    citation_ids_used: list[str] = Field(default_factory=list)
    evaluation_timestamp: str
    is_stale: bool = False
    stale_warning: Optional[str] = None
    validation_status: ValidationStatus = "passed"
    fallback_reason: Optional[str] = None
    provider_name: str = "deterministic"
    model_version: Optional[str] = None
    context_fingerprint: str = ""
    disclaimer: str = EXPLANATION_DISCLAIMER


class ExplanationValidationReport(BaseModel):
    """Outcome of post-generation numerical, citation, date, and safety validation."""

    model_config = ConfigDict(extra="forbid")

    is_valid: bool
    schema_valid: bool = True
    numerical_valid: bool = True
    rule_consistent: bool = True
    citations_valid: bool = True
    dates_valid: bool = True
    non_accusatory_valid: bool = True
    uncertainty_present: bool = True
    violations: list[str] = Field(default_factory=list)
    invalid_citations: list[str] = Field(default_factory=list)
    unexpected_numbers: list[str] = Field(default_factory=list)
    prohibited_phrases_found: list[str] = Field(default_factory=list)


class InvalidInputExplanation(BaseModel):
    """Structured explanation for RULE-06 ingestion/CSV validation errors (distinct from persisted findings)."""

    model_config = ConfigDict(extra="forbid")

    rule_code: Literal["RULE-06"] = "RULE-06"
    error_code: str
    field_name: Optional[str] = None
    source_row_number: Optional[int] = None
    summary: str
    reason_for_rejection: str
    remediation_steps: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Input validation rejects malformed records before ledger posting; "
        "no persisted finding was created."
    )
