"""
Fail-Closed Integration Policy Engine (Governance, Consent, Circuit Breaker, & Rate Limiting).

Enforces:
- PRD §25 Decision D-16 (no unapproved real external govt API calls without authorization).
- Production prohibition on synthetic adapters (`APP_ENV == 'production'`).
- Legal/Terms & Privacy approval checks (`terms_approved`, `privacy_approved`).
- Per-organization consent check for OAuth/consent providers (EntityLocker / DigiLocker).
- Circuit breaker state (`open` blocks traffic until cooldown expires -> `half_open`).
- Sliding-window per-provider rate limiting.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from trustsetu.core.config import Settings
from trustsetu.core.errors import AppError
from trustsetu.models.integrations import IntegrationProvider, OrganizationExternalReference
from trustsetu.modules.integrations.security.ssrf import validate_outbound_url

_BLOCKED_CLASSIFICATIONS = frozenset({
    "NO_PUBLIC_API",
    "DOCUMENTATION_PENDING",
    "ACCESS_PENDING",
    "GOVERNMENT_APPROVAL_REQUIRED",
    "API_KEY_REQUIRED",
    "REQUIREMENT_NOT_APPROVED",
})


@dataclass(frozen=True)
class PolicyEvaluationResult:
    allowed: bool
    block_code: str | None = None
    block_reason: str | None = None
    circuit_transitioned_to: str | None = None


class ProviderRateLimiter:
    """Thread-safe sliding window per provider_key rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, list[float]] = {}

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def check_and_consume(self, provider_key: str, max_per_min: int) -> bool:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            recent = [ts for ts in self._buckets.get(provider_key, []) if ts > cutoff]
            if len(recent) >= max(1, max_per_min):
                self._buckets[provider_key] = recent
                return False
            recent.append(now)
            self._buckets[provider_key] = recent
            return True


_RATE_LIMITER = ProviderRateLimiter()


def reset_integration_rate_limiter() -> None:
    _RATE_LIMITER.reset()


def evaluate_provider_execution(
    *,
    provider: IntegrationProvider,
    settings: Settings,
    target_url: str | None = None,
    org_reference: OrganizationExternalReference | None = None,
    require_org_ref: bool = False,
    now: datetime | None = None,
) -> PolicyEvaluationResult:
    """Fail closed if any governance, environment, consent, rate, circuit, or SSRF guard fails."""
    ref_now = now or datetime.now(UTC)

    # 1. Production prohibition on synthetic test adapters
    if provider.is_synthetic and settings.APP_ENV == "production":
        return PolicyEvaluationResult(
            allowed=False,
            block_code="SYNTHETIC_BLOCKED_IN_PRODUCTION",
            block_reason="Synthetic integration adapters are strictly disabled in production.",
        )

    if provider.is_synthetic and not settings.SYNTHETIC_INTEGRATIONS_ENABLED:
        return PolicyEvaluationResult(
            allowed=False,
            block_code="SYNTHETIC_INTEGRATIONS_DISABLED",
            block_reason="Synthetic integrations are disabled by runtime configuration.",
        )

    # 2. Global enablement for non-synthetic integrations (PRD D-16 gate)
    if not provider.is_synthetic and not settings.EXTERNAL_INTEGRATIONS_ENABLED:
        return PolicyEvaluationResult(
            allowed=False,
            block_code="EXTERNAL_INTEGRATIONS_DISABLED",
            block_reason=(
                "Live external government integrations remain disabled pending PRD Decision D-16 "
                "and institutional onboarding."
            ),
        )

    # 3. Discovery classification & governance authorization check
    if not provider.is_synthetic and provider.discovery_classification in _BLOCKED_CLASSIFICATIONS:
        return PolicyEvaluationResult(
            allowed=False,
            block_code=f"INTEGRATION_{provider.discovery_classification}",
            block_reason=(
                f"Provider '{provider.display_name}' is classified as "
                f"{provider.discovery_classification}; automated live access is blocked."
            ),
        )

    if not provider.is_enabled:
        return PolicyEvaluationResult(
            allowed=False,
            block_code="PROVIDER_DISABLED",
            block_reason=f"Provider '{provider.provider_key}' is currently disabled.",
        )

    if not provider.is_synthetic and not (provider.terms_approved and provider.privacy_approved):
        return PolicyEvaluationResult(
            allowed=False,
            block_code="TERMS_OR_PRIVACY_PENDING",
            block_reason="Provider terms of service and DPDP privacy review are not approved.",
        )

    if settings.APP_ENV == "production" and not provider.allow_in_production:
        return PolicyEvaluationResult(
            allowed=False,
            block_code="PROVIDER_NOT_APPROVED_FOR_PRODUCTION",
            block_reason="Provider is not authorized for production execution.",
        )

    # 4. Organization reference and consent verification
    if require_org_ref:
        if org_reference is None:
            return PolicyEvaluationResult(
                allowed=False,
                block_code="ORGANIZATION_EXTERNAL_REF_REQUIRED",
                block_reason="Organization external reference must be registered before synchronization.",
            )
        if org_reference.authorization_status in {"suspended", "revoked"}:
            return PolicyEvaluationResult(
                allowed=False,
                block_code="EXTERNAL_REFERENCE_REVOKED",
                block_reason="Organization external reference authorization is suspended or revoked.",
            )
        if provider.integration_mode == "oauth_consent" and org_reference.consent_status != "consented":
            return PolicyEvaluationResult(
                allowed=False,
                block_code="ORGANIZATION_CONSENT_REQUIRED",
                block_reason="Explicit NGO consent is required before accessing consent-gated records.",
            )

    # 5. Circuit breaker state check
    circuit_transition: str | None = None
    if provider.circuit_state == "open":
        opened_at = provider.circuit_opened_at
        if opened_at is not None:
            elapsed = (ref_now - opened_at).total_seconds()
            if elapsed < settings.INTEGRATION_CIRCUIT_COOLDOWN_SECONDS:
                return PolicyEvaluationResult(
                    allowed=False,
                    block_code="CIRCUIT_BREAKER_OPEN",
                    block_reason=(
                        f"Circuit breaker for '{provider.provider_key}' is open after repeated "
                        "failures; retrying is paused during cooldown."
                    ),
                )
            circuit_transition = "half_open"
        else:
            return PolicyEvaluationResult(
                allowed=False,
                block_code="CIRCUIT_BREAKER_OPEN",
                block_reason=f"Circuit breaker for '{provider.provider_key}' is open.",
            )

    # 6. Rate limiting
    if not _RATE_LIMITER.check_and_consume(provider.provider_key, provider.rate_limit_per_min):
        return PolicyEvaluationResult(
            allowed=False,
            block_code="PROVIDER_RATE_LIMIT_EXCEEDED",
            block_reason=f"Outbound rate limit reached for provider '{provider.provider_key}'.",
        )

    # 7. Target URL SSRF & host-allowlist verification
    if target_url is not None:
        validate_outbound_url(
            target_url,
            allowed_hosts=list(provider.allowed_hosts or []),
            allow_synthetic_loopback=provider.is_synthetic,
            app_env=settings.APP_ENV,
            resolve_dns=not provider.is_synthetic,
        )

    return PolicyEvaluationResult(allowed=True, circuit_transitioned_to=circuit_transition)


def raise_for_policy_block(res: PolicyEvaluationResult) -> None:
    """Convert a policy denial into a structured non-500 client/dependency AppError."""
    code = res.block_code or "INTEGRATION_POLICY_BLOCKED"
    msg = res.block_reason or "Integration request blocked by governance policy."
    status_code = 429 if code == "PROVIDER_RATE_LIMIT_EXCEEDED" else (503 if "CIRCUIT" in code else 403)
    raise AppError(status_code=status_code, code=code, message=msg)


def validate_org_reference_belonging(org_id: UUID, ref: OrganizationExternalReference | None) -> None:
    if ref is not None and ref.organization_id != org_id:
        raise AppError(
            status_code=403,
            code="CROSS_TENANT_REFERENCE_DENIED",
            message="External reference does not belong to this organization.",
        )
