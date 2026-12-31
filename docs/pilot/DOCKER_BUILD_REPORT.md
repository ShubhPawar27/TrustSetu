# TrustSetu360 × JANVISHWAS — Docker Containerization & Build Report (Step 12)

**Date:** 2026-12-30  
**Host Constraint:** `0.73 GB` free physical RAM (`7.75 GB` total). Only `postgres:16-alpine` (`420 MB`) and `cgr.dev/chainguard/minio:latest` (`236 MB`) are cached locally.

## 1. Docker Compose Validation Matrix

| File | Command | Exit | Status | Notes |
|---|---|---|---|---|
| [`docker-compose.yml`](../../docker-compose.yml) | `docker compose -f docker-compose.yml config --quiet` | `0` | **`PASS`** | Local dev (`db` + `minio`, loopback bound) |
| [`infrastructure/clamav/docker-compose.clamav.yml`](../../infrastructure/clamav/docker-compose.clamav.yml) | `docker compose ... config --quiet` | `0` | **`PASS`** | Pinned `clamav/clamav:1.4`, `mem_limit: 1600m`, `no-new-privileges:true`, `127.0.0.1:3310` |
| [`infrastructure/mlops/docker-compose.mlops.yml`](../../infrastructure/mlops/docker-compose.mlops.yml) | `docker compose ... config --quiet` | `0` | **`PASS`** | MLOps monitoring stack blueprint |
| [`infrastructure/staging/docker-compose.staging.yml`](../../infrastructure/staging/docker-compose.staging.yml) (no secret) | `docker compose ... config --quiet` | `1` | **`PASS` (fail-closed)** | Refuses to render without `POSTGRES_PASSWORD` in `.env.staging` |
| [`infrastructure/staging/docker-compose.staging.yml`](../../infrastructure/staging/docker-compose.staging.yml) (ephemeral placeholder) | `docker compose ... config --quiet` | `0` | **`PASS`** | `target: prod`, `read_only: true`, `internal: true`, `MALWARE_SCAN_POLICY=clamav_required`, `AI_PROVIDER=disabled` |

## 2. Dockerfile Review

- [`services/api/Dockerfile`](../../services/api/Dockerfile): `python:3.11-slim`, minimal runtime libs (`libmagic1`, `libpq5`), dedicated non-root `appuser`, `HEALTHCHECK` against `127.0.0.1:8000/health`.
- [`apps/web/Dockerfile`](../../apps/web/Dockerfile): Multi-stage `node:20-alpine` (`dev`/`build`) → `nginx:alpine` (`prod`) copying hardened `nginx.conf` (`CSP`, `frame-ancestors 'none'`, `Permissions-Policy`, `COOP: same-origin`).

## 3. Live `docker build` Status

- **`BLOCKED_RESOURCE`** (deliberately skipped to preserve host stability): Host currently has **`0.73 GB` free physical RAM** (`7.75 GB` total). Pulling `node:20-alpine` + `nginx:alpine` + `python:3.11-slim` and executing containerized `npm ci` + `vite build` + `pip install` risks OOM-killing Docker Desktop / PostgreSQL. Run live `docker build` on CI or staging host with `>= 4 GB` free RAM (`D-22`).
