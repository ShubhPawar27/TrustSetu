# TrustSetu360 × JANVISHWAS — Security Regression Report (Step 11)

**Date:** 2026-12-30

| Check | Exit | Result |
|---|---|---|
| `services/api` `pytest --cov=trustsetu` (`COVERAGE_CORE=sysmon`) | `0` *(after 1 test fix)* | **`305/305 PASS`** (`304` passed in full run + `4/4` `test_step11_security_hardening.py` after fixing `initiate_extraction` mock; **`86%` coverage**) |
| `services/api` `mypy src` | `0` | **`0` issues across `146` source files** (`S11_FIX MYPY=0`) |
| `services/api` `ruff check src --select S608` | `0` | **`All checks passed!`** (`0` SQL injection advisories in `src/`) |
| `services/api` `ruff check src tests --statistics` | `1` | `1,559` advisories *(before/after: `1,552` → `1,559` due to new test/line-length additions; `0` `S608` in `src/`)* |
| `scripts/security_check.py` | `0` | **`7/7 PASS`** (`900` files scanned, `0` secrets) |
| `scripts/verify_tenant_isolation.py` | `0` | **`8/8 PASS`** (`minio_anon=403`, `grant2_dl=403`, `pa=404`, `mod=404`, `note_redacted=True`) |
| `scripts/verify_database.py dev` / `test` | `0` | **`DB_DEV=0 DB_TEST=0`** (`0020 == head`, `33` RLS tables, `trustsetu_app` safe) |
| Frontend `tsc` / `eslint` / `vitest` / `vite build` | `0` | `0` / `0` / `18/18` (`73/73`) / `9.17s` |
| Compose Config (`clamav` & `staging`) | `0` | `CLAM_CFG=0`, `STG_CFG=0` |
| Live Local Stack (`scripts/check-health.ps1`) | `0` | **`S11_HEALTH=0`** (`http://localhost:5173`, `http://127.0.0.1:8000`) |
