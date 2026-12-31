"""
External Payload Validation, PII Scrubbing, Decimal Normalization & Binary Safety Verification.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from pydantic import ValidationError

from trustsetu.core.errors import AppError
from trustsetu.core.file_validation import (
    _detect_signature_mime,
    _validate_image_safety,
    _validate_pdf_safety,
)
from trustsetu.modules.integrations.contracts.base import AdapterSyncPayload

_PII_MASK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), "[PAN_REDACTED]"),
    (re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"), "[ID_REDACTED]"),
    (re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"), "[IFSC_REDACTED]"),
]

_SENSITIVE_FIELD_KEYS = frozenset({
    "aadhaar",
    "pan",
    "bank_account",
    "account_number",
    "ifsc",
    "password",
    "token",
    "secret",
    "api_key",
    "storage_key",
})


def scrub_text_pii(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = raw
    for pat, repl in _PII_MASK_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    return cleaned


def sanitize_external_summary_dict(raw: dict[str, Any]) -> dict[str, Any]:
    """Strip sensitive keys and tax/personal identifier patterns before DB persistence."""
    cleaned: dict[str, Any] = {}
    for k, v in raw.items():
        key_l = str(k).lower()
        if any(s in key_l for s in _SENSITIVE_FIELD_KEYS):
            continue
        if isinstance(v, str):
            cleaned[k] = scrub_text_pii(v)
        elif isinstance(v, dict):
            cleaned[k] = sanitize_external_summary_dict(v)
        else:
            cleaned[k] = v
    return cleaned


def parse_and_validate_adapter_json(raw_bytes: bytes) -> AdapterSyncPayload:
    """Strictly parse external JSON bytes against typed Pydantic contract models."""
    try:
        parsed_raw = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AppError(
            status_code=502,
            code="INVALID_EXTERNAL_JSON",
            message="External provider returned malformed JSON payload.",
        ) from exc

    if not isinstance(parsed_raw, dict):
        raise AppError(
            status_code=502,
            code="INVALID_EXTERNAL_PAYLOAD_SHAPE",
            message="External provider payload must be a JSON object.",
        )

    parsed_raw.setdefault("response_sha256", hashlib.sha256(raw_bytes).hexdigest())
    try:
        return AdapterSyncPayload.model_validate(parsed_raw)
    except ValidationError as exc:
        raise AppError(
            status_code=502,
            code="EXTERNAL_CONTRACT_VALIDATION_FAILED",
            message="External payload failed strict schema and financial decimal validation.",
            details=[{"loc": ".".join(str(x) for x in e["loc"]), "msg": e["msg"]} for e in exc.errors()[:10]],
        ) from exc


def validate_external_document_bytes(
    *,
    content: bytes,
    declared_mime_type: str,
    expected_sha256: str | None = None,
    max_bytes: int = 10_485_760,
) -> str:
    """
    Validate binary content downloaded from an authorized external source before private MinIO ingestion.
    Returns verified lowercase SHA-256 hex digest.
    """
    if not content:
        raise AppError(status_code=502, code="EMPTY_EXTERNAL_DOCUMENT", message="External document payload is empty.")
    if len(content) > max_bytes:
        raise AppError(
            status_code=502,
            code="EXTERNAL_DOCUMENT_TOO_LARGE",
            message=f"External document exceeds maximum upload size ({max_bytes} bytes).",
        )
    detected = _detect_signature_mime(content)
    if detected != declared_mime_type:
        raise AppError(
            status_code=502,
            code="INVALID_EXTERNAL_DOCUMENT_SIGNATURE",
            message="Downloaded document magic bytes do not match declared MIME type.",
        )
    if declared_mime_type == "application/pdf":
        _validate_pdf_safety(content)
    elif declared_mime_type == "image/jpeg":
        _validate_image_safety(content, "JPEG")
    elif declared_mime_type == "image/png":
        _validate_image_safety(content, "PNG")
    actual_sha = hashlib.sha256(content).hexdigest()
    if expected_sha256 and actual_sha.lower() != expected_sha256.strip().lower():
        raise AppError(
            status_code=502,
            code="EXTERNAL_DOCUMENT_CHECKSUM_MISMATCH",
            message="External document SHA-256 checksum mismatch.",
        )
    return actual_sha
