# GOVERNMENT_ONBOARDING_PACK.md — Institutional Integration Onboarding Pack

**Project:** TrustSetu360 × JANVISHWAS  
**Version:** 1.0  
**Date:** 2026-12-02

## 1. Required Decision & Legal Prerequisites

Before enabling any live external connector in `production`:

1. **Product Owner Decision `D-16`:** Confirm scope of approved government/partner integrations in `docs/PRD.md §25` and `docs/DECISIONS.md`.
2. **Institutional MoU / Terms Acceptance:** Verify permitted use, caching restrictions, rate caps, and attribution rules (`terms_approved=true` in `integration_providers`).
3. **DPDP Privacy Sign-Off:** Complete data minimization review and record NGO consent basis (`privacy_approved=true`).
4. **Security & STQC Readiness:** Maintain HTTPS TLS `verify=True`, host allowlists (`allowed_hosts`), VAPT / Safe-to-Host evidence, and secret manager bindings (`ENV:<KEY>`).

## 2. Channel-Specific Onboarding Steps

### A. API Setu & EntityLocker (MeitY)
1. Register institutional partner profile at `https://partners.apisetu.gov.in` via MeriPehchaan / organization KYC.
2. Submit organizational authorization letter and citizen-transparency / NGO compliance use case.
3. Obtain Sandbox client credentials (`https://sandbox.api-setu.in`) first, verify schemas against `services/api/src/trustsetu/modules/integrations/contracts/base.py`.
4. Provision runtime client secret only into environment/secret store (`EXT_API_SETU_CLIENT_SECRET`), never in Git or database tables.
5. Keep OAuth user consent mandatory (`integration_mode = "oauth_consent"`) for EntityLocker document pulls.

### B. Open Government Data Platform (`data.gov.in`)
1. Register developer account at `https://data.gov.in` and verify terms for aggregate scheme/grant CSV/JSON datasets.
2. Bind issued API key via `ENV:EXT_DATA_GOV_API_KEY` (masked in all DB logs via `mask_url_credentials`).

### C. PFMS / Ministry Grant Portals (`pfms.nic.in`, `e-anudaan.gov.in`)
1. Coordinate departmental authorization via `helpdesk-pfms@gov.in` or ministry nodal officers if authorized machine-to-machine or bulk EAT data exchange is sanctioned for pilot NGOs.
2. Until institutional onboarding is executed, pilot NGOs continue uploading authorized grant sanctions and PFMS/e-Anudaan utilization statements into private MinIO storage with timestamped `SourceRecord` metadata.

## 3. Operational Cutover Runbook Checklist

- [ ] `APP_ENV=production` verified -> `SYNTHETIC_BLOCKED_IN_PRODUCTION` enforced automatically (`synthetic_gov_sandbox` disabled).
- [ ] Secrets provisioned cleanly via host secret manager (`EXT_API_SETU_CLIENT_SECRET`, `EXT_DATA_GOV_API_KEY`, `INTEGRATION_WEBHOOK_SIGNING_SECRET`, SMTP relay secrets).
- [ ] `EXTERNAL_INTEGRATIONS_ENABLED=true` enabled only after `D-16` approval.
- [ ] Per-provider `allowed_hosts`, `timeout_ms`, `max_retries`, `rate_limit_per_min` reviewed.
- [ ] Prometheus metrics scrape configured on `/api/v1/admin/integrations/metrics` (`PLATFORM_ADMIN` scoped token / private monitoring network).
