# TrustSetu360 × JANVISHWAS — STEP 08 Readiness Assessment

**Date:** 2026-12-28 (finalized 2026-12-29)  
**Verdict:** **`GO`** for local development & isolated staging blueprint · **`NO-GO`** for production launch, production AI enablement, and live government API integrations.

## 1. Readiness Matrix

| Tier | Status | Key Gate Evidence / Blockers |
|---|---|---|
| **Local AI/ML Research & Full-Stack QA** | **GO** | `124/124` ML tests (`ML_PYTEST=0`), `security_check.py 7/7` (`854` files), Step 07 ProofExtract (`Exp C CER 0.0991`), AskJANVISHWAS (`hi/mr R@1 1.000` corrected labels, `6/6` union probes), AnomalyLab `exp_15_7_002` (`legit_fpr 0.042` hybrid), Step 06B Playwright `11/11` |
| **India-Region Staging Deployment (Step 08)** | **CONDITIONAL GO** | Requires `D-22` host selection, TLS/WAF/KMS, ClamAV sidecar (`MALWARE_SCAN_POLICY=clamav_required`), `COVERAGE_CORE=sysmon` full backend report, staging load test, and `README.md` refresh |
| **Production AI Enablement** | **NO-GO** | Requires `D-17`–`D-21` approvals + real consented NGO invoice/scan & anomaly evaluations |
| **Live Government API Integration** | **NO-GO** | Requires `PRD-D-16` approval, institutional MoUs, and partner API keys |

## 2. Recommended Step 08 Scope

1. Provision approved India-region staging environment (`D-22`) with PostgreSQL `16`, private S3/KMS, TLS, WAF, and ClamAV sidecar (`infrastructure/clamav/docker-compose.clamav.yml`).
2. Run full backend coverage report under `COVERAGE_CORE=sysmon` and staging load benchmarks.
3. Update root `README.md` to reflect Alembic `0020`, OpenAPI `131` paths / `160` operations, Playwright E2E, and Step 07 ML improvements.
4. Collect consented pilot NGO evaluation documents to measure real-world OCR (incl. Hindi/Marathi Devanagari scans) and real-world AnomalyLab FPR before requesting `D-17`–`D-21` sign-offs.
