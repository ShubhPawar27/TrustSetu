# TrustSetu360 × JANVISHWAS — Full Regression Report (Step 12)

**Date:** 2026-12-30  
**Scope:** Fresh, end-to-end verification executed during Step 12 (zero historical numbers recycled).

| Check | Exit | Result |
|---|---|---|
| Backend `pytest --cov=trustsetu` (`COVERAGE_CORE=sysmon`) | `0` | **`305 passed, 0 failed, 72 warnings`** in `237.90s` (**`86%` coverage**; `12,913` stmts, `1,823` missed, `63` files at 100%) |
| Backend `mypy src` | `0` | **`Success: no issues found in 146 source files`** |
| Backend `ruff check src --select S608` | `0` | **`All checks passed!`** (`0` SQLi advisories in `src/`) |
| Backend `ruff check src tests --statistics` | `1` | **`1,559` advisories** (`1,404` `E501`, `42` `S608` in `tests/`, `32` `E402`, `16` `ARG001`, `13` `S107`, `10` `ARG002`, `8` `S105`, `7` `S106`, others) |
| ML `pytest` | `0` | **`124 passed, 0 failed`** in `113.96s` |
| Frontend `tsc --noEmit` | `0` | **`0` errors** |
| Frontend `eslint src` | `0` | **`0` errors** |
| Frontend `vitest run` | `0` | **`18/18` test files · `73/73` tests passed** in `36.70s` |
| Frontend `vite build` | `0` | **Built cleanly in `17.51s`** (`index-*.js` `335.81 kB` / `105.71 kB` gzip; `BarChart-*.js` `385.53 kB` / `106.22 kB` gzip) |
| `verify_database.py dev` | `0` | **PASS** (`trustsetu`, PG `16.16`, Alembic `0020`, `46` tables, `33` RLS, `trustsetu_app`) |
| `verify_database.py test` | `0` | **PASS** (`trustsetu_full_pytest`, PG `16.16`, Alembic `0020`, `46` tables, `33` RLS, `trustsetu_app`) |
| `verify_tenant_isolation.py` | `0` | **`8/8 PASS`** (`trustsetu_step04_20261227`) |
| `security_check.py` | `0` | **`7/7 PASS`** (`924` files scanned, `0` secrets) |
| `verify-models.ps1` | `0` | **`4/4 PASS`** (`all_ok: true`) |
| `start-local.ps1` / `check-health.ps1` / `verify-installation.ps1` / `stop-local.ps1` | `0` | **ALL PASS** (`ready=True`, Alembic `0020`) |
| Docker Compose configs (`dev`, `clamav`, `mlops`, `staging` w/ placeholder) | `0` | **ALL PASS** (staging fails closed without `POSTGRES_PASSWORD`) |
| `NYAYASETU` source scan | `0` | **`0` matches** across `apps/web/src`, `services/api/src`, `ml/src` |
| Live `docker build` (`api` & `web`) | — | **`BLOCKED_RESOURCE`** (`0.73 GB` free host RAM) |
| Live ClamAV daemon container | — | **`BLOCKED_EXTERNAL`** (`0.73 GB` free host RAM; `>= 4 GB` recommended) |
| Playwright E2E | — | **Not re-run in Step 12** (no UI changes made in Step 12; last full pass `7/7` in Step 10) |
