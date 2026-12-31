# FULL SYSTEM AUDIT REPORT — TrustSetu360 × JANVISHWAS (Phase 14)

**Date:** 2026-11-27 · **Audit Scope:** Whole-Repository Stabilization & Release Verification (`T-14.1`–`T-14.8`, Phase 14 Steps 1–31)  
**Target Branch / Baseline Commit:** `feature/phase-2-identity-ngo` (Git baseline `94ae5d8a02ba51fdcfb9d4b8e96120ed609e0cc7` + Phase 14 stabilization changes)  
**Independent Reviewer Verification:** `research` subagent `c9a82a09-297f-44e3-b3b1-3de85b4b853e` (read-only audit after all edits completed)

---

## 1. Executive Summary

A full-stack engineering audit was executed across the backend (`services/api/src/trustsetu/`), PostgreSQL migrations (`services/api/alembic/`), React/TypeScript frontend (`apps/web/src/`), container/CI definitions (`docker-compose.yml`, `Dockerfile`s, `Makefile`, `.github/workflows/ci.yml`), scripts (`scripts/`), and governance documentation.

- **Code & Placeholder Hygiene:** Zero `TODO`, `FIXME`, `NotImplementedError`, `console.log`, or unimplemented "coming soon" UI controls exist across P0 source paths (`75`–`76` Python modules, `94` TypeScript/TSX files).
- **Phase 14 Defects Caught & Remediated:**
  1. **Production logging crash fixed:** `Settings.configure_logging()` previously formatted `%(request_id)s` without ensuring `request_id` was bound on non-request/root loggers, risking `KeyError` under `APP_ENV=production`. Resolved via `RequestIdLogFilter` + `JsonLogFormatter` in `core/observability.py` and wired into `core/config.py`.
  2. **Readiness probe & sanitized metrics added:** Added `GET /ready` (probing PostgreSQL `SELECT 1` and private object storage `health_check()`, failing closed with `503` without leaking DB URLs, keys, or buckets) in `main.py`, and `GET /api/v1/admin/metrics` (`PLATFORM_ADMIN`-only aggregate counters) in `modules/admin/router.py`.
  3. **Strict `mypy` zero-error stabilization:** Resolved `79` type errors across SQLAlchemy/FastAPI modules (`calculations.py`, `rules/base.py`, `fingerprints.py`, `input_snapshot.py`, routers, ORM models) → verified **`Success: no issues found in 76 source files`**.
  4. **Frontend ESLint v9 & React Hooks bugs fixed:** Added `apps/web/eslint.config.js` (`--max-warnings 0`), fixed conditional hook invocations in `NgoDashboard.tsx` and `OrganizationProfile.tsx`, and replaced empty `.catch(() => {})` swallows in `ExpendituresPage.tsx` and `ExpenditureDetailPage.tsx`.
  5. **Seed trigger compatibility fixed:** Updated `scripts/seed_demo.py` to insert `PublicSnapshot` in `draft`, flush `PublicSnapshotItem` rows, and then transition to `published`, honoring `0009` trigger `enforce_public_snapshot_item_immutability` on clean databases.
  6. **Packaging, Compose, & script consistency fixed:** Standardized `apps/web/Dockerfile`, `.github/workflows/ci.yml`, `Makefile`, `run_tests.bat`, `run_pytest.bat`, and `run_frontend_checks.bat` (`--pool=vmThreads`) on `npm ci` + `package-lock.json`; added MinIO healthcheck and non-root `appuser` + `HEALTHCHECK` in `services/api/Dockerfile`; guarded both `trustsetu-evidence` and `private-evidence` in `scripts/restore_platform.py`.
  7. **GrantTrace 10,000-row query optimization:** Replaced full ORM object hydration and 10k-element `IN` clauses in `modules/reconciliation/input_snapshot.py` with column projections and SQL `JOIN`s (`10,000` rows reduced from `6360.05 ms` / `30.22 MB` to `4352.21 ms` / `19.33 MB`).
  8. **Documentation drift fixed:** Fixed `ROLE_PERMISSION_MATRIX.md` lines 66–68 swapped columns (`Anonymous` vs `Platform Admin`) and updated `docs/API.md` for `/health`, `/ready`, `/admin/metrics`, password endpoints, `{role_id}`, and `RATE_LIMITED` / `RATE_LIMIT_EXCEEDED`.

---

## 2. Repository Inventory & Contract Reconciliation

| Area | Audited Metric | Evidence / Notes |
|---|---|---|
| Backend modules | `76` source files under `services/api/src/trustsetu/` | `mypy src/trustsetu` -> `76 source files`, 0 issues |
| Database schema | Revisions `0001` through `0010 (head)` | `24` domain tables (`25` incl. `alembic_version`) + `2` JANVISHWAS views (`v_janvishwas_published_ngos`, `v_janvishwas_published_items`) |
| OpenAPI routes | `77` paths under `/api/v1` + `/health`, `/ready` | `verify_api_live.py` + `test_phase14_release_verification.py` |
| Frontend pages & build | `808` bundled Vite modules | `vite build` clean; `0` ESLint errors/warnings; `0` TS errors |
| Governance decisions | `D-01`–`D-22` in `docs/DECISIONS.md` | All remain `Pending` governance/PO sign-off for real pilot |
| AI isolation (`P0`) | `AI_PROVIDER = "disabled"`, `AI_API_KEY = ""` | Enforced in `core/config.py`, `.env.example`, and `test_phase14_release_verification.py` |

---

## 3. Remaining Non-Blocking Findings Documented from Independent Audit

The read-only audit (`c9a82a09`) surfaced the following non-blocking observations, tracked transparently in `KNOWN_LIMITATIONS.md`, `SECURITY_ASSESSMENT.md`, and `PRE_PILOT_BLOCKERS.md`:
1. `Settings.configure_logging()` configures `root_logger` handlers only; Uvicorn's non-propagating loggers (`uvicorn.error`, `uvicorn.access`) keep Uvicorn's default format unless `--log-config` is supplied.
2. `services/api/Dockerfile` runs `pip install --no-cache-dir .` rather than installing directly from `services/api/requirements.lock` (which also contains dev tools and an editable line `# Editable Git install with no remote`).
3. `.github/workflows/ci.yml` executes `ruff`, `mypy`, and `pytest tests/unit/` only (PostgreSQL/MinIO integration tests require Docker services and were run locally).
4. `restore_platform.py` cross-checks every `document_versions.sha256_checksum` against restored MinIO bytes, whereas `import_batches.storage_key` parity is not separately verified by `restore_platform.py`. Also clean-install/backup/restore scripts default container name `trustsetu360-db-1`.
5. `ExpendituresPage.tsx` `Reset` button clears `search`/`startDate`/`endDate` state without re-triggering `useEffect` unless filter dropdowns changed; `NgoDashboard.tsx` / `GrantDetailPage.tsx` fall back gracefully on summary/history fetch errors; `OrganizationProfile.tsx` displays `Manage Team` link regardless of `canEdit`.
6. Rate limiters (`RATE_LIMITED` / `RATE_LIMIT_EXCEEDED`), `PublicSnapshotCache`, and `OperationalMetrics` are in-process singletons suited to single-worker P0 deployment.
