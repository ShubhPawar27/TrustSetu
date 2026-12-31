"""
ml/generators/document_generator.py — Synthetic PDF document generator

Generates invoice PDFs, payment vouchers, grant agreements, and project reports
using fpdf2. Each document is watermarked "SYNTHETIC TEST DOCUMENT".
Optionally rasterizes to simulate scanned documents using Pillow.

Security: NO real NGO names, real invoice numbers, or real financial data.
All content is clearly synthetic.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional

from ml.contracts.schemas import DocumentAnnotation, DocumentRecord
from ml.generators.base import (
    DOCUMENT_TYPES, FICTIONAL_ORG_PREFIXES, FICTIONAL_ORG_SUFFIXES,
    TEMPLATE_FAMILIES, SeededRNG,
)


DATASET_VERSION = "15.1.0"


class DocumentGenerator:
    """Generate synthetic PDF documents with ground-truth annotations."""

    def __init__(self, seed: int = 42, output_dir: Optional[Path] = None) -> None:
        self.rng = SeededRNG(seed + 5000)
        self.output_dir = output_dir or Path("datasets/raw/documents")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _vendor_name(self) -> str:
        prefix = self.rng.choice(FICTIONAL_ORG_PREFIXES)
        return f"{prefix} Supplies Pvt Ltd (SYNTHETIC)"

    def _generate_invoice_pdf(
        self,
        doc_id: str,
        invoice_number: str,
        invoice_date: date,
        vendor_name: str,
        amount: Decimal,
        org_id: str,
        doc_type: str = "invoice",
    ) -> tuple[bytes, dict]:
        """Generate a watermarked synthetic PDF using fpdf2 for any supported doc_type."""
        try:
            from fpdf import FPDF, XPos, YPos
        except ImportError:
            return self._minimal_pdf_placeholder(doc_id), {}

        def _nl_cell(pdf_obj: FPDF, w: float, h: float, txt: str, **kw) -> None:
            pdf_obj.cell(w, h, txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT, **kw)

        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", size=10)

        # Watermark
        pdf.set_font("Helvetica", style="B", size=28)
        pdf.set_text_color(200, 200, 200)
        pdf.text(30, 150, "SYNTHETIC TEST DOCUMENT")
        pdf.set_text_color(0, 0, 0)

        titles = {
            "invoice": "TAX INVOICE",
            "payment_voucher": "PAYMENT VOUCHER",
            "grant_agreement": "GRANT AGREEMENT SUMMARY",
            "project_report": "PROJECT EXPENDITURE REPORT",
        }
        pdf.set_font("Helvetica", style="B", size=16)
        _nl_cell(pdf, 0, 10, titles.get(doc_type, "SYNTHETIC DOCUMENT"), align="C")
        pdf.set_font("Helvetica", size=10)
        pdf.ln(5)
        _nl_cell(pdf, 0, 6, f"Reference No: {invoice_number}")
        _nl_cell(pdf, 0, 6, f"Date: {invoice_date.strftime('%d %B %Y')}")
        pdf.ln(4)
        pdf.set_font("Helvetica", style="B", size=11)
        _nl_cell(pdf, 0, 6, f"Counterparty: {vendor_name}")
        pdf.set_font("Helvetica", size=10)
        _nl_cell(pdf, 0, 6, f"Organization: Org {org_id[:8].upper()} [SYNTHETIC]")
        pdf.ln(6)

        if doc_type in ("invoice", "payment_voucher"):
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.cell(100, 7, "Description", border=1)
            pdf.cell(40, 7, "Qty", border=1, align="C")
            _nl_cell(pdf, 50, 7, "Amount (INR)", border=1, align="R")
            pdf.set_font("Helvetica", size=10)
            pdf.cell(100, 7, f"Synthetic {doc_type} line item", border=1)
            pdf.cell(40, 7, "1", border=1, align="C")
            _nl_cell(pdf, 50, 7, f"{amount:,.2f}", border=1, align="R")
            pdf.ln(4)
            pdf.set_font("Helvetica", style="B", size=11)
            _nl_cell(pdf, 0, 7, f"Total: INR {amount:,.2f}", align="R")
        else:
            _nl_cell(pdf, 0, 6, f"Synthetic {doc_type.replace('_', ' ')} summary block for document {doc_id[:8]}.")
            _nl_cell(pdf, 0, 6, f"Indicative Award/Budget Context: INR {amount:,.2f}")

        pdf.ln(8)
        pdf.set_font("Helvetica", size=8)
        _nl_cell(pdf, 0, 5, "This is a SYNTHETIC document generated for testing purposes only.")
        _nl_cell(pdf, 0, 5, "Not a valid financial instrument. No real transaction represented.")

        pdf_bytes = pdf.output()

        bboxes = {
            "invoice_number": {"page": 1, "x": 10, "y": 40, "w": 100, "h": 6},
            "invoice_date": {"page": 1, "x": 10, "y": 46, "w": 100, "h": 6},
            "vendor_name": {"page": 1, "x": 10, "y": 60, "w": 190, "h": 6},
            "amount": {"page": 1, "x": 140, "y": 90, "w": 50, "h": 7},
        }
        return bytes(pdf_bytes), bboxes

    def _minimal_pdf_placeholder(self, doc_id: str) -> bytes:
        """Minimal valid PDF when fpdf2 is not installed."""
        content = (
            b"%PDF-1.4\n"
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >> endobj\n"
            b"xref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n"
            b"0000000058 00000 n\n0000000115 00000 n\n"
            b"trailer << /Size 4 /Root 1 0 R >>\n"
            b"startxref\n190\n%%EOF\n"
        )
        return content

    def generate_batch(
        self,
        org_id: str,
        n: int = 10,
        scan_fraction: float = 0.3,
    ) -> tuple[list[DocumentRecord], list[DocumentAnnotation]]:
        """Generate n documents for an org. Returns (doc_records, annotations)."""
        doc_records: list[DocumentRecord] = []
        annotations: list[DocumentAnnotation] = []

        for _ in range(n):
            doc_id = self.rng.uuid()
            doc_type = self.rng.choice(DOCUMENT_TYPES)
            template = self.rng.choice(TEMPLATE_FAMILIES)
            invoice_number = self.rng.invoice_reference()
            inv_date = date(
                self.rng.randint(2022, 2025),
                self.rng.randint(1, 12),
                self.rng.randint(1, 28),
            )
            vendor = self._vendor_name()
            amount = self.rng.decimal_amount(1000, 500000)

            is_scan = self.rng.random() < scan_fraction
            scan_quality: Optional[str] = None

            # Generate PDF bytes for all supported doc types
            pdf_bytes, bboxes = self._generate_invoice_pdf(
                doc_id, invoice_number, inv_date, vendor, amount, org_id, doc_type=doc_type
            )
            if doc_type != "invoice":
                bboxes = {}

            # Optionally rasterize to simulate scan
            if is_scan:
                pdf_bytes = self._simulate_scan(pdf_bytes, label=f"{doc_type.upper()} {invoice_number} INR {amount:.2f}")
                scan_quality = self.rng.choice(["simulated_scan_good", "simulated_scan_poor"])
                bboxes = {}  # No bounding boxes for scanned docs

            sha256 = hashlib.sha256(pdf_bytes).hexdigest()
            file_path = self.output_dir / f"{doc_id}.pdf"
            file_path.write_bytes(pdf_bytes)

            rec = DocumentRecord(
                doc_id=doc_id,
                org_id=org_id,
                expenditure_id=None,
                file_name=f"{doc_type}_{doc_id[:8]}.pdf",
                doc_type=doc_type,
                mime_type="application/pdf",
                size_bytes=len(pdf_bytes),
                sha256=sha256,
                page_count=1,
                upload_date=inv_date,
                storage_key=self.rng.storage_key_synthetic(org_id, doc_id),
                created_at=datetime.combine(inv_date, datetime.min.time()),
                is_synthetic=True,
                dataset_version=DATASET_VERSION,
                source_provenance=f"DocumentGenerator(seed={self.rng.seed})",
            )
            doc_records.append(rec)

            ann = DocumentAnnotation(
                doc_id=doc_id,
                doc_type=doc_type,
                invoice_number=invoice_number if doc_type == "invoice" else None,
                invoice_date=inv_date if doc_type == "invoice" else None,
                vendor_name=vendor if doc_type == "invoice" else None,
                amount=amount if doc_type in ("invoice", "payment_voucher") else None,
                currency="INR",
                transaction_reference=invoice_number,
                page_number=1,
                bounding_boxes=bboxes if bboxes else None,
                expected_text=None,
                template_family=template,
                scan_quality=scan_quality if is_scan else "native_pdf",
                sha256=sha256,
                annotated_at=datetime.combine(inv_date, datetime.min.time()),
                is_synthetic=True,
                dataset_version=DATASET_VERSION,
                source_provenance=f"DocumentGenerator(seed={self.rng.seed})",
            )
            annotations.append(ann)

        return doc_records, annotations

    def _simulate_scan(self, pdf_bytes: bytes, label: str = "SYNTHETIC SCAN") -> bytes:
        """
        Rasterize simulated scanned PDF page with vectorized noise, watermark, and blur.
        Runs in a few milliseconds per page using numpy + Pillow.
        """
        try:
            import io
            import numpy as np
            from PIL import Image, ImageDraw, ImageFilter

            w, h = 816, 1056
            seed = int.from_bytes(hashlib.sha256(pdf_bytes[:64]).digest()[:4], "little")
            np_rng = np.random.default_rng(seed)
            arr = np_rng.integers(232, 256, size=(h, w), dtype=np.uint8)
            img = Image.fromarray(arr, mode="L")
            draw = ImageDraw.Draw(img)
            draw.text((80, 120), "SYNTHETIC TEST DOCUMENT (SIMULATED SCAN)", fill=90)
            draw.text((80, 170), label, fill=35)
            img = img.rotate(float(np_rng.uniform(-1.5, 1.5)), fillcolor=248)
            img = img.filter(ImageFilter.GaussianBlur(radius=0.5))

            buf = io.BytesIO()
            img.save(buf, format="PDF")
            return buf.getvalue()
        except Exception:
            return pdf_bytes
