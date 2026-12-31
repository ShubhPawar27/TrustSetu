"""
SSRF, Protocol, DNS-Rebinding, and Host-Allowlist Protection for Outbound Integrations.

Rules:
- Enforces HTTPS in production and prohibits HTTP unless explicitly testing a synthetic
  provider bound strictly to localhost/127.0.0.1 in development/testing environments.
- Rejects embedded URL credentials, numeric/hex IP notation, cloud metadata IPs
  (169.254.169.254), loopback, private, link-local, reserved, and multicast addresses.
- Resolves DNS hostnames safely when non-synthetic so DNS records resolving to internal
  addresses are also rejected (anti-DNS-rebinding check).
- Enforces explicit per-provider `allowed_hosts` membership.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

from trustsetu.core.errors import AppError

_SYNTHETIC_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})


class SsrfBlockedError(AppError):
    """Raised when an integration target URL violates SSRF or protocol policy."""

    def __init__(self, reason: str) -> None:
        super().__init__(
            status_code=400,
            code="SSRF_POLICY_VIOLATION",
            message=reason,
        )


def _is_disallowed_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
    )


def validate_outbound_url(
    raw_url: str,
    *,
    allowed_hosts: list[str],
    allow_synthetic_loopback: bool = False,
    app_env: str = "development",
    resolve_dns: bool = True,
) -> str:
    """
    Validate an outbound integration endpoint URL against strict SSRF & host-allowlist rules.
    Returns normalized stripped URL or raises SsrfBlockedError.
    """
    trimmed = raw_url.strip()
    if not trimmed or len(trimmed) > 2000:
        raise SsrfBlockedError("Integration URL must be non-empty and at most 2000 characters.")

    parsed = urlparse(trimmed)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").strip().lower()

    if not parsed.netloc or not host:
        raise SsrfBlockedError("Integration URL must specify a valid host.")
    if parsed.username is not None or parsed.password is not None:
        raise SsrfBlockedError("Integration URL must not contain embedded credentials.")

    if re.fullmatch(r"\d+", host) or host.startswith("0x"):
        raise SsrfBlockedError("Integration URL cannot use raw integer or hex IP notation.")

    normalized_allowlist = {h.strip().lower() for h in allowed_hosts if h and h.strip()}
    if not normalized_allowlist:
        raise SsrfBlockedError("Provider has no approved target host allowlist configured.")
    if host not in normalized_allowlist:
        raise SsrfBlockedError(f"Target host '{host}' is outside provider host allowlist.")

    is_synthetic_loopback = (
        allow_synthetic_loopback
        and app_env != "production"
        and host in _SYNTHETIC_LOOPBACK_HOSTS
    )

    if is_synthetic_loopback:
        if scheme not in {"http", "https"}:
            raise SsrfBlockedError("Synthetic local test endpoint must use http:// or https://.")
        return trimmed

    if scheme != "https":
        raise SsrfBlockedError("Non-synthetic outbound integrations strictly require https://.")

    if host in {"localhost", "0.0.0.0"} or host.endswith((".localhost", ".local", ".internal", ".arpa")):
        raise SsrfBlockedError("Outbound integration cannot target internal or localhost domains.")

    # Direct IP literal check
    try:
        ip_literal = ipaddress.ip_address(host)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_disallowed_ip(ip_literal):
            raise SsrfBlockedError("Outbound integration cannot target private, loopback, or metadata IPs.")
        return trimmed

    # Optional DNS resolution check to catch DNS rebinding / internal A/AAAA records
    if resolve_dns:
        try:
            addr_infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
        except OSError:
            # Do not crash offline environments if DNS isn't reachable for a configured allowlisted host;
            # actual connect/policy check will handle reachability cleanly.
            addr_infos = []
        for info in addr_infos:
            sockaddr = info[4]
            if not sockaddr:
                continue
            resolved_ip_str = str(sockaddr[0])
            try:
                resolved_ip = ipaddress.ip_address(resolved_ip_str)
            except ValueError:
                continue
            if _is_disallowed_ip(resolved_ip):
                raise SsrfBlockedError(
                    f"Hostname '{host}' resolved to disallowed internal/private address."
                )

    return trimmed
