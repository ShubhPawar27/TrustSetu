"""
Secret Reference Resolution & Credential Redaction Utilities.

Security rules:
- Never store raw API keys or client secrets in the database.
- Resolve credentials strictly from allowed environment variable references (`ENV:<KEY>`).
- Redact Authorization headers, API keys, and query tokens before persisting or logging URLs.
"""
from __future__ import annotations

import os
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from trustsetu.core.errors import AppError

_ALLOWED_SECRET_ENV_VARS = frozenset({
    "EXT_DATA_GOV_API_KEY",
    "EXT_API_SETU_CLIENT_SECRET",
    "INTEGRATION_WEBHOOK_SIGNING_SECRET",
})

_SENSITIVE_QUERY_KEYS = frozenset({
    "api-key",
    "api_key",
    "apikey",
    "token",
    "access_token",
    "client_secret",
    "secret",
    "signature",
})


def resolve_secret_reference(secret_ref_name: str | None) -> str:
    """Resolve an `ENV:<VAR>` reference safely or fail closed."""
    if not secret_ref_name or not secret_ref_name.startswith("ENV:"):
        raise AppError(
            status_code=503,
            code="INTEGRATION_CREDENTIAL_UNAVAILABLE",
            message="Integration credential reference is not configured.",
        )
    env_key = secret_ref_name[4:].strip()
    if env_key not in _ALLOWED_SECRET_ENV_VARS:
        raise AppError(
            status_code=403,
            code="INVALID_SECRET_REFERENCE",
            message="Credential reference is outside allowed environment secret bindings.",
        )
    val = os.environ.get(env_key, "").strip()
    if not val or val.startswith("replace-with"):
        raise AppError(
            status_code=503,
            code="INTEGRATION_CREDENTIAL_MISSING",
            message=f"Required runtime credential '{env_key}' is not provisioned.",
        )
    return val


def mask_url_credentials(raw_url: str | None) -> str | None:
    """Redact sensitive query parameters before logging or storing `request_endpoint_masked`."""
    if not raw_url:
        return raw_url
    parsed = urlparse(raw_url)
    if not parsed.query:
        return re.sub(r"://[^/@]+@", "://[REDACTED]@", raw_url)
    pairs = parse_qsl(parsed.query, keep_blank_values=True)
    masked_pairs = [
        (k, "[REDACTED]" if k.lower() in _SENSITIVE_QUERY_KEYS else v)
        for k, v in pairs
    ]
    cleaned = parsed._replace(query=urlencode(masked_pairs))
    return re.sub(r"://[^/@]+@", "://[REDACTED]@", urlunparse(cleaned))


def sanitize_headers_for_log(headers: dict[str, str] | None) -> dict[str, str]:
    """Return header mapping with all credential-bearing headers redacted."""
    if not headers:
        return {}
    sensitive = {"authorization", "x-api-key", "api-key", "x-webhook-signature", "cookie"}
    return {
        k: ("[REDACTED]" if k.lower() in sensitive else v)
        for k, v in headers.items()
    }
