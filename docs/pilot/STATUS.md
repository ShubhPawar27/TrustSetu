# TrustSetu360 × JANVISHWAS — Current Project Status

**Last Updated:** 2026-12-30  
**Current Stage:** **STEP 12 — COMPLETE** *(stopped before Step 13)*  
**Production Verdict:** **`NO-GO`** pending `D-01`–`D-22`, `PRD-D-05`, `PRD-D-16`, India-region staging (`D-22`), live ClamAV host (`>= 4 GB` free RAM), privileged-role MFA, external API keys/MoUs, and legal DPDP review.  
**Safety Flags:** `AI_PROVIDER=disabled`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`, `PROOFEXTRACT_ENABLED=false` (prod default), `NYAYASETU` excluded (`0` source matches).

## Pre-Pilot Release Artifact

- `releases/trustsetu360-pre-pilot-v0.1.0.zip` (**`18.45 MB`**, `1,213` files, `0` secrets, extraction & SHA-256 verified)
- SHA-256: `c395d248b36f9fa43ace48fa16df885e5f4a730e27dea679991157f3a16363c9`

## Local Services & Database

- Docker: `trustsetu360-db-1` (`healthy`, PG `16.16`, Alembic `0020`), `trustsetu360-minio-1` (`healthy`)
- Local launcher: `.\scripts\start-local.ps1` (frontend `http://localhost:5173`, backend `http://127.0.0.1:8000`)
- Health/install verifier: `.\scripts\verify-installation.ps1` (**`PASS`**)
- *Note:* Non-daemon local servers were cleanly stopped via `stop-local.ps1` after Step 12 verification (`run_command` terminates non-daemon child processes on shell exit).

## Fresh Verification Snapshot (Step 12)

- **Backend `pytest` / `mypy` / `S608` / Ruff:** `305/305` (`86%` `sysmon`, `237.90s`) / `0` issues (`146` files) / `0` `S608` in `src/` / `1,559` total advisories
- **ML `pytest` / `verify-models`:** `124/124` (`113.96s`) / `4/4 PASS` (`all_ok: true`)
- **Frontend `tsc` / `eslint` / `vitest` / `vite build`:** `0` / `0` / `18/18` (`73/73`, `36.70s`) / `17.51s`
- **DB Parity & Tenant Isolation:** `DB_DEV=0`, `DB_TEST=0` (`33` RLS tables), `verify_tenant_isolation 8/8`
- **Security Audit:** `7/7 PASS` (`924` files scanned, `0` secrets)
- **Compose Configs:** `DEV_CFG=0`, `CLAM_CFG=0`, `MLOPS_CFG=0`, `STG_CFG_WITH_PLACEHOLDER=0` (live `docker build` & ClamAV daemon skipped due to `0.73 GB` free RAM)
- **Loopback Benchmark:** `max_tested_safe_concurrency=5` (`11.00 RPS`, `0.0%` errors, `p95=37.31 ms`; `c=10` hit `PUBLIC_SEARCH_RATE_LIMIT_PER_MIN=60`)

See [`STEP_12_COMPLETION_REPORT.md`](./STEP_12_COMPLETION_REPORT.md) and [`STEP_13_READINESS.md`](./STEP_13_READINESS.md).
