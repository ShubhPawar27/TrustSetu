# Deployment & Operations Guide — TrustSetu360 × JANVISHWAS

## 1. Prerequisites

- Docker Desktop / Docker Engine with Compose (PostgreSQL 16 + MinIO)
- Python 3.13 (`services/api/.venv` and `ml/.venv`)
- Node.js 20+ (`apps/web`)

## 2. Database & Storage Startup

```powershell
docker compose up -d db minio
cd d:\Projects\TrustSetu360\services\api
alembic upgrade head   # Upgrades cleanly through 0018_phase17_real_data_ingestion
```

## 3. Populate Permitted Real-World Data (`real_world`) & Optional Local Demo (`synthetic_demo`)

```powershell
# Load permitted open public datasets (World Bank India, IATI/UNICEF India XML, UN SDG India)
python d:\Projects\TrustSetu360\scripts\ingest_real_world_data.py

# Seed baseline P0 users & golden workflow fixtures
python d:\Projects\TrustSetu360\scripts\seed_demo.py

# Local development/testing ONLY (refuses execution when APP_ENV=production)
python d:\Projects\TrustSetu360\scripts\seed_synthetic_demo_env.py
```

## 4. Start Backend & Frontend Services

```powershell
# Backend API (port 8000)
python -m trustsetu.main

# Frontend UI (port 5173, proxies /api -> http://localhost:8000)
cd d:\Projects\TrustSetu360\apps\web
npm run dev
```

Or run `d:\Projects\TrustSetu360\start_project.bat` on Windows.

## 5. Production Guardrails

- Set `APP_ENV=production`, strong `SESSION_SECRET`, `CSRF_SIGNING_KEY`, TLS termination, and restricted `CORS_ALLOWED_ORIGINS`.
- `seed_demo.py` and `seed_synthetic_demo_env.py` automatically refuse execution in `production`.
- `approve_and_publish_snapshot()` blocks publishing any `synthetic_demo` disclosure in `production`.
