# Step 03 Database Verification & Integration Test Results

**Execution Date:** 2026-12-26  
**Target Environment:** Docker `trustsetu360-db-1` (`PostgreSQL 16.16`) & isolated test databases (`trustsetu_full_pytest`, `trustsetu_step03_clean_20261226`, `trustsetu_step03_restore_20261226`).  
**Primary Dev Database (`trustsetu`):** Read-only audited; `0` row differences across all `47` tables (`19,161` rows preserved).

---

## 1. Automated Verification Commands & Outcomes

| Suite / Check | Target | Result | Exit Code | Notes |
|---|---|---|---|---|
| `services\api\.venv\Scripts\python.exe -m pytest -v --tb=short` | `trustsetu_full_pytest` | **`257 passed, 0 failed, 0 skipped`** (`129.93s`) | `0` | `72` httpx `DeprecationWarning`s (`cookies=<...>` in older phase tests) |
| `pytest tests/integration/test_phase17_1_hardening.py -v --tb=short` | `trustsetu_full_pytest` | **`6 passed`** (`11.26s`) | `0` | Repaired missing fixtures + `Secure` cookie + `try...finally` cleanup |
| `services\api\.venv\Scripts\python.exe -m mypy src` | `services/api/src` | **`Success: no issues found in 144 source files`** | `0` | Clean |
| `python -m compileall -q services\api\src services\api\alembic scripts` | Codebase syntax | **`0` errors** | `0` | Clean |
| `verify_database.bat dev` | `trustsetu` | **`DATABASE VERIFICATION PASSED (ALL CHECKS OK)`** | `0` | Schema, `0019` head, `46` ORM parity, `33` RLS, `trustsetu_app` |
| `verify_infra.bat` | Docker / PG / MinIO | **`INFRASTRUCTURE VERIFICATION PASSED (ALL CHECKS OK)`** | `0` | Healthy PG & MinIO (`88` private objects) |

---

## 2. Database Integrity, Constraints, RLS & DR Drills (`trustsetu_step03_clean_20261226` & `trustsetu_step03_restore_20261226`)

| Verification Drill | Assertions Executed | Outcome |
|---|---|---|
| Clean Migration (`0001 -> 0019`) + Idempotency | Fresh `alembic upgrade head` (`exit 0`) + repeat `alembic upgrade head` (`exit 0`) + `alembic check` (`0` missing tables/columns) | PASS |
| Python Decimal & Financial Money Validation | `parse_api_money` rejects `float`, `>2dp`, negative, `NaN`, empty string, `0.00` (`allow_zero=False`) | PASS |
| Golden Reconciliation Math (`12L / 10L / 7.6L`) | SQL + `calculate_grant_financial_metrics`: `award=1200000.00`, `received=1000000.00`, `recognized_exp=760000.00`, `remaining_award=440000.00`, `remaining_received=240000.00`, `undisbursed=200000.00` | PASS |
| Negative DB Constraints (`12` violations) | Case-insensitive duplicate email (`23505`), duplicate active membership (`23505`), invalid project/grant dates (`23514`), negative/zero expenditure (`23514`), lowercase currency (`23514`), cross-org grant/project FKs (`23503`), orphan project delete (`23503`), duplicate funding receipt (`23505`), self-superseding expenditure (`23514`) | PASS (`12/12` rejected) |
| Query Plan Index Verification (`EXPLAIN`) | Verified index plans utilizing `expenditures_org_status_date_idx` and `public_snapshots_pub_geo_sector_idx` | PASS |
| Concurrency Race & Transaction Rollback | 4 concurrent receipt inserts yielded `['COMMITTED', 'UNIQUE_VIOLATION', 'UNIQUE_VIOLATION', 'UNIQUE_VIOLATION']`; explicit rollback left `0` partial writes | PASS |
| `trustsetu_app` RLS & Revoked Privileges | `row_security='on'`, `0` rows without GUC, strict Org A vs Org B isolation inside TX, `InsufficientPrivilege` on `DELETE` across `grants`, `funding_receipts`, `budget_allocations`, `expenditures`, `audit_events`, `external_financial_adjustments`, `ml_model_events` | PASS |
| Coordinated `pg_dump` / `pg_restore` Drill | Dev `pg_dump` (`1,971,147` B, `562` TOC lines); synthetic clean dump (`283,841` B) restored cleanly into `trustsetu_step03_restore_20261226` (`exit 0`, `47` tables, `0019`, golden grant `1200000.00`); temp DBs dropped cleanly | PASS |

---

## 3. Defects Found & Resolved in Step 03

| ID | File | Root Cause | Resolution | Verification |
|---|---|---|---|---|
| `BUG-03-01` | [env.py](file:///d:/Projects/TrustSetu360/services/api/alembic/env.py) | Imported only 4 model modules instead of all `46` models in `trustsetu.models` | Updated to `import trustsetu.models` | `alembic check` + `verify_database.bat dev` (`46` parity) |
| `BUG-03-02` | [conftest.py](file:///d:/Projects/TrustSetu360/services/api/tests/conftest.py) | Lacked fail-closed runtime database identity guard | Added assertion blocking `trustsetu`, `postgres`, or blank DB names | Verified `conftest.py` active in `257/257` pytest run |
| `BUG-03-03` | [test_phase17_1_hardening.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_phase17_1_hardening.py) | Previously unexecuted file referenced non-existent `db_session`/`async_client`/`seeded_users` fixtures, checked `"signature"` before `"Binary null bytes"`, omitted `https://test` Secure cookie & CSRF headers, ignored `SOURCE_REVIEW_REQUIRED` real-world upload guard, hit `public_snapshots_one_published_uq` on `ORG1_ID`, and lacked cleanup | Rewrote fixtures inline using `AsyncSessionLocal`/`ASGITransport`/`_login` + CSRF + `https://test`, tested both real-world `409` gate and synthetic IATI commit, switched synthetic RLS probe to `ORG2_ID`, and added `try...finally` cleanup | `6/6` in file; `257/257` full backend pytest passed |
