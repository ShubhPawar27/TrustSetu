# FINANCIAL VERIFICATION REPORT — TrustSetu360 × JANVISHWAS (Phase 14)

**Date:** 2026-11-27 · **Scope:** Golden INR Accounting Invariants (`FIN-01`–`FIN-12`), Decimal Arithmetic, Corrections, CSV Imports, & GrantTrace Deterministic Rules

---

## 1. Exact Monetary Architecture & Precision Controls

- **Storage & Types:** PostgreSQL `NUMERIC(18,2)` columns across `grants`, `funding_receipts`, `budget_allocations`, `expenditures`, `reported_balances`, `public_snapshot_items`; `Decimal` arithmetic (`ROUND_HALF_UP` / `0.01` quantization where applicable) inside `services/api/src/trustsetu/modules/accounting/calculations.py`; string serialization (`"1200000.00"`) across all `/api/v1` payloads; `CHAR(3) = 'INR'` enforced by DB check constraints.
- **Immutability & History:**
  - `expenditures`: `REVOKE DELETE ON expenditures FROM trustsetu_app`; posted records reject direct `PATCH` (`409 STATE_CONFLICT`) and accept changes solely via `POST /expenditures/{id}/corrections` (`supersedes_expenditure_id`, `correction_reason`).
  - `budget_allocations`: versioned revisions (`revision_number`, `is_current`) ensure only the latest active allocation enters calculations while preserving history.
  - `funding_receipts`: idempotent retry via `(organization_id, grant_id, idempotency_key)` uniqueness.

---

## 2. Golden Arithmetic Verification (`FIN-01` – `FIN-12`)

Verified across unit tests (`test_calculations.py`), live PostgreSQL E2E tests (`test_phase6_finance.py`, `test_phase8_expenditures.py`, `test_phase9_csv_imports.py`, `test_phase10_reconciliation.py`, `test_phase14_release_verification.py`), and disaster-recovery verification (`restore_platform.py`):

| Formula / Metric | Seeded Fixture Computation | Verified Exact Output |
|---|---|---|
| Total Grant Awarded (`FIN-01`) | `SUM(grants.award_amount)` | **`₹12,00,000.00`** (`"1200000.00"`) |
| Funds Received (`FIN-02`) | `SUM(funding_receipts.amount)` | **`₹10,00,000.00`** (`"1000000.00"`) |
| Recognized Expenditure (`FIN-04`) | `SUM(expenditures.amount WHERE status='posted')` (excludes `draft`, `superseded`, `void`) | **`₹7,60,000.00`** (`"760000.00"`) |
| Remaining Award (`FIN-01`) | `award_amount - recognized_expenditure` | **`₹4,40,000.00`** (`"440000.00"`) |
| Remaining Received Funds (`FIN-02`) | `funds_received - recognized_expenditure` | **`₹2,40,000.00`** (`"240000.00"`) |
| Undisbursed Award (`FIN-03`) | `award_amount - funds_received` | **`₹2,00,000.00`** (`"200000.00"`) |
| CSV Import Batch (`FIN-05`/`AT-05`) | Phase 9 `50,000.00` valid batch (`7,60,000 + 50,000`) | **`₹8,10,000.00`** (`"810000.00"`) |
| Phase 14 42-Step Isolated Fixture | Award `12,00,000` - Received `10,00,000` - Posted/Corrected/CSV `7,60,000` | **`440000.00`** / **`240000.00`** / **`200000.00`** |

*(Extended synthetic verification script `scripts/seed_golden_extended.py` adds realistic multi-condition NGO scenarios including a ₹50,000 CSV batch, a corrected superseding entry, an unusual ₹1,85,000 solar filtration unit without triggering false fraud verdicts, and a ₹32,000 logistics entry without evidence, explicitly distinct from the canonical `seed_demo.py` baseline.)*

---

## 3. Deterministic GrantTrace Rules (`RULE-01` – `RULE-06`, AI-Free)

Verified in `test_granttrace_engine.py`, `test_fingerprints.py`, `test_phase10_reconciliation.py`, and `test_phase14_release_verification.py`:
- **`RULESET_VERSION = "1.0.0"`**, zero LLM/ML dependencies (`AI_PROVIDER = "disabled"`).
- **Reproducibility (`FIN-10`):** Canonical SHA-256 `input_fingerprint` reuses identical completed evaluations (`HTTP 200`, `reused=true`), prevents concurrent overlapping runs (`409 STATE_CONFLICT`), marks runs `is_stale=true` on subsequent financial mutations, and rolls back safely on errors leaving zero partial findings.
- **Rules Verified:**
  - `RULE-01`: Normalized duplicate invoice reference candidates.
  - `RULE-02`: Budget category overspend across current revisions (skips unallocated categories).
  - `RULE-03`: Expense date outside inclusive grant/project period bounds.
  - `RULE-04`: Missing required evidence only when explicit config exists (distinguishing `absent`, `quarantined`, `present`, `storage_unavailable`). Note: `GRANTTRACE_EVIDENCE_THRESHOLD` env override is not currently exposed as a field on `Settings` (`input_snapshot.py:441`), so threshold defaults to explicit rule request parameters.
  - `RULE-05`: Balance mismatch against explicit `reported_balances` rows (skips when absent; preserves null vs zero).
  - `RULE-06`: Invalid financial amounts, currencies, and dates rejected at ingestion time.
- **Scale Optimization (`Step 23`):** Column-projected snapshot queries + SQL `JOIN` on `EvidenceLink` in `input_snapshot.py` lowered 10,000-row evaluation time from `6360.05 ms` / `30.22 MB` to **`4352.21 ms` / `19.33 MB`** (`15/15` unit+integration GrantTrace tests pass in `18.62s`).
