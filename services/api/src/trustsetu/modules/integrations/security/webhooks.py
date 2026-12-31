"""
HMAC-SHA256 Webhook Signature Verification & Replay-Window Guard.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime


def compute_webhook_signature(secret: str, timestamp_iso: str, raw_body: bytes) -> str:
    """Compute canonical `v1=<hex>` HMAC-SHA256 webhook signature over `timestamp.body`."""
    signed_payload = timestamp_iso.encode("utf-8") + b"." + raw_body
    digest = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return f"v1={digest}"


def verify_webhook_signature(
    *,
    secret: str,
    signature_header: str | None,
    timestamp_iso: str | None,
    raw_body: bytes,
    max_skew_seconds: int = 300,
    now: datetime | None = None,
) -> tuple[bool, str | None, datetime | None]:
    """
    Verify HMAC-SHA256 webhook signature and replay timestamp window.
    Returns `(is_valid, error_code_if_invalid, parsed_timestamp)`.
    """
    if not secret or not secret.strip():
        return False, "WEBHOOK_SECRET_NOT_CONFIGURED", None
    if not signature_header or not timestamp_iso:
        return False, "MISSING_SIGNATURE_HEADERS", None

    try:
        parsed_ts = datetime.fromisoformat(timestamp_iso.replace("Z", "+00:00"))
        if parsed_ts.tzinfo is None:
            parsed_ts = parsed_ts.replace(tzinfo=UTC)
    except ValueError:
        return False, "INVALID_WEBHOOK_TIMESTAMP", None

    ref_now = now or datetime.now(UTC)
    skew = abs((ref_now - parsed_ts).total_seconds())
    if skew > max_skew_seconds:
        return False, "WEBHOOK_TIMESTAMP_OUT_OF_WINDOW", parsed_ts

    expected = compute_webhook_signature(secret, timestamp_iso, raw_body)
    if not hmac.compare_digest(expected, signature_header.strip()):
        return False, "INVALID_WEBHOOK_SIGNATURE", parsed_ts

    return True, None, parsed_ts
