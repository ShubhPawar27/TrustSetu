"""
Official Government, Open Data, & Synthetic Contract Provider Catalog Registry.

Classifications strictly reflect live official portal discovery (Steps 3-4) and PRD Decision D-16:
- No unapproved government APIs are mocked as live or enabled in production.
- Synthetic contract provider (`synthetic_gov_sandbox`) is explicitly marked `is_synthetic=True`
  and strictly blocked whenever `APP_ENV == 'production'`.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.models.integrations import IntegrationProvider
from trustsetu.modules.integrations.contracts.base import ProviderCatalogSeed

DEFAULT_PROVIDER_CATALOG: list[ProviderCatalogSeed] = [
    ProviderCatalogSeed(
        provider_key="ngo_darpan",
        display_name="NGO DARPAN (NITI Aayog)",
        category="government_registry",
        official_portal_url="https://ngodarpan.gov.in",
        discovery_classification="NO_PUBLIC_API",
        integration_mode="manual_reference",
        auth_type="none",
        secret_ref_name=None,
        allowed_hosts=["ngodarpan.gov.in"],
        base_url="https://ngodarpan.gov.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes=(
            "Official NITI Aayog / NIC registry portal. Direct third-party open REST API is not publicly "
            "published; verified manually via timestamped SourceRecord observations (no scraping)."
        ),
    ),
    ProviderCatalogSeed(
        provider_key="fcra_online",
        display_name="FCRA Online Services (MHA)",
        category="government_registry",
        official_portal_url="https://fcraonline.gov.in",
        discovery_classification="NO_PUBLIC_API",
        integration_mode="manual_reference",
        auth_type="none",
        secret_ref_name=None,
        allowed_hosts=["fcraonline.gov.in", "fcraonline.nic.in"],
        base_url="https://fcraonline.gov.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes=(
            "MHA public dashboards/reports exist at fcraonline.gov.in; no public REST/SOAP API for "
            "external developers. Context-specific applicability follows PRD BR-07."
        ),
    ),
    ProviderCatalogSeed(
        provider_key="pfms",
        display_name="PFMS (CGA / NIC)",
        category="grant_portal",
        official_portal_url="https://pfms.nic.in",
        discovery_classification="GOVERNMENT_APPROVAL_REQUIRED",
        integration_mode="manual_reference",
        auth_type="mtls_planned",
        secret_ref_name=None,
        allowed_hosts=["pfms.nic.in"],
        base_url="https://pfms.nic.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes=(
            "CGA/NIC EAT module & restricted departmental exchange. Public REST API documentation is "
            "not open; institutional approval via helpdesk-pfms@gov.in required."
        ),
    ),
    ProviderCatalogSeed(
        provider_key="e_anudaan",
        display_name="e-Anudaan Grant Portals (Central Ministries)",
        category="grant_portal",
        official_portal_url="https://e-anudaan.gov.in",
        discovery_classification="NO_PUBLIC_API",
        integration_mode="manual_reference",
        auth_type="none",
        secret_ref_name=None,
        allowed_hosts=["e-anudaan.gov.in"],
        base_url="https://e-anudaan.gov.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes=(
            "Web portal for Grants-in-Aid using NGO Darpan ID and internal PFMS checks. No public "
            "external REST API; uses manual/user-provided grant records."
        ),
    ),
    ProviderCatalogSeed(
        provider_key="api_setu",
        display_name="API Setu Partner Gateway (MeitY)",
        category="government_registry",
        official_portal_url="https://partners.apisetu.gov.in",
        discovery_classification="ACCESS_PENDING",
        integration_mode="read_only_api",
        auth_type="oauth2_client_credentials",
        secret_ref_name="ENV:EXT_API_SETU_CLIENT_SECRET",
        allowed_hosts=["partners.apisetu.gov.in", "apisetu.gov.in", "sandbox.api-setu.in"],
        base_url="https://sandbox.api-setu.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes=(
            "Official MeitY API gateway with partner onboarding & sandbox framework. Requires "
            "organizational registration, authorization letters, and API credentials."
        ),
    ),
    ProviderCatalogSeed(
        provider_key="entity_locker",
        display_name="EntityLocker / DigiLocker (MeitY)",
        category="document_wallet",
        official_portal_url="https://digilocker.gov.in",
        discovery_classification="ACCESS_PENDING",
        integration_mode="oauth_consent",
        auth_type="oauth2_client_credentials",
        secret_ref_name="ENV:EXT_API_SETU_CLIENT_SECRET",
        allowed_hosts=["digilocker.gov.in", "apisetu.gov.in"],
        base_url="https://digilocker.gov.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes=(
            "Consent-gated institutional document wallet integrated through API Setu Requester onboarding. "
            "Requires explicit organization OAuth consent per sync."
        ),
    ),
    ProviderCatalogSeed(
        provider_key="data_gov_in",
        display_name="Open Government Data Platform (data.gov.in)",
        category="open_data",
        official_portal_url="https://data.gov.in",
        discovery_classification="API_KEY_REQUIRED",
        integration_mode="read_only_api",
        auth_type="api_key",
        secret_ref_name="ENV:EXT_DATA_GOV_API_KEY",
        allowed_hosts=["api.data.gov.in", "data.gov.in"],
        base_url="https://api.data.gov.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes=(
            "Official OGD REST endpoint (`GET /resource/{resource_id}?api-key=...&format=json`). "
            "Optional contextual aggregate datasets only after key & license review."
        ),
    ),
    ProviderCatalogSeed(
        provider_key="mca21",
        display_name="MCA21 Corporate & Section-8 Registry",
        category="government_registry",
        official_portal_url="https://www.mca.gov.in",
        discovery_classification="NO_PUBLIC_API",
        integration_mode="manual_reference",
        auth_type="none",
        secret_ref_name=None,
        allowed_hosts=["www.mca.gov.in", "mca.gov.in"],
        base_url="https://www.mca.gov.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes="Official MCA portal for Section-8 company master data; manual CIN observation in MVP.",
    ),
    ProviderCatalogSeed(
        provider_key="gstn_gsp",
        display_name="GSTN Developer & GSP Ecosystem",
        category="government_registry",
        official_portal_url="https://developer.gst.gov.in",
        discovery_classification="GOVERNMENT_APPROVAL_REQUIRED",
        integration_mode="read_only_api",
        auth_type="oauth2_client_credentials",
        secret_ref_name=None,
        allowed_hosts=["developer.gst.gov.in", "www.gst.gov.in"],
        base_url="https://developer.gst.gov.in",
        is_enabled=False,
        allow_in_production=False,
        is_synthetic=False,
        decision_ref="D-16",
        notes="Requires GSP/ASP licensing and taxpayer consent onboarding.",
    ),
    ProviderCatalogSeed(
        provider_key="synthetic_gov_sandbox",
        display_name="Synthetic Integration Contract Sandbox (NON-PRODUCTION)",
        category="synthetic_test",
        official_portal_url="http://127.0.0.1",
        discovery_classification="SYNTHETIC_CONTRACT_ONLY",
        integration_mode="synthetic_mock",
        auth_type="hmac_webhook",
        secret_ref_name=None,
        allowed_hosts=["127.0.0.1", "localhost"],
        base_url=None,
        is_enabled=True,
        allow_in_production=False,
        is_synthetic=True,
        decision_ref="D-16",
        notes=(
            "Explicitly synthetic contract adapter for local/CI verification of schema parsing, retries, "
            "circuit breakers, GrantTrace financial comparison, and signed webhooks. Prohibited in production."
        ),
    ),
]


async def ensure_default_provider_catalog(db: AsyncSession) -> list[IntegrationProvider]:
    """Idempotently seed official discovery catalog without overwriting admin updates."""
    existing_rows = list(
        (await db.execute(select(IntegrationProvider))).scalars().all()
    )
    by_key = {row.provider_key: row for row in existing_rows}
    now = datetime.now(UTC)
    created_any = False

    for item in DEFAULT_PROVIDER_CATALOG:
        if item.provider_key not in by_key:
            row = IntegrationProvider(
                id=uuid.uuid4(),
                provider_key=item.provider_key,
                display_name=item.display_name,
                category=item.category,
                official_portal_url=item.official_portal_url,
                discovery_classification=item.discovery_classification,
                integration_mode=item.integration_mode,
                auth_type=item.auth_type,
                secret_ref_name=item.secret_ref_name,
                allowed_hosts=item.allowed_hosts,
                base_url=item.base_url,
                is_enabled=item.is_enabled,
                allow_in_production=item.allow_in_production,
                is_synthetic=item.is_synthetic,
                timeout_ms=item.timeout_ms,
                max_retries=item.max_retries,
                rate_limit_per_min=item.rate_limit_per_min,
                terms_approved=item.terms_approved,
                privacy_approved=item.privacy_approved,
                decision_ref=item.decision_ref,
                circuit_state="closed",
                consecutive_failures=0,
                notes=item.notes,
                created_at=now,
                updated_at=now,
            )
            db.add(row)
            by_key[item.provider_key] = row
            created_any = True

    if created_any:
        await db.flush()

    return sorted(by_key.values(), key=lambda p: p.provider_key)
