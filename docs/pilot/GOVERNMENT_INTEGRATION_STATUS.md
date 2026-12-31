# TrustSetu360 × JANVISHWAS — Government & External Integration Status (Step 08)

**Date:** 2026-12-29  
**Policy:** Zero fabricated government APIs or bypassed CAPTCHAs. Every status below reflects verified repository configuration and live Step 08 Admin Integrations UI (`docs/evidence/step08/screenshots/j08_admin_integrations.png`).

## 1. Standardized Step 08 Status Taxonomy

Implemented in [`apps/web/src/pages/admin/AdminIntegrationsPage.tsx`](../../apps/web/src/pages/admin/AdminIntegrationsPage.tsx):
`CONNECTED`, `AVAILABLE`, `API_KEY_REQUIRED`, `APPROVAL_REQUIRED`, `MANUAL_IMPORT_ONLY`, `UNAVAILABLE`, `ERROR`.

*(Visual QA catch resolved in Step 08: updated `mapDataSourceStatus()` so `PUBLIC_DATA_AVAILABLE` maps cleanly to **`AVAILABLE`** instead of `UNAVAILABLE`, and `NO_PUBLIC_API` / `ACCESS_PENDING` / `GOVERNMENT_APPROVAL_REQUIRED` map accurately to `MANUAL_IMPORT_ONLY` / `APPROVAL_REQUIRED`.)*

## 2. Connector & Data Source Matrix

| Source / Provider | Standardized Status | Underlying Classification / Auth | Credential Placeholder | Notes |
|---|---|---|---|---|
| **World Bank Open Data (India)** | `AVAILABLE` | `PUBLIC_DATA_AVAILABLE` (CC BY 4.0, no key) | None | Live sync supported via Admin UI (`350` source records staged/committed) |
| **IATI Open Activity Feeds (India XML)** | `AVAILABLE` | `PUBLIC_DATA_AVAILABLE` (open XML, no key) | None | `500` records ingested with mapping `v2.0.0` |
| **IATI Datastore API v3** | `API_KEY_REQUIRED` | `API_KEY_REQUIRED` | `EXT_IATI_SUBSCRIPTION_KEY` (wired in `config.py` + `.env.example`) | Official subscription key required |
| **UN SDG API (India M49 356)** | `AVAILABLE` | `PUBLIC_DATA_AVAILABLE` (open JSON API) | None | `196/200` committed batch recorded |
| **Open Government Data (data.gov.in)** | `API_KEY_REQUIRED` | `API_KEY_REQUIRED` | `EXT_DATA_GOV_API_KEY` | Official API key required |
| **API Setu Partner Gateway (MeitY)** | `API_KEY_REQUIRED` / `APPROVAL_REQUIRED` | `ACCESS_PENDING` | `EXT_API_SETU_CLIENT_SECRET` | Partner onboarding & OAuth2 credentials required |
| **EntityLocker / DigiLocker (MeitY)** | `API_KEY_REQUIRED` / `APPROVAL_REQUIRED` | `ACCESS_PENDING` | `EXT_API_SETU_CLIENT_SECRET` | Consent-gated OAuth required |
| **NGO DARPAN (NITI Aayog)** | `MANUAL_IMPORT_ONLY` | `NO_PUBLIC_API` | None | Manual verified CSV/XLSX/observation only (no scraping) |
| **FCRA Online (MHA)** | `MANUAL_IMPORT_ONLY` | `NO_PUBLIC_API` | None | No public REST API; manual observation only |
| **MCA21 / MCA CSR Data** | `MANUAL_IMPORT_ONLY` | `NO_PUBLIC_API` / `CAPTCHA_PROTECTED` | None | Never bypassed; manual/file import only |
| **e-Anudaan (DoSJE)** | `MANUAL_IMPORT_ONLY` | `NO_PUBLIC_API` | None | Authenticated portal only |
| **PFMS (CGA / NIC)** | `APPROVAL_REQUIRED` | `GOVERNMENT_APPROVAL_REQUIRED` | Departmental mTLS | Requires formal MoU & whitelist |
| **Ministry of Tribal Affairs NGO Portal** | `UNAVAILABLE` | Restricted / external timeout | None | Manual import fallback |
| **Synthetic Integration Sandbox** | `CONNECTED` *(non-prod only)* | `SYNTHETIC_CONTRACT_ONLY` | Local HMAC | Strictly prohibited in production |

## 3. Secret Hygiene

- Added `EXT_IATI_SUBSCRIPTION_KEY: str = ""` to [`services/api/src/trustsetu/core/config.py`](../../services/api/src/trustsetu/core/config.py) matching `.env.example`.
- `scripts/security_check.py`: **`7/7 PASS` (`866` files scanned, `0` secrets exposed)**.
