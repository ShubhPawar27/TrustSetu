# GRANTTRACE_EVALUATION_REPORT.md — TrustSetu360 × JANVISHWAS

**Phase:** Phase 10 — GrantTrace Deterministic Reconciliation  
**Ruleset Version:** `1.0.0` (`D-P10-03`)  
**Date:** 2026-11-25  
**Environment:** Windows local dev · Python 3.13.7 · FastAPI + SQLAlchemy Async · PostgreSQL 16 (Docker)

---

## 1. Golden Financial Verification (`AT-07`)

Evaluated on the seeded **Community Water Access Initiative** (`11111111-1111-1111-1111-111111111111`) grant (`aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa`):

| Metric | Expected Golden Value | Observed API Value | Status |
|---|---|---|---|
| `award_amount` | `1200000.00` (₹12,00,000.00) | `1200000.00` | ✅ EXACT |
| `funds_received` | `1000000.00` (₹10,00,000.00) | `1000000.00` | ✅ EXACT |
| `recognized_expenditure` | `760000.00` (₹7,60,000.00) | `760000.00` | ✅ EXACT |
| `remaining_award` | `440000.00` (₹4,40,000.00) | `440000.00` | ✅ EXACT |
| `remaining_received_funds` | `240000.00` (₹2,40,000.00) | `240000.00` | ✅ EXACT |
| `undisbursed_award` | `200000.00` (₹2,00,000.00) | `200000.00` | ✅ EXACT |
| Draft exclusion (`TXN-2026-006`, `TXN-2026-007`) | `0` findings while `draft` | `0` findings | ✅ EXACT |

---

## 2. Rule Evaluation Verification (`RULE-01` – `RULE-06`)

| Rule | Unit Tests (`test_granttrace_engine.py`) | Integration Verification (`test_phase10_reconciliation.py`) | Outcome |
|---|---|---|---|
| `RULE-01` (Duplicate Invoice, `AT-06`) | Normalized matching (`"  inv-2026  pipe-01 "` == `"INV-2026 PIPE-01"`), blank/None exclusion | Posted duplicate invoice (`inv-dup-01` / `"  INV-DUP-01 "`) triggers `RULE-01` finding with 2 `subject` expenditure records; superseded rows excluded | ✅ PASS |
| `RULE-02` (Budget Overspend) | Multi-project allocation sum, exact boundary `<=`, unallocated category skip | ₹2,30,000 posted vs ₹2,00,000 allocated produces `observed="230000.00"`, `expected="200000.00"`, `difference="30000.00"` | ✅ PASS |
| `RULE-03` (Out-of-Period) | Grant + stricter project inclusive bounds, missing date skip | `2025-12-15` against `2026-04-01`–`2027-03-31` produces `RULE-03` finding | ✅ PASS |
| `RULE-04` (Missing Required Evidence) | Unconfigured=0, absent, ready, quarantined, storage outage safe skip | Threshold `100000.00` flags unlinked ₹1,50,000 item; disappears (`0` `RULE-04` findings) after linking `ready` document | ✅ PASS |
| `RULE-05` (Balance Mismatch) | Golden match, mismatch, missing expenditure (`None`) safe skip | Reported `380000.00` vs calculated `360000.00` produces `difference="20000.00"`; golden `440000.00` produces `0` findings | ✅ PASS |
| `RULE-06` (Invalid Transactions) | Returns `0` findings at reconciliation (`D-P10-02`) | Rejected at ingestion in Phases 8/9 (`test_phase8_expenditures.py`, `test_phase9_csv_imports.py`) | ✅ PASS |

---

## 3. Reproducibility, Failure Recovery & Security Gates

- **Equivalent Run Reuse:** Second `POST .../reconciliations` with identical `input_fingerprint` and `ruleset_version="1.0.0"` returned `HTTP 200`, `reused=true`, and the same `rule_runs.id`.
- **Stale Evaluation Detection:** Adding a `reported_balances` entry flipped existing completed runs to `is_stale=true` on `GET .../reconciliations`; subsequent `POST` generated a new `201` run with updated `input_fingerprint`.
- **Failure Recovery & Concurrency Guard:** Simulated `GrantTraceEngine.run` exception rolled back partial writes, transitioned `rule_runs.status` to `'failed'` with `0` persisted findings, emitted `reconciliation.run_failed`, and allowed clean retry. An active `'running'` row blocked overlapping execution with `409 STATE_CONFLICT`.
- **Tenant Isolation, RLS & Least Privilege:**
  - `401` unauthenticated; `404` concealment for ORG2, `PLATFORM_ADMIN`, and `PUBLICATION_MODERATOR`.
  - Org-scoped Reviewer read `200`, write `403`; grant-scoped Reviewer `200` on assigned grant and `403` on unassigned grant runs.
  - Rate limit (`5 reconciliations / 10 min / org`) enforced (`HTTP 429 RATE_LIMIT_EXCEEDED`).
  - PostgreSQL RLS (`*_org_isolation`) and `trustsetu_app` `REVOKE DELETE` verified on `rule_runs`, `findings`, `finding_records`, and `reported_balances`.

---

## 4. Measured Performance Benchmarks (`test_performance_benchmarks_100_1000_10000_rows`)

Measured via `time.perf_counter()` and `tracemalloc` against live PostgreSQL 16 (end-to-end `POST /organizations/{org_id}/grants/{grant_id}/reconciliations`, batched SQL snapshot + pure Python evaluation + atomic persistence):

| Dataset Size (Posted Rows) | End-to-End Elapsed Time (ms) | Peak Python Traced Memory (MB) | Findings Persisted |
|---|---|---|---|
| **100 rows** | **269.46 ms** | **0.41 MB** | 0 |
| **1,000 rows** | **813.82 ms** | **3.19 MB** | 0 |
| **10,000 rows** | **7,347.11 ms** (~7.35 s) | **30.21 MB** | 0 |

Zero N+1 queries were executed during snapshot construction; memory and runtime scaled sub-linearly-to-linearly across 100× dataset growth.
