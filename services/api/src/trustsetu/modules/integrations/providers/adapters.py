"""
Pluggable Provider Adapters for External Verification and Synthetic Contract Testing.

Real government providers remain fail-closed (`BlockedGovernmentAdapter`) until authorized
under PRD Decision D-16. `SyntheticGovAdapter` runs strictly against synthetic contract URLs
or deterministic fixtures in non-production environments.
"""
from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import httpx

from trustsetu.core.config import Settings
from trustsetu.core.errors import AppError
from trustsetu.models.integrations import IntegrationProvider, OrganizationExternalReference
from trustsetu.modules.integrations.clients.http_client import bounded_http_get
from trustsetu.modules.integrations.contracts.base import (
    AdapterSyncPayload,
    ExternalFinancialObservationContract,
    ExternalGrantContract,
    ExternalOrgProfileContract,
)
from trustsetu.modules.integrations.validation.external_validator import (
    parse_and_validate_adapter_json,
)


class ExternalProviderAdapter(ABC):
    @abstractmethod
    async def fetch_sync_payload(
        self,
        *,
        provider: IntegrationProvider,
        org_ref: OrganizationExternalReference,
        operation: str,
        settings: Settings,
        cursor_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> AdapterSyncPayload:
        ...

    @abstractmethod
    async def health_check(
        self,
        *,
        provider: IntegrationProvider,
        settings: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> tuple[bool, int, str]:
        ...


class FailClosedGovernmentAdapter(ExternalProviderAdapter):
    """Fail-closed adapter for government systems without approved credentials or public APIs."""

    async def fetch_sync_payload(
        self,
        *,
        provider: IntegrationProvider,
        org_ref: OrganizationExternalReference,
        operation: str,
        settings: Settings,
        cursor_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> AdapterSyncPayload:
        raise AppError(
            status_code=403,
            code=f"INTEGRATION_{provider.discovery_classification}",
            message=(
                f"Automated sync for '{provider.display_name}' is blocked "
                f"({provider.discovery_classification}). Record verified observations manually."
            ),
        )

    async def health_check(
        self,
        *,
        provider: IntegrationProvider,
        settings: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> tuple[bool, int, str]:
        raise AppError(
            status_code=403,
            code=f"INTEGRATION_{provider.discovery_classification}",
            message=f"Live health check blocked by governance policy ({provider.discovery_classification}).",
        )


class SyntheticGovAdapter(ExternalProviderAdapter):
    """
    Synthetic Contract Sandbox Adapter (non-production only).
    Supports:
    - Real HTTP calls to an approved local loopback synthetic contract server (`provider.base_url`
      on `127.0.0.1` / `localhost`) OR injected ASGI `httpx.AsyncBaseTransport`.
    - Deterministic synthetic fallback fixture ONLY when `base_url` is unset and `APP_ENV != 'production'`.
    """

    async def fetch_sync_payload(
        self,
        *,
        provider: IntegrationProvider,
        org_ref: OrganizationExternalReference,
        operation: str,
        settings: Settings,
        cursor_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> AdapterSyncPayload:
        if settings.APP_ENV == "production":
            raise AppError(
                status_code=403,
                code="SYNTHETIC_BLOCKED_IN_PRODUCTION",
                message="Synthetic adapter cannot execute in production.",
            )

        if provider.base_url:
            base = provider.base_url.rstrip("/")
            cursor_q = f"&cursor={cursor_token}" if cursor_token else ""
            target = f"{base}/synthetic/{operation}?external_id={org_ref.external_identifier}{cursor_q}"
            resp = await bounded_http_get(
                url=target,
                provider=provider,
                settings=settings,
                headers={"Accept": "application/json"},
                transport=transport,
            )
            if resp.status_code != 200:
                raise AppError(
                    status_code=502,
                    code="EXTERNAL_PROVIDER_HTTP_ERROR",
                    message=f"Synthetic provider endpoint returned HTTP {resp.status_code}.",
                )
            payload = parse_and_validate_adapter_json(resp.body_bytes)
            return payload.model_copy(
                update={
                    "http_status": resp.status_code,
                    "latency_ms": resp.latency_ms,
                    "response_sha256": resp.sha256_hex,
                }
            )

        # Deterministic offline synthetic fixture when no contract server URL is bound
        now = datetime.now(UTC)
        ext_id = org_ref.external_identifier
        seed_obj: dict[str, Any] = {
            "provider": provider.provider_key,
            "external_id": ext_id,
            "operation": operation,
            "synthetic": True,
        }
        payload_hash = hashlib.sha256(json.dumps(seed_obj, sort_keys=True).encode("utf-8")).hexdigest()

        if operation == "verify_org":
            profile = ExternalOrgProfileContract(
                external_record_id=f"syn-org-{ext_id}",
                external_identifier=ext_id,
                legal_name=org_ref.external_entity_name or "Community Water & Sanitation Trust",
                registration_type=org_ref.registration_type or "darpan_unique_id",
                registration_status="SYNTHETIC_ACTIVE",
                state="Maharashtra",
                district="Pune",
                observed_at=now,
                source_url="https://ngodarpan.gov.in",
                is_synthetic=True,
            )
            return AdapterSyncPayload(
                records_received=1,
                response_sha256=payload_hash,
                http_status=200,
                latency_ms=4,
                org_profiles=[profile],
            )

        if operation == "fetch_grants":
            grant_item = ExternalGrantContract(
                external_record_id=f"syn-grant-{ext_id}-01",
                grant_reference="GRANT-WATER-2026-01",
                grant_title="Rural Clean Water & Watershed Program 2026",
                funder_name="Synthetic Ministry Grant Portal",
                approved_amount_inr=Decimal("1200000.00"),
                period_start=date(2026, 4, 1),
                period_end=date(2027, 3, 31),
                observed_at=now,
                source_url="https://pfms.nic.in",
                is_synthetic=True,
            )
            return AdapterSyncPayload(
                records_received=1,
                response_sha256=payload_hash,
                http_status=200,
                latency_ms=5,
                grants=[grant_item],
            )

        obs_item = ExternalFinancialObservationContract(
            external_record_id=f"syn-obs-{ext_id}-01",
            grant_reference="GRANT-WATER-2026-01",
            record_kind="disbursement_observation",
            observed_amount_inr=Decimal("1000000.00"),
            tranche_reference="SYN-TRANCHE-01",
            period_start=date(2026, 4, 1),
            period_end=date(2027, 3, 31),
            observed_at=now,
            source_url="https://pfms.nic.in",
            is_synthetic=True,
        )
        return AdapterSyncPayload(
            records_received=1,
            response_sha256=payload_hash,
            http_status=200,
            latency_ms=5,
            financial_observations=[obs_item],
        )

    async def health_check(
        self,
        *,
        provider: IntegrationProvider,
        settings: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> tuple[bool, int, str]:
        if settings.APP_ENV == "production":
            raise AppError(
                status_code=403,
                code="SYNTHETIC_BLOCKED_IN_PRODUCTION",
                message="Synthetic health check prohibited in production.",
            )
        if provider.base_url:
            base = provider.base_url.rstrip("/")
            resp = await bounded_http_get(
                url=f"{base}/synthetic/health",
                provider=provider,
                settings=settings,
                transport=transport,
            )
            return resp.status_code == 200, resp.latency_ms, f"HTTP {resp.status_code}"
        return True, 2, "Synthetic adapter healthy (offline contract fixture mode)"


def resolve_adapter_for_provider(provider: IntegrationProvider) -> ExternalProviderAdapter:
    if provider.is_synthetic or provider.provider_key == "synthetic_gov_sandbox":
        return SyntheticGovAdapter()
    return FailClosedGovernmentAdapter()
