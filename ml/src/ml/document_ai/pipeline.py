"""
ml/document_ai/pipeline.py — Complete Executable ProofExtract Pipeline (Step 19)

Orchestrates:
  File validation + SHA-256 check
  -> Page-level classification & routing
  -> Native PDF extraction (pdfplumber/pypdf) and/or CV preprocessing + RapidOCR CPU
  -> Layout region reconstruction
  -> Multi-strategy structured financial field extraction
  -> Exact Decimal & ISO date normalization
  -> Deterministic arithmetic & field consistency checks
  -> Transparent uncalibrated confidence & abstention gate
  -> Traceable ExtractionResult JSON (committed=False always)
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Optional

from ml.document_ai.classifier import classify_document
from ml.document_ai.confidence import assess_confidence_and_abstention
from ml.document_ai.contracts import (
    ExtractionResult,
    OCRArtifactInfo,
    TextSpan,
)
from ml.document_ai.cv_preprocessing import CV_PREPROCESSING_VERSION, PreprocessProfile
from ml.document_ai.field_extractor import EXTRACTOR_VERSION, extract_structured_fields
from ml.document_ai.file_guard import (
    DEFAULT_MAX_PAGES,
    DEFAULT_MAX_SIZE_BYTES,
    FileSecurityError,
    validate_document_bytes,
)
from ml.document_ai.layout_analyzer import analyze_layout
from ml.document_ai.native_pdf import extract_native_pdf_pages
from ml.document_ai.ocr_engine import (
    DEFAULT_OCR_TIMEOUT_SECONDS,
    OCRProcessingError,
    OCRTimeoutError,
    inspect_and_verify_ocr_artifacts,
    render_pdf_pages_to_rgb,
    run_ocr_on_image_array,
    run_ocr_on_image_bytes,
)
from ml.document_ai.validator import validate_extracted_fields

PIPELINE_VERSION = "15.2.0"


def _get_peak_memory_mb() -> Optional[float]:
    try:
        import psutil
        return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)
    except Exception:
        return None


class ProofExtractPipeline:
    """Stateless, reproducible ProofExtract document intelligence runner."""

    def __init__(
        self,
        preprocess_profile: PreprocessProfile = "contrast_deskew",
        max_size_bytes: int = DEFAULT_MAX_SIZE_BYTES,
        max_pages: int = DEFAULT_MAX_PAGES,
        ocr_timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
        force_ocr_on_all_pages: bool = False,
    ) -> None:
        self.preprocess_profile = preprocess_profile
        self.max_size_bytes = max_size_bytes
        self.max_pages = max_pages
        self.ocr_timeout_seconds = ocr_timeout_seconds
        self.force_ocr_on_all_pages = force_ocr_on_all_pages

    def process_bytes(
        self,
        data: bytes,
        filename: str,
        document_id: str,
        document_version_id: str,
        expected_sha256: Optional[str] = None,
    ) -> ExtractionResult:
        """Process immutable document bytes and return structured ExtractionResult."""
        t0 = time.perf_counter()

        try:
            meta = validate_document_bytes(
                data=data,
                filename=filename,
                document_id=document_id,
                document_version_id=document_version_id,
                expected_sha256=expected_sha256,
                max_size_bytes=self.max_size_bytes,
                max_pages=self.max_pages,
            )
        except FileSecurityError as exc:
            return ExtractionResult(
                document_id=document_id,
                document_version_id=document_version_id,
                input_sha256="",
                pipeline_version=PIPELINE_VERSION,
                extractor_version=EXTRACTOR_VERSION,
                preprocessing_profile=self.preprocess_profile,
                preprocessing_version=CV_PREPROCESSING_VERSION,
                status="unsupported_document",
                committed=False,
                abstention_reasons=[exc.code],
                warnings=[exc.message],
                total_duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                peak_memory_mb=_get_peak_memory_mb(),
            )

        doc_route, page_classes = classify_document(data, meta.mime_type)
        meta.document_route = doc_route
        if doc_route == "unsupported":
            return ExtractionResult(
                document_id=document_id,
                document_version_id=document_version_id,
                input_sha256=meta.sha256,
                pipeline_version=PIPELINE_VERSION,
                extractor_version=EXTRACTOR_VERSION,
                preprocessing_profile=self.preprocess_profile,
                preprocessing_version=CV_PREPROCESSING_VERSION,
                file_metadata=meta,
                page_classifications=page_classes,
                status="unsupported_document",
                committed=False,
                abstention_reasons=["UNSUPPORTED_DOCUMENT_ROUTE"],
                warnings=["No extractable native or visual pages detected."],
                total_duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                peak_memory_mb=_get_peak_memory_mb(),
            )

        all_spans: list[TextSpan] = []
        page_texts: list[str] = []
        warnings: list[str] = []
        ocr_artifact: Optional[OCRArtifactInfo] = None

        try:
            if meta.mime_type in ("image/png", "image/jpeg"):
                ocr_artifact = inspect_and_verify_ocr_artifacts()
                ocr_res = run_ocr_on_image_bytes(
                    data,
                    document_id=document_id,
                    document_version_id=document_version_id,
                    preprocess_profile=self.preprocess_profile,
                    timeout_seconds=self.ocr_timeout_seconds,
                )
                all_spans.extend(ocr_res.spans)
                if ocr_res.recognized_text:
                    page_texts.append(ocr_res.recognized_text)
                warnings.extend(ocr_res.warnings)
            else:
                # PDF document: support native_text, ocr, or hybrid per-page routing
                if self.force_ocr_on_all_pages:
                    native_pages = []
                    ocr_pages = [p.page_number for p in page_classes]
                else:
                    native_pages = [p.page_number for p in page_classes if p.route == "native_text"]
                    ocr_pages = [p.page_number for p in page_classes if p.route == "ocr"]

                native_results = extract_native_pdf_pages(data, target_pages=native_pages) if native_pages else {}

                rendered_imgs: dict = {}
                if ocr_pages:
                    ocr_artifact = inspect_and_verify_ocr_artifacts()
                    rendered_imgs = render_pdf_pages_to_rgb(data, target_pages=ocr_pages)

                for pc in page_classes:
                    pno = pc.page_number
                    if pno in native_results and not self.force_ocr_on_all_pages:
                        ninfo = native_results[pno]
                        all_spans.extend(ninfo["spans"])
                        if ninfo["text"]:
                            page_texts.append(ninfo["text"])
                        warnings.extend(ninfo["warnings"])
                    elif pno in rendered_imgs:
                        ocr_res = run_ocr_on_image_array(
                            rendered_imgs[pno],
                            document_id=document_id,
                            document_version_id=document_version_id,
                            page_number=pno,
                            preprocess_profile=self.preprocess_profile,
                            timeout_seconds=self.ocr_timeout_seconds,
                        )
                        all_spans.extend(ocr_res.spans)
                        if ocr_res.recognized_text:
                            page_texts.append(ocr_res.recognized_text)
                        warnings.extend(ocr_res.warnings)
        except (OCRTimeoutError, OCRProcessingError) as exc:
            return ExtractionResult(
                document_id=document_id,
                document_version_id=document_version_id,
                input_sha256=meta.sha256,
                pipeline_version=PIPELINE_VERSION,
                extractor_version=EXTRACTOR_VERSION,
                preprocessing_profile=self.preprocess_profile,
                preprocessing_version=CV_PREPROCESSING_VERSION,
                ocr_artifact=ocr_artifact,
                file_metadata=meta,
                page_classifications=page_classes,
                status="failed",
                committed=False,
                abstention_reasons=["OCR_PROCESSING_ERROR"],
                warnings=[str(exc)],
                total_duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                peak_memory_mb=_get_peak_memory_mb(),
            )

        regions, reconstructed_lines = analyze_layout(all_spans)
        raw_fields = extract_structured_fields(reconstructed_lines, regions)
        validated_fields, arithmetic = validate_extracted_fields(raw_fields)

        joined_text = "\n\n".join(page_texts).strip()
        status, abstention_reasons = assess_confidence_and_abstention(
            validated_fields,
            arithmetic,
            raw_text_length=len(joined_text),
        )

        return ExtractionResult(
            document_id=document_id,
            document_version_id=document_version_id,
            input_sha256=meta.sha256,
            pipeline_version=PIPELINE_VERSION,
            extractor_version=EXTRACTOR_VERSION,
            preprocessing_profile=self.preprocess_profile,
            preprocessing_version=CV_PREPROCESSING_VERSION,
            ocr_artifact=ocr_artifact,
            file_metadata=meta,
            page_classifications=page_classes,
            layout_regions=regions,
            status=status,
            committed=False,
            fields=validated_fields,
            arithmetic_consistency=arithmetic,
            abstention_reasons=abstention_reasons,
            warnings=list(dict.fromkeys(warnings)),
            raw_text_preview=joined_text[:4000] if joined_text else None,
            total_duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            peak_memory_mb=_get_peak_memory_mb(),
        )

    def process_file(
        self,
        file_path: Path,
        document_id: Optional[str] = None,
        document_version_id: Optional[str] = None,
        expected_sha256: Optional[str] = None,
    ) -> ExtractionResult:
        """Process a local file path safely."""
        data = file_path.read_bytes()
        doc_id = document_id or file_path.stem
        ver_id = document_version_id or doc_id
        return self.process_bytes(
            data=data,
            filename=file_path.name,
            document_id=doc_id,
            document_version_id=ver_id,
            expected_sha256=expected_sha256,
        )
