# TrustSetu360 × JANVISHWAS — Test Report

**Verification Scope:** Phase 17 Real-World Data Integration, Universal Multi-Format Ingestion (`CSV`, `XLSX`, `JSON`, `XML-IATI`, `PDF`, `manual`, `REST API`), Extended GrantTrace Rules (`RULE-01`–`RULE-10`), `real_world` vs. `synthetic_demo` Isolation, Frontend Updates, ML Regression, Live API Health, and Security Audit.  
**Scope Exclusion:** Zero `NYAYASETU` modules, routes, or test cases exist in the verified repository.

---

## 1. Executive Test Matrix

| Suite / Gate | Command / Harness | Result | Notes |
|---|---|---|---|
| **Backend Static Type Check** | `mypy src` (inside `services/api`) | **PASS** — `Success: no issues found in 144 source files` (`exit code 0`) | Executed post-final backend edits |
| **Backend Full Regression Suite** | `pytest` across `services/api/tests` on isolated fresh DB `trustsetu_full_pytest` (migrated `0001 -> 0018`, seeded via `seed_demo.py`, connected to live MinIO `.env`) | **250 passed, 0 failed, 0 skipped** (`74 warnings` in `182.64s`) | Includes `test_phase15_2_scanned_png_rapidocr_end_to_end` and 6 new Phase 17 integration tests |
| **Phase 17 Real-Data & Ingestion Integration** | `services/api/tests/integration/test_phase17_real_data_and_ingestion.py` | **6 passed, 0 failed** | Executed both standalone and inside full 250-test run |
| **ML / AnomalyLab / AI Regression** | `pytest` across `ml/tests` | **121 passed, 0 failed** (`194.49s`, `exit code 0`) | Full ML verification post-Phase 17 changes |
| **Frontend TypeScript Check** | `tsc --noEmit` (`apps/web`) | **PASS** (`0` errors, `exit code 0`) | Covers updated `api.ts`, `UniversalIngestionPanel.tsx`, and all modified pages |
| **Frontend ESLint** | `eslint . --max-warnings 0` (`apps/web`) | **PASS** (`0` errors, `0` warnings) | Strict zero-warning policy |
| **Frontend Unit & Component Tests** | `vitest run` (`apps/web`) | **16 test files passed, 64 tests passed** (`25.15s`) | Includes 3 Phase 17 tests in `src/test/phase17.test.tsx` |
| **Frontend Production Bundle** | `vite build` (`apps/web`) | **PASS** (`828 modules transformed`, `14.23s`) | Production asset build verified |
| **Live API Contract Verification** | `scripts/verify_api_live.py` against `http://localhost:8000` | **10/10 passed** | `GET /health -> 200`; `GET /api/v1/openapi.json -> 200 OK (125 paths documented)`; missing public NGO returns `404` |
| **Phase 2 Security Audit** | `scripts/security_check.py` | **7/7 PASSED** (`769 files inspected, zero secrets found`) | `.gitignore`, `.env.example`, secrets scan, DB least-privilege role `trustsetu_app`, audit sanitization |
| **Live Browser E2E (`chrome_devtools` MCP)** | Browser subagent against `http://localhost:5173` | **NOT_RUN / BLOCKED** | `chrome_devtools` MCP reported Chrome remote debugging not active (`DevToolsActivePort` missing at `C:\Users\Dell\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`) |

---

## 2. Backend Details & Phase 17 Coverage

### 2.1 Environment & Isolation Notes
- Earlier integration test suites (Phases 6–13) delete non-seeded rows in whichever PostgreSQL database `DATABASE_URL` targets.
- To preserve the populated live `trustsetu` database (`real_world` + `synthetic_demo` datasets), full backend regression ran against an isolated clean PostgreSQL database `trustsetu_full_pytest`, migrated cleanly from revision `0001` through `0018` and initialized with `seed_demo.py`, with MinIO credentials loaded cleanly from `.env`.
- All 250 tests passed with **0 skipped** and **0 failed**, including MinIO object storage and RapidOCR scanned PNG end-to-end extraction (`test_phase15_2_scanned_png_rapidocr_end_to_end`).

### 2.2 Phase 17 Integration Test Cases (`test_phase17_real_data_and_ingestion.py`)
1. Cross-organization and unauthorized access denial on universal ingestion and installment endpoints.
2. Multi-currency international grant creation (`funding_category=international_development`, positive `inr_conversion_rate`) and INR normalization math.
3. Grant installment creation & accounting consistency.
4. Universal multi-format ingestion workflow (`CSV` / `JSON` / `XML-IATI` / `XLSX` / `PDF` / `manual`) preview + commit + batch rollback + idempotency.
5. Extended expenditure filtering (`financial_year`, `payment_method`, `currency`, `data_origin`, `sort_by`) and `CSV`/`JSON` export.
6. Public disclosure `environment_scope` isolation & production fail-closed guard refusing `synthetic_demo` approval when `APP_ENV == "production"`.

---

## 3. Live Database State Verified

Queried against active PostgreSQL database `trustsetu` after all ingestion, seeding, and test runs:

| Scope (`environment_scope`) | Orgs | Projects | Grants | Transactions | Docs | Findings | Review Cases |
|---|---|---|---|---|---|---|---|
| `real_world` | `243` | `851` | `851` | `4,980` (`1,898` receipts, `974` installments, `2,108` expenditures) | `1` | `0` | `0` |
| `synthetic_demo` | `100` | `250` | `300` | `5,000` (`1,750` receipts, `1,750` installments, `1,500` expenditures) | `500` (`is_synthetic_demo=true`) | `150` (`RULE-01`–`RULE-10`) | `100` |

---

## 4. Live Ingestion Runs Observed

Executed via `scripts/ingest_real_world_data.py` against official public endpoints:
- `data_sources` registry populated with `12` cataloged entries.
- `world_bank_india` (World Bank Projects API): `committed=350, valid=350, dup=0`.
- `iati_public_xml` (UNICEF / IATI Public XML): `committed=500, valid=500, dup=0`.
- `un_sdg_india` (UN SDG India Indicator API): `committed=196, valid=196, dup=4`.
- Portals gated by CAPTCHA, interactive OAuth/MOU, or login walls (e.g., NGO Darpan / FCRA Online / MCA21 / GeM / PFMS authenticated feeds) remain cleanly documented in `GOVERNMENT_INTEGRATION_STATUS.md` as manual import / deferred external integrations without credential bypass.

---

## 5. Browser E2E Verification Status

- Live runtime daemons are active on `http://0.0.0.0:8000` (FastAPI/Uvicorn) and `http://localhost:5173/` (Vite), backed by healthy Docker containers `trustsetu360-db-1` and `trustsetu360-minio-1`.
- Interactive browser UI checks via `chrome_devtools` MCP returned **BLOCKED** because Chrome is not running with remote debugging enabled (`chrome://inspect/#remote-debugging`, missing `DevToolsActivePort`). Once enabled in Chrome, re-running browser E2E can visually capture the live Phase 17 flows.
