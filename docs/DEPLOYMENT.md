# DEPLOYMENT.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Proposed operations guide; not a verified production deployment · **Date:** 23 November 2026

**Caution:** The original `ARCHITECTURE.md` and actual application repository were not available for inspection. Paths, commands, hosting names and session providers must be confirmed against the deployed implementation. This file specifies deployment controls, not evidence that deployment has been performed.

## 1. Deployment objectives and supported environments

| Environment | Purpose | Data |
|---|---|---|
| Local development | Run and test approved modular monolith | Synthetic only |
| CI / isolated test | Migrations, unit/integration/security tests | Synthetic only |
| Controlled pilot (after approval) | Demonstrate complete MVP securely | Synthetic or lawfully approved pilot data |
| Production | Future permitted deployment | Only after security, privacy, reliability and legal review |

The P0 application must function without hosted AI, automatic government APIs, queue infrastructure, model servers or a separate JANVISHWAS backend.

## 2. Proposed deployment topology

```mermaid
flowchart TB
 B[Browser] -->|HTTPS| EDGE[Approved TLS reverse proxy]
 EDGE --> FE[React frontend static web service]
 EDGE --> API[FastAPI modular monolith]
 API -->|private network| DB[(PostgreSQL)]
 API -->|private credentials| OBJ[(Private object storage)]
 API --> LOG[Sanitized operational logs]
 DB --> BACK[Encrypted backup process]
 OBJ --> BACK
```

Backend API and public web site may share one origin behind the proxy. Keep database and object storage on private networks; do not publish their admin interfaces. If the actual architecture differs, update this document before deployment.

## 3. Local environment setup checklist

1. Clone repository and inspect `AGENTS.md`, `ARCHITECTURE.md`, `README.md` and dependency lockfiles.
2. Install the tools required by the **actual** repository (proposed: Docker Compose, Python and Node tooling).
3. Copy the sanitized environment template to a local untracked secret file; use test-only credentials.
4. Start approved PostgreSQL and private object storage; ensure healthy connections.
5. Install backend/frontend dependencies with existing lockfiles and package managers.
6. Apply versioned database migrations to a fresh local PostgreSQL database.
7. Seed fictional demonstration users/NGOs only in local/test environment.
8. Start API and frontend using documented repository commands.
9. Verify identity, private/public API access, document upload and public approved snapshot.
10. Run relevant unit/integration/security tests before making feature changes.

**Do not invent fixed shell commands or service names before checking the actual repository.** Record exact commands in README after the stack is confirmed.

## 4. Environment configuration

| Variable | Requirement |
|---|---|
| `APP_ENV` | development/test/production; fail startup if unsupported |
| `APP_BASE_URL`, `API_BASE_URL` | Approved public origin and API URL |
| `DATABASE_URL` | Private PostgreSQL connection string, secret server-side |
| `CORS_ALLOWED_ORIGINS` | Restrictive origin allowlist |
| `SESSION_SIGNING_KEY` | Required if signed session auth chosen; rotate securely |
| `SESSION_COOKIE_NAME`, `SESSION_TTL_SECONDS` | Cookie session configuration, pending architecture |
| `CSRF_SIGNING_KEY` | Required if approved signed CSRF token mechanism used |
| `STORAGE_PROVIDER`, `STORAGE_BUCKET` | Approved private object-storage adapter and bucket |
| `STORAGE_REGION`, `STORAGE_ENDPOINT` | Storage-provider-dependent |
| `STORAGE_ACCESS_KEY_ID`, `STORAGE_SECRET_ACCESS_KEY` | Server-side only where provider requires |
| `MAX_UPLOAD_SIZE_BYTES` | Approved P0 document/CSV upload limit |
| `LOG_LEVEL` | Sanitized production logging |
| `AI_PROVIDER_API_KEY`, `AI_MODEL_NAME` | **Not required for P0**; P1-only after approval |

Do not place secrets in frontend build variables, Docker image layers, CI logs or committed `.env` files. Use production secret-management facility where available. Rotate compromised keys; separate environments and database roles.

## 5. Infrastructure requirements

### 5.1 PostgreSQL

- Version and provider must match approved `ARCHITECTURE.md`.
- Restrict network access to backend and trusted administrators.
- Use TLS and encrypted storage/backups as appropriate.
- Create non-superuser application role, migration role and read-limited/operational roles where needed.
- Configure row-level security context and protect against owner/BYPASSRLS leakage.
- Enable monitoring for failed connections, storage capacity, long-running queries and migration failures.

### 5.2 Private object storage

- Bucket is private; no anonymous list/download of raw invoices or registration documents.
- Use scoped credentials, safe MIME/size handling and private version references.
- Back up original bytes and metadata consistently with PostgreSQL.
- Restrict signed download URL lifetime and enforce backend permission before issuing.

### 5.3 Edge/frontend

- Terminate TLS; redirect HTTP to HTTPS in production.
- Configure correct forwarded headers only from trusted reverse proxy.
- Restrict CORS; enable content security and safe caching where applicable.
- Do not public-cache authenticated, financial or private evidence responses.
- Public snapshot cache must expire or be invalidated on approval/retraction.

## 6. Deployment pipeline

### 6.1 Pre-deploy

- Review Git diff and change approval; ensure no secrets or out-of-scope changes.
- Confirm production environment configuration and migrations.
- Run format, lint, type checking, unit, integration, RLS/authorization, API contract and frontend build checks.
- Ensure backup and recovery plan exists before schema changes.
- Confirm zero P0 reliance on unapproved external AI/government services.

### 6.2 Release procedure

1. Record target commit/build and migration version.
2. Take/verify pre-change DB and private-object backups.
3. Apply approved backward-compatible schema migration in controlled stage.
4. Deploy backend and frontend versions compatible with current schema.
5. Validate service readiness and approved public/private routing.
6. Execute smoke tests: login, own NGO, denied NGO B, grant summary, evidence authorization, reviewer scope, JANVISHWAS current published snapshot.
7. Monitor logs/errors and business operation status for regressions.
8. Record deployment outcome and known issues.

Avoid manual schema edits, destructively resetting the database or running demonstration seed data in production.

### 6.3 Rollback strategy

- Roll back application artifact to last known-good compatible release.
- Prefer additive/backward-compatible DB migrations. Database rollback after irreversible migrations may require forward fix or tested restore; never blindly down-migrate live data.
- Restore DB and object store together when required. Verify migration/identity/evidence/publication consistency afterward.
- On disclosure/privacy incident, immediately restrict public route/caches and follow incident plan while preserving audit evidence.

## 7. Health checks and metrics

**Checks:** API process reachable, DB connection, migration compatibility, object-storage access where appropriate and public snapshot read path. Operational health endpoints must not expose secrets, storage keys, DB URLs, internal schema or sensitive fixture data.

**Signals:** error rate, p95 ordinary API latency, auth denials, failed import/reconciliation/approval, private download failures, DB saturation and storage errors. Log correlation/request IDs and sanitized event metadata; use durable `audit_events` for critical business actions.

**Performance goal:** PRD proposes p95 ordinary read APIs <500 ms under documented light load; no measured value is currently available. Set production SLO only after observed tests.

## 8. Backup/recovery plan

- Back up PostgreSQL (schema+records) **and** private evidence bytes.
- Encrypt backups and restrict access independently from app roles.
- Proposed pilot policy: daily DB backup and periodic object backup; exact frequency and retention pending approval.
- Provisional RPO 24 hours and RTO 4 hours are **targets to validate**, not verified guarantees.
- Perform a joint restoration drill before handling real pilot data; validate membership/RLS, referential integrity, document hashes/links, financial totals, reviewer history and current public publication.
- Record restoration duration, data consistency results and access rights.

## 9. Security and privacy release gate

- Active authenticated permission checks and PostgreSQL RLS passed cross-org tests.
- Cookie/session/CSRF and rate-limit controls validated for selected auth architecture.
- Private storage inaccessible anonymously; no secrets in frontend bundle.
- Mod-only public approval; drafts private; retraction removes current public profile.
- No real NGO/personal data until lawful access, retention/deletion and hosting controls approved.
- No claim of government-endorsed verification, fraud detection or AI accuracy.

## 10. Incident response and failure runbooks

| Incident | Immediate action | Recovery |
|---|---|---|
| DB unavailable | Fail requests safely, stop writes, alert operator | Restore DB connectivity; verify transactions; no false success |
| Object store unavailable | Stop uploads/downloads safely | Restore service; reconcile document metadata and objects |
| Bad CSV import | Keep batch failed, no partial data | Correct source and revalidate under new safe batch intent |
| Reconciliation failure | Show failed run status | Fix rule/input issue, rerun with controlled fingerprint |
| Public privacy leak | Disable affected public route/caches immediately | Retract snapshot, preserve audit, patch access, investigate |
| Credential exposure | Revoke/rotate secret and review access | Redeploy with new secret; inspect logs/audit |
| Bad migration | Stop incompatible rollout | Compatible forward fix or verified DB/object restore |
| P1 AI service unavailable | Keep P0 workflows operational | Return safe abstention/unavailable state; no privileged fallback |

## 11. Required handoff records

Deployment owner must provide: actual approved commands, architecture/version matrix, secrets locations (never secret values), migration revision, environment-specific service names, rollback steps, recovery records, monitoring access policy and acceptance test report. The Git repository, not this planning draft, is the final source for executable operations.


---

## Phase 15.7 Deployment & Operations Addendum (2026-12-02)

- **Database Migrations:** Target head updated to `0014` (`0013_model_registry` + `0014_phase15_7_project_milestones`); verified cleanly from empty DB via `scripts/verify_clean_install.py` (`31` tables, `2` public views).
- **Windows Dev Invocation:** Launch backend via `python -m trustsetu.main` inside `services/api` (explicit `SelectorEventLoop` avoids Uvicorn's `ProactorEventLoop` + `psycopg` async error).
- **Backup & Restore:** Coordinated PostgreSQL + MinIO restore drill verified cleanly at `0014` (`46` objects restored, `0` missing DB document keys, `36.958s`). Monitoring containers (`infrastructure/mlops/docker-compose.mlops.yml`) remain static validated config (not running locally). Production AI stays disabled (`AI_PROVIDER="disabled"`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`) pending `D-17`–`D-22`.

## Phase 16 Deployment & Integration Governance Addendum (2026-12-02)

- **Database Migrations (`0015`–`0017`):** Target Alembic head updated to `0017` (`0015_phase16_external_integrations`, `0016_phase16_snapshot_source_status`, `0017_phase16_org_fk_set_null`); verified cleanly from empty DB via `scripts/verify_clean_install.py` (`37` tables, `2` views, `0017` head, `/ready=200`).
- **Fail-Closed External Defaults (`.env.example` & `core/config.py`):** `PRODUCTION_GOVERNMENT_INTEGRATIONS_GO=False`, `INTEGRATION_ALLOW_SYNTHETIC_SANDBOX=True` (automatically rejected whenever `APP_ENV=production`), `NOTIFICATION_EMAIL_MODE=local_capture`, `NOTIFICATION_SMS_ENABLED=False`. Never commit `INTEGRATION_WEBHOOK_SIGNING_SECRET` or external OAuth/API secrets; reference secret names via `ENV:` in `integration_providers.secret_ref_name`.
- **DR Drill (`0017`):** Verified via `backup_platform.py` + `restore_platform.py` (`rev=0017`, `60` MinIO objects, golden `1200000.00`/`1000000.00`/`760000.00`, `rls_cross_tenant_rows=0`, `33.395s`). Also see `PHASE_17_READINESS.md` & `INTEGRATION_FAILURE_RUNBOOK.md`.
