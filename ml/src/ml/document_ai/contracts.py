"""
ml/document_ai/contracts.py — Phase 15.2 ProofExtract Canonical Data Contracts

Defines typed Pydantic v2 models separating:
- Secure file metadata
- Page-level document classification
- Native PDF / OCR engine raw outputs (with artifact provenance)
- Layout regions
- Structured financial field candidates (with normalized Decimal / ISO values)
- Consistency validation & transparent uncalibrated confidence + abstention codes
- End-to-end ExtractionResult and BenchmarkMetrics

Security: No raw ground-truth annotations are ever referenced or permitted here.
Financial: Monetary values are represented strictly as Decimal / decimal strings.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


DocumentRoute = Literal[
    "native_pdf_text",
    "scanned_pdf_image",
    "hybrid_pdf",
    "image_png",
    "image_jpeg",
    "unsupported",
]

ExtractionMethod = Literal["native_text", "ocr", "skipped", "failed"]

OverallExtractionStatus = Literal[
    "suggested",
    "needs_manual_review",
    "unsupported_document",
    "failed",
]

FieldValidationStatus = Literal[
    "valid",
    "invalid",
    "missing",
    "ambiguous",
    "inconsistent_arithmetic",
    "unsupported_format",
]


class BoundingBox(BaseModel):
    """Normalized page-relative bounding box [0..1] or PDF point coordinates."""

    page: int = Field(ge=1)
    x0: float
    y0: float
    x1: float
    y1: float
    coord_space: Literal["normalized_0_1", "pdf_points", "pixels"] = "normalized_0_1"


class TextSpan(BaseModel):
    """Single word/line span extracted from native PDF or OCR."""

    text: str
    page: int = Field(ge=1)
    bbox: Optional[BoundingBox] = None
    engine_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    source: ExtractionMethod = "native_text"


class PageClassification(BaseModel):
    """Deterministic page-level inspection and routing decision."""

    page_number: int = Field(ge=1)
    route: Literal["native_text", "ocr", "empty", "unsupported"]
    native_char_count: int = Field(ge=0)
    has_embedded_images: bool = False
    reason: str


class FileValidationMetadata(BaseModel):
    """Validated input document properties (no private MinIO storage_key)."""

    document_id: str
    document_version_id: str
    filename: str
    mime_type: str
    size_bytes: int = Field(ge=0)
    sha256: str
    page_count: int = Field(ge=0)
    image_dimensions: Optional[tuple[int, int]] = None
    document_route: DocumentRoute


class OCRArtifactInfo(BaseModel):
    """Provenance and integrity record for OCR / parser models."""

    engine_name: str
    engine_version: str
    model_artifact_version: str
    model_checksums: dict[str, str] = Field(default_factory=dict)
    software_license: str
    weight_license: str


class OCRPageResult(BaseModel):
    """Standard OCR output contract for one rendered page."""

    document_id: str
    document_version_id: str
    page_number: int = Field(ge=1)
    recognized_text: str
    spans: list[TextSpan] = Field(default_factory=list)
    mean_engine_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    ocr_engine_name: str
    ocr_engine_version: str
    model_artifact_version: str
    preprocessing_profile: str
    preprocessing_version: str
    inference_duration_ms: float = Field(ge=0.0)
    warnings: list[str] = Field(default_factory=list)


class LayoutRegion(BaseModel):
    """Semantic document region inferred from coordinates and reading order."""

    region_type: Literal[
        "heading",
        "invoice_metadata",
        "vendor_details",
        "recipient_details",
        "item_table",
        "totals_summary",
        "footer",
        "unclassified",
    ]
    page: int = Field(ge=1)
    text: str
    lines: list[str] = Field(default_factory=list)
    bbox: Optional[BoundingBox] = None


class CandidateAlternative(BaseModel):
    """Alternative extraction candidate when a document contains conflicting signals."""

    raw_text: str
    normalized_value: Optional[str] = None
    page_number: int = Field(ge=1)
    bbox: Optional[BoundingBox] = None
    heuristic_score: float = Field(ge=0.0, le=1.0)
    source_label: Optional[str] = None


class ExtractedFieldCandidate(BaseModel):
    """Structured field suggestion with provenance and abstention awareness."""

    field_name: Literal[
        "document_type",
        "invoice_number",
        "invoice_date",
        "vendor_name",
        "transaction_reference",
        "receipt_reference",
        "subtotal",
        "discount",
        "tax_amount",
        "total_amount",
        "currency",
    ]
    raw_text: Optional[str] = None
    normalized_value: Optional[str] = None
    page_number: Optional[int] = Field(default=None, ge=1)
    bbox: Optional[BoundingBox] = None
    method: ExtractionMethod = "skipped"
    ocr_engine_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    heuristic_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    confidence_calibrated: bool = Field(
        default=False,
        description="Always False unless empirically calibrated on validated labelled dev set",
    )
    validation_status: FieldValidationStatus = "missing"
    human_confirmed: bool = False
    warnings: list[str] = Field(default_factory=list)
    alternatives: list[CandidateAlternative] = Field(default_factory=list)


class ArithmeticConsistencyResult(BaseModel):
    """Exact Decimal invoice arithmetic check (subtotal - discount + tax == total)."""

    checked: bool
    consistent: Optional[bool] = None
    subtotal: Optional[str] = None
    discount: Optional[str] = None
    tax_amount: Optional[str] = None
    expected_total: Optional[str] = None
    observed_total: Optional[str] = None
    delta: Optional[str] = None
    reason: str


class ExtractionResult(BaseModel):
    """Complete ProofExtract output contract (never auto-commits financial records)."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    document_version_id: str
    input_sha256: str
    pipeline_version: str = "15.2.0"
    extractor_version: str
    preprocessing_profile: str
    preprocessing_version: str
    ocr_artifact: Optional[OCRArtifactInfo] = None
    file_metadata: Optional[FileValidationMetadata] = None
    page_classifications: list[PageClassification] = Field(default_factory=list)
    layout_regions: list[LayoutRegion] = Field(default_factory=list)
    status: OverallExtractionStatus
    committed: bool = Field(default=False, description="Always False — no auto-posting")
    fields: list[ExtractedFieldCandidate] = Field(default_factory=list)
    arithmetic_consistency: Optional[ArithmeticConsistencyResult] = None
    abstention_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(
        default_factory=lambda: [
            "AI-assisted suggestion only; not independently verified accounting evidence.",
            "Heuristic confidence is uncalibrated; explicit human confirmation is mandatory before drafting or posting.",
        ]
    )
    raw_text_preview: Optional[str] = Field(
        default=None,
        description="Bounded text extract for human verification; never logged or exposed publicly",
    )
    total_duration_ms: float = Field(default=0.0, ge=0.0)
    peak_memory_mb: Optional[float] = None
    extracted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
