# TrustSetu360 × JANVISHWAS — Quick Start Guide

**Shell:** Windows PowerShell 5.1 | **Safety Defaults:** `AI_PROVIDER=disabled`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`.

```powershell
# 1. One-time prerequisite check & local .env bootstrap
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-local.ps1

# 2. Start Docker (db/minio), backend (127.0.0.1:8000), and frontend (localhost:5173)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-local.ps1

# 3. Verify health, DB parity, security, and local AI/ML models
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify-installation.ps1

# 4. Stop tracked local servers (preserves Docker volumes)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop-local.ps1
```

## Local URLs
- **Portal (JANVISHWAS):** http://localhost:5173
- **Public NGO Directory:** http://localhost:5173/ngos
- **AskJANVISHWAS:** http://localhost:5173/ask
- **Backend API:** http://127.0.0.1:8000 (`/health`, `/ready`, `/api/v1/openapi.json`)
- **MinIO Console:** http://127.0.0.1:9001

See [INSTALLATION.md](./INSTALLATION.md) and [docs/pilot/LOCAL_APPLICATION_STARTUP.md](./docs/pilot/LOCAL_APPLICATION_STARTUP.md).
