# TrustSetu360 × JANVISHWAS — STEP 07 Readiness Assessment

**Updated:** 2026-12-28 (Post Step 06B)  
**Verdict:** **`GO`** for local development & isolated staging preparation · **`NO-GO`** for production AI activation and live government API integrations.

## 1. Readiness Summary

| Tier | Status | Evidence |
|---|---|---|
| **Local Development & Full-Stack Automated QA** | **GO** | `296/296` BE pytest, `124/124` ML pytest, `73/73` FE Vitest, **`11/11` Playwright authenticated Chrome E2E (`Journeys 01–12`)**, `tsc`/`eslint`/`vite build` `0`, `mypy 0/145`, `security_check.py 7/7` (`831` files), `verify_tenant_isolation.bat 8/8`, `verify_backend.bat --isolated-e2e 21/21`, primary `trustsetu` intact |
| **Staging Deployment Prep** | **CONDITIONAL GO** | Capture full `COVERAGE_CORE=sysmon` baseline, provision ClamAV (`D-09`), configure staging host/TLS (`D-22`), run load/backup drills, update root `README.md` |
| **Production AI Deployment** | **NO-GO** | Pending `D-17`–`D-22`; `AI_PROVIDER="disabled"`, `auto_retrain_enabled=false`, `auto_promote_enabled=false` |
| **Live Government API Integrations** | **NO-GO** | Pending `D-16`, institutional MoUs, and partner API keys |

## 2. Exact Instructions to Resolve External Dependencies

1. **Governance (`D-01`–`D-22`):** Product Owner resolves `D-05`/`D-16` ID collisions, signs off on `DECISIONS.md`, and documents legal/privacy retention (`D-12`, `D-17`).
2. **Open Data API Keys (`data_gov_in`, `iati_datastore`):** Register official developer keys and inject solely via secret manager env vars (`EXT_DATA_GOV_API_KEY`, `EXT_IATI_SUBSCRIPTION_KEY`) — never commit keys to Git.
3. **Restricted Gov Portals (`pfms`, `api_setu`, `entity_locker`):** Submit institutional onboarding agreements; keep adapters disabled until formal sandbox/prod credentials arrive.
4. **Malware Scanning (`D-09`):** Deploy ClamAV sidecar on staging/prod and switch `MALWARE_SCAN_POLICY=clamav_required`.
5. **AI Enablement (`D-18`–`D-21`):** Complete consented real-data evaluation for ProofExtract OCR, Hindi/Marathi AskJANVISHWAS retrieval, and AnomalyLab before enabling any optional provider or reviewer flag.
