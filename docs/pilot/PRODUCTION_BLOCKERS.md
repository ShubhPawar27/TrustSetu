# TrustSetu360 × JANVISHWAS — Production Blockers (Step 06B)

**Date:** 2026-12-28  
**Production Release Verdict:** **`NO-GO`** (Local Development & Isolated QA: **`GO`**)

## 1. Mandatory External & Governance Blockers

1. **Governance Decisions `D-01`–`D-22` Pending** (incl. `D-16` & `D-05` ID collisions between `PRD.md` and `DECISIONS.md`).
2. **Production AI Prohibited (`D-17`–`D-21`):** `AI_PROVIDER="disabled"`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`.
3. **Live Government API Integration Blocked (`D-16`):** No MoUs, API Setu partner credentials, PFMS exchange approval, or `EXT_DATA_GOV_API_KEY` / `EXT_IATI_SUBSCRIPTION_KEY` configured.
4. **Hosting & Security Infrastructure (`D-08`, `D-09`, `D-22`):** No approved production host/TLS/WAF, no active ClamAV daemon (`MALWARE_SCAN_POLICY=disabled` in local dev -> files marked `not_scanned`), managed S3/KMS not provisioned.
5. **Independent Model Evaluation on Consented Real Data:** ProofExtract OCR (`vendor_name_cer=0.472`, `p50=11.9s`), AskJANVISHWAS Hindi retrieval (`recall@1=0.1667`), and AnomalyLab (`legitimate_unusual fpr=0.40`) require real-data validation before any operational reliance.

## 2. Non-Blocking Engineering Polish Items (Recommended for Step 07)

1. Capture full backend pytest coverage under `COVERAGE_CORE=sysmon` so Python 3.13 async coroutine coverage is reported accurately (vs `61%` default C tracer).
2. Optional Ruff `E501` line-length formatting sweep (`1,366` of `1,527` remaining warnings).
3. Update root `README.md` to reflect Alembic `0020`, OpenAPI `131` paths / `160` operations, and Playwright E2E runner instructions.
4. Run external SAST / dependency CVE audit / multi-worker load benchmarks on staging host once `D-22` is selected.
5. Resolve `D-05` / `D-16` specification numbering conflicts before owner sign-off.
