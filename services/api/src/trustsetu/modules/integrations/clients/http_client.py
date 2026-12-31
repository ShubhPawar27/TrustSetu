"""
Bounded External HTTP Client & Circuit-Breaker Recorder.

Guarantees:
- Uses `httpx.AsyncClient` with `follow_redirects=False` (blocks open-redirect SSRF).
- Enforces connect & read timeouts plus max response byte size caps.
- Retries ONLY safe idempotent GET calls on transient transport/5xx errors, never non-idempotent POSTs.
- Never verifies TLS with `verify=False`.
- Records circuit-breaker consecutive failures / recovery without leaking headers or secrets.
"""
from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass
from datetime import datetime

import httpx

from trustsetu.core.config import Settings
from trustsetu.core.errors import AppError
from trustsetu.models.integrations import IntegrationProvider
from trustsetu.modules.integrations.security.ssrf import validate_outbound_url


@dataclass(frozen=True)
class BoundedHttpResponse:
    status_code: int
    body_bytes: bytes
    content_type: str
    sha256_hex: str
    latency_ms: int


def record_circuit_success(provider: IntegrationProvider, now: datetime) -> None:
    provider.consecutive_failures = 0
    provider.circuit_state = "closed"
    provider.circuit_opened_at = None
    provider.last_health_status = "healthy"
    provider.last_health_checked_at = now
    provider.updated_at = now


def record_circuit_failure(
    provider: IntegrationProvider,
    *,
    settings: Settings,
    now: datetime,
    health_label: str = "unhealthy",
) -> None:
    provider.consecutive_failures = int(provider.consecutive_failures or 0) + 1
    provider.last_health_status = health_label
    provider.last_health_checked_at = now
    provider.updated_at = now
    if provider.consecutive_failures >= settings.INTEGRATION_CIRCUIT_FAILURE_THRESHOLD:
        provider.circuit_state = "open"
        provider.circuit_opened_at = now


async def bounded_http_get(
    *,
    url: str,
    provider: IntegrationProvider,
    settings: Settings,
    headers: dict[str, str] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> BoundedHttpResponse:
    """
    Execute an SSRF-validated, redirect-disabled, byte-bounded HTTP GET with retries.
    TLS certificate validation is strictly enforced (`verify=True`).
    """
    safe_url = validate_outbound_url(
        url,
        allowed_hosts=list(provider.allowed_hosts or []),
        allow_synthetic_loopback=provider.is_synthetic,
        app_env=settings.APP_ENV,
        resolve_dns=not provider.is_synthetic and transport is None,
    )

    timeout_sec = max(0.2, min(30.0, (provider.timeout_ms or 5000) / 1000.0))
    timeout = httpx.Timeout(connect=min(3.0, timeout_sec), read=timeout_sec, write=timeout_sec, pool=timeout_sec)
    max_attempts = 1 + max(0, min(5, int(provider.max_retries or 0)))
    max_bytes = max(1024, settings.INTEGRATION_MAX_RESPONSE_BYTES)

    last_exc: Exception | None = None
    last_status: int | None = None
    started = time.perf_counter()

    client_kwargs: dict[str, object] = {
        "timeout": timeout,
        "follow_redirects": False,
        "verify": True,
    }
    if transport is not None:
        client_kwargs["transport"] = transport

    async with httpx.AsyncClient(**client_kwargs) as client:  # type: ignore[arg-type]
        for attempt in range(max_attempts):
            try:
                resp = await client.get(safe_url, headers=headers)
                if 300 <= resp.status_code < 400:
                    raise AppError(
                        status_code=502,
                        code="EXTERNAL_REDIRECT_BLOCKED",
                        message="External HTTP redirects are disabled by SSRF safety policy.",
                    )
                last_status = resp.status_code
                if resp.status_code in (429, 502, 503, 504) and attempt + 1 < max_attempts:
                    await asyncio.sleep(0.05 * (2**attempt))
                    continue

                raw = resp.content
                if len(raw) > max_bytes:
                    raise AppError(
                        status_code=502,
                        code="EXTERNAL_RESPONSE_TOO_LARGE",
                        message=f"External response exceeded maximum allowed size ({max_bytes} bytes).",
                    )
                latency_ms = int((time.perf_counter() - started) * 1000)
                return BoundedHttpResponse(
                    status_code=resp.status_code,
                    body_bytes=raw,
                    content_type=(resp.headers.get("content-type") or "").split(";")[0].strip().lower(),
                    sha256_hex=hashlib.sha256(raw).hexdigest(),
                    latency_ms=latency_ms,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt + 1 < max_attempts:
                    await asyncio.sleep(0.05 * (2**attempt))
                    continue

    if last_exc is not None:
        raise AppError(
            status_code=504 if isinstance(last_exc, httpx.TimeoutException) else 503,
            code="EXTERNAL_PROVIDER_TIMEOUT" if isinstance(last_exc, httpx.TimeoutException) else "EXTERNAL_PROVIDER_UNAVAILABLE",
            message="External integration endpoint failed to respond cleanly within bounded timeout.",
        ) from last_exc

    raise AppError(
        status_code=502,
        code="EXTERNAL_PROVIDER_HTTP_ERROR",
        message=f"External integration endpoint returned HTTP status {last_status}.",
    )
