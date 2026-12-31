# TrustSetu360 × JANVISHWAS — Staging Security Report (Step 11)

**Date:** 2026-12-30 | **Status:** **`VERIFIED` *(blueprint)*** · Remote deployment **`BLOCKED_EXTERNAL` (`D-22`)**

- **Validated Files:**
  - [`infrastructure/staging/docker-compose.staging.yml`](../../infrastructure/staging/docker-compose.staging.yml) (`STG_CFG=0`)
  - [`infrastructure/clamav/docker-compose.clamav.yml`](../../infrastructure/clamav/docker-compose.clamav.yml) (`CLAM_CFG=0`)
  - [`apps/web/Dockerfile`](../../apps/web/Dockerfile) (`target: prod` + `apps/web/nginx.conf` CSP & security headers)
  - [`services/api/Dockerfile`](../../services/api/Dockerfile) (non-root `appuser`, `HEALTHCHECK`)
  - [`scripts/rollback-staging.ps1`](../../scripts/rollback-staging.ps1) (non-destructive image rollback blueprint)
- **Container Hardening:** `mem_limit` added to `clamav` (`1600m`), `api` (`1024m`), and `web` (`256m`); `no-new-privileges:true`; `read_only: true` API filesystem with bounded `/tmp` `tmpfs`; internal-only `internal_data` network; `web` bound to `127.0.0.1:8080`.
- **Live Startup Note:** Full Docker Compose staging stack (incl. ClamAV `1600m`) was **not** started on this host due to **`0.80 GB` free physical RAM**.
