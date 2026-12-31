# GOVERNMENT_API_DISCOVERY_REPORT.md — TrustSetu360 × JANVISHWAS

**Phase:** 16 — Government & Third-Party API Integration Discovery  
**Date:** 2026-12-02  
**Authority Policy:** `docs/PRD.md §14`, `docs/PRD.md §25 (D-16 Pending)`, `AGENTS.md §8`

## 1. Purpose and Verification Standard

This report documents live official-portal research conducted on 2026-12-02 across Government of India domains (`apisetu.gov.in`, `ngodarpan.gov.in`, `fcraonline.gov.in`, `fcraonline.nic.in`, `pfms.nic.in`, `e-anudaan.gov.in`, `digilocker.gov.in`, `data.gov.in`, `www.mca.gov.in`, `developer.gst.gov.in`, `meity.gov.in`). Zero unauthorized scraping, undocumented endpoint probing, CAPTCHA bypass, or fabricated credentials were performed.

## 2. Official Provider Discovery Matrix

| Provider Key | Official System / Portal | Discovery Classification | Public REST API Status | Onboarding / Access Requirements | MVP / Phase 16 Runtime Mode |
|---|---|---|---|---|---|
| `ngo_darpan` | **NGO DARPAN (NITI Aayog / NIC)** (`https://ngodarpan.gov.in`) | `NO_PUBLIC_API` | No open self-service public REST API | Manual Darpan Unique ID lookup on web portal; direct backend integrations restricted to government channels | Fail-closed (`403 INTEGRATION_NO_PUBLIC_API`); manual `SourceRecord` + advisory format validation (`STATE/YYYY/NNNNNN`) |
| `fcra_online` | **FCRA Online Services (MHA / NIC)** (`https://fcraonline.gov.in`, `https://fcraonline.nic.in`) | `NO_PUBLIC_API` | No public REST/SOAP API; web dashboards and application tracking only | MHA portal interface with MFA/e-Sign; backend validations internal to NIC | Fail-closed (`403 INTEGRATION_NO_PUBLIC_API`); manual timestamped observation respecting `BR-07` |
| `pfms` | **PFMS (CGA / NIC)** (`https://pfms.nic.in`) | `GOVERNMENT_APPROVAL_REQUIRED` | No public self-service REST API | Departmental EAT module workflow or authorized institutional onboarding (`helpdesk-pfms@gov.in`) | Fail-closed (`403 INTEGRATION_GOVERNMENT_APPROVAL_REQUIRED`) |
| `e_anudaan` | **e-Anudaan Ministry Portals** (`https://e-anudaan.gov.in`) | `NO_PUBLIC_API` | No public external API documentation | Web portal using NGO Darpan ID; internal backend links to PFMS | Fail-closed (`403 INTEGRATION_NO_PUBLIC_API`); manual grant sanction / report evidence |
| `api_setu` | **API Setu Partner Gateway (MeitY)** (`https://partners.apisetu.gov.in`, `https://sandbox.api-setu.in`) | `ACCESS_PENDING` | Partner & sandbox gateway available for approved organizations | Partner registration (`partners.apisetu.gov.in`), institutional use-case review, authorization letters, OAuth client credentials | Fail-closed (`403 INTEGRATION_ACCESS_PENDING`) |
| `entity_locker` | **EntityLocker / DigiLocker (MeitY)** (`https://digilocker.gov.in`) | `ACCESS_PENDING` | Consent-based Requester/Issuer flows via API Setu onboarding | Requester onboarding + explicit organization OAuth consent per sync | Fail-closed (`403 INTEGRATION_ACCESS_PENDING`) + DB consent gate |
| `data_gov_in` | **Open Government Data Platform** (`https://data.gov.in`, `https://api.data.gov.in`) | `API_KEY_REQUIRED` | Public OGD REST endpoint (`GET /resource/{resource_id}?api-key=...&format=json`) | Registered developer API key (32-char hex), dataset license review, bounded query usage | Fail-closed until `EXT_DATA_GOV_API_KEY` + terms/privacy approved |
| `mca21` | **MCA21 Corporate & Section-8 Portal** (`https://www.mca.gov.in`) | `NO_PUBLIC_API` | Web filings portal; no unauthenticated public developer REST API | Authorized data service onboarding | Fail-closed; manual 21-char CIN reference observation |
| `gstn_gsp` | **GSTN / GSP Ecosystem** (`https://developer.gst.gov.in`) | `GOVERNMENT_APPROVAL_REQUIRED` | Licensed GSP/ASP ecosystem | GSP licensing / ASP partnership + taxpayer consent | Fail-closed (`403 INTEGRATION_GOVERNMENT_APPROVAL_REQUIRED`) |
| `synthetic_gov_sandbox` | **Synthetic Contract Sandbox (NON-PRODUCTION)** (`http://127.0.0.1`) | `SYNTHETIC_CONTRACT_ONLY` | Local test/CI contract HTTP server + offline deterministic fixture | Development/Testing only; strictly prohibited when `APP_ENV=production` | Enabled in non-production for contract, circuit-breaker & E2E verification |

## 3. Architectural Conclusions

1. **Manual Provenance Remains Authoritative MVP Path (`PRD §14.1`):** Because no open real-time public REST APIs exist for NGO DARPAN, FCRA Online, PFMS, or e-Anudaan without institutional MoUs and `D-16` approval, TrustSetu360 keeps full functionality without external APIs while hardening manual verification workflows (`NGO_SUBMITTED`, `EXTERNAL_SOURCE_OBSERVED`, `REVIEWED_FOR_CONSISTENCY`).
2. **Fail-Closed Policy Enforcement:** Even if an operator attempts to toggle `is_enabled=true` on a government provider, `admin_update_provider` and `evaluate_provider_execution` block execution unless `EXTERNAL_INTEGRATIONS_ENABLED=true`, `terms_approved=true`, `privacy_approved=true`, and provider discovery classification permits runtime execution.
