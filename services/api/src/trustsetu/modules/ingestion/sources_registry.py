"""
Verified Real-World Indian & International Data Source Catalog (`data_sources`).

Every classification is backed by empirical endpoint/portal verification and never
fabricates private government API access or bypasses CAPTCHA/auth gates.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.models.ingestion import DataSource

DEFAULT_DATA_SOURCES: list[dict[str, object]] = [
    {
        "source_key": "world_bank_india",
        "display_name": "World Bank Open Data — India Projects & Indicators",
        "category": "international_open_data",
        "official_url": "https://search.worldbank.org/api/v2/projects?countrycode_exact=IN&format=json",
        "status": "PUBLIC_DATA_AVAILABLE",
        "license_name": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "auth_requirement": "None (Open Public API)",
        "data_origin": "INTERNATIONAL_PUBLIC",
        "supported_formats": ["rest_api", "json"],
        "rate_limit_notes": "Respectful pagination (<= 100 rows/page, >= 200ms interval).",
        "notes": "Live India development projects, implementing entities, USD commitments, and indicators. Clearly classified as international development data, never Indian govt grants.",
    },
    {
        "source_key": "un_sdg_india",
        "display_name": "UN Sustainable Development Goals API — India (M49 356)",
        "category": "international_open_data",
        "official_url": "https://unstats.un.org/sdgs/UNSDGAPIV5/v1/sdg/Goal/Data?areaCode=356",
        "status": "PUBLIC_DATA_AVAILABLE",
        "license_name": "UN Open Data Terms",
        "auth_requirement": "None (Open Public JSON API)",
        "data_origin": "INTERNATIONAL_PUBLIC",
        "supported_formats": ["rest_api", "json"],
        "rate_limit_notes": "Paginated indicator series queries.",
        "notes": "Official UNSD SDG indicator time-series for India (areaCode=356).",
    },
    {
        "source_key": "iati_public_xml",
        "display_name": "IATI Open Activity Feeds (India-Filtered, e.g. UNICEF India)",
        "category": "international_open_data",
        "official_url": "https://open.unicef.org/sites/transparency/files/countrydata/iatiActivity_India.xml",
        "status": "PUBLIC_DATA_AVAILABLE",
        "license_name": "IATI Open Data / Publisher License",
        "auth_requirement": "None (Open IATI 2.03 XML + Registry CKAN)",
        "data_origin": "INTERNATIONAL_PUBLIC",
        "supported_formats": ["rest_api", "xml"],
        "rate_limit_notes": "Streaming XML parse with size & activity caps.",
        "notes": "Parses genuine IATI 2.03 XML activities filtered to recipient-country IN, including participating partner NGOs, budgets, and transactions.",
    },
    {
        "source_key": "iati_datastore",
        "display_name": "IATI Datastore API v3",
        "category": "international_open_data",
        "official_url": "https://docs.datastore.iatistandard.org/en/latest/",
        "status": "API_KEY_REQUIRED",
        "license_name": "IATI Open Standard",
        "auth_requirement": "Ocp-Apim-Subscription-Key (ENV:EXT_IATI_SUBSCRIPTION_KEY)",
        "data_origin": "INTERNATIONAL_PUBLIC",
        "supported_formats": ["rest_api", "json", "xml"],
        "rate_limit_notes": "Azure APIM subscription tier limits.",
        "notes": "Requires free IATI Developer Portal subscription key for live Datastore queries; XML upload remains available without key.",
    },
    {
        "source_key": "data_gov_in",
        "display_name": "Open Government Data (OGD) Platform India",
        "category": "indian_government",
        "official_url": "https://data.gov.in/",
        "status": "API_KEY_REQUIRED",
        "license_name": "Government Open Data License — India (GODL)",
        "auth_requirement": "API Key for api.data.gov.in (ENV:EXT_DATA_GOV_API_KEY); catalog API open; portal CSV downloads CAPTCHA/WAF gated",
        "data_origin": "OFFICIAL_PUBLIC",
        "supported_formats": ["csv", "json", "xlsx"],
        "rate_limit_notes": "API key rate limits apply; manual CSV/JSON upload supported for authorized user-downloaded OGD datasets.",
        "notes": "Catalog discovery via OGDP v2 works openly; bulk resource files return HTTP 403/CAPTCHA to bots and must be downloaded manually or fetched via api.data.gov.in with an approved key.",
    },
    {
        "source_key": "ngo_darpan",
        "display_name": "NGO DARPAN (NITI Aayog)",
        "category": "indian_government",
        "official_url": "https://ngodarpan.gov.in/",
        "status": "NO_PUBLIC_API",
        "license_name": "Government Portal Terms",
        "auth_requirement": "Portal session / no public unauthenticated REST API",
        "data_origin": "OFFICIAL_PUBLIC",
        "supported_formats": ["csv", "xlsx", "manual"],
        "rate_limit_notes": "Manual/authorized export upload only (no scraping).",
        "notes": "Supports authorized NGO DARPAN registration/profile verification via structured manual entry or exported CSV/XLSX import.",
    },
    {
        "source_key": "pfms",
        "display_name": "PFMS (Public Financial Management System, CGA/NIC)",
        "category": "indian_government",
        "official_url": "https://pfms.nic.in/",
        "status": "GOVERNMENT_APPROVAL_REQUIRED",
        "license_name": "CGA/NIC Restricted Institutional Exchange",
        "auth_requirement": "Departmental MOU & whitelisted mTLS",
        "data_origin": "AUTHORIZED_GOVERNMENT",
        "supported_formats": ["csv", "xlsx", "xml"],
        "rate_limit_notes": "Pending formal institutional onboarding.",
        "notes": "Not publicly connected; supports manual upload of NGO-authorized PFMS EAT sanction/release reports.",
    },
    {
        "source_key": "fcra_online",
        "display_name": "FCRA Online Services (Ministry of Home Affairs)",
        "category": "indian_government",
        "official_url": "https://fcraonline.nic.in/",
        "status": "NO_PUBLIC_API",
        "license_name": "MHA Portal Terms",
        "auth_requirement": "No public REST/SOAP API",
        "data_origin": "OFFICIAL_PUBLIC",
        "supported_formats": ["csv", "pdf", "manual"],
        "rate_limit_notes": "Manual reference & return upload only.",
        "notes": "FCRA registration/return references imported manually or via authorized PDF/CSV filings.",
    },
    {
        "source_key": "e_anudaan",
        "display_name": "e-Anudaan Grants Portal (DoSJE)",
        "category": "indian_government",
        "official_url": "https://eanudaan.dosje.gov.in/",
        "status": "NO_PUBLIC_API",
        "license_name": "DoSJE Portal Terms",
        "auth_requirement": "Authenticated agency/NGO portal login",
        "data_origin": "OFFICIAL_PUBLIC",
        "supported_formats": ["csv", "xlsx", "manual"],
        "rate_limit_notes": "Manual/exported grant statement import only.",
        "notes": "Portal login required; direct REST API unavailable.",
    },
    {
        "source_key": "mca_csr",
        "display_name": "MCA Corporate Data Management — CSR Data",
        "category": "indian_government",
        "official_url": "https://mcacdm.nic.in/csr-data",
        "status": "NO_PUBLIC_API",
        "license_name": "Ministry of Corporate Affairs Portal Terms",
        "auth_requirement": "CAPTCHA-protected web portal (never bypassed)",
        "data_origin": "OFFICIAL_PUBLIC",
        "supported_formats": ["csv", "xlsx", "json"],
        "rate_limit_notes": "User-downloaded CSR CSV/XLSX import supported cleanly.",
        "notes": "Portal enforces CAPTCHA (`captcha: true` observed). Users can export CSR tables manually from mcacdm.nic.in or OGD and ingest via CSV/XLSX.",
    },
    {
        "source_key": "tribal_ngo_grants",
        "display_name": "Ministry of Tribal Affairs NGO Grants Portal",
        "category": "indian_government",
        "official_url": "https://ngo.tribal.gov.in/",
        "status": "NO_PUBLIC_API",
        "license_name": "MoTA Portal Terms",
        "auth_requirement": "Restricted portal; timed out externally",
        "data_origin": "OFFICIAL_PUBLIC",
        "supported_formats": ["csv", "xlsx", "manual"],
        "rate_limit_notes": "Manual or authorized export upload only.",
        "notes": "Supports structured NGO grant-in-aid import from authorized spreadsheets.",
    },
    {
        "source_key": "api_setu",
        "display_name": "API Setu Partner Gateway (MeitY)",
        "category": "indian_government",
        "official_url": "https://apisetu.gov.in/",
        "status": "ACCESS_PENDING",
        "license_name": "MeitY NeGD Partner Agreement",
        "auth_requirement": "OAuth2 client credentials & partner registration",
        "data_origin": "AUTHORIZED_GOVERNMENT",
        "supported_formats": ["rest_api"],
        "rate_limit_notes": "Partner gateway quota pending onboarding.",
        "notes": "Institutional registration required before sandbox or live credential issuance.",
    },
]


async def ensure_default_data_sources(db: AsyncSession) -> list[DataSource]:
    """Idempotently seed/sync the verified data_sources catalog."""
    existing = {
        row.source_key: row
        for row in (await db.execute(select(DataSource))).scalars().all()
    }
    now = datetime.now(UTC)
    changed = False
    for item in DEFAULT_DATA_SOURCES:
        key = str(item["source_key"])
        if key not in existing:
            raw_formats = item["supported_formats"]
            fmts = [str(f) for f in raw_formats] if isinstance(raw_formats, (list, tuple)) else []
            row = DataSource(
                id=uuid.uuid4(),
                source_key=key,
                display_name=str(item["display_name"]),
                category=str(item["category"]),
                official_url=str(item["official_url"]),
                status=str(item["status"]),
                license_name=str(item["license_name"]),
                auth_requirement=str(item["auth_requirement"]),
                data_origin=str(item["data_origin"]),
                supported_formats=fmts,
                rate_limit_notes=str(item["rate_limit_notes"]),
                notes=str(item["notes"]),
                last_checked_at=now,
                created_at=now,
                updated_at=now,
            )
            db.add(row)
            existing[key] = row
            changed = True
    if changed:
        await db.flush()
    return sorted(existing.values(), key=lambda r: (r.category, r.display_name))
