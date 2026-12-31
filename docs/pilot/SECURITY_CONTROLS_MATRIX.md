# TrustSetu360 × JANVISHWAS — Security Controls Matrix (Step 11)

**Date:** 2026-12-30 | **Scope:** TrustSetu360 × JANVISHWAS (`NYAYASETU` excluded)

| Domain | Control | Status | Evidence |
|---|---|---|---|
| **Malware Scanning** | `run_malware_scan()` wired across Documents, CSV, **and Universal Ingestion (`CSV/XLSX/XML/JSON`)** | `VERIFIED` | `test_step09_financial_integrity.py`, `test_step11_security_hardening.py` |
| **Malware Scanning** | ProofExtract blocks `quarantined`/`infected` + `not_scanned` under `clamav_required` | `VERIFIED` | `proofextract/service.py`, `test_step11_security_hardening.py` |
| **Malware Scanning** | Live ClamAV daemon container (`clamav/clamav:1.4`) | `BLOCKED_EXTERNAL` | Blueprint validated (`CLAM_CFG=0`); NOT started locally (`0.83 GB` free physical RAM) |
| **Authentication** | bcrypt hashing, HttpOnly/SameSite=Lax cookies, CSRF header tie, 5-fail/15m lockout, reset TTL `2h` | `VERIFIED` | `core/security.py`, `auth/router.py`, `test_db_and_auth_e2e.py` |
| **Authentication** | Privileged-role MFA (TOTP / WebAuthn) | `NOT_IMPLEMENTED` | Future security milestone pending owner scope approval |
| **Authorization / RBAC** | Server-side org membership, reviewer scope, separation of duties (`PA`/`MOD` denied private finance) | `VERIFIED` | `verify_tenant_isolation.py` **`8/8 PASS`** (`pa=404, mod=404, grant2=403`) |
| **API Headers** | `nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`, `COOP: same-origin`, prod `HSTS` | `VERIFIED` | `main.py`, `test_step11_security_hardening.py` |
| **Frontend Headers** | Nginx `Content-Security-Policy` (`frame-ancestors 'none'`), `Permissions-Policy`, `COOP` | `VERIFIED` | `apps/web/nginx.conf`, `test_step11_security_hardening.py` |
| **Database Security** | `33` RLS tables, `trustsetu_app` (`NOSUPERUSER, NOBYPASSRLS, row_security=on`), **`0` `S608` in `src/`** | `VERIFIED` | `DB_DEV=0 DB_TEST=0`, `ruff check src --select S608` |
| **Object Storage** | Private MinIO bucket (`anon=403`), scoped auth before download, SHA-256 verification | `VERIFIED` | `verify_tenant_isolation.py` (`minio_anon=403, grant1_dl=200, grant2_dl=403`) |
| **Secret Hygiene** | `.gitignore`, `.env.example`, `SESSION_SECRET`/`CSRF_SIGNING_KEY` validators, secret scan | `VERIFIED` | `security_check.py` **`7/7 PASS` (`900` files, `0` secrets)** |
| **AI Privacy & Governance** | `AI_PROVIDER=disabled`, `auto_retrain=false`, `auto_promote=false`, `PROOFEXTRACT_ENABLED=false` (prod) | `VERIFIED` | `ai_governance/policy.py`; `D-17`–`D-22` `BLOCKED_GOVERNANCE` |
| **Legal Privacy (DPDP)** | Technical minimization, correction/export/audit, consent/grievance gaps | `PARTIALLY_VERIFIED` | Requires qualified legal review (NOT legal certification) |
| **Staging Infra** | `docker-compose.staging.yml` (`mem_limit`, `read_only`, `no-new-privileges`, `internal_data`) | `VERIFIED` *(blueprint)* | `STG_CFG=0`; remote India-region host `BLOCKED_EXTERNAL` (`D-22`) |
