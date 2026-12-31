"""
ml/document_ai/field_extractor.py — Structured Financial Field Extraction (Step 14)

Extracts structured candidates from actual native PDF or OCR text lines + layout
regions across alternate label phrasings and layouts without template hardcoding:
- document_type
- invoice_number
- invoice_date
- vendor_name
- transaction_reference
- receipt_reference
- subtotal
- discount
- tax_amount
- total_amount
- currency

Security: NEVER reads or imports ground-truth annotations.
Returns multiple candidates & explicit alternatives whenever conflicting signals exist.
"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Optional

from ml.document_ai.contracts import (
    BoundingBox,
    CandidateAlternative,
    ExtractedFieldCandidate,
    ExtractionMethod,
    LayoutRegion,
    TextSpan,
)
from ml.document_ai.normalization import (
    normalize_currency_code,
    normalize_date_string,
    normalize_inr_amount,
    normalize_reference_identifier,
)

EXTRACTOR_VERSION = "15.7.0"

_OCR_CORP_SUFFIX_RE = re.compile(
    r"(?<=[a-zA-Z])(Pvt|Ltd|LLP|Limited|Private|Services|Supplies|Equipment|Logistics|Foundation|Trust|Society|Enterprises|Solutions|Industries|Corporation|Agency|Associates|Exports|Imports|Systems|Works|Motors|Clinic|Hospital)(?=$|[\s,(.\-])",
)


def _restore_ocr_spacing(text: str) -> str:
    """Restore word spacing frequently dropped by PP-OCRv3 on fused English tokens."""
    if not text:
        return text
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    s = re.sub(r"([A-Z]{2,})([A-Z][a-z])", r"\1 \2", s)
    s = re.sub(r"([A-Za-z])(\()", r"\1 \2", s)
    s = _OCR_CORP_SUFFIX_RE.sub(r" \1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s

# Label-aware regex patterns (ordered by specificity)
_INVOICE_NUM_PATTERNS = [
    re.compile(r"(?i)\b(?:tax\s+)?invoice\s*(?:no\.?|num(?:ber)?|#)?\s*[:\-;]?\s*([A-Z0-9][A-Z0-9\-/]{2,40})"),
    re.compile(r"(?i)\b(?:inv|bill)\s*(?:no\.?|#)\s*[:\-;]?\s*([A-Z0-9][A-Z0-9\-/]{2,40})"),
    re.compile(r"(?i)\breference\s*(?:no\.?|#)\s*[:\-;]?\s*([A-Z0-9][A-Z0-9\-/]{2,40})"),
]
_VOUCHER_NUM_PATTERNS = [
    re.compile(r"(?i)\b(?:payment\s+)?voucher\s*(?:no\.?|num(?:ber)?|#)?\s*[:\-;]?\s*([A-Z0-9][A-Z0-9\-/]{2,40})"),
]
_RECEIPT_REF_PATTERNS = [
    re.compile(r"(?i)\breceipt\s*(?:no\.?|num(?:ber)?|ref(?:erence)?|#)?\s*[:\-;]?\s*([A-Z0-9][A-Z0-9\-/]{2,40})"),
    re.compile(r"(?i)\btranche\s*(?:ref(?:erence)?|id|no\.?)\s*[:\-;]?\s*([A-Z0-9][A-Z0-9\-/]{2,40})"),
]
_TXN_REF_PATTERNS = [
    re.compile(r"(?i)\b(?:transaction|txn|utr|neft|rtgs|ref(?:erence)?)\s*(?:no\.?|ref(?:erence)?|id|#)?\s*[:\-]\s*([A-Z0-9][A-Z0-9\-/]{2,40})"),
    re.compile(r"(?i)\b(SYN-[A-Z]+-\d{4}-\d{2,6}|INV-\d{4}-\d{2,6}|VCH-\d{4}-\d{2,6}|RCP-\d{4}-\d{2,6})\b"),
]
_DATE_LABEL_RE = re.compile(
    r"(?i)\b(?:invoice\s+date|voucher\s+date|receipt\s+date|date\s+of\s+issue|issue\s+date|dated|date)\s*[:\-]?\s*"
    r"(\d{4}[/-]\d{1,2}[/-]\d{1,2}|\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}|\d{1,2}-[A-Za-z]{3,9}-\d{4})"
)
_STANDALONE_DATE_RE = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4})\b",
    re.IGNORECASE,
)
_VENDOR_LABEL_RE = re.compile(
    r"(?i)^(?:vendor(?:\s*name)?|supplier(?:\s*name)?|counterparty|billed\s*by|issued\s*by|payee|from)\s*[:\-;]\s*(.+)$"
)
_VENDOR_NO_COLON_RE = re.compile(
    r"(?i)^(?:vendor(?:\s+name)?|supplier(?:\s+name)?|billed\s+by|issued\s+by|payee)\s+([A-Z][A-Za-z0-9&.,'()\-\s]{2,100})$"
)
_RECIPIENT_STOP_RE = re.compile(r"(?i)\b(bill\s+to|billed\s+to|organization|recipient|synthetic\s+test)\b")

_MONEY_TOKEN_RE = r"(?:(?:INR|Rs\.?|₹)\s*)?(\d+(?:,\d{2,3})*(?:\.\d{1,2})?)(?:\s*(?:INR|/-))?"

_TOTAL_LABEL_PATTERNS = [
    (re.compile(r"(?i)\b(?:grand\s*total|total\s*payable|net\s*payable|amount\s*payable|invoice\s*total|total\s*amount)\b[^0-9₹\n]{0,20}" + _MONEY_TOKEN_RE), 0.92, "grand_total"),
    (re.compile(r"(?i)(?:^|\s)total\s*(?:\(INR\))?\s*[:\-;]?\s*" + _MONEY_TOKEN_RE), 0.85, "total"),
    (re.compile(r"(?i)\bamount\s*(?:paid|due)?\s*[:\-;]\s*" + _MONEY_TOKEN_RE), 0.72, "amount"),
]
_SUBTOTAL_LABEL_RE = re.compile(r"(?i)\b(?:sub\s*-?\s*total|subtotal|taxable\s+value)\b[^0-9₹\n]{0,18}" + _MONEY_TOKEN_RE)
_DISCOUNT_LABEL_RE = re.compile(r"(?i)\b(?:discount|less\s+discount|rebate)\b[^0-9₹\n]{0,18}" + _MONEY_TOKEN_RE)
_TAX_LABEL_RE = re.compile(r"(?i)\b(?:total\s+tax|gst(?:\s*@\s*\d+%)?|tax(?:\s+amount)?|igst|cgst\+sgst)\b[^0-9₹\n]{0,18}" + _MONEY_TOKEN_RE)


def _line_mean_ocr_conf(spans: list[TextSpan]) -> Optional[float]:
    confs = [s.engine_confidence for s in spans if s.engine_confidence is not None]
    if not confs:
        return None
    return round(sum(confs) / len(confs), 4)


def _line_method(spans: list[TextSpan]) -> ExtractionMethod:
    if any(s.source == "ocr" for s in spans):
        return "ocr"
    if any(s.source == "native_text" for s in spans):
        return "native_text"
    return "skipped"


def _detect_document_type(lines: list[dict]) -> ExtractedFieldCandidate:
    full_top = "\n".join(l["text"] for l in lines[:12]).lower()
    full_all = "\n".join(l["text"] for l in lines).lower()
    page = lines[0]["page"] if lines else 1
    bbox = lines[0]["bbox"] if lines else None
    method = _line_method(lines[0]["spans"]) if lines else "skipped"
    ocr_conf = _line_mean_ocr_conf(lines[0]["spans"]) if lines else None

    checks = [
        ("payment_voucher", re.compile(r"\bpayment\s+voucher\b|\bvoucher\s+no\b")),
        ("funding_receipt", re.compile(r"\bfunding\s+receipt\b|\btranche\s+receipt\b|\bdonation\s+receipt\b")),
        ("invoice", re.compile(r"\btax\s+invoice\b|\binvoice\b")),
        ("grant_agreement", re.compile(r"\bgrant\s+agreement\b")),
        ("project_report", re.compile(r"\bproject\s+(?:expenditure\s+)?report\b")),
    ]
    for doc_type, pat in checks:
        if pat.search(full_top) or pat.search(full_all):
            in_top = bool(pat.search(full_top))
            return ExtractedFieldCandidate(
                field_name="document_type",
                raw_text=doc_type,
                normalized_value=doc_type,
                page_number=page,
                bbox=bbox,
                method=method,
                ocr_engine_confidence=ocr_conf,
                heuristic_confidence=0.9 if in_top else 0.72,
                confidence_calibrated=False,
                validation_status="valid",
            )

    return ExtractedFieldCandidate(
        field_name="document_type",
        raw_text=None,
        normalized_value=None,
        validation_status="missing",
        warnings=["Could not classify document_type from header/body keywords."],
    )


def _extract_currency(lines: list[dict]) -> ExtractedFieldCandidate:
    for ln in lines:
        code, status, warn = normalize_currency_code(ln["text"])
        if status == "unsupported_format":
            return ExtractedFieldCandidate(
                field_name="currency",
                raw_text=ln["text"],
                normalized_value=None,
                page_number=ln["page"],
                bbox=ln["bbox"],
                method=_line_method(ln["spans"]),
                ocr_engine_confidence=_line_mean_ocr_conf(ln["spans"]),
                heuristic_confidence=0.85,
                validation_status="unsupported_format",
                warnings=[warn] if warn else [],
            )
        if code == "INR":
            return ExtractedFieldCandidate(
                field_name="currency",
                raw_text=ln["text"],
                normalized_value="INR",
                page_number=ln["page"],
                bbox=ln["bbox"],
                method=_line_method(ln["spans"]),
                ocr_engine_confidence=_line_mean_ocr_conf(ln["spans"]),
                heuristic_confidence=0.95,
                validation_status="valid",
            )

    return ExtractedFieldCandidate(
        field_name="currency",
        raw_text=None,
        normalized_value=None,
        validation_status="missing",
        warnings=["Explicit INR/₹ currency marker not found in text."],
    )


def _extract_invoice_number(lines: list[dict], doc_type: Optional[str]) -> ExtractedFieldCandidate:
    patterns = list(_INVOICE_NUM_PATTERNS)
    if doc_type == "payment_voucher":
        patterns = _VOUCHER_NUM_PATTERNS + patterns
    elif doc_type == "funding_receipt":
        patterns = _RECEIPT_REF_PATTERNS + patterns
    else:
        # Fallback for scanned documents where OCR missed the document-type heading
        patterns = patterns + _VOUCHER_NUM_PATTERNS + _RECEIPT_REF_PATTERNS + [_TXN_REF_PATTERNS[1]]

    cands: list[CandidateAlternative] = []
    seen_vals: set[str] = set()
    best_line: Optional[dict] = None

    for ln in lines:
        txt = ln["text"]
        for idx, pat in enumerate(patterns):
            m = pat.search(txt)
            if m:
                raw = m.group(1)
                norm = normalize_reference_identifier(raw)
                # Guard against label-only captures or common words like "Date"/"INR"
                if norm and norm.upper() not in {"DATE", "INR", "NA", "NONE"} and any(c.isdigit() for c in norm):
                    if norm not in seen_vals:
                        seen_vals.add(norm)
                        score = max(0.55, 0.93 - idx * 0.08)
                        cands.append(
                            CandidateAlternative(
                                raw_text=raw,
                                normalized_value=norm,
                                page_number=ln["page"],
                                bbox=ln["bbox"],
                                heuristic_score=score,
                                source_label="pattern_match",
                            )
                        )
                        if best_line is None:
                            best_line = ln
                    break

    if not cands:
        return ExtractedFieldCandidate(
            field_name="invoice_number",
            validation_status="missing",
            warnings=["No invoice/reference identifier pattern matched."],
        )

    cands.sort(key=lambda c: c.heuristic_score, reverse=True)
    top = cands[0]
    status = "ambiguous" if len(cands) > 1 and cands[0].normalized_value != cands[1].normalized_value and (cands[0].heuristic_score - cands[1].heuristic_score) < 0.1 else "valid"
    warnings = ["Multiple distinct invoice/reference candidates found."] if status == "ambiguous" else []
    return ExtractedFieldCandidate(
        field_name="invoice_number",
        raw_text=top.raw_text,
        normalized_value=top.normalized_value,
        page_number=top.page_number,
        bbox=top.bbox,
        method=_line_method(best_line["spans"]) if best_line else "skipped",
        ocr_engine_confidence=_line_mean_ocr_conf(best_line["spans"]) if best_line else None,
        heuristic_confidence=top.heuristic_score,
        validation_status=status,
        warnings=warnings,
        alternatives=cands[1:],
    )


def _extract_date(lines: list[dict]) -> ExtractedFieldCandidate:
    cands: list[tuple[dict, str, float]] = []
    for ln in lines:
        m = _DATE_LABEL_RE.search(ln["text"])
        if m:
            cands.append((ln, m.group(1), 0.92))
            continue
        m2 = _STANDALONE_DATE_RE.search(ln["text"])
        if m2:
            cands.append((ln, m2.group(1), 0.72))

    if not cands:
        return ExtractedFieldCandidate(
            field_name="invoice_date",
            validation_status="missing",
            warnings=["No recognizable invoice/document date found."],
        )

    cands.sort(key=lambda x: x[2], reverse=True)
    best_ln, raw_date, base_score = cands[0]
    norm = normalize_date_string(raw_date)

    alts: list[CandidateAlternative] = []
    distinct_isos = set()
    if norm.iso_date:
        distinct_isos.add(norm.iso_date)
    for ln_a, raw_a, sc_a in cands[1:]:
        nd = normalize_date_string(raw_a)
        if nd.iso_date and nd.iso_date not in distinct_isos:
            distinct_isos.add(nd.iso_date)
            alts.append(
                CandidateAlternative(
                    raw_text=raw_a,
                    normalized_value=nd.iso_date,
                    page_number=ln_a["page"],
                    bbox=ln_a["bbox"],
                    heuristic_score=sc_a,
                )
            )

    val_status = norm.status
    warnings = [norm.warning] if norm.warning else []
    if val_status == "valid" and len(distinct_isos) > 1 and len(cands) > 1 and (cands[0][2] - cands[1][2]) < 0.05:
        val_status = "ambiguous"
        warnings.append("Multiple distinct candidate dates found.")

    return ExtractedFieldCandidate(
        field_name="invoice_date",
        raw_text=raw_date,
        normalized_value=norm.iso_date,
        page_number=best_ln["page"],
        bbox=best_ln["bbox"],
        method=_line_method(best_ln["spans"]),
        ocr_engine_confidence=_line_mean_ocr_conf(best_ln["spans"]),
        heuristic_confidence=base_score if val_status == "valid" else 0.45,
        validation_status=val_status,  # type: ignore[arg-type]
        warnings=warnings,
        alternatives=alts,
    )


def _extract_vendor_name(lines: list[dict]) -> ExtractedFieldCandidate:
    for idx, ln in enumerate(lines):
        method = _line_method(ln["spans"])
        txt = _restore_ocr_spacing(ln["text"].strip()) if method == "ocr" else ln["text"].strip()
        m = _VENDOR_LABEL_RE.match(txt) or _VENDOR_NO_COLON_RE.match(txt)
        if m:
            raw = m.group(1).strip()
            # Clean trailing recipient metadata if OCR merged same line
            raw_clean = re.split(r"(?i)\s+(?:bill\s*to|date|invoice\s*no)\s*[:\-;]", raw)[0].strip()
            if method == "ocr":
                raw_clean = _restore_ocr_spacing(raw_clean)
            if raw_clean and not _RECIPIENT_STOP_RE.search(raw_clean):
                return ExtractedFieldCandidate(
                    field_name="vendor_name",
                    raw_text=ln["text"].strip(),
                    normalized_value=raw_clean[:120],
                    page_number=ln["page"],
                    bbox=ln["bbox"],
                    method=method,
                    ocr_engine_confidence=_line_mean_ocr_conf(ln["spans"]),
                    heuristic_confidence=0.9 if _VENDOR_LABEL_RE.match(txt) else 0.78,
                    validation_status="valid",
                )
        # Handle label on line i and vendor name on line i+1
        if re.match(r"(?i)^(?:vendor|supplier|billed\s+by|issued\s+by|from)\s*[:\-;]?\s*$", txt) and idx + 1 < len(lines):
            nxt = lines[idx + 1]
            nxt_method = _line_method(nxt["spans"])
            nxt_txt = _restore_ocr_spacing(nxt["text"].strip()) if nxt_method == "ocr" else nxt["text"].strip()
            if nxt_txt and not _RECIPIENT_STOP_RE.search(nxt_txt):
                return ExtractedFieldCandidate(
                    field_name="vendor_name",
                    raw_text=nxt["text"].strip(),
                    normalized_value=nxt_txt[:120],
                    page_number=nxt["page"],
                    bbox=nxt["bbox"],
                    method=nxt_method,
                    ocr_engine_confidence=_line_mean_ocr_conf(nxt["spans"]),
                    heuristic_confidence=0.78,
                    validation_status="valid",
                )

    return ExtractedFieldCandidate(
        field_name="vendor_name",
        validation_status="missing",
        warnings=["Vendor/supplier label not found."],
    )


def _extract_reference(lines: list[dict], patterns: list[re.Pattern], field_name: str) -> ExtractedFieldCandidate:
    for ln in lines:
        for idx, pat in enumerate(patterns):
            m = pat.search(ln["text"])
            if m:
                raw = m.group(1)
                norm = normalize_reference_identifier(raw)
                if norm and any(c.isdigit() for c in norm):
                    return ExtractedFieldCandidate(
                        field_name=field_name,  # type: ignore[arg-type]
                        raw_text=raw,
                        normalized_value=norm,
                        page_number=ln["page"],
                        bbox=ln["bbox"],
                        method=_line_method(ln["spans"]),
                        ocr_engine_confidence=_line_mean_ocr_conf(ln["spans"]),
                        heuristic_confidence=max(0.65, 0.9 - idx * 0.1),
                        validation_status="valid",
                    )
    return ExtractedFieldCandidate(
        field_name=field_name,  # type: ignore[arg-type]
        validation_status="missing",
    )


def _extract_labeled_money(
    lines: list[dict],
    pattern: re.Pattern,
    field_name: str,
    base_conf: float = 0.88,
) -> ExtractedFieldCandidate:
    for ln in lines:
        m = pattern.search(ln["text"])
        if m:
            raw = m.group(0).strip()
            num_token = m.group(1)
            # Parse full matched snippet or numeric token
            parsed = normalize_inr_amount(raw if re.search(r"(?i)INR|Rs|₹", raw) else num_token)
            if parsed.status != "valid":
                parsed = normalize_inr_amount(num_token)
            return ExtractedFieldCandidate(
                field_name=field_name,  # type: ignore[arg-type]
                raw_text=m.group(1),
                normalized_value=parsed.normalized_amount,
                page_number=ln["page"],
                bbox=ln["bbox"],
                method=_line_method(ln["spans"]),
                ocr_engine_confidence=_line_mean_ocr_conf(ln["spans"]),
                heuristic_confidence=base_conf if parsed.status == "valid" else 0.4,
                validation_status=parsed.status,  # type: ignore[arg-type]
                warnings=[parsed.warning] if parsed.warning else [],
            )
    return ExtractedFieldCandidate(
        field_name=field_name,  # type: ignore[arg-type]
        validation_status="missing",
    )


def _extract_total_amount(lines: list[dict]) -> ExtractedFieldCandidate:
    """
    Extract total_amount using label priority & totals-summary layout cue rather than
    blindly picking the largest number on the page. Preserves conflicting totals as alternatives.
    """
    cands: list[tuple[CandidateAlternative, dict]] = []

    for ln in lines:
        txt = ln["text"]
        # Skip lines explicitly labeled subtotal, tax, discount, or unit rate
        if _SUBTOTAL_LABEL_RE.search(txt) or _DISCOUNT_LABEL_RE.search(txt) or _TAX_LABEL_RE.search(txt):
            continue
        for pat, score, lbl in _TOTAL_LABEL_PATTERNS:
            m = pat.search(txt)
            if m:
                raw_tok = m.group(1)
                parsed = normalize_inr_amount(raw_tok)
                if parsed.status == "valid" and parsed.normalized_amount is not None:
                    # Slight score boost when located in bottom half / totals_summary region or later pages
                    region_boost = 0.04 if ln.get("region_type") == "totals_summary" else 0.0
                    cands.append((
                        CandidateAlternative(
                            raw_text=raw_tok,
                            normalized_value=parsed.normalized_amount,
                            page_number=ln["page"],
                            bbox=ln["bbox"],
                            heuristic_score=round(min(0.99, score + region_boost), 3),
                            source_label=lbl,
                        ),
                        ln,
                    ))
                break

    if not cands:
        return ExtractedFieldCandidate(
            field_name="total_amount",
            validation_status="missing",
            warnings=["No labeled total amount found."],
        )

    cands.sort(key=lambda item: (item[0].heuristic_score, item[0].page_number), reverse=True)
    best_alt, best_ln = cands[0]

    # Collect distinct alternatives (including conflicting totals)
    distinct_alts: list[CandidateAlternative] = []
    seen = {best_alt.normalized_value}
    conflict_detected = False
    for alt, _ln in cands[1:]:
        if alt.normalized_value not in seen:
            seen.add(alt.normalized_value)
            distinct_alts.append(alt)
            if abs(best_alt.heuristic_score - alt.heuristic_score) <= 0.08:
                conflict_detected = True

    warnings = []
    val_status = "valid"
    if conflict_detected:
        val_status = "ambiguous"
        warnings.append(
            f"Conflicting total candidates detected: {best_alt.normalized_value} vs {distinct_alts[0].normalized_value}."
        )

    return ExtractedFieldCandidate(
        field_name="total_amount",
        raw_text=best_alt.raw_text,
        normalized_value=best_alt.normalized_value,
        page_number=best_alt.page_number,
        bbox=best_alt.bbox,
        method=_line_method(best_ln["spans"]),
        ocr_engine_confidence=_line_mean_ocr_conf(best_ln["spans"]),
        heuristic_confidence=best_alt.heuristic_score if not conflict_detected else 0.52,
        validation_status=val_status,  # type: ignore[arg-type]
        warnings=warnings,
        alternatives=distinct_alts,
    )


def extract_structured_fields(
    lines: list[dict],
    regions: list[LayoutRegion],
) -> list[ExtractedFieldCandidate]:
    """Extract all 11 ProofExtract fields from reconstructed text lines and layout regions."""
    doc_type_cand = _detect_document_type(lines)
    doc_type_val = doc_type_cand.normalized_value

    return [
        doc_type_cand,
        _extract_invoice_number(lines, doc_type_val),
        _extract_date(lines),
        _extract_vendor_name(lines),
        _extract_reference(lines, _TXN_REF_PATTERNS, "transaction_reference"),
        _extract_reference(lines, _RECEIPT_REF_PATTERNS, "receipt_reference"),
        _extract_labeled_money(lines, _SUBTOTAL_LABEL_RE, "subtotal", base_conf=0.86),
        _extract_labeled_money(lines, _DISCOUNT_LABEL_RE, "discount", base_conf=0.84),
        _extract_labeled_money(lines, _TAX_LABEL_RE, "tax_amount", base_conf=0.84),
        _extract_total_amount(lines),
        _extract_currency(lines),
    ]
