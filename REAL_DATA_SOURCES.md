# Real-World Data Sources — TrustSetu360 × JANVISHWAS

**Date:** 4 December 2026 · **Scope:** TrustSetu360 Core + Module 2 JANVISHWAS (excluding NYAYASETU)

## 1. Accessible Real-World Public Sources Verified & Integrated

Only verified, unauthenticated, open-licensed public sources were queried via HTTPS and committed into `environment_scope = 'real_world'`:

| Source Key | Publisher | Endpoint / Feed Verified | License | Auth Required | HTTP Result Observed | What Was Ingested (`real_world`) |
|---|---|---|---|---|---|---|
| `world_bank_india` | World Bank Group | `https://search.worldbank.org/api/v2/projects?countrycode_exact=IN&format=json` | CC BY 4.0 | None | `200 OK` (882 India projects total) | 350 India development projects, implementing partner entities, commitments & dates (`USD`) |
| `iati_public_xml` | UNICEF / International Aid Transparency Initiative | `https://open.unicef.org/sites/transparency/files/countrydata/iatiActivity_India.xml` (allowlisted redirect to `unicefdatasites.prod.acquia-sites.com`) | CC BY 4.0 / IATI 2.03 | None | `200 OK` (57.5 MB XML) | 500 India `<iati-activity>` grants/projects + 4,979 total real financial transactions (`1,898` receipts + `974` installments + `2,107` expenditures) |
| `un_sdg_india` | United Nations Statistics Division | `https://unstats.un.org/sdgs/UNSDGAPIV5/v1/sdg/Goal/Data?goal=...&areaCode=356` | UN Open Data | None | `200 OK` | Official India (M49=356) SDG Goal 1, 3, 4, 6 national baseline indicator series (`196` committed, `4` duplicates skipped) |
| `ogd_india_catalog` | Open Government Data (OGD) Platform India | `https://data.gov.in/backend/dmspublic/v1/resources` | GODL India | None for catalog metadata | `200 OK` | Live searchable catalog metadata for NGO/grant public datasets |
| `iati_registry` | IATI Registry (CKAN API) | `https://iatiregistry.org/api/3/action/package_search` | Open Publisher Licenses | None | `200 OK` (13,819 open packages) | Publisher & activity feed discovery catalog |

## 2. Portals Audited with Explicit Access / Legal / Technical Barriers (Never Bypassed)

| Portal | Observed Behaviour | Classification | Authorized Alternative |
|---|---|---|---|
| **NITI Aayog NGO DARPAN** (`ngodarpan.gov.in`) | Interactive web portal; no documented open bulk API without departmental onboarding | `APPROVAL_REQUIRED` / `MANUAL_IMPORT_AVAILABLE` | NGOs/admins upload exported DARPAN registration records via CSV, XLSX, JSON, or manual ingestion |
| **OGD India CSV File Downloads** (`data.gov.in/files/...`) | Homepage uses `captcha: true`; direct bulk file downloads return HTTP `403 Forbidden`; API key required for resource API | `CAPTCHA_PROTECTED` / `API_KEY_REQUIRED` | Live catalog discovery via `/api/v1/data-sources/ogd-catalog` + operator-downloaded open CSV/XLSX upload |
| **PFMS** (`pfms.nic.in`), **FCRA Online** (`fcraonline.nic.in`), **Tribal NGO Portal** (`ngo.tribal.gov.in`) | Unreachable / timeouts from external internet (`ECONNREFUSED` / timeout); formal government MoU & IP allowlist required | `TIMEOUT` / `AUTH_REQUIRED` | Remains strictly fail-closed until Decision D-16 partnership credentials exist |
| **e-Anudaan** (`eanudaan.dosje.gov.in`) | Authenticated login portal only; no anonymous REST API | `AUTH_REQUIRED` | NGO sanction letters & UC PDFs uploaded by NGO into private evidence storage |
| **MCA CSR Portal** (`mcacdm.nic.in/csr-data`) | CAPTCHA-protected public query portal | `CAPTCHA_PROTECTED` | Official CSR schedule spreadsheets uploaded manually via Ingestion Center |
| **API Setu** (`apisetu.gov.in`) | Partner registration & OAuth/client-credential onboarding required | `APPROVAL_REQUIRED` | Pre-registered provider adapter awaits organization client ID/secret & D-16 |

## 3. Provenance & Labeling Safeguard

International development activities (`world_bank_india`, `iati_public_xml`) are explicitly stored with `funding_category = 'international_development'`, `data_origin = 'INTERNATIONAL_PUBLIC'`, explicit ISO currency (`USD`), and `source_status = 'API_RETRIEVED'` or `'EXTERNAL_SOURCE_OBSERVED'`. They are **never** disguised as domestic Indian NGO statutory filings (`NGO_SUBMITTED`) or Indian Rupee operational ledger totals.
