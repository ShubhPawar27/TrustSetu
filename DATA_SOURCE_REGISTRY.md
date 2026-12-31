# Data Source Registry (`data_sources`) — TrustSetu360 × JANVISHWAS

Maintained in PostgreSQL table `data_sources` (migration `0018`), seeded by [`sources_registry.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/sources_registry.py), and served via `GET /api/v1/data-sources`.

| `source_key` | Display Name | Category | Data Origin | Status | Auth Requirement | Supported Formats |
|---|---|---|---|---|---|---|
| `world_bank_india` | World Bank Projects & Operations (India) | `international_development` | `INTERNATIONAL_PUBLIC` | `PUBLIC_API_ACCESSIBLE` | None (`CC BY 4.0`) | `rest_api`, `json` |
| `iati_public_xml` | IATI India Activity & Financial Feed (UNICEF / Open Publishers) | `international_development` | `INTERNATIONAL_PUBLIC` | `PUBLIC_API_ACCESSIBLE` | None (`CC BY 4.0`) | `xml`, `iati` |
| `un_sdg_india` | UN SDG Indicators API (India M49=356) | `statistical_indicator` | `OFFICIAL_PUBLIC` | `PUBLIC_API_ACCESSIBLE` | None (`UN Open Data`) | `rest_api`, `json` |
| `iati_registry` | IATI Registry Open Dataset Catalog (CKAN) | `international_development` | `INTERNATIONAL_PUBLIC` | `PUBLIC_API_ACCESSIBLE` | None | `rest_api`, `json`, `xml` |
| `ogd_india_catalog` | Open Government Data (data.gov.in) Catalog | `indian_government_catalog` | `OFFICIAL_PUBLIC` | `PUBLIC_API_ACCESSIBLE` | Catalog open; Data API key for resource queries | `rest_api`, `json` |
| `ogd_india_downloads` | Open Government Data (data.gov.in) File Downloads | `indian_government_catalog` | `OFFICIAL_PUBLIC` | `CAPTCHA_PROTECTED` | HTTP 403 / CAPTCHA for headless downloads; Manual import supported | `csv`, `xlsx`, `json` |
| `ngo_darpan` | NITI Aayog NGO DARPAN | `indian_ngo_registry` | `AUTHORIZED_GOVERNMENT` | `APPROVAL_REQUIRED` | Departmental onboarding / portal login | `csv`, `xlsx`, `manual` |
| `mca_csr_portal` | Ministry of Corporate Affairs (MCA) CSR Data | `corporate_csr` | `OFFICIAL_PUBLIC` | `CAPTCHA_PROTECTED` | Human CAPTCHA on portal; Manual export import supported | `csv`, `xlsx` |
| `pfms_gov` | Public Financial Management System (PFMS) | `indian_government_finance` | `AUTHORIZED_GOVERNMENT` | `APPROVAL_REQUIRED` | D-16 departmental integration & allowlisted IP | `rest_api`, `json` |
| `fcra_online` | MHA FCRA Online Services | `fcra_compliance` | `AUTHORIZED_GOVERNMENT` | `APPROVAL_REQUIRED` | Portal login & D-16 authorization | `pdf`, `csv`, `manual` |
| `eanudaan_dosje` | Ministry of Social Justice e-Anudaan | `indian_government_grant` | `AUTHORIZED_GOVERNMENT` | `AUTH_REQUIRED` | Institutional portal credentials | `pdf`, `csv`, `manual` |
| `api_setu` | NeGD / MeitY API Setu Partner Gateway | `government_api_gateway` | `AUTHORIZED_GOVERNMENT` | `APPROVAL_REQUIRED` | Registered partner OAuth credentials | `rest_api`, `json` |
