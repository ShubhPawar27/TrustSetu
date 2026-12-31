# TrustSetu360 × JANVISHWAS — Local Application Startup Guide (Step 08)

**Date:** 2026-12-29  
**Shell Requirement:** Windows PowerShell 5.1 (no `&&` / `||` operators; paths with spaces quoted safely).

## 1. Verified One-Command Scripts (`scripts/`)

| Script | Purpose | Safety Guarantee |
|---|---|---|
| [`scripts/start-local.ps1`](../../scripts/start-local.ps1) | Verifies deps, checks Docker, starts `db` & `minio`, waits for healthy status, checks Alembic revision (`0020`), starts FastAPI (`selector_loop_factory`) on `127.0.0.1:8000` and Vite on `localhost:5173`, checks `/health` & `/ready`, prints URLs | Non-destructive; no DB reset; no auto-seeding; `AI_PROVIDER=disabled`; optional `-EnableProofExtractDev` & `-SkipFrontend` flags |
| [`scripts/stop-local.ps1`](../../scripts/stop-local.ps1) | Stops only PID trees tracked inside `.local-runtime/*.pid` | Never kills unrelated user processes; Docker containers remain running unless `-StopDocker` passed |
| [`scripts/check-health.ps1`](../../scripts/check-health.ps1) | Checks `db`, `minio`, Alembic revision, `/health`, `/ready`, `/api/v1/openapi.json`, frontend `5173`, and optional loopback Ollama probe | Strictly read-only |
| [`scripts/run-tests.ps1`](../../scripts/run-tests.ps1) | Runs `-Suite all\|backend\|ml\|frontend\|security\|lint` (uses `COVERAGE_CORE=sysmon` for backend pytest) | Non-destructive test suites |
| [`scripts/verify-models.ps1`](../../scripts/verify-models.ps1) | Invokes [`scripts/verify_models.py`](../../scripts/verify_models.py) inside `ml/.venv` for SHA-256 verification and live CPU smoke inference | Read-only; zero model promotion |

## 2. Quick Start Commands

```powershell
# Start full local stack
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-local.ps1

# Verify health
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check-health.ps1

# Verify AI/ML artifacts + live CPU smoke inference
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify-models.ps1

# Run targeted or full tests
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run-tests.ps1 -Suite security

# Stop tracked local servers (leaving Docker volumes intact)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop-local.ps1
```

## 3. Verified Running Local URLs (`START_LOCAL=0`, `CHECK_HEALTH=0`)

- **Frontend Portal (JANVISHWAS):** http://localhost:5173
- **Public NGO Directory:** http://localhost:5173/ngos
- **AskJANVISHWAS Assistant:** http://localhost:5173/ask
- **Backend API Base:** http://127.0.0.1:8000
- **API Health:** http://127.0.0.1:8000/health
- **API Ready:** http://127.0.0.1:8000/ready
- **OpenAPI Specification:** http://127.0.0.1:8000/api/v1/openapi.json
- **MinIO Console:** http://127.0.0.1:9001

## 4. Runtime Safety Posture

- `AI_PROVIDER=disabled`
- `auto_retrain_enabled=false`
- `auto_promote_enabled=false`
- `PROOFEXTRACT_ENABLED=false` (unless explicitly launched with `-EnableProofExtractDev`)
- `NOTIFICATION_EMAIL_MODE=local_capture` (`NOTIFICATION_SMS_ENABLED=false`)
- Tracked runtime PIDs & logs: `.local-runtime/` (do not commit).
