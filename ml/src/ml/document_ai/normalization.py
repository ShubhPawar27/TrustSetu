"""
ml/document_ai/normalization.py — Exact Financial, Date & Reference Normalization (Steps 15 & 16)

Financial rules:
- Uses decimal.Decimal exclusively (never float)
- Supports Indian comma grouping (1,25,000.50), standard commas (45,000.00),
  ₹ / INR / Rs. prefixes, and plain decimals
- Rejects malformed/ambiguous decimal separators (e.g. 12.345.67) and foreign
  currencies (USD/EUR/GBP) without auto-conversion
- Never substitutes 0.00 for missing or unparseable values

Date rules:
- Normalizes unambiguous formats (YYYY-MM-DD, DD Month YYYY, DD MMM YYYY,
  Month DD YYYY, and DD/MM/YYYY when day > 12) to ISO YYYY-MM-DD
- Explicitly flags ambiguous numeric dates (e.g. 04/05/2025) as ambiguous instead of guessing
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional


_FOREIGN_CURRENCY_RE = re.compile(r"(?i)\b(USD|EUR|GBP|AUD|CAD|SGD|AED|JPY)\b|[$€£¥]")
_INR_CURRENCY_RE = re.compile(r"(?i)(₹|\bINR\b|\bRs\.?\b|\bRupees?\b)")

# Match clean decimal numbers with either standard or Indian commas (no double dots)
_AMOUNT_BODY_RE = re.compile(
    r"^\s*(?:INR|Rs\.?|₹)?\s*([-+]?\d+(?:,\d{2,3})*(?:\.\d{1,2})?)\s*(?:INR|/-)?\s*$",
    re.IGNORECASE,
)

# Ambiguous EU/US style multiple dots or reversed comma-decimal like 45.000,50
_AMBIGUOUS_NUMBER_RE = re.compile(r"^\d+\.\d{3}[.,]\d+|^\d+,\d{1,2}$")


@dataclass
class NormalizedMoney:
    raw_text: str
    normalized_amount: Optional[str]  # Exact 2-dp decimal string or None
    currency: Optional[str]
    status: str  # valid | invalid | ambiguous | unsupported_format
    warning: Optional[str] = None


@dataclass
class NormalizedDate:
    raw_text: str
    iso_date: Optional[str]
    status: str  # valid | invalid | ambiguous
    warning: Optional[str] = None


def normalize_currency_code(raw_text: Optional[str]) -> tuple[Optional[str], str, Optional[str]]:
    """Detect currency code without performing implicit conversions."""
    if not raw_text or not raw_text.strip():
        return None, "missing", "Currency indicator not found."
    if _FOREIGN_CURRENCY_RE.search(raw_text):
        return None, "unsupported_format", f"Unsupported non-INR currency detected in '{raw_text.strip()}'."
    if _INR_CURRENCY_RE.search(raw_text):
        return "INR", "valid", None
    return None, "missing", "No explicit INR currency marker detected."


def normalize_inr_amount(raw_text: Optional[str]) -> NormalizedMoney:
    """
    Parse monetary text into exact Decimal '0.00' string.
    Returns explicit status on invalid, ambiguous, or non-INR formats.
    """
    if not raw_text or not raw_text.strip():
        return NormalizedMoney(
            raw_text=raw_text or "",
            normalized_amount=None,
            currency=None,
            status="invalid",
            warning="Empty monetary string.",
        )

    cleaned = raw_text.strip()
    if _FOREIGN_CURRENCY_RE.search(cleaned):
        return NormalizedMoney(
            raw_text=cleaned,
            normalized_amount=None,
            currency=None,
            status="unsupported_format",
            warning="Non-INR currency marker detected; conversion disabled.",
        )

    currency = "INR" if _INR_CURRENCY_RE.search(cleaned) else None

    # Strip trailing OCR currency noise like "/-" before regex
    candidate = re.sub(r"\s*/-\s*$", "", cleaned)
    # Strip optional INR/Rs./₹ prefix/suffix
    stripped_num = re.sub(r"(?i)\b(?:INR|Rs\.?)\b|₹", "", candidate).strip()

    if _AMBIGUOUS_NUMBER_RE.match(stripped_num) or stripped_num.count(".") > 1:
        return NormalizedMoney(
            raw_text=cleaned,
            normalized_amount=None,
            currency=currency,
            status="ambiguous",
            warning=f"Ambiguous decimal/thousands separator in '{cleaned}'.",
        )

    m = _AMOUNT_BODY_RE.match(cleaned)
    if not m:
        return NormalizedMoney(
            raw_text=cleaned,
            normalized_amount=None,
            currency=currency,
            status="invalid",
            warning=f"Unparseable monetary format '{cleaned}'.",
        )

    num_str = m.group(1).replace(",", "")
    try:
        dec = Decimal(num_str).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return NormalizedMoney(
            raw_text=cleaned,
            normalized_amount=None,
            currency=currency,
            status="invalid",
            warning=f"Decimal conversion failed for '{cleaned}'.",
        )

    if dec < Decimal("0.00"):
        return NormalizedMoney(
            raw_text=cleaned,
            normalized_amount=str(dec),
            currency=currency,
            status="invalid",
            warning=f"Negative monetary amount '{dec}' requires manual verification.",
        )

    return NormalizedMoney(
        raw_text=cleaned,
        normalized_amount=f"{dec:.2f}",
        currency=currency or "INR",
        status="valid",
    )


def normalize_date_string(raw_text: Optional[str]) -> NormalizedDate:
    """
    Parse unambiguous date strings into ISO YYYY-MM-DD.
    Flags ambiguous DD/MM/YYYY vs MM/DD/YYYY dates (both <= 12) instead of guessing.
    """
    if not raw_text or not raw_text.strip():
        return NormalizedDate(raw_text="", iso_date=None, status="invalid", warning="Empty date.")

    s = re.sub(r"\s+", " ", raw_text.strip())
    # Strip ordinal suffixes like 20th -> 20
    s_clean = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r"\1", s, flags=re.IGNORECASE)

    unambiguous_formats = (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d %B %Y",
        "%d %b %Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%B %d, %Y",
        "%b %d, %Y",
        "%B %d %Y",
        "%b %d %Y",
    )
    for fmt in unambiguous_formats:
        try:
            dt = datetime.strptime(s_clean, fmt).date()
            return NormalizedDate(raw_text=raw_text.strip(), iso_date=dt.isoformat(), status="valid")
        except ValueError:
            pass

    # Check numeric slash/dash DMY vs MDY
    m = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", s_clean)
    if m:
        p1, p2, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if p1 > 12 and 1 <= p2 <= 12:
            try:
                return NormalizedDate(
                    raw_text=raw_text.strip(),
                    iso_date=date(yr, p2, p1).isoformat(),
                    status="valid",
                )
            except ValueError:
                return NormalizedDate(raw_text=raw_text.strip(), iso_date=None, status="invalid", warning="Out-of-range calendar date.")
        if p2 > 12 and 1 <= p1 <= 12:
            try:
                return NormalizedDate(
                    raw_text=raw_text.strip(),
                    iso_date=date(yr, p1, p2).isoformat(),
                    status="valid",
                )
            except ValueError:
                return NormalizedDate(raw_text=raw_text.strip(), iso_date=None, status="invalid", warning="Out-of-range calendar date.")
        if p1 == p2 and 1 <= p1 <= 12:
            return NormalizedDate(
                raw_text=raw_text.strip(),
                iso_date=date(yr, p1, p2).isoformat(),
                status="valid",
            )
        if 1 <= p1 <= 12 and 1 <= p2 <= 12:
            return NormalizedDate(
                raw_text=raw_text.strip(),
                iso_date=None,
                status="ambiguous",
                warning=f"Ambiguous numeric date '{raw_text.strip()}' (DD/MM vs MM/DD).",
            )

    return NormalizedDate(
        raw_text=raw_text.strip(),
        iso_date=None,
        status="invalid",
        warning=f"Unsupported date format '{raw_text.strip()}'.",
    )


def normalize_reference_identifier(raw_text: Optional[str], max_length: int = 80) -> Optional[str]:
    """
    Non-destructively normalize invoice/transaction/receipt references:
    trim outer whitespace & trailing punctuation while preserving internal structure/hyphens.
    """
    if not raw_text:
        return None
    cleaned = re.sub(r"\s+", " ", raw_text.strip())
    cleaned = cleaned.strip(":;., ")
    # Fix common OCR whitespace inside ref tokens around hyphens: "INV - 2024 - 001" -> "INV-2024-001"
    cleaned = re.sub(r"\s*-\s*", "-", cleaned)
    if not cleaned or len(cleaned) > max_length:
        return None
    return cleaned
