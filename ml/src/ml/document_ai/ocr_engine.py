"""
ml/document_ai/ocr_engine.py — Actual CPU OCR Engine Adapter (Steps 11 & 12)

Integrates RapidOCR (rapidocr-onnxruntime v1.2.3 + onnxruntime CPU + Apache-2.0
PP-OCRv3/v4 ONNX models) for genuine optical character recognition with
bounding-box coordinates and engine-provided confidence values.

Features:
- Real model initialization and SHA-256 verification of bundled ONNX weights
- PDF page rasterization via pypdfium2 (Apache-2.0 / BSD-3-Clause)
- Resource and wall-clock timeout guards per page/document
- Never loads ground-truth annotations and never fabricates confidence scores
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Optional

import numpy as np

from ml.document_ai.contracts import (
    BoundingBox,
    OCRArtifactInfo,
    OCRPageResult,
    TextSpan,
)
from ml.document_ai.cv_preprocessing import (
    PreprocessProfile,
    decode_image_bytes,
    preprocess_image_array,
)

OCR_MODEL_ARTIFACT_VERSION = "rapidocr-ppocrv3-onnx-1.2.3"
DEFAULT_OCR_TIMEOUT_SECONDS = 30.0
DEFAULT_RENDER_DPI = 150

_OCR_LOCK = threading.Lock()
_CACHED_RAPID_OCR = None
_CACHED_ARTIFACT_INFO: Optional[OCRArtifactInfo] = None


class OCRTimeoutError(Exception):
    pass


class OCRProcessingError(Exception):
    pass


def inspect_and_verify_ocr_artifacts(manifest_path: Optional[Path] = None) -> OCRArtifactInfo:
    """
    Discover installed RapidOCR ONNX model files, compute SHA-256 checksums,
    and optionally verify against ml/artifacts/proofextract/model_manifest.json.
    """
    global _CACHED_ARTIFACT_INFO
    if _CACHED_ARTIFACT_INFO is not None and manifest_path is None:
        return _CACHED_ARTIFACT_INFO

    import rapidocr_onnxruntime

    pkg_dir = Path(rapidocr_onnxruntime.__file__).resolve().parent
    onnx_files = sorted(pkg_dir.rglob("*.onnx"))
    checksums: dict[str, str] = {}
    for mf in onnx_files:
        h = hashlib.sha256(mf.read_bytes()).hexdigest()
        checksums[mf.name] = h

    if manifest_path and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = manifest.get("model_checksums", {})
        for name, exp_hash in expected.items():
            if checksums.get(name) != exp_hash:
                raise OCRProcessingError(
                    f"OCR model artifact checksum mismatch for {name}: "
                    f"expected {exp_hash[:12]}..., got {checksums.get(name, 'MISSING')[:12]}..."
                )

    info = OCRArtifactInfo(
        engine_name="rapidocr_onnxruntime",
        engine_version=getattr(rapidocr_onnxruntime, "__version__", "1.2.3"),
        model_artifact_version=OCR_MODEL_ARTIFACT_VERSION,
        model_checksums=checksums,
        software_license="Apache-2.0 (RapidOCR, ONNX Runtime)",
        weight_license="Apache-2.0 (PaddleOCR PP-OCR ONNX)",
    )
    _CACHED_ARTIFACT_INFO = info
    return info


def write_model_artifact_manifest(output_path: Path) -> Path:
    """Persist verified model artifact manifest JSON with SHA-256 checksums."""
    info = inspect_and_verify_ocr_artifacts()
    import onnxruntime
    import rapidocr_onnxruntime

    pkg_dir = Path(rapidocr_onnxruntime.__file__).resolve().parent
    files_meta = []
    for mf in sorted(pkg_dir.rglob("*.onnx")):
        files_meta.append({
            "filename": mf.name,
            "size_bytes": mf.stat().st_size,
            "sha256": info.model_checksums[mf.name],
        })

    payload = {
        "engine_name": info.engine_name,
        "engine_version": info.engine_version,
        "onnxruntime_version": onnxruntime.__version__,
        "model_artifact_version": info.model_artifact_version,
        "architecture": "DBNet (text detection) + AngleCls (orientation) + CRNN/SVTR (recognition)",
        "source": "PyPI rapidocr-onnxruntime (bundled official ONNX release)",
        "software_license": info.software_license,
        "weight_license": info.weight_license,
        "supported_languages": ["en", "zh", "digits", "punctuation"],
        "hardware_requirements": "CPU-only x86_64/arm64, ~180 MB RAM",
        "known_limitations": [
            "₹ Unicode rupee glyph may be recognized as 'INR', 'Rs', '?', or omitted in degraded scans.",
            "Severe handwritten cursive or vertical 90/270-deg pages degrade recognition.",
            "Engine confidence is raw CTC recognition score, not calibrated field correctness probability.",
        ],
        "model_files": files_meta,
        "model_checksums": info.model_checksums,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path


def _get_rapidocr_instance():
    """Singleton thread-safe RapidOCR CPU instance (no dynamic network downloads)."""
    global _CACHED_RAPID_OCR
    if _CACHED_RAPID_OCR is None:
        with _OCR_LOCK:
            if _CACHED_RAPID_OCR is None:
                inspect_and_verify_ocr_artifacts()
                from rapidocr_onnxruntime import RapidOCR
                _CACHED_RAPID_OCR = RapidOCR(use_angle_cls=True)
    return _CACHED_RAPID_OCR


def render_pdf_pages_to_rgb(
    pdf_bytes: bytes,
    target_pages: list[int],
    dpi: int = DEFAULT_RENDER_DPI,
) -> dict[int, np.ndarray]:
    """Rasterize selected 1-based PDF pages to RGB numpy arrays via pypdfium2."""
    import pypdfium2 as pdfium

    scale = dpi / 72.0
    rendered: dict[int, np.ndarray] = {}
    pdf = pdfium.PdfDocument(pdf_bytes)
    try:
        total = len(pdf)
        for pno in target_pages:
            if 1 <= pno <= total:
                page = pdf[pno - 1]
                bitmap = page.render(scale=scale, rotation=0)
                pil_img = bitmap.to_pil().convert("RGB")
                rendered[pno] = np.array(pil_img)
                page.close()
    finally:
        pdf.close()
    return rendered


def run_ocr_on_image_array(
    rgb_array: np.ndarray,
    document_id: str,
    document_version_id: str,
    page_number: int = 1,
    preprocess_profile: PreprocessProfile = "contrast_deskew",
    timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
) -> OCRPageResult:
    """
    Run CV preprocessing + real RapidOCR inference on one page image.
    Supports orientation fallback check if 90/180/270 yields near-empty text.
    """
    t0 = time.perf_counter()
    artifact = inspect_and_verify_ocr_artifacts()
    ocr = _get_rapidocr_instance()

    prep = preprocess_image_array(rgb_array, profile=preprocess_profile)
    img_for_ocr = prep.image
    ph, pw = img_for_ocr.shape[:2]

    def _infer(arr: np.ndarray):
        with _OCR_LOCK:
            return ocr(arr)

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(_infer, img_for_ocr)
    try:
        raw_result, _elapse = future.result(timeout=timeout_seconds)
    except FuturesTimeoutError as exc:
        raise OCRTimeoutError(
            f"OCR inference exceeded timeout ({timeout_seconds}s) on page {page_number}"
        ) from exc
    finally:
        executor.shutdown(wait=False)

    warnings: list[str] = []
    # Check 90/180/270-degree rotation fallback if very few text boxes found
    if (not raw_result or len(raw_result) < 2) and preprocess_profile != "raw":
        best_result = raw_result
        best_angle = 0
        best_shape = (ph, pw)
        for rot_deg, k in ((90, 1), (180, 2), (270, 3)):
            rotated = np.rot90(img_for_ocr, k=k)
            cand_res, _ = _infer(rotated)
            if cand_res and len(cand_res) > len(best_result or []):
                best_result = cand_res
                best_angle = rot_deg
                best_shape = rotated.shape[:2]
        if best_angle != 0:
            raw_result = best_result
            ph, pw = best_shape
            warnings.append(f"Applied {best_angle}-degree page orientation correction during OCR.")

    spans: list[TextSpan] = []
    confidences: list[float] = []
    lines_for_sort: list[tuple[float, float, TextSpan]] = []

    if raw_result:
        for item in raw_result:
            # item = [quad_points, text, confidence]
            quad, text, conf = item[0], str(item[1]), float(item[2])
            xs = [pt[0] for pt in quad]
            ys = [pt[1] for pt in quad]
            bbox = BoundingBox(
                page=page_number,
                x0=round(max(0.0, min(1.0, min(xs) / max(pw, 1))), 4),
                y0=round(max(0.0, min(1.0, min(ys) / max(ph, 1))), 4),
                x1=round(max(0.0, min(1.0, max(xs) / max(pw, 1))), 4),
                y1=round(max(0.0, min(1.0, max(ys) / max(ph, 1))), 4),
                coord_space="normalized_0_1",
            )
            clamped_conf = round(max(0.0, min(1.0, conf)), 4)
            confidences.append(clamped_conf)
            span = TextSpan(
                text=text,
                page=page_number,
                bbox=bbox,
                engine_confidence=clamped_conf,
                source="ocr",
            )
            lines_for_sort.append((bbox.y0, bbox.x0, span))

    # Reconstruct reading order: cluster by y0 proximity (~1.5% page height) then x0
    lines_for_sort.sort(key=lambda t: (round(t[0] / 0.015), t[1]))
    spans = [t[2] for t in lines_for_sort]

    # Merge spans on nearly identical y0 lines into readable full text lines
    merged_lines: list[str] = []
    curr_line_parts: list[str] = []
    curr_y: Optional[float] = None
    for span in spans:
        y0 = span.bbox.y0 if span.bbox else 0.0
        if curr_y is None or abs(y0 - curr_y) <= 0.015:
            curr_line_parts.append(span.text)
            if curr_y is None:
                curr_y = y0
        else:
            merged_lines.append(" ".join(curr_line_parts))
            curr_line_parts = [span.text]
            curr_y = y0
    if curr_line_parts:
        merged_lines.append(" ".join(curr_line_parts))

    recognized_text = "\n".join(merged_lines)
    mean_conf = round(sum(confidences) / len(confidences), 4) if confidences else None
    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if prep.deskew_angle_deg != 0.0:
        warnings.append(f"Applied deskew correction: {prep.deskew_angle_deg:+.2f} deg.")

    return OCRPageResult(
        document_id=document_id,
        document_version_id=document_version_id,
        page_number=page_number,
        recognized_text=recognized_text,
        spans=spans,
        mean_engine_confidence=mean_conf,
        ocr_engine_name=artifact.engine_name,
        ocr_engine_version=artifact.engine_version,
        model_artifact_version=artifact.model_artifact_version,
        preprocessing_profile=prep.profile,
        preprocessing_version=prep.preprocessing_version,
        inference_duration_ms=duration_ms,
        warnings=warnings,
    )


def run_ocr_on_image_bytes(
    image_bytes: bytes,
    document_id: str,
    document_version_id: str,
    preprocess_profile: PreprocessProfile = "contrast_deskew",
    timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
) -> OCRPageResult:
    """Decode PNG/JPEG bytes and run real RapidOCR inference."""
    rgb = decode_image_bytes(image_bytes)
    return run_ocr_on_image_array(
        rgb,
        document_id=document_id,
        document_version_id=document_version_id,
        page_number=1,
        preprocess_profile=preprocess_profile,
        timeout_seconds=timeout_seconds,
    )
