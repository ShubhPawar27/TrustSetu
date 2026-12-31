# TrustSetu360 × JANVISHWAS — Clean Installation & Lifecycle Report (Step 12)

**Date:** 2026-12-30  
**Target Environment:** Windows 11 · Windows PowerShell 5.1 · Python 3.11+ (`services/api/.venv`) / 3.13 (`ml/.venv`) · Node.js 20 · Docker Desktop (`postgres:16-alpine`, `cgr.dev/chainguard/minio:latest`)

## 1. Windows PowerShell 5.1 Lifecycle Scripts Verified

| Script | Purpose | Step 12 Status |
|---|---|---|
| [`scripts/setup-local.ps1`](../../scripts/setup-local.ps1) | Checks `python`/`node`/`npm`/`docker`, bootstraps `.env` only if missing, creates venvs, runs `npm ci` safely | Created (`Step 12`), syntax-clean |
| [`scripts/start-local.ps1`](../../scripts/start-local.ps1) | Starts `db`/`minio`, checks Alembic `0020` (non-destructive), launches FastAPI (`selector_loop_factory`) & Vite, verifies `/health`, `/ready`, `/` | **`PASS` (`START_EXIT=0`, `33s`)** |
| [`scripts/stop-local.ps1`](../../scripts/stop-local.ps1) | Gracefully stops tracked PID trees (`web` & `api`), preserves Docker volumes | **`PASS` (`STOP_EXIT=0`)** |
| [`scripts/restart-local.ps1`](../../scripts/restart-local.ps1) | Clean stop + start wrapper | Created (`Step 12`) |
| [`scripts/check-health.ps1`](../../scripts/check-health.ps1) | Probes Docker containers, Alembic `0020`, `/health`, `/ready`, OpenAPI, frontend, optional Ollama | **`PASS` (`ALL OK` live)** |
| [`scripts/verify-installation.ps1`](../../scripts/verify-installation.ps1) | Runs `check-health.ps1`, `verify_database.py dev`, `security_check.py`, `verify-models.ps1` | **`PASS` (`VERIFY_INSTALL_EXIT=0`)** |
| [`scripts/backup-local.ps1`](../../scripts/backup-local.ps1) | Non-destructive wrapper for `scripts/backup_platform.py` | Created (`Step 12`) |
| [`scripts/restore-local.ps1`](../../scripts/restore-local.ps1) | Isolated-DB wrapper for `scripts/restore_platform.py` (refuses `trustsetu`, `postgres`, `template0`, `template1`) | Created (`Step 12`) |
| [`scripts/run-tests.ps1`](../../scripts/run-tests.ps1) | Unified test runner | Pre-existing (`Step 08`) |
| [`scripts/verify-models.ps1`](../../scripts/verify-models.ps1) | Runs `scripts/verify_models.py` (checksums + live smoke inference) | **`PASS` (`4/4`, `all_ok: true`)** |

## 2. Live Installation Verification Evidence (`verify-installation.ps1`)

- **Containers:** `trustsetu360-db-1` (`healthy`), `trustsetu360-minio-1` (`healthy`)
- **Database (`dev`):** PostgreSQL `16.16`, Alembic `0020` == head `0020`, `46` business tables, `23` `NUMERIC` columns, `PK=47, FK=146, UQ=41, CHECK=154, Indexes=173`, `33` RLS tables, `trustsetu_app` verified (`NOSUPERUSER`, `NOBYPASSRLS`, `DELETE` revoked on audit/finance tables)
- **Live HTTP:** `/health` `200`, `/ready` `200` (`ready=True`), `/api/v1/openapi.json` `200`, `http://localhost:5173/` `200`
- **Security Audit:** `7/7 PASS` (`924` files scanned, `0` secrets)
- **AI/ML Artifacts & Smoke:** `4/4 PASS` (`anomalylab_exp_15_5_001` `8/8`, `askjanvishwas_hybrid` `2/2`, `explainmyalert_and_ollama_probe` `15.3.0`, `proofextract_pipeline` `3/3`)

## 3. Isolated Extraction Note

Full clean-PC reinstall (fresh `npm ci` + `pip install` on a separate machine) was **not** executed locally; instead, the release ZIP was extracted and SHA-256 verified across all `1,213` packaged files in an isolated temporary directory (`extraction_verified: true`). Note that non-daemon background processes launched inside a transient agent shell exit when that shell terminates — interactive user terminals keep `start-local.ps1` running until `stop-local.ps1`.
