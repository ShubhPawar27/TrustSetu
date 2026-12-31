# TrustSetu360 × JANVISHWAS — India-Region Staging Deployment Blueprint (Step 10)

**Files:** [`infrastructure/staging/docker-compose.staging.yml`](../../infrastructure/staging/docker-compose.staging.yml) · [`infrastructure/staging/.env.staging.example`](../../infrastructure/staging/.env.staging.example)  
**Gate:** Requires owner approval of **Decision `D-22`** before deploying to any remote host.

## Architecture & Security Controls

- **Data Residency:** Target India region (`ap-south-1` or approved NIC/MeitY cloud).
- **Database:** PostgreSQL `16-alpine` on isolated `internal_data` Docker network (`internal: true`, no host port exposure). Runtime app connects as restricted role `trustsetu_app`.
- **Malware Scanning:** `clamav/clamav:1.4` sidecar with `MALWARE_SCAN_POLICY=clamav_required` (fails closed `503` if daemon unreachable, `422` if infected).
- **Container Hardening:** `no-new-privileges:true`, `read_only: true` API filesystem with bounded `/tmp` `tmpfs` (`noexec,nosuid`).
- **Reverse Proxy / TLS:** `web` binds strictly to `127.0.0.1:8080` behind an operator-managed TLS/WAF ingress.
- **Fail-Closed Defaults:** `AI_PROVIDER=disabled`, `PROOFEXTRACT_ENABLED=false`, `EXPLAINMYALERT_LLM_ENABLED=false`, `ASKJANVISHWAS_LLM_ENABLED=false`, `EXTERNAL_INTEGRATIONS_ENABLED=false`, `SYNTHETIC_INTEGRATIONS_ENABLED=false`, `NOTIFICATION_SMS_ENABLED=false`.

## Validation Command (Verified `STAGING_COMPOSE_CFG=0`)

```powershell
$env:POSTGRES_PASSWORD='dummy-validation-only'
docker compose -f infrastructure/staging/docker-compose.staging.yml config --quiet
```
