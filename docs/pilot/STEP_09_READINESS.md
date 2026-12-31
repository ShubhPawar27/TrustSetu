# TrustSetu360 × JANVISHWAS — Step 09 Readiness Assessment

**Date:** 2026-12-29  
**Verdict:** **`GO`** for Step 09 (Staging Hardening, Real-World Pilot Data Onboarding & Pre-Release Review) · **`NO-GO`** for unapproved Production Launch, Production AI Enablement, or Live Government APIs.

## 1. Readiness Gates Met in Step 08

- Full backend regression: **`296/296` passed**, **`86%` true async coverage (`COVERAGE_CORE=sysmon`)**, **`0` `mypy` errors (`145` files)**.
- Full ML regression: **`124/124` passed**; live `verify-models.ps1`: **`4/4` PASS (`all_ok: true`)**.
- Frontend quality: **`tsc=0`, `eslint=0`, `vitest 18/18 (73/73)`, `vite build` `13.36s`**.
- Step 08 isolated Playwright E2E: **`7/7` passed** covering `J01`–`J17` (incl. live ProofExtract subprocess run) + **4 responsive viewports** (`375px`, `768px`, `1366px`, `1920px`).
- Security scan: **`7/7` passed** (`866` files scanned, `0` secrets).
- One-command PowerShell 5.1 stack lifecycle scripts (`start-local.ps1`, `stop-local.ps1`, `check-health.ps1`, `run-tests.ps1`, `verify-models.ps1`) implemented and verified live (`START_LOCAL=0`, `CHECK_HEALTH=0`).

## 2. Recommended Step 09 Priorities

1. **Governance Decisions (`D-01`–`D-22`, `PRD-D-05`, `PRD-D-16`):** Obtain formal owner sign-offs before enabling production AI or real NGO private data processing.
2. **India-Region Staging Provisioning (`D-22`):** PostgreSQL `16`, TLS, WAF, KMS/S3, and ClamAV sidecar (`MALWARE_SCAN_POLICY=clamav_required`).
3. **Data Cleanup Note:** Review and supersede (do not silently edit) the pre-existing seeded `Community Water Access Initiative` snapshot `v1` text discrepancy (`INR 240,000` vs `1,000,000 - 780,000`).
4. **Real Consented Pilot Evaluation:** Measure ProofExtract (EN/HI/MR scans) and AnomalyLab FPR on consented real documents once `D-17` is approved.
5. **Lint Debt Reduction:** Gradually address `ruff` baseline (`1,372` `E501` line-length advisories + `S608` review).
