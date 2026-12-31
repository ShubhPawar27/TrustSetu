# TrustSetu360 × JANVISHWAS — ClamAV & Privileged-Role MFA Readiness (Step 12)

**Date:** 2026-12-30

## 1. ClamAV Malware Scanning — `PARTIALLY_VERIFIED` (`BLOCKED_EXTERNAL` for Live Daemon)

| Layer | Status | Evidence |
|---|---|---|
| Upload & universal ingestion scan hook (`PDF/JPG/PNG/CSV/XLSX/XML/JSON`) | **`VERIFIED`** | `run_malware_scan(raw_bytes)` wired in `ingestion/router.py` before parsing (`Step 11`) |
| ProofExtract pre-inference scan gate | **`VERIFIED`** | Blocks `not_scanned` under `MALWARE_SCAN_POLICY=clamav_required` (`proofextract/service.py`) |
| Fail-closed behavior (`503` unreachable, `422` `FOUND`, `OK -> clean`) | **`VERIFIED`** | `test_step09_financial_integrity.py`, `test_step11_security_hardening.py` |
| Pinned Compose blueprint (`clamav/clamav:1.4`, `mem_limit: 1600m`, `127.0.0.1:3310`, `no-new-privileges`) | **`VERIFIED`** | `CLAM_CFG=0`, `STG_CFG_WITH_PLACEHOLDER=0` |
| Live ClamAV daemon container | **`BLOCKED_EXTERNAL`** | Host has `0.73 GB` free physical RAM (`7.75 GB` total); `clamd` requires `~1.2–1.6 GB` RAM (`>= 4 GB` free RAM recommended on staging host, `D-22`). Windows Defender left untouched. |

## 2. Privileged-Role MFA (TOTP / WebAuthn) — `NOT_IMPLEMENTED`

- **Current state:** Admin, Reviewer, and Moderator accounts use password hashing, session cookies, CSRF tokens, brute-force lockout, and rate limiting. TOTP / WebAuthn second-factor enrollment and enforcement are **not yet implemented** (`SB-04`).
- **Pre-production gate:** Implement optional/mandatory TOTP MFA (with recovery codes and encrypted secret storage) for `admin`, `reviewer`, and `moderator` roles before production launch or external pilot with real NGO financial evidence.
