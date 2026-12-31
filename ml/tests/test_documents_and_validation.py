"""
ml/tests/test_documents_and_validation.py — Document generator, preprocessor & validator tests
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from ml.generators.document_generator import DocumentGenerator
from ml.generators.annotation_generator import AnnotationGenerator
from ml.document_ai.preprocessor import (
    preprocess_document, preprocess_batch, DocumentPreprocessingError, MAX_SIZE_BYTES,
)
from ml.pipelines.validator import FinancialDatasetValidator, validate_dataset


class TestDocumentGenerationAndPreprocessing:
    def test_generate_and_preprocess_documents(self, tmp_path: Path) -> None:
        raw_dir = tmp_path / "raw_docs"
        proc_dir = tmp_path / "proc_docs"
        gen = DocumentGenerator(seed=42, output_dir=raw_dir)
        docs, anns = gen.generate_batch("00000000-0000-0000-0000-000000000001", n=6, scan_fraction=0.5)

        assert len(docs) == 6
        assert len(anns) == 6

        enriched = AnnotationGenerator().enrich_annotations(anns)
        for d, a in zip(docs, enriched):
            pdf_file = raw_dir / f"{d.doc_id}.pdf"
            assert pdf_file.exists()
            assert hashlib.sha256(pdf_file.read_bytes()).hexdigest() == d.sha256 == a.sha256
            assert a.expected_text is not None
            assert "SYNTHETIC TEST DOCUMENT" in a.expected_text

        manifests = preprocess_batch(raw_dir, proc_dir)
        assert len(manifests) == 6
        assert (proc_dir / "preprocessing_manifest.json").exists()
        for entry in manifests:
            assert "error" not in entry
            assert entry["page_count"] >= 1
            assert len(entry["rendered_pages"]) >= 1
            assert Path(entry["rendered_pages"][0]).exists()

    def test_reject_invalid_magic_bytes(self, tmp_path: Path) -> None:
        bad_file = tmp_path / "bad.pdf"
        bad_file.write_bytes(b"NOT_A_PDF_EXECUTABLE")
        with pytest.raises(DocumentPreprocessingError, match="magic bytes"):
            preprocess_document(bad_file, tmp_path / "out", "bad_doc")

    def test_reject_oversized_file(self, tmp_path: Path) -> None:
        big_file = tmp_path / "big.pdf"
        big_file.write_bytes(b"%PDF-1.4\n" + b"0" * (MAX_SIZE_BYTES + 10))
        with pytest.raises(DocumentPreprocessingError, match="too large"):
            preprocess_document(big_file, tmp_path / "out", "big_doc")


class TestDatasetValidator:
    def test_referential_integrity_pass_and_fail(self) -> None:
        v = FinancialDatasetValidator()
        orgs = [{"org_id": "O1"}]
        grants = [{"grant_id": "G1", "org_id": "O1"}]
        good_exps = [{"expenditure_id": "E1", "grant_id": "G1", "org_id": "O1"}]
        bad_exps = [{"expenditure_id": "E2", "grant_id": "G_MISSING", "org_id": "O_MISSING"}]

        assert v.validate_referential_integrity(good_exps, grants, orgs).is_pass is True
        fail_res = v.validate_referential_integrity(bad_exps, grants, orgs)
        assert fail_res.is_pass is False
        assert len(fail_res.failures) == 2

    def test_validator_rejects_duplicate_and_non_synthetic(self) -> None:
        bad_records = [
            {
                "expenditure_id": "E1", "grant_id": "G1", "org_id": "O1", "category": "salaries",
                "amount": "100.00", "currency": "INR", "expenditure_date": "2023-01-01",
                "status": "posted", "is_synthetic": True, "dataset_version": "15.1.0",
            },
            {
                "expenditure_id": "E1", "grant_id": "G1", "org_id": "O1", "category": "salaries",
                "amount": "200.00", "currency": "INR", "expenditure_date": "2023-01-02",
                "status": "posted", "is_synthetic": False, "dataset_version": "15.1.0",
            },
        ]
        res = validate_dataset("financial", bad_records)
        assert res.is_pass is False
