# TrustSetu360 × JANVISHWAS — Installation Guide

## Prerequisites (Windows 11 / PowerShell 5.1 or Linux Staging)
- Python `3.11+` (`3.13` verified locally)
- Node.js `20+` & `npm`
- Docker Desktop / Engine with Compose v2 (`>= 8 GB` RAM recommended; `>= 4 GB` free RAM if running optional ClamAV `1.4`)

## Setup Steps
1. Extract the pre-pilot release ZIP or clone the repository.
2. Copy `.env.example` → `.env` and replace placeholder secrets (`SESSION_SECRET`, `CSRF_SIGNING_KEY` `>= 32` random chars; DB & MinIO passwords).
3. Run `.\scripts\setup-local.ps1 -InstallDeps` (installs `services/api/.venv`, `ml/.venv`, and `apps/web/node_modules`).
4. Run `.\scripts\start-local.ps1` (starts `db`, `minio`, backend on `127.0.0.1:8000`, frontend on `localhost:5173`; non-destructive).
5. Run `.\scripts\verify-installation.ps1` to verify health, Alembic `0020`, `33` RLS tables, secret hygiene, and local AI/ML checksums.

## Model Downloads
Release ZIP excludes `.onnx` / `.joblib` weights. Re-fetch offline caches per [MODEL_SERVING_GUIDE.md](./MODEL_SERVING_GUIDE.md) and [docs/pilot/MODEL_REGISTRY.md](./docs/pilot/MODEL_REGISTRY.md) and verify with `.\scripts\verify-models.ps1`.
