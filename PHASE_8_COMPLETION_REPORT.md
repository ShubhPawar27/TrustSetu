# PHASE_8_COMPLETION_REPORT.md — TrustSetu360 × JANVISHWAS

**Phase:** Phase 8 — Expenditure Ledger and Historical Corrections (`T-8.1`–`T-8.6`)  
**Application Version:** 0.5.0  
**Release Gate Covered:** Gate 3 (Financial Integrity — Expenditure Ledger & Posted Correction History; CSV Import & GrantTrace Reconciliation remain Phases 9–10)  
**Date:** 2026-11-25  
**Status:** ✅ COMPLETE & VERIFIED (Automated Tests + Live HTTP E2E; Interactive Browser UI blocked on Chrome DevTools availability)

---

## 1. Executive Summary

Phase 8 implements the production-oriented expenditure ledger, exact decimal INR financial balance calculations, immutable posted-record protection, and atomic historical correction workflows backed by PostgreSQL 16 (with Row-Level Security and least-privilege `trustsetu_app` grants), S3-compatible private evidence integration (MinIO), FastAPI endpoints, and React/TypeScript frontend workflows.

All backend unit and integration tests (**77 passed, 0 failed**), frontend TypeScript checks (**0 errors**), Vitest component/unit tests (**24 passed, 0 failed**), Vite production build (**776 modules**), security audit (**7/7 passed**, 160 files scanned), live API smoke checks (**10/10 passed**, 40 OpenAPI paths), and live HTTP E2E + backend restart persistence checks passed. Live visual inspection via the Chrome DevTools browser subagent was blocked because local Chrome remote debugging (`DevToolsActivePort`) was unavailable in this environment.

---

## 2. Implemented Deliverables

### 2.1 Database Models & Alembic Migration (`0005_phase8_expenditures.py`)
- Updated `services/api/src/trustsetu/models/finance.py`:
  - Added composite `(organization_id, id)` uniqueness (`import_batches_org_id_uq`) on `ImportBatch`.
  - Added `idempotency_key` and `correction_reason` columns to `Expenditure`, nonblank checks, `expenditure_import_consistency_check`, `expenditure_correction_reason_required`, and composite scoped foreign keys `expenditures_org_supersedes_fk` and `expenditures_org_import_batch_fk`.
- Created and applied Alembic migration `services/api/alembic/versions/0005_phase8_expenditures.py` (`0004 -> 0005 (head)`):
  - Added partial unique indexes `expenditures_org_supersedes_uq` (preventing duplicate active replacement rows for the same superseded expenditure) and `expenditures_org_idem_uq` (scoped idempotency).
  - Added query indexes covering status, grant, project, and expense date filtering.
  - Enabled PostgreSQL Row-Level Security (`expenditures_org_isolation`) and revoked `DELETE` on `expenditures` from `trustsetu_app`.

### 2.2 Financial Calculations & Backend APIs
- **`services/api/src/trustsetu/modules/accounting/calculations.py`:**
  - Extended `GrantFinancialMetrics` with `posted_expenditure_count`, `award_utilization_pct`, `received_utilization_pct`, `_compute_utilization_pct`, and `get_organization_financial_summary` aggregations per grant, project, and budget-vs-actual category.
  - Excludes `draft`, `superseded`, and `void` entries from `recognized_expenditure` while preserving negative overspent/overdrawn balances without zero-clamping.
- **`services/api/src/trustsetu/modules/accounting/router.py`:**
  - `GET /api/v1/organizations/{org_id}/expenditures` & `POST /api/v1/organizations/{org_id}/expenditures`: filters by grant, project, status, category, date range, and text query; validates positive 2-decimal `INR` amounts (`Decimal`), rejects `extra="forbid"` body overrides (such as `organization_id`), enforces idempotency replay/conflict handling, retains duplicate-looking `invoice_reference` candidates (no uniqueness constraint on `invoice_reference`), and records `expenditure.created` / `expenditure.posted` audit events.
  - `GET /api/v1/organizations/{org_id}/expenditures/{expenditure_id}` & `PATCH /api/v1/organizations/{org_id}/expenditures/{expenditure_id}`: returns linked evidence and `correction_chain`; restricts `PATCH` edits and transitions (`draft -> posted`, `draft -> void` per `D-P8-01`) strictly to `draft` records while returning `409 STATE_CONFLICT` for `posted`, `superseded`, or `void` expenditures.
  - `POST /api/v1/organizations/{org_id}/expenditures/{expenditure_id}/corrections`: uses `SELECT ... FOR UPDATE` row locking to atomically mark the original `posted` row `superseded` and insert a replacement `posted` row linked via `supersedes_expenditure_id` with mandatory `correction_reason`, preserves historical evidence on the original record, optionally carries forward `evidence_links` (`carry_forward_evidence`), and logs `expenditure.corrected`.
  - Enforces organization isolation (`404` concealment across orgs, `403` for non-write roles) and grant/project-scoped reviewer read-only filtering.
- **`services/api/src/trustsetu/modules/documents/router.py`:**
  - Extended `_resolve_reviewer_scopes`, `_scope_filter_clause`, and `_enrich_evidence_links` so grant- or project-scoped reviewers can view and download private evidence linked to in-scope expenditures.

### 2.3 Frontend Components & Workflows (`apps/web/src/`)
- Updated `src/lib/api.ts` with Phase 8 DTOs (`GrantFinancialSummaryDto`, `OrgFinancialSummaryDto`, `ExpenditureDto`) and `expendituresApi`.
- Added `src/pages/ngo/ExpendituresPage.tsx` (summary metrics, filters, pagination, and Record Expenditure modal) and `src/pages/ngo/ExpenditureDetailPage.tsx` (metadata, Draft Edit/Post/Void actions, `EntityEvidenceSection` attachment panel, and Historical Correction workflow + linked correction chain).
- Updated `src/components/EntityEvidenceSection.tsx` (added `'expenditure'` `targetType`), `src/pages/ngo/NgoDashboard.tsx`, `src/pages/ngo/GrantDetailPage.tsx`, `src/app/shells/NgoShell.tsx`, `src/app/shells/ReviewerShell.tsx`, and `src/App.tsx`.

---

## 3. Verification Evidence

| Check | Command / Scope | Observed Outcome |
|---|---|---|
| Database Migration | `python -m alembic current` | `0005 (head)` on live PostgreSQL 16 |
| Backend Unit & Integration Suite | `python -m pytest -v` (in `services/api`) | **77 passed, 0 failed** (44.03s; includes 4 `test_calculations.py` unit tests & 6 `test_phase8_expenditures.py` live PG + MinIO tests covering Golden ₹12L/₹10L/₹7.6L & ₹50k→₹45k correction = ₹7.55L, concurrency/rollback, RLS/`trustsetu_app`, and reviewer scope) |
| Frontend Typecheck | `node .\node_modules\typescript\bin\tsc --noEmit` | **Exit 0 (0 errors)** |
| Frontend Unit & UI Tests | `node .\node_modules\vitest\vitest.mjs run` | **4 test files, 24 passed, 0 failed** (`phase8.test.tsx` 3 tests, `phase7.test.tsx` 5 tests, `components.test.tsx` 8 tests, `lib.test.ts` 8 tests) |
| Frontend Production Bundle | `node .\node_modules\vite\bin\vite.js build` | **Exit 0**, `776 modules transformed`, `dist/` emitted cleanly |
| Security Audit Script | `python d:\Projects\TrustSetu360\scripts\security_check.py` | **7/7 checks passed** (`160 files inspected, zero secrets found`, `trustsetu_app` verified) |
| Live API Verification | `python d:\Projects\TrustSetu360\scripts\verify_api_live.py` | **10/10 checks passed** (`40 paths documented`, auth cookies, CSRF, public snapshot isolation) |
| Live HTTP E2E & Restart Persistence | `live_e2e_verify.py` against `run_server.py` (`:8000`) & Vite (`:5173`) | **Passed**: Vite HTML & `/api/v1` proxy 200; posted `TXN-LIVE-E2E` (`50000.00`), uploaded PDF evidence & corrected to `45000.00` (`recognized=805000.00`); restarted backend process and confirmed persisted `805000.00`, `superseded`/`posted` states, `chain_len=2`, evidence download 200, and `expenditure.corrected` audit event; cleaned up restoring seeded `760000.00` |
| Interactive Browser UI E2E | Browser subagent (`Phase 8 Browser Verifier`) | **BLOCKED** — Chrome DevTools connection failed (`DevToolsActivePort` missing in `User Data`); live UI component behavior verified via Vitest (`phase8.test.tsx`) and live HTTP proxy verification |

---

## 4. Scope Boundaries & Next Phase

- **Out of Scope / Deferred:** Bulk CSV import upload/validation/commit UI (`Phase 9`, `T-9.1`–`T-9.6`, `FR-06.2`–`FR-06.4`, `FR-06.8`) and GrantTrace reconciliation rules `RULE-01`–`RULE-06` (`Phase 10`). `import_batch_id` and `source_row_number` columns are preserved for Phase 9, and duplicate-looking `invoice_reference` values remain permitted without uniqueness rejection.
- **Next Implementation Phase:** **Phase 9 — Bulk Expenditure Import (CSV)** (`TASKS.md` `T-9.1`–`T-9.6`).
