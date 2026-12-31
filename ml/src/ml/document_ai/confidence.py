"""
ml/document_ai/confidence.py — Transparent Confidence & Abstention Engine (Step 18)

Separates:
1. Raw OCR engine confidence
2. Uncalibrated heuristic extraction score
3. Deterministic validation status
4. Human confirmation status (always False before human action)

Applies fail-closed abstention policy (`needs_manual_review` / `unsupported_document`)
with explicit machine-readable reason codes whenever quality/consistency gates fail.
"""
from __future__ import annotations

from typing import Optional

from ml.document_ai.contracts import (
    ArithmeticConsistencyResult,
    ExtractedFieldCandidate,
    OverallExtractionStatus,
)

MIN_SUGGEST_HEURISTIC_CONF = 0.65
MIN_SUGGEST_OCR_CONF = 0.55


def assess_confidence_and_abstention(
    fields: list[ExtractedFieldCandidate],
    arithmetic: Optional[ArithmeticConsistencyResult],
    raw_text_length: int,
    has_unsupported_currency: bool = False,
) -> tuple[OverallExtractionStatus, list[str]]:
    """
    Determine overall extraction status and explicit abstention reason codes.
    Never silently accepts low-confidence, ambiguous, or unreadable financial values.
    """
    reasons: list[str] = []
    by_name = {f.field_name: f for f in fields}

    if raw_text_length < 15:
        reasons.append("UNREADABLE_TEXT")

    if has_unsupported_currency or (
        by_name.get("currency") and by_name["currency"].validation_status == "unsupported_format"
    ):
        reasons.append("UNSUPPORTED_CURRENCY")

    doc_type = by_name.get("document_type")
    doc_type_val = doc_type.normalized_value if doc_type else None

    # Check required financial fields for invoices & vouchers
    if doc_type_val in ("invoice", "payment_voucher", "funding_receipt", None):
        tot = by_name.get("total_amount")
        if not tot or tot.validation_status == "missing" or tot.normalized_value is None:
            reasons.append("MISSING_REQUIRED_TOTAL")
        elif tot.validation_status == "ambiguous":
            reasons.append("CONFLICTING_TOTAL_CANDIDATES")
        elif tot.validation_status == "inconsistent_arithmetic":
            reasons.append("INCONSISTENT_INVOICE_ARITHMETIC")
        elif tot.validation_status in ("invalid", "unsupported_format"):
            reasons.append("AMBIGUOUS_OR_INVALID_AMOUNT")

        dt = by_name.get("invoice_date")
        if dt and dt.validation_status == "ambiguous":
            reasons.append("AMBIGUOUS_DATE_FORMAT")

        inv = by_name.get("invoice_number")
        if inv and inv.validation_status == "ambiguous":
            reasons.append("CONFLICTING_REFERENCE_CANDIDATES")

    # Check low OCR or heuristic confidence on populated core fields
    for key in ("invoice_number", "invoice_date", "total_amount"):
        cand = by_name.get(key)
        if cand and cand.normalized_value is not None:
            if cand.heuristic_confidence is not None and cand.heuristic_confidence < MIN_SUGGEST_HEURISTIC_CONF:
                reasons.append(f"LOW_HEURISTIC_CONFIDENCE:{key}")
            if cand.ocr_engine_confidence is not None and cand.ocr_engine_confidence < MIN_SUGGEST_OCR_CONF:
                reasons.append(f"LOW_OCR_CONFIDENCE:{key}")

    if arithmetic and arithmetic.checked and arithmetic.consistent is False:
        if "INCONSISTENT_INVOICE_ARITHMETIC" not in reasons:
            reasons.append("INCONSISTENT_INVOICE_ARITHMETIC")

    # Deduplicate preserving order
    unique_reasons = list(dict.fromkeys(reasons))
    status: OverallExtractionStatus = "needs_manual_review" if unique_reasons else "suggested"
    return status, unique_reasons
