# TrustSetu360 × JANVISHWAS — Step 05 Backend Verification & Test Results

**Date:** 2026-12-28  
**Migration Head:** `0019` (`47` base tables, `33` RLS tables / `13` `FORCE RLS`)  
**Primary Dev Database (`trustsetu`):** `0` mutations (`19,161` rows preserved; verified pre- and post-testing + coordinated backup [backup_20261228T050340Z](file:///d:/Projects/TrustSetu360/backups/backup_20261228T050340Z/backup_manifest.json))

---

## 1. Master Test & Verification Summary (`TEST SUMMARY`)

| Verification Suite / Command | Scope | Passed | Failed | Skipped | Duration | Environment / Target | Exit Code |
|---|---|---|---|---|---|---|---|
| Backend Static Checks (`pip check`, `compileall`, `ruff --select F821`) | All backend packages & Python AST/forward-refs | All checks | `0` | `0` | `<10s` | `services/api/.venv` (`Python 3.13.7`) | `0` |
| Backend Type Safety (`mypy src`) | Strict typing (`mypy.strict = true`) | `144` source files | `0` | `0` | `—` | `services/api/src` | `0` |
| Backend Unit Suite (`pytest tests/unit -q`) | Pure financial, security, CSV, state machine, Windows cleanup | `168` | `0` | `0` | `14.22s` | `services/api/.venv` | `0` |
| Full Backend Suite (`pytest --cov=trustsetu --cov-report=term-missing -v`) | `168` unit + `117` integration tests (`285` total; `72` httpx warnings) | `285` | `0` | `0` | `228.91s` (`3m48s`) | `trustsetu_full_pytest` + MinIO `private-evidence` | `0` |
| Step 05 Runtime Integration (`test_step05_backend_runtime.py`) | Readiness/500 headers, session/CSRF/CORS/prod logs, 6-format ingestion, AI/Gov gates | `4` (in full `285`) | `0` | `0` | `—` | `trustsetu_full_pytest` + MinIO | `0` |
| Windows Handle Cleanup Unit Tests (`test_step05_windows_cleanup.py`) | Venv process-tree reap + `WinError 32` retry / strict non-suppression | `2` (in `168` unit) | `0` | `0` | `7.16s` | `services/api/.venv` | `0` |
| ML & Governance Suite (`ml/.venv pytest -v`) | ProofExtract OCR, ExplainMyAlert, AskJANVISHWAS ONNX, AnomalyLab, MLOps | `121` | `0` | `0` | `101.51s` (`1m41s`) | `ml/.venv` (`Python 3.13.7`, CPU offline) | `0` |
| ML Artifact Verification (`step05_verify_ml_artifacts.py`) | SHA-256 AnomalyLab `exp_15_5_001`, AskJANVISHWAS & ProofExtract manifests | All OK | `0` | `0` | `—` | `ml/artifacts/*` | `0` |
| Frontend Unit/UI (`apps/web npx vitest run`) | All `17` frontend test files incl. branding, workspaces, AI/Integrations UI | `68` | `0` | `0` | `18.36s` | `apps/web` (`jsdom`) | `0` |
| Frontend Build & Static (`tsc --noEmit`, `eslint --max-warnings 0`, `vite build`) | Strict TypeScript, zero-warning ESLint, `830`-module Vite production bundle | `830` modules | `0` | `0` | `12.82s` build | `apps/web/dist` | `0` |
| Repo Infrastructure & DB Verifiers (`verify_infra`, `verify_database dev`, `verify_database test`) | Docker PG `16.16` + MinIO, `0019` head, `46` ORM parity, `33` RLS, `trustsetu_app` | All checks | `0` | `0` | `—` | `trustsetu` & `trustsetu_full_pytest` | `0` |
| Tenant Isolation Verifier (`verify_tenant_isolation.bat`) | Cross-org, RBAC, reviewer scope, `12L/10L/7.6L`, MinIO, JANVISHWAS | `8/8` checks | `0` | `0` | `—` | `trustsetu_step04_20261227` + MinIO | `0` |
| Live Dev Read-Only Verifier (`verify_backend.bat`) | Live server (`127.0.0.1:8000`) `/health`, `/ready`, `/openapi.json` (`125`/`154`), CORS, `401` | `8/8` checks | `0` | `0` | `—` | `http://127.0.0.1:8000` (read-only) | `0` |
| Isolated Live TCP E2E (`verify_backend.bat --isolated-e2e`) | Dynamic Uvicorn processes (`testing/dev` HTTP + `production` `503`/JSON log probe) + cleanup | `21/21` checks | `0` | `0` | `~40s` | `trustsetu_step04_20261227` (`84` rows restored) | `0` |
| Security & Secret Audit (`scripts/security_check.py`) | `.gitignore`, `.env.example`, `810` source files secret scan, DB privileges, audit redaction | `7/7` checks | `0` | `0` | `—` | Repository (`810` files) + PG `trustsetu` | `0` |
| Coordinated Backup & Restore TOC (`scripts/backup_platform.py`) | `pg_dump -Fc` + `102` MinIO objects + SHA-256 verification + `pg_restore --list` | `102` objects / `562` TOC lines | `0` | `0` | `9.356s` | `backups/backup_20261228T050340Z` | `0` |
| Read-Only Browser Smoke (`browser` subagent vs preview `5173` + `8000`) | `/`, `/ngos`, `/ask`, `/login` (`0` console errors); `/api/v1/docs` (`200` HTML; CDN blocked by CORP) | `4/4` FE pages + `/docs` `200` | `0` server `500` | Authenticated UI E2E deferred to Step 06 | `—` | Temp Vite `5173` + live `8000` | `—` |

> **Backend Code Coverage (`pytest --cov=trustsetu`):** `12,518` statements traced, `4,832` missed (`61%` aggregate line coverage across `services/api/src`), with `100%` model, security, audit, and rule evaluation core coverage. Full repository `ruff check src tests --statistics` reports `1,821` pre-existing stylistic/S-rule findings (primarily `1,335` `E501` line-length and `152` `UP017` UTC alias notices) and **`0` critical `F821` undefined-name errors**.

---

## 2. Primary Dev Database Preservation & Integrity Evidence (`trustsetu`)

Verified identically before Step 05 mutations (`19,161` rows) and after all Step 05 testing:
- **Alembic Revision:** `0019` · **Base Tables:** `47` · **Total Rows:** **`19,161`** (`0`-row delta).
- **Environment Isolation (`real_world` vs `synthetic_demo`):**
  - `organizations`: `243` `real_world`, `100` `synthetic_demo` (`343` total).
  - `grants`: `1` INR `real_world` (`1,200,000.00`), `850` USD `real_world` (`78,276,544,698.00`), `270` INR `synthetic_demo` (`3,720,500,000.00`), `30` USD `synthetic_demo` (`2,818,000.00`).
  - `funding_receipts`: `1,898` `real_world` (`100,420,242.00`), `1,750` `synthetic_demo` (`3,634,246,333.10`).
  - `expenditures`: `real_world` [`5` posted INR `760,000.00`, `2` draft INR `40,000.00`, `1` void INR `4,250.50`, `2,100` posted USD `238,569,097.00`]; `synthetic_demo` [`1,200` posted INR `58,371,424.00`, `150` draft INR `7,575,828.00`, `150` posted USD `7,116,980.00`].
  - `external_financial_adjustments`: `809` USD rows preserving IATI types (`1`: `cash_refund` `-217,131.00`, `11`: `commitment_reduction` `-387,626.00`, `2`: `commitment_reduction` `-331,915.00`, `4`: `expenditure_adjustment` `-666,816.00`).
  - `grant_installments`: separated cleanly by currency (`INR`: `1,225` received `2,816,016,666.43`, `350` released `815,466,666.77`; `USD`: `175` received `2,762,999.90`, `974` released `50,492,823.00`).
