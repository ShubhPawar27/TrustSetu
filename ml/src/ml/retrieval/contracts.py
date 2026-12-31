"""
Typed Pydantic v2 contracts for Phase 15.4 AskJANVISHWAS (Steps 6, 8-13, 28-32).

All public financial facts retain exact Decimal string formatting, source metadata,
reporting-period context, and strict public/private separation.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

ASK_SCHEMA_VERSION = "15.4.0"
CORPUS_V2_VERSION = "15.4.0"
CHUNKING_VERSION = "15.4.0"

AskIntent = Literal[
    "NGO_DISCOVERY",
    "NGO_PROFILE",
    "GRANT_AWARD",
    "FUNDING_RECEIVED",
    "EXPENDITURE_TOTAL",
    "EXPENDITURE_CATEGORY",
    "PROJECT_INFORMATION",
    "REPORTING_PERIOD",
    "SOURCE_INFORMATION",
    "DISCLOSURE_AVAILABILITY",
    "REGISTRATION_INFORMATION",
    "FCRA_INFORMATION",
    "PUBLICATION_FRESHNESS",
    "SUPPORTED_COMPARISON",
    "PRIVATE_DATA_REQUEST",
    "UNSUPPORTED_REQUEST",
    "AMBIGUOUS_REQUEST",
]

AnswerabilityStatus = Literal[
    "answered",
    "ambiguous",
    "unavailable",
    "unsupported",
    "temporarily_unavailable",
]

GenerationMethod = Literal[
    "structured_deterministic",
    "hybrid_deterministic",
    "llm_rag_grounded",
    "deterministic_fallback",
]

PublicChunkType = Literal[
    "ngo_overview",
    "funding_fact",
    "expenditure_fact",
    "expenditure_category",
    "project_summary",
    "source_observation",
    "reporting_period",
    "fcra_registration",
    "disclosure_availability",
]


class PublicCorpusChunk(BaseModel):
    """Single provenance-bound chunk derived exclusively from a currently published snapshot."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    organization_id: str
    snapshot_id: str
    snapshot_version: int
    chunk_type: PublicChunkType
    title: str
    text: str
    public_name: str
    public_state: str
    public_district: str
    public_sector: str
    reporting_period_start: Optional[str] = None
    reporting_period_end: Optional[str] = None
    published_at: str
    amount_inr: Optional[str] = None
    currency: Optional[str] = None
    category_label: Optional[str] = None
    source_name: Optional[str] = None
    source_status: Optional[str] = None
    source_date: Optional[str] = None
    source_url: Optional[str] = None
    language: str = "en"
    content_sha256: str = ""


class PublicCorpusManifest(BaseModel):
    """Reproducible manifest for versioned published-only AskJANVISHWAS knowledge corpora."""

    model_config = ConfigDict(extra="forbid")

    corpus_version: str = CORPUS_V2_VERSION
    schema_version: str = ASK_SCHEMA_VERSION
    chunking_version: str = CHUNKING_VERSION
    generated_at: str
    snapshot_count: int
    snapshot_versions: dict[str, int] = Field(default_factory=dict)
    chunk_count: int
    content_sha256: str
    embedding_model_id: Optional[str] = None
    embedding_dim: Optional[int] = None
    index_config: dict[str, Any] = Field(default_factory=dict)
    is_synthetic: bool = True
    data_use_restrictions: str = (
        "Published public snapshots only. Excludes drafts, retracted/superseded snapshots, "
        "private documents, individual expenditures, reviewer notes, and audit logs."
    )


class RequestedPeriod(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_text: Optional[str] = None
    fy_label: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    explicit_year: Optional[int] = None
    is_latest: bool = False


class PublicOrganizationChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: str
    public_name: str
    public_state: str
    public_district: str
    public_sector: str
    reporting_period_start: Optional[str] = None
    reporting_period_end: Optional[str] = None
    published_at: str
    snapshot_version: int


class ParsedPublicQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_query: str
    normalized_query: str
    language: Literal["en", "hi", "mr", "unknown"] = "en"
    intent: AskIntent
    intent_confidence: float = 1.0
    candidate_org_names: list[str] = Field(default_factory=list)
    resolved_org_id: Optional[str] = None
    state_filter: Optional[str] = None
    district_filter: Optional[str] = None
    sector_filter: Optional[str] = None
    requested_period: RequestedPeriod = Field(default_factory=RequestedPeriod)
    requested_category: Optional[str] = None
    is_private_request: bool = False
    is_injection_attempt: bool = False
    injection_signals: list[str] = Field(default_factory=list)
    ambiguity_candidates: list[PublicOrganizationChoice] = Field(default_factory=list)
    used_conversation_context: bool = False


class FinancialFactItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    citation_id: str
    fact_type: str
    label: str
    amount_inr: Optional[str] = None
    text_value: Optional[str] = None
    currency: Optional[str] = None
    reporting_period: str
    source_name: str
    source_status: str
    source_date: str


class PublicCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    citation_id: str
    organization_id: str
    snapshot_id: str
    snapshot_version: int
    source_name: str
    source_status: str
    source_date: str
    reporting_period: str
    source_url: Optional[str] = None
    profile_path: str
    chunk_type: str


class RetrievedChunkCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk: PublicCorpusChunk
    score: float
    retrieval_method: Literal["structured", "keyword_bm25", "semantic_onnx", "hybrid_rrf"]


class GroundedPublicContext(BaseModel):
    """Bounded context derived solely from verified current published disclosures."""

    model_config = ConfigDict(extra="forbid")

    context_version: str = ASK_SCHEMA_VERSION
    query: ParsedPublicQuery
    resolved_organization: Optional[PublicOrganizationChoice] = None
    matched_organizations: list[PublicOrganizationChoice] = Field(default_factory=list)
    financial_facts: list[FinancialFactItem] = Field(default_factory=list)
    citations: list[PublicCitation] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunkCandidate] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    allowed_citation_ids: list[str] = Field(default_factory=list)
    snapshot_revalidated: bool = True
    precheck_status: AnswerabilityStatus = "answered"
    precheck_reason: Optional[str] = None


class AskAnswerResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_id: str
    conversation_id: Optional[str] = None
    answer: str
    answerability_status: AnswerabilityStatus
    resolved_public_organization: Optional[PublicOrganizationChoice] = None
    clarification_choices: list[PublicOrganizationChoice] = Field(default_factory=list)
    intent: AskIntent
    language: str = "en"
    reporting_period: Optional[str] = None
    financial_facts: list[FinancialFactItem] = Field(default_factory=list)
    citations: list[PublicCitation] = Field(default_factory=list)
    publication_timestamp: Optional[str] = None
    generation_method: GenerationMethod
    fallback_reason: Optional[str] = None
    provider_name: str = "deterministic"
    model_version: Optional[str] = None
    prompt_version: Optional[str] = None
    limitations: list[str] = Field(default_factory=list)
    suggested_follow_up_questions: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Information is grounded solely in current moderator-approved JANVISHWAS public disclosures "
        "with explicit source attribution and does not imply government certification or compliance scores."
    )


class AskValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_valid: bool
    schema_valid: bool = True
    numerical_valid: bool = True
    citations_valid: bool = True
    safety_valid: bool = True
    publication_valid: bool = True
    violations: list[str] = Field(default_factory=list)
    invalid_citations: list[str] = Field(default_factory=list)
    unexpected_numbers: list[str] = Field(default_factory=list)
