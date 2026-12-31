"""
ml/tests/test_proofextract_pipeline.py — Comprehensive Phase 15.2 ProofExtract Tests

Covers Step 29 requirements (items 1-27):
- Native PDF, real scanned PDF OCR, PNG, JPEG, multipage & hybrid PDF routing
- Rotated & blurred/low-quality scans
- Security file guard (corrupt bytes, active PDF /JavaScript, size limit, page limit, untrusted URLs)
- OCR timeout enforcement
- Structured extraction across all contract fields + Indian comma formatting
- Ambiguous date & conflicting total abstention + exact Decimal arithmetic consistency
- Bounding-box provenance, ONNX artifact SHA-256 verification, ground-truth isolation
- Golden Synthetic Invoice SYN-INV-2026-001 end-to-end verification
"""
from __future__ import annotations

import hashlib
import inspect
import io
import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from PIL import Image

from ml.document_ai.classifier import classify_document
from ml.document_ai.dataset_expander import (
    _images_to_image_only_pdf,
    _rasterize_and_degrade_pages,
    _render_vector_pdf_bytes,
    generate_golden_invoice_suite,
)
from ml.document_ai.file_guard import FileSecurityError, validate_document_bytes
from ml.document_ai.normalization import (
    normalize_currency_code,
    normalize_date_string,
    normalize_inr_amount,
    normalize_reference_identifier,
)
from ml.document_ai.ocr_engine import (
    OCRTimeoutError,
    inspect_and_verify_ocr_artifacts,
    write_model_artifact_manifest,
)
from ml.document_ai.pipeline import ProofExtractPipeline


class TestFileGuardAndLimits:
    def test_rejects_corrupt_spoofed_bytes_and_urls(self) -> None:
        with pytest.raises(FileSecurityError, match="magic bytes"):
            validate_document_bytes(b"MZ_FAKE_EXE", "bad.pdf", "d1", "v1")

        with pytest.raises(FileSecurityError, match="External URLs"):
            validate_document_bytes(b"%PDF-1.4...", "https://evil.example/inv.pdf", "d1", "v1")

        with pytest.raises(FileSecurityError, match="active content"):
            validate_document_bytes(
                b"%PDF-1.4\n1 0 obj << /JS (alert(1)) >> endobj",
                "xss.pdf",
                "d1",
                "v1",
            )

    def test_enforces_size_checksum_and_page_limits(self) -> None:
        sample = _render_vector_pdf_bytes(
            "invoice", "dev_layout_a", "INV-2026-00001", "2026-01-15",
            "Test Vendor", Decimal("1000.00"), None, None, Decimal("1000.00"),
        )
        with pytest.raises(FileSecurityError, match="exceeds limit"):
            validate_document_bytes(sample, "inv.pdf", "d1", "v1", max_size_bytes=50)

        with pytest.raises(FileSecurityError, match="SHA-256 mismatch"):
            validate_document_bytes(sample, "inv.pdf", "d1", "v1", expected_sha256="0" * 64)

        multi = _render_vector_pdf_bytes(
            "invoice", "dev_layout_a", "INV-2026-00002", "2026-01-15",
            "Test Vendor", Decimal("1000.00"), None, None, Decimal("1000.00"),
            multipage=True,
        )
        with pytest.raises(FileSecurityError, match="page count"):
            validate_document_bytes(multi, "multi.pdf", "d1", "v1", max_pages=1)


class TestNormalizationAndConsistency:
    def test_indian_comma_decimal_and_foreign_currency_rejection(self) -> None:
        assert normalize_inr_amount("INR 45,000.00").normalized_amount == "45000.00"
        assert normalize_inr_amount("₹1,25,000.50").normalized_amount == "125000.50"
        assert normalize_inr_amount("Rs. 45,000").normalized_amount == "45000.00"
        assert normalize_inr_amount("12.345.67").status == "ambiguous"
        assert normalize_inr_amount("USD 1,200.00").status == "unsupported_format"
        assert normalize_currency_code("EUR 500")[1] == "unsupported_format"
        assert normalize_currency_code("₹ 500")[0] == "INR"

    def test_unambiguous_and_ambiguous_dates(self) -> None:
        assert normalize_date_string("2026-11-20").iso_date == "2026-11-20"
        assert normalize_date_string("20 Nov 2026").iso_date == "2026-11-20"
        assert normalize_date_string("20/11/2026").iso_date == "2026-11-20"
        amb = normalize_date_string("04/05/2025")
        assert amb.status == "ambiguous"
        assert amb.iso_date is None

    def test_reference_normalization_preserves_hyphens(self) -> None:
        assert normalize_reference_identifier(" SYN - INV - 2026 - 001 ; ") == "SYN-INV-2026-001"


class TestRealInferenceAndEdgeCases:
    def test_native_pdf_scanned_pdf_png_jpeg_and_golden_invoice(self, tmp_path: Path) -> None:
        golden = generate_golden_invoice_suite(tmp_path / "golden")
        pipe = ProofExtractPipeline(preprocess_profile="contrast_deskew")

        # 1. Native PDF extraction
        nat_res = pipe.process_file(
            Path(golden["files"]["native_pdf"]["path"]),
            expected_sha256=golden["files"]["native_pdf"]["sha256"],
        )
        assert nat_res.committed is False
        assert nat_res.file_metadata is not None
        assert nat_res.file_metadata.document_route == "native_pdf_text"
        nat_map = {f.field_name: f for f in nat_res.fields}
        assert nat_map["invoice_number"].normalized_value == "SYN-INV-2026-001"
        assert nat_map["invoice_date"].normalized_value == "2026-11-20"
        assert nat_map["vendor_name"].normalized_value == "Example Water Equipment Supplier"
        assert nat_map["total_amount"].normalized_value == "45000.00"
        assert nat_map["currency"].normalized_value == "INR"
        assert nat_map["total_amount"].bbox is not None
        assert nat_map["total_amount"].confidence_calibrated is False

        # 2. Scanned PNG with real RapidOCR inference
        png_res = pipe.process_file(
            Path(golden["files"]["scanned_png"]["path"]),
            expected_sha256=golden["files"]["scanned_png"]["sha256"],
        )
        assert png_res.file_metadata is not None
        assert png_res.file_metadata.document_route == "image_png"
        assert png_res.ocr_artifact is not None
        assert png_res.ocr_artifact.engine_name == "rapidocr_onnxruntime"
        png_map = {f.field_name: f for f in png_res.fields}
        assert png_map["invoice_number"].normalized_value == "SYN-INV-2026-001"
        assert png_map["invoice_date"].normalized_value == "2026-11-20"
        assert png_map["total_amount"].normalized_value == "45000.00"
        assert png_map["total_amount"].ocr_engine_confidence is not None

        # 3. JPEG + Indian comma formatting
        vec = _render_vector_pdf_bytes(
            "invoice", "dev_layout_a", "INV-2026-77777", "2026-03-10",
            "Pragati Pumps Pvt Ltd", Decimal("125000.50"), None, None, Decimal("125000.50"),
            use_indian_commas=True,
        )
        imgs = _rasterize_and_degrade_pages(vec, seed=7, uneven_lighting=True)
        jpg_buf = io.BytesIO()
        Image.fromarray(imgs[0]).save(jpg_buf, format="JPEG", quality=80)
        jpg_res = pipe.process_bytes(jpg_buf.getvalue(), "scan.jpg", "doc-jpg", "ver-jpg")
        assert jpg_res.file_metadata is not None
        assert jpg_res.file_metadata.document_route == "image_jpeg"
        jpg_map = {f.field_name: f for f in jpg_res.fields}
        assert jpg_map["total_amount"].normalized_value == "125000.50"

    def test_hybrid_multipage_routing_rotated_and_blurred(self) -> None:
        vec_multi = _render_vector_pdf_bytes(
            "invoice", "dev_layout_b", "INV-2026-88888", "2026-04-02",
            "Samata Supplies", Decimal("10000.00"), Decimal("500.00"), Decimal("1800.00"), Decimal("11300.00"),
            multipage=True,
        )
        from pypdf import PdfReader, PdfWriter
        p1_imgs = _rasterize_and_degrade_pages(vec_multi, seed=11, rotate_deg=90.0)
        p1_pdf = _images_to_image_only_pdf([p1_imgs[0]])
        writer = PdfWriter()
        writer.add_page(PdfReader(io.BytesIO(p1_pdf)).pages[0])
        writer.add_page(PdfReader(io.BytesIO(vec_multi)).pages[1])
        hyb_buf = io.BytesIO()
        writer.write(hyb_buf)
        hyb_bytes = hyb_buf.getvalue()

        route, pages = classify_document(hyb_bytes, "application/pdf")
        assert route == "hybrid_pdf"
        assert [p.route for p in pages] == ["ocr", "native_text"]

        res = ProofExtractPipeline().process_bytes(hyb_bytes, "hybrid.pdf", "d-hyb", "v-hyb")
        res_map = {f.field_name: f for f in res.fields}
        assert res.arithmetic_consistency is not None
        assert res.arithmetic_consistency.checked is True
        assert res.arithmetic_consistency.consistent is True
        assert res_map["total_amount"].normalized_value == "11300.00"

    def test_abstention_on_conflicting_totals_missing_fields_and_inconsistency(self) -> None:
        # Conflicting totals + inconsistent arithmetic + ambiguous date + missing vendor
        bad_pdf = _render_vector_pdf_bytes(
            "invoice", "dev_layout_a", "INV-2026-99999", "04/05/2025",
            None, Decimal("10000.00"), None, Decimal("1800.00"), Decimal("15000.00"),
            conflicting_total=Decimal("11800.00"),
        )
        res = ProofExtractPipeline().process_bytes(bad_pdf, "conflict.pdf", "d-bad", "v-bad")
        assert res.status == "needs_manual_review"
        assert any("CONFLICTING_TOTAL" in r or "INCONSISTENT_INVOICE_ARITHMETIC" in r for r in res.abstention_reasons)
        assert "AMBIGUOUS_DATE_FORMAT" in res.abstention_reasons
        res_map = {f.field_name: f for f in res.fields}
        assert res_map["vendor_name"].validation_status == "missing"
        assert len(res_map["total_amount"].alternatives) >= 1

    def test_timeout_artifact_verification_and_ground_truth_isolation(self, tmp_path: Path) -> None:
        manifest_path = write_model_artifact_manifest(tmp_path / "model_manifest.json")
        info = inspect_and_verify_ocr_artifacts(manifest_path=manifest_path)
        assert len(info.model_checksums) == 3

        # Tampered manifest must fail closed
        bad_manifest = tmp_path / "bad_manifest.json"
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        k = next(iter(data["model_checksums"]))
        data["model_checksums"][k] = "0" * 64
        bad_manifest.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(Exception, match="checksum mismatch"):
            inspect_and_verify_ocr_artifacts(manifest_path=bad_manifest)

        # Ensure inference code never imports annotations or ground_truth loaders
        import ml.document_ai.pipeline as p_mod
        import ml.document_ai.field_extractor as f_mod
        for src in (inspect.getsource(p_mod), inspect.getsource(f_mod)):
            assert "annotations_" not in src
            assert "ground_truth" not in src
            assert "datasets/" not in src

        # Zero timeout triggers controlled OCRTimeoutError -> status='failed'
        golden = generate_golden_invoice_suite(tmp_path / "g_timeout")
        pipe_timeout = ProofExtractPipeline(ocr_timeout_seconds=0.0001)
        res_fail = pipe_timeout.process_file(Path(golden["files"]["scanned_png"]["path"]))
        assert res_fail.status == "failed"
        assert "OCR_PROCESSING_ERROR" in res_fail.abstention_reasons
