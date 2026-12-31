# TrustSetu360 × JANVISHWAS — STEP 06 Integration Report

**Date:** 2026-12-28  
**Project Root:** `d:\Projects\TrustSetu360`  
**Scope:** Full-Stack Frontend/Backend Integration, Notifications Migration `0020`, AI Provider Fail-Closed Adapters, Manifest Checksum Verification Fix, Ruff Lint Cleanup, Test Coverage Analysis, Public Portal Browser E2E, and Security/Isolation Gates.  
**Excluded:** `NYAYASETU` (`0` references/implementations).

## 1. Executive Summary

Step 06 completed backend, AI/ML, frontend, database migration (`0020`), lint/test, security, and live public-portal browser verification with zero regressions to existing real-world records in `trustsetu`.

| Domain / Gate | Status | Verified Evidence |
|---|---|---|
| Infrastructure (`verify_infra.bat`) | **PASS** | `INFRA=0`, Docker `29.9.3`, `trustsetu360-db-1` (`PG 16.16`), `trustsetu360-minio-1` (`private-evidence` private policy verified) |
| Database Schema (`verify_database.bat dev` & `test`) | **PASS** | `DB_DEV=0`, `DB_TEST=0`, Alembic `0020 (head)`, `46` ORM business tables, `33` RLS tables, `23` NUMERIC columns, `PK=47, FK=146, UQ=41, CHECK=154, Indexes=173`, `trustsetu_app` verified |
| Primary `trustsetu` Data Preservation | **PASS** | Exact counts preserved: `343` orgs, `1,102` projects, `1,151` grants, `3,648` receipts, `3,608` expenditures, `25` notifications (`0` E2E writes; isolated clone dropped cleanly) |
| Security Audit (`scripts/security_check.py`) | **PASS** | `7/7` checks passed, `823` files inspected, zero secrets found (`SECURITY_CHECK=0`) |
| Tenant Isolation (`verify_tenant_isolation.bat`) | **PASS** | `8/8` checks passed on isolated `trustsetu_step04_20261227` (`TENANT_ISO=0`) |
| Live Dev Read-Only (`verify_backend.bat`) | **PASS** | `8/8` checks passed on `http://127.0.0.1:8000` (`BE_LIVE_RO=0`, OpenAPI `3.1.0`, `131` paths, `160` unique ops, `/public/ngos=200 (data=1)`) |
| Isolated Full HTTP E2E (`verify_backend.bat --isolated-e2e`) | **PASS** | `21/21` checks passed on `trustsetu_step04_20261227` (now upgraded to `0020`), incl. production-mode fail-closed probe (`BE_ISOLATED_E2E=0`) |
| Backend Pytest (`services/api`) | **PASS** | `296 passed, 0 failed, 72 warnings` in `301.81s` (`BE_FULL_PYTEST=0`), default coverage `61%` (see §4 on Python 3.13 `sysmon` async tracing discovery) |
| Backend MyPy (`mypy src`) | **PASS** | `Success: no issues found in 145 source files` (`BE_MYPY=0`) |
| Backend Ruff (`ruff check src tests`) | **IMPROVED** | Reduced from `1,858` findings to `1,527` (`416` safe auto-fixes + manual `B904`/`B905`/`DTZ011`/`E741`/`F841`/`SIM210`/`SIM118`/`RET504`/`C416`/`C402` fixes; `0` errors on new/modified Step 06 files excluding `E501`) |
| AI/ML Pytest (`ml`) | **PASS** | `124 passed, 0 failed` in `187.93s` (`ML_PYTEST=0`) |
| Frontend (`apps/web`) | **PASS** | `tsc --noEmit` (`0`), `eslint . --max-warnings 0` (`0`), Vitest **`18/18` files / `73/73` tests passed** (`FE_VITEST=0`, single-thread pool), `vite build` (`FE_BUILD=0`) |
| Browser E2E — Journey 10 (Public Portal & AskJANVISHWAS) | **PASS** | Verified live at `1440x900` & `375x812`: `0` console errors, `0` HTTP 500s, footer `/demo` removed, grounded INR citations & Hindi banner verified |
| Browser E2E — Journeys `01`–`09`, `11`–`12` (Authenticated UI) | **PAUSED / NOT RUN** | Browser subagent paused cleanly at `/login` (`admin@communitywater.org` pre-filled); credentials are omitted from subagent prompts per security rules. API/DB/RBAC layers verified via automated tests. |

## 2. Key Bugs Caught & Fixed During Step 06 Verification

1. **Manifest SHA-256 Checksum Verification Bug (`services/api/src/trustsetu/modules/ai_governance/policy.py`):**
   - `verify_local_manifest_checksums()` previously used `if ... elif ... elif`, causing manifests containing both `"models"` (metadata only, no `sha256`) and `"onnx_files"` (such as `ml/artifacts/askjanvishwas/model_manifest.json`) to return `verified: 0, total: 0` instead of hashing the ONNX artifacts.
   - Fixed by converting to additive `if` checks across all manifest layouts with resolved-path deduplication; verified live by `test_step06_admin_summary_and_ai_ops_readiness` and `test_ai_governance_policy_and_checksum_edge_cases`.
2. **Frontend Test Type Mismatch (`apps/web/src/test/step06.test.tsx`):**
   - Removed invalid `organization_id`/`reporting_period`/`funds_received`/`grant_count`/`category_breakdown` fields from the `OrgFinancialSummaryDto` mock so it matches `apps/web/src/lib/api.ts` strictly (`FE_TSC=0`, `FE_BUILD=0`).
3. **Vitest Windows Pool Teardown (`apps/web/vite.config.ts`):**
   - Using `--pool=vmThreads` exited `-1073741819` on Windows teardown even when all tests passed; running `npx vitest run` with the repository's `singleThread: true` thread pool exited cleanly (`FE_VITEST=0`, `18/18` files, `73/73` tests).
4. **Ruff Code Hygiene Across `services/api`:**
   - Fixed `416` safe lint findings (`UP017`, `I001`, `UP037`, `UP035`, `F541`, `C420`, `F401`, `UP012`, `SIM300`), plus targeted manual fixes: timezone-aware `datetime.now(tz=UTC).date()` in `compliance_readiness.py`, `zip(..., strict=True)` in `reconciliation/repository.py`, `raise ... from exc` (`B904`) across `admin/router.py`, `grants/router.py`, `ingestion/router.py`, `ingestion/service.py`, `organizations/router.py`, unambiguous variable names (`E741`) in `documents/router.py`, `RET504`, `F841`, `SIM210`, `SIM118`, `SIM108`, `C416`, and `C402`.
   - Remaining `1,527` Ruff warnings are predominantly line-length formatting (`1,366` `E501`), test/adapter literals (`S608`, `S105`–`S107`, `S104`), and `E402` (intentional Windows event loop setup before imports in `main.py`).
5. **Isolated Step 04 Database Upgraded to `0020`:**
   - `trustsetu_step04_20261227` was upgraded cleanly from `0019` to `0020` so `verify_backend.bat --isolated-e2e` and `verify_tenant_isolation.bat` run on full schema parity.

## 3. New Automated Tests Added in Step 06

- `services/api/tests/unit/test_step06_connectors_reporting_governance.py` (`4` unit tests): host allowlist & World Bank / UN SDG / OGD normalization, CSV formula injection neutralization & watermark, AI governance fail-closed decisions + checksum mismatch detection, review case & disclosure transition guards.
- `services/api/tests/integration/test_step06_reporting_and_governance_workflows.py` (`3` integration tests on `s4` fixture): grant/project CSV exports & cross-tenant `404` concealment, reviewer case CSV/JSON exports & RBAC boundaries, AI Ops rollback guardrails + public JANVISHWAS analytics/search/synthetic isolation.
- `services/api/tests/integration/test_step06_full_integration.py` (`4` integration tests): `/admin/summary`, `/admin/metrics`, `/admin/ai-ops/overview` + ONNX SHA-256 verification, compliance readiness checklist & isolation, workflow notifications read/retry & audit trail, ExplainMyAlert validation guidance + milestone PATCH + JSON exports.
- `apps/web/src/test/step06.test.tsx` (`5` frontend tests): footer `/demo` exclusion, `AdminDashboard`, `NgoDashboard` Compliance Readiness & notification read action, `ProjectDetailPage` Export JSON & Milestone Update modal, and Step 06 AI/ingestion wiring.
- `ml/tests/test_ai_provider_adapters.py` (`3` ML tests): fail-closed provider config validation and adapter tests (`AI_PROVIDER="disabled"` default).

## 4. Backend Coverage Tracing Discovery

- Under default `coverage.py` C tracer on Windows Python `3.13.7` + SQLAlchemy async/greenlet, total reported coverage remained `61%` (`12,780` statements, `4,954` missed), falsely showing lines inside executed `async def` functions as unexecuted (e.g., `compliance_readiness.py` showed `22%`, missing lines `49-260`, despite passing `test_step06_compliance_readiness_and_isolation`).
- Running the same single file (`test_step06_full_integration.py`) with `COVERAGE_CORE=sysmon` (PEP 669 monitoring core) recorded **`68%`** coverage on `compliance_readiness.py`, confirming coroutine lines are actually executing. Full-suite `COVERAGE_CORE=sysmon` measurement is queued for Step 07 baseline reporting.

## 5. Governance & Release Posture

- **`AI_PROVIDER="disabled"`**, **`auto_retrain_enabled=false`**, **`auto_promote_enabled=false`**.
- **Pending Owner Decisions:** `D-16` through `D-22` remain **Pending**; **Production AI deployment: `NO-GO`**; **Live government API integration: `NO-GO`**.
- Primary `trustsetu` database and MinIO persistent volumes are intact and unchanged.
