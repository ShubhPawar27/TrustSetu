"""
Centralized Deny-by-Default Public Field Allowlist & Privacy Scanner — TrustSetu360 × JANVISHWAS (D-07).

Controls:
- Only explicitly allowed organization metadata & snapshot item types are permitted.
- Rejects sensitive financial, personal-ID, storage-key, signed-URL, reviewer-note,
  or fraud/trustworthiness content in any public-facing text or label.
- Validates public source URLs for SSRF, storage-signature leakage, and non-HTTP(S) schemes.
"""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

from trustsetu.core.errors import validation_error

ALLOWED_PUBLIC_ORG_FIELDS = frozenset(
    {
        "public_name",
        "public_state",
        "public_district",
        "public_sector",
        "public_description",
        "reporting_period_start",
        "reporting_period_end",
    }
)

FINANCIAL_ITEM_TYPES = frozenset(
    {
        "funding_award",
        "funding_receipt",
        "expenditure_total",
        "expenditure_category",
    }
)

HYBRID_ITEM_TYPES = frozenset(
    {
        "project_summary",
    }
)

TEXT_ITEM_TYPES = frozenset(
    {
        "registration_reference",
        "fcra_reference",
        "disclosure_availability",
        "transparency_indicator",
    }
)

ALLOWED_ITEM_TYPES = FINANCIAL_ITEM_TYPES | HYBRID_ITEM_TYPES | TEXT_ITEM_TYPES

ALLOWED_PUBLIC_SOURCE_STATUSES = frozenset(
    {
        "NGO_SUBMITTED",
        "REVIEWED_FOR_CONSISTENCY",
        "EXTERNAL_SOURCE_OBSERVED",
        "API_RETRIEVED",
        "NOT_ASSESSED",
        "NOT_APPLICABLE",
    }
)

# Sensitive content heuristics for fail-closed privacy protection
_RESTRICTED_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
        "Personal/tax PAN identifier pattern is not permitted in public disclosures.",
    ),
    (
        re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
        "12-digit personal identification (e.g. Aadhaar-like) number is not permitted publicly.",
    ),
    (
        re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
        "Bank IFSC routing code is not permitted in public disclosures.",
    ),
    (
        re.compile(
            r"(?i)\b(?:bank\s+account|account\s+no\.?|a/c\s+no\.?|ifsc\s+code|routing\s+number|beneficiary\s+phone|beneficiary\s+aadhaar|aadhaar\s+number|password_hash|session\s+token|ts360_session)\b"
        ),
        "Private banking, beneficiary PII, or credential terminology is prohibited publicly.",
    ),
    (
        re.compile(
            r"(?i)(?:storage_key|x-amz-signature|x-amz-credential|aws_secret_access_key|/organizations/[0-9a-f-]{36}/documents/)"
        ),
        "Private object storage key or signed download URL reference is prohibited publicly.",
    ),
    (
        re.compile(
            r"(?i)\b(?:reviewer\s+internal\s+note|internal\s+working\s+note|fraud\s+score|trust\s+score|trustworthiness\s+rating)\b"
        ),
        "Internal reviewer notes and fraud/trustworthiness scores are strictly prohibited.",
    ),
]


def scan_restricted_public_text(field_name: str, value: str | None) -> list[dict[str, str]]:
    """
    Inspect a text value for restricted PII, banking details, storage keys, or internal notes.
    Returns list of validation error dicts (empty when safe).
    """
    if not value:
        return []
    errors: list[dict[str, str]] = []
    for pattern, msg in _RESTRICTED_PATTERNS:
        if pattern.search(value):
            errors.append(
                {
                    "field": field_name,
                    "code": "RESTRICTED_PUBLIC_CONTENT",
                    "message": msg,
                }
            )
    return errors


def assert_safe_public_texts(fields: dict[str, str | None]) -> None:
    """Validate all supplied public text fields; raises 422 VALIDATION_ERROR on violation."""
    errors: list[dict[str, str]] = []
    for fname, val in fields.items():
        errors.extend(scan_restricted_public_text(fname, val))
    if errors:
        raise validation_error(errors)


def validate_public_source_url(raw_url: str | None) -> str | None:
    """
    Strict SSRF & storage-leak guard for public_source_url.
    Only clean http/https URLs without userinfo, local/private IPs, or signed storage query tokens.
    """
    if raw_url is None:
        return None
    cleaned = raw_url.strip()
    if not cleaned:
        return None

    try:
        parsed = urlparse(cleaned)
    except Exception as exc:
        raise validation_error(
            [{"field": "public_source_url", "code": "INVALID_URL", "message": "Invalid URL format."}]
        ) from exc

    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise validation_error(
            [
                {
                    "field": "public_source_url",
                    "code": "INVALID_URL_SCHEME",
                    "message": "Public source URL must use http:// or https:// with a valid host.",
                }
            ]
        )

    if parsed.username or parsed.password:
        raise validation_error(
            [
                {
                    "field": "public_source_url",
                    "code": "UNSAFE_URL",
                    "message": "Public source URL must not contain embedded credentials.",
                }
            ]
        )

    host = (parsed.hostname or "").lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        raise validation_error(
            [
                {
                    "field": "public_source_url",
                    "code": "DISALLOWED_HOST",
                    "message": "Local or internal hostnames are prohibited in public URLs.",
                }
            ]
        )

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise validation_error(
                [
                    {
                        "field": "public_source_url",
                        "code": "DISALLOWED_IP",
                        "message": "Private or loopback IP addresses are prohibited in public URLs.",
                    }
                ]
            )
    except ValueError:
        pass

    lower_full = cleaned.lower()
    if any(tok in lower_full for tok in ("x-amz-signature", "x-amz-credential", "minio", "/documents/")):
        raise validation_error(
            [
                {
                    "field": "public_source_url",
                    "code": "PRIVATE_STORAGE_URL_FORBIDDEN",
                    "message": "Private document or signed object-storage URLs cannot be published.",
                }
            ]
        )

    return cleaned
