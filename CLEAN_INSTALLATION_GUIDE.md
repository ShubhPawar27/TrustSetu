# CLEAN INSTALLATION GUIDE — TrustSetu360 × JANVISHWAS

**Date:** 2026-11-27 · **Verified Against:** Alembic `0010 (head)` · `scripts/verify_clean_install.py`

---

## 1. Prerequisites

- Docker Desktop (with Compose v2)
- Python `3.11+` (`3.13` verified locally with `services/api/.venv`)
- Node.js `20+` and **npm** (`apps/web/package-lock.json` is authoritative; `pnpm` is no longer required)
- Git

---

## 2. Environment Configuration

1. Copy environment template from repository root:
   ```bash
   cp .env.example .env
   ```
2. Update `.env` before non-local deployment (`APP_ENV=production` rejects placeholder `SESSION_SECRET` / `CSRF_SIGNING_KEY` and blocks demo seeders):
   - `DATABASE_URL` & `TRUSTSETU_APP_DATABASE_URL`
   - `SESSION_SECRET` (>= 32 random chars) & `CSRF_SIGNING_KEY` (>= 32 random chars)
   - `STORAGE_ENDPOINT`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY_ID`, `STORAGE_SECRET_ACCESS_KEY`
   - `AI_PROVIDER=disabled` (mandatory for P0)
   - `MALWARE_SCAN_POLICY=disabled` (dev only) or `clamav_required` (pilot/prod)

---

## 3. Clean Container Stack & Database Initialization

```bash
# 1. Start PostgreSQL 16 + MinIO (+ API & Web containers, or run API/Web natively)
docker compose up -d db minio

# 2. Backend dependencies (local venv)
cd services/api
python -m venv .venv
# Activate venv, then:
pip install -e ".[dev]"   # or use requirements.lock for pinned dev snapshot

# 3. Apply all Alembic migrations (0001 -> 0010)
alembic upgrade head

# 4. Seed canonical golden synthetic fixture (dev/test only; APP_ENV!=production)
cd ../..
python scripts/seed_demo.py
# Optional extended synthetic scenarios (CSV batch, correction, unusual/missing rows, retracted snapshot):
python scripts/seed_golden_extended.py

# 5. Frontend dependencies & production build verification
cd apps/web
npm ci
npm run lint
npm run type-check
npm run build
```

---

## 4. Automated Clean-Install Verification Drill (`scripts/verify_clean_install.py`)

To prove reproducibility from an empty PostgreSQL database without touching your working `trustsetu` database:
```powershell
cd services\api
$env:PYTHONPATH="d:\Projects\TrustSetu360\services\api\src;d:\Projects\TrustSetu360\services\api\.venv\Lib\site-packages"
python d:\Projects\TrustSetu360\scripts\verify_clean_install.py
```
This script creates an isolated `trustsetu_clean_verify` database, applies `alembic upgrade head` (`0001`–`0010`), verifies `24` domain tables + `2` views, verifies `APP_ENV=production` refuses `seed_demo.py`, runs `seed_demo.py` twice cleanly to confirm idempotency & exact Golden INR math (`₹12L` / `₹10L` / `₹7.6L`), probes `/health`, `/ready`, and `/api/v1/public/ngos`, and drops the temporary verification database cleanly.
