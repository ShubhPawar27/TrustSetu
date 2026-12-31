"""
ml/generators/annotation_generator.py — Field-level ground truth annotation helper

Builds and validates DocumentAnnotation records with expected text,
template family, scan quality metadata, and SHA-256 verification.
"""
from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional

from ml.contracts.schemas import DocumentAnnotation


DATASET_VERSION = "15.1.0"


class AnnotationGenerator:
    """Build and export field-level ground truth annotations for synthetic documents."""

    def __init__(self, dataset_version: str = DATASET_VERSION) -> None:
        self.dataset_version = dataset_version

    def build_expected_text(self, ann: DocumentAnnotation) -> str:
        """Synthesize canonical expected text block matching the annotation fields."""
        lines = [f"DOCUMENT TYPE: {ann.doc_type.upper()}"]
        if ann.invoice_number:
            lines.append(f"Invoice No: {ann.invoice_number}")
        if ann.invoice_date:
            lines.append(f"Date: {ann.invoice_date.isoformat()}")
        if ann.vendor_name:
            lines.append(f"Vendor: {ann.vendor_name}")
        if ann.amount is not None:
            lines.append(f"Total: {ann.currency or 'INR'} {ann.amount:.2f}")
        if ann.transaction_reference:
            lines.append(f"Ref: {ann.transaction_reference}")
        lines.append("SYNTHETIC TEST DOCUMENT")
        return "\n".join(lines)

    def enrich_annotations(
        self, annotations: list[DocumentAnnotation]
    ) -> list[DocumentAnnotation]:
        """Populate expected_text when missing and preserve SHA-256 & bounding boxes."""
        enriched: list[DocumentAnnotation] = []
        for ann in annotations:
            exp_text = ann.expected_text or self.build_expected_text(ann)
            enriched.append(
                DocumentAnnotation(
                    **{
                        **ann.model_dump(),
                        "expected_text": exp_text,
                        "dataset_version": self.dataset_version,
                    }
                )
            )
        return enriched

    def save_annotations(
        self, annotations: list[DocumentAnnotation], output_path: Path
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps([a.model_dump(mode="json") for a in annotations], indent=2, default=str),
            encoding="utf-8",
        )
        return output_path
