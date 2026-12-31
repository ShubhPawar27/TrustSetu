# TrustSetu360 × JANVISHWAS — External API Readiness (Step 06B)

**Date:** 2026-12-28  
**Governance Gate:** PRD `D-16` (`Pending`), `EXTERNAL_INTEGRATIONS_ENABLED=false` (default).

| Provider | Category | Official URL | Technical Status | Auth / Prerequisite | Live Calls Performed | Readiness |
|---|---|---|---|---|---|---|
| **World Bank Open Data** | International Open | `https://search.worldbank.org/api/v2/projects` | Connector implemented + unit tested + `350` `source_records` in `trustsetu` | None (CC BY 4.0) | Previously ingested `2026-12-04`; not re-fetched in 06B | **VERIFIED** (offline/mocked + stored records) |
| **IATI Open XML Feeds** | International Open | `https://open.unicef.org/sites/transparency/files/countrydata/iatiActivity_India.xml` | Parser + `mapping_version 2.0.0` + `500` `source_records` + `809` adjustments | None (Open XML) | Previously ingested `2026-12-04`; not re-fetched in 06B | **VERIFIED** (stored records + versioned adjustments) |
| **UN SDG API** | International Open | `https://unstats.un.org/sdgs/UNSDGAPIV5/` | Connector implemented + mocked unit test | None (UN Open Data) | `0` rows in `external_source_observations` | **PARTIALLY_VERIFIED** |
| **IATI Datastore v3** | International Open | `https://docs.datastore.iatistandard.org/en/latest/` | Registered | `EXT_IATI_SUBSCRIPTION_KEY` | None | **BLOCKED** (API key required) |
| **OGD Platform India (`data.gov.in`)** | Indian Gov Open | `https://data.gov.in/` | Catalog connector mocked unit test | `EXT_DATA_GOV_API_KEY`; bulk downloads CAPTCHA/WAF gated | None | **BLOCKED** (API key / manual download) |
| **NGO DARPAN** | Indian Gov | `https://ngodarpan.gov.in/` | `NO_PUBLIC_API` — manual/CSV workflow | Portal export only (zero scraping) | `1` CWAI manual record | **BLOCKED** (`NO_PUBLIC_API`) |
| **FCRA Online, e-Anudaan, MCA CSR, MoTA** | Indian Gov | Official portals | `NO_PUBLIC_API` — manual/CSV workflow | Portal export only (zero scraping) | None | **BLOCKED** (`NO_PUBLIC_API`) |
| **PFMS, API Setu, EntityLocker, GSTN** | Indian Gov Restricted | Official gateways | Registry + fail-closed policy + synthetic sandbox tested | Institutional MoU + `D-16` approval + partner keys | None | **BLOCKED** (Govt approval pending) |
