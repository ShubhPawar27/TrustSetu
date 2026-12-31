# ADMIN MANUAL — TrustSetu360 × JANVISHWAS (Platform Admin & Operations)

**Date:** 2026-11-27 · **Audience:** `PLATFORM_ADMIN` Operators & Infrastructure Administrators

---

## 1. Security Boundary Reminder

Platform Administrators govern user accounts, platform roles (`PLATFORM_ADMIN`, `PUBLICATION_MODERATOR`), canonical organization creation, and scoped `ReviewerAssignment` metadata (`D-04`, `D-05`). By design (`ROLE_PERMISSION_MATRIX.md`, PostgreSQL RLS, `AGENTS.md §8`), Platform Admins do **NOT** automatically have read/write access to NGO private financial ledgers, uploaded documents, or internal reviewer notes (`403`/`404` enforced server-side).

---

## 2. Platform Admin Console Workflows (`/admin`)

1. Sign in (`platform@trustsetu.org` in synthetic demo).
2. **User & Role Governance (`/admin`, `/admin/roles`):**
   - List controlled accounts, create users cleanly (without plaintext email broadcast), enable/disable accounts (`PATCH /api/v1/admin/users/{id}/status`), and assign or revoke `PLATFORM_ADMIN` / `PUBLICATION_MODERATOR` platform roles.
   - Last active `PLATFORM_ADMIN` protection prevents self-lockout (`409`).
3. **Scoped Reviewer Assignments:**
   - Assign reviewers explicitly at `organization`, `grant`, or `project` scope (`POST /api/v1/admin/reviewer-assignments`).
   - View non-financial review case metadata (`GET /api/v1/admin/review-cases`) and assign or reassign scoped reviewers (`POST /api/v1/review/cases/{id}/assign`).
   - Revoking an assignment or disabling a user takes immediate effect on subsequent requests.

---

## 3. Health, Readiness, Metrics, & Operational Logging

- **Liveness Probe:** `GET /health` → `200 {"status": "ok", "service": "trustsetu-api"}`
- **Readiness Probe:** `GET /ready` → checks PostgreSQL `SELECT 1` and private object storage `health_check()`. Returns `200 {"status": "ready", ...}` or `503 {"status": "not_ready", ...}` without leaking DB credentials, URLs, or storage paths.
- **Sanitized Operational Metrics (`PLATFORM_ADMIN`-only):** `GET /api/v1/admin/metrics` returns in-process counters (`uptime_seconds`, `requests_total`, `errors_4xx_total`, `errors_5xx_total`, `avg_request_latency_ms`, `failures`: `import_failures`, `reconciliation_failures`, `publication_failures`, `storage_failures`). Anonymous requests receive `401`; non-Platform-Admin roles receive `403`.
- **Production Logging:** Set `APP_ENV=production` in `.env`. `Settings.configure_logging()` enables `JsonLogFormatter` + `RequestIdLogFilter` on root handlers so background or middleware-less loggers emit structured JSON with `request_id: "-"`.

---

## 4. Database, Seeding, Backup & Restore Hygiene

- Never run `scripts/seed_demo.py` or `scripts/seed_golden_extended.py` in production (`APP_ENV=production` automatically refuses execution).
- Never grant `SUPERUSER` or `BYPASSRLS` to runtime database roles `trustsetu_app` or `janvishwas_public`.
- Execute coordinated `scripts/backup_platform.py` + `scripts/restore_platform.py` per `DISASTER_RECOVERY_RUNBOOK.md`.
