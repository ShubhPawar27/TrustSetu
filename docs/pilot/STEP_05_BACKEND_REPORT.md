# STEP 05 — Complete Backend Recovery, Runtime Verification & API Stabilization Report

**Project:** TrustSetu360 × JANVISHWAS (`TrustSetu`)  
**Project Root:** `d:\Projects\TrustSetu360`  
**Date:** 2026-12-28  
**Migration Revision:** `0019 (head)` (`47` PostgreSQL base tables, `33` RLS policies / `13` `FORCE RLS`)  
**Live Backend URI:** `http://127.0.0.1:8000` (`trustsetu.main:app`, `selector_loop_factory`)  
**Gate Outcome:** `STEP 05: PASS (Synthetic Dev/Test Verified; Production AI & Live Govt Pilot Remain NO-GO Pending D-16..D-22)`

---

## 1. Executive Summary

Step 05 restored the Windows development environment after host server restart, eliminated Windows-specific event-loop and subprocess handle-locking issues, verified and backed up the existing real-world and synthetic PostgreSQL + MinIO datasets without a single row mutation, executed all repository operational verifiers, verified real-world connectors and offline/online AI/ML boundaries, passed full regression suites across Backend (`285/285`), ML (`121/121`), Frontend (`68/68` + `830`-module production Vite build), and security auditing (`7/7` across `810` files), and left the FastAPI server (`http://127.0.0.1:8000`) and Docker containers (`trustsetu360-db-1`, `trustsetu360-minio-1`) healthy for Step 06.

Five defects uncovered during Step 05 live testing (`BUG-05-01` through `BUG-05-05`) were resolved with automated regression coverage, while production external AI (`D-17`–`D-22`) and unapproved live `.gov.in` integrations (`D-16`) remain strictly fail-closed (`NO-GO`).

---

## 2. Environment Restoration, Backup & Real-World Data Preservation

- **Runtime & Services Preserved:** Docker `29.9.3` containers `trustsetu360-db-1` (PostgreSQL `16.16`) and `trustsetu360-minio-1` (MinIO S3) healthy; live FastAPI Uvicorn daemon running cleanly on `http://127.0.0.1:8000` with `trustsetu.main:selector_loop_factory`.
- **Virtual Environments Checked (`Python 3.13.7`):** `services/api/.venv` (`pip check` `0` errors) and `ml/.venv` (`pip check` `0` errors); frontend `apps/web/node_modules` clean.
- **Coordinated Backup Created & Verified Before Mutation:** `backups/backup_20261228T050340Z` (`rev=0019`, `102` MinIO objects, `1,971,147` bytes `db_dump.dump`, SHA-256 artifact checksums matched `backup_manifest.json`, `pg_restore --list` verified `562` TOC entries).
- **Zero-Mutation Proof on Primary `trustsetu` Database:**
  - Verified identical pre-testing (`19,161` rows) and post-testing (`19,161` rows across `47` base tables, `alembic_version = 0019`).
  - Verified zero `NYAYASETU` implementations anywhere in code or schema.

---

## 3. `BACKEND STATUS` Table

| Subsystem | Runtime Mode | Backing Dependency / Policy | Verification Outcome | Notes |
|---|---|---|---|---|
| FastAPI ASGI Entry (`trustsetu.main:app`) | Live `http://127.0.0.1:8000` | Windows `selector_loop_factory` (`psycopg` async) | **VERIFIED** | Docs disabled (`404`) when `APP_ENV="production"` (`BUG-05-04`) |
| Health & Dependency Readiness | `/health`, `/ready` | PostgreSQL `SELECT 1` + MinIO `health_check()` | **VERIFIED** | Fail-closed `503` without secret/URI leakage (`BUG-05-02` headers added) |
| PostgreSQL Persistence & RLS | `trustsetu` (`dev`), `trustsetu_full_pytest` (`test`), `trustsetu_step04_20261227` (`iso`) | `PostgreSQL 16.16`, `0019 (head)`, `trustsetu_app` (`NOBYPASSRLS`) | **VERIFIED** | `47` tables, `PK=47/FK=145/UQ=41/CHECK=154/Idx=173`, `33` RLS |
| Private Evidence Storage | `trustsetu360-minio-1` (`private-evidence`) | S3v4 API, SHA-256 checksums, `no-store` downloads | **VERIFIED** | Direct HTTP `403`, never returns `storage_key` in API/audit |
| Session Auth, CSRF & CORS | `ts360_session` (`ItsDangerous`) + `X-CSRF-Token` | Cookie `HttpOnly SameSite=Lax` (`Secure` in test/prod) | **VERIFIED** | Allowlisted `http://localhost:5173`; `5`-failure brute-force lockout (`429`) |
| Financial Ledger & GrantTrace | Decimal `NUMERIC(18,2)` + Rules `RULE-01`..`10` | `accounting`, `grants`, `projects`, `reconciliation` | **VERIFIED** | Immutable posted records via superseding corrections; idempotent runs |
| Universal Multi-Format Ingestion | `csv`, `xlsx`, `json`, `xml`, `pdf`, `manual` | `ingestion_batches`, `raw_ingestion_records`, `source_records` | **VERIFIED** | Rejects spoofed magic bytes (`422`), isolates `real_world` vs `synthetic_demo` |
| Review Cases, Disclosures & JANVISHWAS | `review_cases`, `disclosures`, `janvishwas` | Scoped reviewer assignments, Moderator publish/retract | **VERIFIED** | Approved `real_world` snapshots only; `synthetic_demo` `404` publicly |
| P1 Milestones & Reporting Exports | `project_milestones`, `/export?format=csv\|json` | CSV formula injection escaping (`sanitize_csv_cell`) | **VERIFIED** | Exact Decimal strings preserved |
| AI Governance & Online AI Gates | `AI_PROVIDER="disabled"`, `D-17`..`D-22` Pending | `ai_governance`, `proofextract`, `explainmyalert`, `askjanvishwas` | **VERIFIED GATED** | Prod AI `NO-GO`; ProofExtract `503`; ExplainMyAlert deterministic only |
| External Gov Integrations Registry | `EXTERNAL_INTEGRATIONS_ENABLED=False`, `D-16` Pending | SSRF allowlist, HMAC webhooks, notification outbox | **VERIFIED GATED** | Official `.gov.in` marked `NO_PUBLIC_API`/`ACCESS_PENDING`; sandbox non-prod only |

---

## 4. `API VERIFICATION` Summary (`125` OpenAPI Paths / `154` Operations + `2` Root Probes)

Full route-by-route inventory recorded in [API_VERIFICATION_MATRIX.md](file:///d:/Projects/TrustSetu360/docs/pilot/API_VERIFICATION_MATRIX.md).

| Module / Router Tag | Route Count | Status Classification | Verified Flows & Error Contracts |
|---|---|---|---|
| Root Operational Probes (`/health`, `/ready`) | `2` | **VERIFIED WORKING** | `/health` `200`, `/ready` `200` / simulated DB or storage down `503` |
| `Authentication` | `6` | **VERIFIED WORKING** | Login `200`/`401`/`422`/`429`, `/me` CSRF reload, logout `204` -> `401`, password change/reset |
| `Organizations and memberships` | `10` | **VERIFIED WORKING** | CRUD, financial summary, audit events, profile summary, member invite/revoke (`409` last admin) |
| `Projects` | `8` | **VERIFIED WORKING** | Project CRUD, P1 milestones (`0014`), allocations, CSV/JSON report export |
| `Grants, receipts and allocations` | `12` | **VERIFIED WORKING** | Grants CRUD, installments (`grant_installments`), receipts w/ idempotency, reported balances |
| `Expenditures and financial corrections` | `6` | **VERIFIED WORKING** | Draft/posted CRUD, immutable posted superseding corrections, FY/currency/origin filters |
| `CSV expenditure imports` | `8` | **VERIFIED WORKING** | Template, upload, validate, preview vs commit atomicity, error CSV formula escaping |
| `Data sources and multi-format ingestion` | `10` | **VERIFIED WORKING** | `csv`/`xlsx`/`json`/`xml`/`pdf`/`manual` staging/commit/rollback, `ogd-catalog`, admin public sync (`409` review gate) |
| `Documents and evidence` | `12` | **VERIFIED WORKING** | MinIO PDF/JPG/PNG upload, immutable versions, authorized streaming download (`200`/`403`/`404`), SSRF source guards |
| `GrantTrace deterministic reconciliation` | `8` | **VERIFIED WORKING** | Deterministic rules `RULE-01`..`10`, fingerprint reuse (`201 -> 200 reused=true`), finding detail & summary |
| `Reviewer cases and clarification` | `12` | **VERIFIED WORKING** | Org/grant/project scope (`403` hijack denial), clarification, `note` redaction, workload KPIs |
| `Disclosure approval and publication` | `14` | **VERIFIED WORKING** | Draft -> submit -> moderator approve/return/retract lifecycle, privacy allowlist, concurrent atomic publish |
| `Public JANVISHWAS` | `4` | **VERIFIED WORKING** | Directory, facets, profile (`1` `real_world` NGO `200`, `synthetic_demo`/`draft`/`retracted` `404`), aggregate analytics |
| `JANVISHWAS Public Assistant (AskJANVISHWAS)` | `3` | **VERIFIED NON-PROD / PROD GATED (`D-20`)** | `/public/questions` `200` + `no-store` (`testing`/`dev`), `synthetic_demo` `404`, `APP_ENV="production"` `503` |
| `ExplainMyAlert Grounded Explanations` | `4` | **VERIFIED DETERMINISTIC / LLM DISABLED (`D-19`)** | `generation_method="deterministic_template"`, `provider_name="deterministic"`, immutable versions (`0012`) |
| `ProofExtract Document AI (Gated)` | `5` | **DISABLED BY CONFIG / PROD GATED (`D-17`/`D-18`)** | Default runtime `503`; unit/integration OCR pipeline tested under controlled synthetic test overrides |
| `AI Governance & MLOps` | `4` | **VERIFIED (`PLATFORM_ADMIN` Only)** | `/overview` (`NO-GO`, `D-17`..`D-22` `Pending`), SHA-256 verify, rollback, Prometheus metrics (`403` NGO) |
| `Platform administration` | `10` | **VERIFIED WORKING** | User CRUD, status, platform roles (`409` last admin), reviewer assignment/revocation, metrics |
| `Reporting & Exports (P1)` | `3` | **VERIFIED WORKING** | Grant/Project/Review Case CSV & JSON exports (`sanitize_csv_cell`, Decimal strings) |
| `External Integrations & Governance` | `15` | **VERIFIED INFRA & POLICY / GOVT PENDING (`D-16`)** | Provider catalog, consent refs, HMAC webhook replay guard, outbox, SSRF block, `synthetic_gov_sandbox` non-prod only |

---

## 5. `AUTHENTICATION RESULTS` Table

| Identity / Check | Expected Outcome | Live HTTP / Test Outcome | Security Guarantees Verified |
|---|---|---|---|
| Unauthenticated Private Access | `401 AUTH_REQUIRED` | `/grants` `401`, `/admin/ai-ops/overview` `401` | Fail closed before DB entity lookup |
| Empty / Bad Password / Disabled Account | `422` / `401` (`ACCOUNT_DISABLED` masked cleanly) | Empty `422`, unknown user `401`, wrong pw `401`, disabled `401` | Generic message prevents enumeration; brute-force locks after `5` attempts (`429`) |
| `NGO_ADMIN` & `NGO_FINANCE` Login | `200 OK` + session cookie + `X-CSRF-Token` | Own Org `200`, Cross-Org B `404`, cannot approve disclosure or self-review (`403`) | `HttpOnly`, `SameSite=Lax`, `Secure` (`APP_ENV != "development"`), secret absent from body |
| Browser Reload (`/api/v1/auth/me`) & CSRF | Refreshes `X-CSRF-Token`; state changes reject bad/missing token | `/auth/me` `200` + header; missing/wrong CSRF -> `403 ACCESS_DENIED` | Origin CORS allowlist (`http://localhost:5173` allowed, untrusted `400`) |
| Logout & Session Expiry | `204 No Content`; expired/logged-out cookie `401` | Logout `204` -> subsequent `/auth/me` `401`; expired TTL `-1` -> `401` | No lingering authenticated session after logout |
| `REVIEWER` (Org vs Grant/Project Scope) | Assigned scope `200`, out-of-scope & ledger mutations `403` | Workload `200`, `add_note` `200`, Org project write `403`, wrong grant `403` | Assignment revocation enforced immediately (`BUG-04-*` regressions pass) |
| `PUBLICATION_MODERATOR` & `PLATFORM_ADMIN` | Role-specific governance `200`, NGO private ledger `403`/`404` | Moderator `/moderation/disclosures` `200`, Admin `/admin/*` `200`, both `404` on Org A finance | Separation of duties strictly preserved |

---

## 6. `FINANCIAL VERIFICATION` & Real-World Connectors

| Dataset / Scope | Entity / Period Check | Verified Aggregate / Semantics | Source & Separation Compliance |
|---|---|---|---|
| Isolated Org A Synthetic Fixture (`verify_backend.bat --isolated-e2e`) | `Grant A1` (`INR`) + Project/Milestone/Receipt/Correction | `total_awarded="1200000.00"`, `total_received="1000000.00"`, `recognized_expenditure="760000.00"`, `remaining_received_funds="240000.00"`, `undisbursed_award="200000.00"` | Draft/superseded excluded; receipt replay idempotent; posted correction supersedes cleanly |
| Dev `trustsetu` `real_world` NGO Profile (`public_snapshots` = 1) | `"Community Water Access Initiative"` (`Maharashtra`) | `5` posted INR expenditures (`"760000.00"`), `1` INR grant (`"1200000.00"`), `2` drafts (`"40000.00"` excluded), `1` void (`"4250.50"` excluded) | Rendered live on `http://localhost:5173/` and `/ngos` (`0` mock data) |
| Dev `trustsetu` International Open Connectors (`real_world`) | World Bank (`350`), IATI XML (`500`), UN SDG (`196`), Installments (`2,724`), Adjustments (`809`) | `850` USD `real_world` commitments (`78,276,544,698.00`), `1,898` receipts (`100,420,242.00`), `2,100` posted USD tx (`238,569,097.00`); IATI negative adjustments separated into `cash_refund` (`187`), `commitment_reduction` (`489`), `expenditure_adjustment` (`133`) | Tagged `INTERNATIONAL_PUBLIC` / `API_RETRIEVED` / `EXTERNAL_SOURCE_OBSERVED`; never labeled Indian NGO grants or summed across `INR`/`USD` |
| Dev `trustsetu` `synthetic_demo` Separation | `100` orgs, `300` grants (`270` INR / `30` USD), `1,750` receipts, `1,500` expenditures | Excluded from `/api/v1/public/ngos*`, `/api/v1/public/analytics`, `/api/v1/public/ngos/*/questions` (`404`) | Separate UI labels; `404` enforced on JANVISHWAS and `production` publish guard |

---

## 7. `AI/ML VERIFICATION` Table

| Capability / Module | Registered Model & Artifact Status | Offline ML Suite | Backend Runtime Gate & Safety |
|---|---|---|---|
| **ProofExtract** (OCR + Regex Invoice Extraction) | `proofextract_ocr` (`15.2.0`), `ml/artifacts/proofextract/model_manifest.json` | Verified in `121/121` ML pytest (PDF, rotated/blurred PNG, JPEG, Indian decimals, abstention) | `PROOFEXTRACT_ENABLED=False`, `APP_ENV="production"` -> `503 GOVERNANCE_APPROVAL_REQUIRED` (`D-17`/`D-18` Pending) |
| **ExplainMyAlert** (Grounded Financial Alert Explanation) | `explainmyalert_grounded` (`15.3.0`), deterministic templates (`en`/`hi`/`mr`) | `ExplainMyAlertEngine` loaded + verified in `ml/tests` (`140`-case V2 suite, prompt-injection block) | Deterministic mode active (`generation_method="deterministic_template"`, `200 OK`); external LLM disabled (`D-19` Pending) |
| **AskJANVISHWAS** (Public Disclosure Q&A & Hybrid Retrieval) | `askjanvishwas_hybrid` (`15.4.0`), `ml/artifacts/askjanvishwas/model_manifest.json` (CPU ONNX + BM25) | Verified in `121/121` ML pytest (`360+` cases, retracted exclusion, abstention) | Non-prod `200` w/ `no-store` (`synthetic_demo` `404`); `APP_ENV="production"` -> `503` (`D-19`/`D-20` Pending) |
| **AnomalyLab** (Financial Anomaly Detection Research) | `anomalylab_iforest` (`15.5.0`), `exp_15_5_001` (`IsolationForest` SHA-256 verified) | `load_verified_artifact_bundle` verified `IsolationForest` + `AnomalyFeaturePipeline`; `121/121` ML pass | **Offline research only**; ZERO online API endpoints; `production_deployment_allowed=false` (`D-17`/`D-21` Pending) |
| **MLOps Registry & Governance** (`ControlledModelServer`) | `4` versions + `5` immutable events in PG (`0013`) | `ControlledModelServer` import + MLOps/concurrency tests passed in `121/121` ML pass | `/admin/ai-ops/*` restricted to `PLATFORM_ADMIN` (`403` NGO); `Production AI: NO-GO` |

---

## 8. `TEST SUMMARY` & `BUG REGISTER`

See [BACKEND_TEST_RESULTS.md](file:///d:/Projects/TrustSetu360/docs/pilot/BACKEND_TEST_RESULTS.md) and [BACKEND_BUG_REPORT.md](file:///d:/Projects/TrustSetu360/docs/pilot/BACKEND_BUG_REPORT.md) for full tabular breakdowns:
- **Backend Pytest:** `285 passed, 0 failed, 0 skipped` (`168` unit + `117` integration, `61%` coverage across `12,518` statements).
- **Backend Static:** `mypy src` `0/144`, `ruff --select F821` `0` errors, `compileall` `0`, `pip check` `0`.
- **ML Pytest & Artifacts:** `121 passed, 0 failed, 0 skipped` (`101.51s`), SHA-256 bundle & manifests verified.
- **Frontend Regression & Build:** `68/68` Vitest (`17` files), `0` TSC/ESLint warnings, `830`-module Vite production bundle (`12.82s`).
- **Ordered Repo Scripts:** `verify_infra.bat` (`0`), `verify_database.bat dev` (`0`), `verify_database.bat test` (`0`), `verify_tenant_isolation.bat` (`8/8`, `0`), `verify_backend.bat` (`8/8`, `0`), `verify_backend.bat --isolated-e2e` (`21/21`, `0`), `security_check.py` (`7/7`, `810` files).
- **Bugs:** `BUG-05-01`..`BUG-05-05` **CLOSED** with regression tests; `OBS-05-01` (`cdn.jsdelivr.net` CORP block in isolated browser sandbox on dev `/api/v1/docs`) documented as non-blocking P3.

---

## 9. Step 06 Readiness & Blocking Governance Decisions

- **STEP 05 Completion:** Backend APIs (`125` paths / `154` operations + `/health` & `/ready`), authentication, CSRF/CORS, MinIO evidence storage, financial precision, multi-format ingestion, GrantTrace rules `01`–`10`, real-world/synthetic separation, AI/ML boundaries, backup verification, and regression suites are stabilized cleanly with **`0` critical unresolved backend defects**.
- **Remaining Governance Blockers (Production Pilot Remains `NO-GO`):**
  - `D-16` External government integration onboarding agreements (`API Setu`, `PFMS`, `GSTN`, `EntityLocker`, `data.gov.in` keys).
  - `D-17`–`D-22` Real NGO PII access, OCR licensing, external LLM authorization, AskJANVISHWAS production approval, AnomalyLab governance, and production hosting/ClamAV malware scanning (`D-09`) & `US-16` Donor Portal `D-05` reconciliation.
- **Next Step:** **STEP 06 — Full Frontend and Backend Integration** (launch full React + Vite `5173` against live backend `127.0.0.1:8000` / isolated E2E workspace and execute full authenticated multi-role browser E2E flows across all pages).
