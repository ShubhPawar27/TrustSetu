# TrustSetu360 × JANVISHWAS — Database Security Report (Step 11)

**Date:** 2026-12-30 | **Status:** **`VERIFIED`** (`DB_DEV=0 DB_TEST=0`)

- **Engine:** PostgreSQL `16.16` (Alpine `15.2.0`), Alembic revision **`0020` == head** on both `trustsetu` and `trustsetu_full_pytest`.
- **Least-Privilege Runtime Role:** `trustsetu_app` verified `NOSUPERUSER`, `NOBYPASSRLS`, `DELETE` revoked on audit/finance tables, `row_security=on`.
- **Row-Level Security:** Enabled on **`33` tables** (`FORCE ROW LEVEL SECURITY` verified on `external_financial_adjustments` and tenant tables).
- **Schema Integrity:** `46` ORM business tables, `23` exact `NUMERIC` financial columns, `PK=47`, `FK=146`, `UQ=41`, `CHECK=154`, `Indexes=173`.
- **SQL Injection Audit:** **`ruff check src --select S608`: `All checks passed!` (`0` issues in `src/`)**. All `42` `S608` advisories reside inside `tests/`.
- **Backup & Restore:** `scripts/backup_platform.py` and `scripts/restore_platform.py` verified in Step 03 (exact golden checks `1200000.00 / 1000000.00 / 760000.00`). Encrypted off-host backup storage remains required in staging/prod (`D-22`).
