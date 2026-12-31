# TrustSetu360 × JANVISHWAS — ClamAV Malware Scanning Verification (Step 11)

**Date:** 2026-12-30 | **Status:** **`PARTIALLY_VERIFIED`** *(Code & Compose blueprint **`VERIFIED`**; live ClamAV daemon **`BLOCKED_EXTERNAL`** due to `0.83 GB` free host RAM)*

## 1. Host Resource Check (Smart Safety Decision)

- Disk free on `D:`: **`270.97 GB`** (`290,952,749,056` bytes)
- Physical RAM free: **`0.80 GB`** (`834,352 KB` of `8,125,220 KB` total)
- Because `clamd` loads `~1.2–1.6 GB` of virus signatures into RAM, starting a live ClamAV container on this laptop risks OOM-killing Docker Desktop / PostgreSQL / live dev servers. Windows Defender and OS security controls were left untouched.

## 2. Hardening Completed in Step 11

- **Pinned Loopback Compose Blueprint (`CLAM_CFG=0`):** [`infrastructure/clamav/docker-compose.clamav.yml`](../../infrastructure/clamav/docker-compose.clamav.yml) pinned `clamav/clamav:1.4`, `mem_limit: 1600m`, `no-new-privileges:true`, `127.0.0.1:3310:3310` loopback only, persistent `clamav_db` volume, `clamdcheck.sh` healthcheck (`start_period: 120s`).
- **Required Staging Profile (`STG_CFG=0`):** [`infrastructure/staging/docker-compose.staging.yml`](../../infrastructure/staging/docker-compose.staging.yml) enforces `MALWARE_SCAN_POLICY=clamav_required` on internal-only network.
- **Full Upload & AI Coverage:**
  - Documents (`PDF/JPG/PNG`) & CSV imports already call `run_malware_scan()`.
  - **Step 11 NEW:** Universal Ingestion (`CSV/XLSX/XML/JSON`) now calls `run_malware_scan(raw_bytes)` before parsing ([`ingestion/router.py`](../../services/api/src/trustsetu/modules/ingestion/router.py)).
  - **Step 11 NEW:** ProofExtract blocks `not_scanned` versions whenever `MALWARE_SCAN_POLICY=clamav_required` ([`proofextract/service.py`](../../services/api/src/trustsetu/modules/proofextract/service.py)).
- **Automated Fail-Closed Unit Proof:** Verified `disabled -> not_scanned`, unreachable daemon -> `503 DEPENDENCY_UNAVAILABLE`, `FOUND` (EICAR-style reply) -> `422 VALIDATION_ERROR`, `OK -> clean + timestamp` (`test_step09_financial_integrity.py`, `test_step11_security_hardening.py`).
