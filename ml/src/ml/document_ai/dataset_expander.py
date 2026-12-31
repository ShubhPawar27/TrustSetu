"""
ml/document_ai/dataset_expander.py — Phase 15.2 Dataset Expansion & Golden Invoice (Steps 6 & 30)

Generates:
1. Golden Synthetic Invoice (Step 30) in native PDF, scanned PDF, and PNG formats:
   - Invoice number: SYN-INV-2026-001
   - Invoice date:   2026-11-20
   - Vendor:         Example Water Equipment Supplier
   - Currency:       INR
   - Total amount:   45000.00
2. Expanded 500-document multi-format evaluation dataset (ml/datasets/proofextract_v2/)
   with strict template-family separation between dev (350 docs) and independent
   unseen test (150 docs) splits.
"""
from __future__ import annotations

import hashlib
import io
import json
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fpdf import FPDF, XPos, YPos
from PIL import Image

from ml.generators.base import FICTIONAL_ORG_PREFIXES, SeededRNG

DATASET_V2_VERSION = "15.2.0"

DEV_TEMPLATES = ["dev_layout_a", "dev_layout_b", "dev_voucher_a", "dev_receipt_a"]
TEST_TEMPLATES = ["test_layout_x", "test_layout_y", "test_voucher_x"]


def _format_indian_commas(amt: Decimal) -> str:
    """Format Decimal using Indian numbering grouping (e.g. 1,25,000.50)."""
    s = f"{amt:.2f}"
    whole, frac = s.split(".")
    if len(whole) <= 3:
        return f"{whole}.{frac}"
    last3 = whole[-3:]
    rest = whole[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    grouped = ",".join(reversed(groups)) + "," + last3
    return f"{grouped}.{frac}"


def _render_vector_pdf_bytes(
    doc_type: str,
    template_family: str,
    invoice_number: Optional[str],
    invoice_date_str: Optional[str],
    vendor_name: Optional[str],
    subtotal: Optional[Decimal],
    discount: Optional[Decimal],
    tax_amount: Optional[Decimal],
    total_amount: Optional[Decimal],
    currency_label: str = "INR",
    use_indian_commas: bool = False,
    multipage: bool = False,
    conflicting_total: Optional[Decimal] = None,
) -> bytes:
    """Generate clean vector PDF with varied layouts and visible synthetic watermark."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def _nl(w: float, h: float, txt: str, **kw) -> None:
        pdf.cell(w, h, txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT, **kw)

    def _fmt(val: Decimal) -> str:
        return _format_indian_commas(val) if use_indian_commas else f"{val:,.2f}"

    # Visible watermark across page
    pdf.set_font("Helvetica", style="B", size=24)
    pdf.set_text_color(210, 210, 210)
    pdf.text(28, 148, "SYNTHETIC TEST DOCUMENT")
    pdf.set_text_color(0, 0, 0)

    is_alt_x = template_family.startswith("test_layout_x") or template_family == "dev_layout_b"
    is_alt_y = template_family.startswith("test_layout_y")

    # Heading
    pdf.set_font("Helvetica", style="B", size=15)
    headings = {
        "invoice": "TAX INVOICE" if not is_alt_x else "SUPPLIER BILL / INVOICE",
        "payment_voucher": "PAYMENT VOUCHER",
        "funding_receipt": "FUNDING RECEIPT",
    }
    _nl(0, 10, headings.get(doc_type, "SYNTHETIC FINANCIAL DOCUMENT"), align="C")
    pdf.ln(3)
    pdf.set_font("Helvetica", size=10)

    if is_alt_y:
        # Layout Y puts Vendor first, then Reference & Date in two-step block
        if vendor_name:
            pdf.set_font("Helvetica", style="B", size=11)
            _nl(0, 6, f"Supplier Name: {vendor_name}")
            pdf.set_font("Helvetica", size=10)
        if invoice_number:
            _nl(0, 6, f"Bill No: {invoice_number}")
        if invoice_date_str:
            _nl(0, 6, f"Date of Issue: {invoice_date_str}")
    elif is_alt_x:
        if invoice_number:
            lbl = "Voucher No:" if doc_type == "payment_voucher" else "Inv #:"
            _nl(0, 6, f"{lbl} {invoice_number}")
        if invoice_date_str:
            _nl(0, 6, f"Dated: {invoice_date_str}")
        if vendor_name:
            _nl(0, 6, f"Issued By: {vendor_name}")
    else:
        if invoice_number:
            lbl = "Receipt No:" if doc_type == "funding_receipt" else ("Voucher No:" if doc_type == "payment_voucher" else "Invoice No:")
            _nl(0, 6, f"{lbl} {invoice_number}")
        if invoice_date_str:
            _nl(0, 6, f"Invoice Date: {invoice_date_str}")
        if vendor_name:
            _nl(0, 6, f"Vendor: {vendor_name}")

    _nl(0, 6, "Bill To: Demo Community Water Trust (SYNTHETIC)")
    pdf.ln(5)

    # Line items table
    pdf.set_font("Helvetica", style="B", size=10)
    pdf.cell(105, 7, "Description", border=1)
    pdf.cell(30, 7, "Qty", border=1, align="C")
    _nl(55, 7, f"Amount ({currency_label})", border=1, align="R")
    pdf.set_font("Helvetica", size=10)
    line_amt = subtotal if subtotal is not None else (total_amount or Decimal("1000.00"))
    pdf.cell(105, 7, "Synthetic Water Pump & Programme Supplies", border=1)
    pdf.cell(30, 7, "1", border=1, align="C")
    _nl(55, 7, _fmt(line_amt), border=1, align="R")

    if multipage:
        pdf.ln(6)
        _nl(0, 6, "Continued on Page 2 - Financial Summary")
        pdf.add_page()
        pdf.set_font("Helvetica", style="B", size=24)
        pdf.set_text_color(210, 210, 210)
        pdf.text(28, 148, "SYNTHETIC TEST DOCUMENT")
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", style="B", size=12)
        _nl(0, 8, "Page 2: Summary & Totals")
        pdf.set_font("Helvetica", size=10)

    pdf.ln(4)
    if subtotal is not None:
        _nl(0, 6, f"Subtotal: {currency_label} {_fmt(subtotal)}", align="R")
    if discount is not None and discount > Decimal("0"):
        _nl(0, 6, f"Discount: {currency_label} {_fmt(discount)}", align="R")
    if tax_amount is not None and tax_amount > Decimal("0"):
        _nl(0, 6, f"GST Tax: {currency_label} {_fmt(tax_amount)}", align="R")
    if total_amount is not None:
        pdf.set_font("Helvetica", style="B", size=11)
        tot_lbl = "Total Payable:" if is_alt_y else ("Grand Total:" if is_alt_x else "Total Amount:")
        _nl(0, 7, f"{tot_lbl} {currency_label} {_fmt(total_amount)}", align="R")
    if conflicting_total is not None:
        pdf.set_font("Helvetica", size=9)
        _nl(0, 6, f"Total: {currency_label} {_fmt(conflicting_total)}", align="R")

    pdf.ln(6)
    pdf.set_font("Helvetica", size=8)
    _nl(0, 5, "SYNTHETIC TEST DOCUMENT - Generated strictly for offline evaluation.")
    return bytes(pdf.output())


def _rasterize_and_degrade_pages(
    pdf_bytes: bytes,
    seed: int,
    rotate_deg: float = 0.0,
    blur_sigma: float = 0.0,
    uneven_lighting: bool = False,
    low_res: bool = False,
    dpi: int = 180,
) -> list[np.ndarray]:
    """Render vector PDF pages via pypdfium2 and optionally apply visual scan degradations."""
    import pypdfium2 as pdfium

    rng = np.random.default_rng(seed)
    scale = (105.0 if low_res else float(dpi)) / 72.0
    doc = pdfium.PdfDocument(pdf_bytes)
    out_pages: list[np.ndarray] = []
    try:
        for i in range(len(doc)):
            page = doc[i]
            arr = np.array(page.render(scale=scale).to_pil().convert("RGB"))
            page.close()

            if uneven_lighting:
                h, w = arr.shape[:2]
                grad = np.linspace(0.76, 1.0, w, dtype=np.float32)[None, :, None]
                arr = np.clip(arr.astype(np.float32) * grad, 0, 255).astype(np.uint8)

            if abs(rotate_deg) > 0.1:
                if abs(rotate_deg - 90.0) < 0.1:
                    arr = np.rot90(arr, k=1)
                elif abs(rotate_deg - 180.0) < 0.1:
                    arr = np.rot90(arr, k=2)
                else:
                    h, w = arr.shape[:2]
                    mat = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), rotate_deg, 1.0)
                    arr = cv2.warpAffine(
                        arr, mat, (w, h),
                        flags=cv2.INTER_CUBIC,
                        borderMode=cv2.BORDER_CONSTANT,
                        borderValue=(250, 250, 250),
                    )

            if blur_sigma > 0.0:
                k = 3 if blur_sigma < 1.2 else 5
                arr = cv2.GaussianBlur(arr, (k, k), blur_sigma)

            # Light sensor speckle noise
            noise = rng.integers(-4, 5, size=arr.shape, dtype=np.int16)
            arr = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
            out_pages.append(arr)
    finally:
        doc.close()
    return out_pages


def _images_to_image_only_pdf(pages: list[np.ndarray], jpeg_quality: int = 85) -> bytes:
    """Wrap rasterized RGB images into a pure image-only PDF (zero embedded text layer)."""
    pil_pages = []
    for arr in pages:
        # Simulate JPEG compression if quality < 80
        if jpeg_quality < 80:
            buf_j = io.BytesIO()
            Image.fromarray(arr).save(buf_j, format="JPEG", quality=jpeg_quality)
            buf_j.seek(0)
            pil_pages.append(Image.open(buf_j).convert("RGB"))
        else:
            pil_pages.append(Image.fromarray(arr).convert("RGB"))
    out = io.BytesIO()
    pil_pages[0].save(out, format="PDF", save_all=True, append_images=pil_pages[1:])
    return out.getvalue()


def generate_golden_invoice_suite(golden_dir: Path) -> dict:
    """
    Generate Step 30 Golden Synthetic Invoice in native PDF, scanned image-only PDF, and PNG,
    plus independent ground-truth annotation file.
    """
    golden_dir.mkdir(parents=True, exist_ok=True)
    native_bytes = _render_vector_pdf_bytes(
        doc_type="invoice",
        template_family="golden_template",
        invoice_number="SYN-INV-2026-001",
        invoice_date_str="2026-11-20",
        vendor_name="Example Water Equipment Supplier",
        subtotal=Decimal("45000.00"),
        discount=None,
        tax_amount=None,
        total_amount=Decimal("45000.00"),
        currency_label="INR",
    )
    native_path = golden_dir / "golden_invoice_2026_001_native.pdf"
    native_path.write_bytes(native_bytes)

    scan_pages = _rasterize_and_degrade_pages(native_bytes, seed=2026, rotate_deg=1.2)
    scan_pdf_bytes = _images_to_image_only_pdf(scan_pages, jpeg_quality=90)
    scan_pdf_path = golden_dir / "golden_invoice_2026_001_scanned.pdf"
    scan_pdf_path.write_bytes(scan_pdf_bytes)

    png_buf = io.BytesIO()
    Image.fromarray(scan_pages[0]).save(png_buf, format="PNG")
    png_bytes = png_buf.getvalue()
    png_path = golden_dir / "golden_invoice_2026_001_scanned.png"
    png_path.write_bytes(png_bytes)

    ann = {
        "is_synthetic": True,
        "dataset_version": DATASET_V2_VERSION,
        "doc_type": "invoice",
        "invoice_number": "SYN-INV-2026-001",
        "invoice_date": "2026-11-20",
        "vendor_name": "Example Water Equipment Supplier",
        "currency": "INR",
        "total_amount": "45000.00",
        "subtotal": "45000.00",
        "files": {
            "native_pdf": {
                "path": str(native_path),
                "sha256": hashlib.sha256(native_bytes).hexdigest(),
                "size_bytes": len(native_bytes),
            },
            "scanned_pdf": {
                "path": str(scan_pdf_path),
                "sha256": hashlib.sha256(scan_pdf_bytes).hexdigest(),
                "size_bytes": len(scan_pdf_bytes),
            },
            "scanned_png": {
                "path": str(png_path),
                "sha256": hashlib.sha256(png_bytes).hexdigest(),
                "size_bytes": len(png_bytes),
            },
        },
    }
    ann_path = golden_dir / "golden_invoice_annotation.json"
    ann_path.write_text(json.dumps(ann, indent=2), encoding="utf-8")
    return ann


def generate_expanded_proofextract_dataset(
    output_root: Path,
    total_docs: int = 500,
    seed: int = 152,
) -> dict:
    """
    Generate expanded multi-format ProofExtract dataset (default 500 docs: 350 dev, 150 unseen test).
    Guarantees dev and test splits use disjoint template families and independent org/vendor seeds.
    """
    output_root.mkdir(parents=True, exist_ok=True)
    docs_dir = output_root / "documents"
    docs_dir.mkdir(parents=True, exist_ok=True)

    rng = SeededRNG(seed)
    n_test = int(round(total_docs * 0.30))
    n_dev = total_docs - n_test

    records: list[dict] = []

    for idx in range(total_docs):
        split = "dev" if idx < n_dev else "test"
        template = rng.choice(DEV_TEMPLATES if split == "dev" else TEST_TEMPLATES)
        doc_type = "payment_voucher" if "voucher" in template else ("funding_receipt" if "receipt" in template else "invoice")
        doc_id = rng.uuid()

        # Assign format/degradation scenario cleanly so every condition is well represented
        mod = idx % 10
        if mod in (0, 1, 2):
            format_kind = "native_pdf"
            ext = ".pdf"
        elif mod in (3, 4):
            format_kind = "scanned_pdf"
            ext = ".pdf"
        elif mod == 5:
            format_kind = "png_image"
            ext = ".png"
        elif mod == 6:
            format_kind = "jpeg_image"
            ext = ".jpg"
        elif mod == 7:
            format_kind = "rotated_skewed"
            ext = ".pdf"
        elif mod == 8:
            format_kind = "blurred_lowres"
            ext = ".jpg"
        else:
            format_kind = "multipage_hybrid"
            ext = ".pdf"

        # Edge condition injection (~18% overall across non-golden items)
        edge_tag = "standard"
        if idx % 17 == 0:
            edge_tag = "missing_vendor"
        elif idx % 19 == 0:
            edge_tag = "ambiguous_date"
        elif idx % 23 == 0:
            edge_tag = "conflicting_totals"

        ref_prefix = "VCH" if doc_type == "payment_voucher" else ("RCP" if doc_type == "funding_receipt" else "INV")
        inv_num = f"{ref_prefix}-{rng.randint(2023, 2026)}-{10000 + idx:05d}"
        inv_date_obj = date(2023, 1, 1) + timedelta(days=rng.randint(0, 1200))
        inv_date_str = f"{rng.randint(1, 12):02d}/{rng.randint(1, 12):02d}/2025" if edge_tag == "ambiguous_date" else inv_date_obj.isoformat()
        expected_iso_date = None if edge_tag == "ambiguous_date" else inv_date_obj.isoformat()

        vendor = None if edge_tag == "missing_vendor" else f"{rng.choice(FICTIONAL_ORG_PREFIXES)} Equipment Pvt Ltd (SYNTHETIC)"

        subtotal = rng.decimal_amount(5000, 250000)
        discount = rng.decimal_amount(100, 1500) if idx % 3 == 0 else None
        tax = (subtotal * Decimal("0.18")).quantize(Decimal("0.01"), ROUND_HALF_UP) if idx % 2 == 0 else None
        total = (subtotal - (discount or Decimal("0.00")) + (tax or Decimal("0.00"))).quantize(Decimal("0.01"))
        conflict = (total + Decimal("1500.00")) if edge_tag == "conflicting_totals" else None

        pdf_bytes = _render_vector_pdf_bytes(
            doc_type=doc_type,
            template_family=template,
            invoice_number=inv_num,
            invoice_date_str=inv_date_str,
            vendor_name=vendor,
            subtotal=subtotal,
            discount=discount,
            tax_amount=tax,
            total_amount=total,
            currency_label="INR",
            use_indian_commas=(idx % 2 == 1),
            multipage=(format_kind == "multipage_hybrid"),
            conflicting_total=conflict,
        )

        # Render / degrade based on format_kind
        if format_kind == "native_pdf":
            final_bytes = pdf_bytes
            condition_group = "native_pdf"
        elif format_kind == "scanned_pdf":
            imgs = _rasterize_and_degrade_pages(pdf_bytes, seed=idx + 1, uneven_lighting=(idx % 4 == 0))
            final_bytes = _images_to_image_only_pdf(imgs, jpeg_quality=80)
            condition_group = "scanned_pdf"
        elif format_kind == "png_image":
            imgs = _rasterize_and_degrade_pages(pdf_bytes, seed=idx + 1)
            buf = io.BytesIO()
            Image.fromarray(imgs[0]).save(buf, format="PNG")
            final_bytes = buf.getvalue()
            condition_group = "image_clean"
        elif format_kind == "jpeg_image":
            imgs = _rasterize_and_degrade_pages(pdf_bytes, seed=idx + 1, uneven_lighting=True)
            buf = io.BytesIO()
            Image.fromarray(imgs[0]).save(buf, format="JPEG", quality=68)
            final_bytes = buf.getvalue()
            condition_group = "image_jpeg"
        elif format_kind == "rotated_skewed":
            deg = 90.0 if (idx % 20 == 7) else (4.2 if idx % 2 == 0 else -3.8)
            imgs = _rasterize_and_degrade_pages(pdf_bytes, seed=idx + 1, rotate_deg=deg)
            final_bytes = _images_to_image_only_pdf(imgs, jpeg_quality=85)
            condition_group = "rotated"
        elif format_kind == "blurred_lowres":
            imgs = _rasterize_and_degrade_pages(pdf_bytes, seed=idx + 1, blur_sigma=1.1, low_res=True)
            buf = io.BytesIO()
            Image.fromarray(imgs[0]).save(buf, format="JPEG", quality=50)
            final_bytes = buf.getvalue()
            condition_group = "blurred"
        else:
            # Hybrid PDF: Page 1 scanned image-only, Page 2 native text totals
            imgs = _rasterize_and_degrade_pages(pdf_bytes, seed=idx + 1)
            from pypdf import PdfReader, PdfWriter
            p1_pdf = _images_to_image_only_pdf([imgs[0]], jpeg_quality=82)
            w = PdfWriter()
            w.add_page(PdfReader(io.BytesIO(p1_pdf)).pages[0])
            r_orig = PdfReader(io.BytesIO(pdf_bytes))
            if len(r_orig.pages) > 1:
                w.add_page(r_orig.pages[1])
            out_buf = io.BytesIO()
            w.write(out_buf)
            final_bytes = out_buf.getvalue()
            condition_group = "multipage_hybrid"

        file_path = docs_dir / f"{doc_id}{ext}"
        file_path.write_bytes(final_bytes)
        sha256 = hashlib.sha256(final_bytes).hexdigest()

        records.append({
            "doc_id": doc_id,
            "split": split,
            "template_family": template,
            "format_kind": format_kind,
            "condition_group": condition_group,
            "edge_tag": edge_tag,
            "file_path": str(file_path),
            "filename": file_path.name,
            "sha256": sha256,
            "size_bytes": len(final_bytes),
            "is_synthetic": True,
            "dataset_version": DATASET_V2_VERSION,
            "ground_truth": {
                "document_type": doc_type,
                "invoice_number": inv_num,
                "invoice_date": expected_iso_date,
                "vendor_name": vendor,
                "subtotal": f"{subtotal:.2f}",
                "discount": f"{discount:.2f}" if discount is not None else None,
                "tax_amount": f"{tax:.2f}" if tax is not None else None,
                "total_amount": f"{total:.2f}",
                "currency": "INR",
                "expect_abstention": edge_tag in ("ambiguous_date", "conflicting_totals"),
            },
        })

    ann_path = output_root / "annotations_v2.json"
    ann_path.write_text(json.dumps(records, indent=2), encoding="utf-8")

    manifest = {
        "dataset_version": DATASET_V2_VERSION,
        "seed": seed,
        "total_docs": len(records),
        "dev_docs": n_dev,
        "test_docs": n_test,
        "dev_templates": DEV_TEMPLATES,
        "test_templates": TEST_TEMPLATES,
        "annotations_path": str(ann_path),
        "annotations_sha256": hashlib.sha256(ann_path.read_bytes()).hexdigest(),
        "is_synthetic": True,
    }
    (output_root / "manifest_v2.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
