# TEST_PLAN.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Proposed test plan · **Date:** 23 November 2026

## 1. Objectives

Verify that every required P0 journey is functional, financially correct, evidence-traceable, secure under multi-organization access, safe for approved public publication and recoverable from common failures. Do not claim a test passed unless executed; retain results with environment and build version. Testing requirements come from `PRD.md` acceptance criteria and the `DATABASE.md`, `API.md`, `SECURITY.md` contracts.

## 2. Test environment and fixture rules

- Use an isolated PostgreSQL test DB with migrations applied from a clean state. Do not rely solely on SQLite or mocked RLS.
- Use a private test storage bucket and synthetic PDF/PNG/JPEG inputs.
- Seed two fictional organizations with NGO Admin/Finance, a scoped reviewer, unassigned reviewer, publication moderator, platform admin and anonymous citizen.
- Include grant/project dates, receipts, budget revisions, invoices, duplicate candidates, out-of-period expense, missing evidence and a legitimate unusual high-value record.
- Assign stable synthetic UUIDs and deterministic timestamps. Mark data as fictional.
- Fail test setup on missing secrets; do not access production DB or real NGO data.
- Test against the exact approved session/auth provider; apply CSRF tests if cookie sessions are used.

## 3. Testing pyramid

| Layer | Target | When |
|---|---|---|
| Unit | Financial formulas, validators, status state machine, source labels | Every relevant change |
| DB integration | PostgreSQL constraints, transactions, RLS, migration history | DB or domain changes |
| API contract | Auth, response schemas, status/error, pagination and idempotency | All route changes |
| Frontend component | Forms, tables, error/empty/loading states, keyboard | UI changes |
| E2E journeys | NGO→Finance→Review→Publication→Public | Each vertical slice and release |
| Security negative tests | Inaccessible IDs, privilege escalation, public data leaks | All protected resources |
| Performance/reliability | Query response, imports, storage failures, backups | MVP release |
| AI evaluation | Extracted field correctness, citation and abstention, offline anomaly benchmark | Only P1/P2 approved releases |

## 4. Financial golden tests

| Test ID | Fixture | Expected result |
|---|---|---|
| FIN-01 | Award ₹12,00,000, receipts ₹10,00,000, spend ₹7,60,000 | Remaining award ₹4,40,000 |
| FIN-02 | Same fixture | Remaining received funds ₹2,40,000 |
| FIN-03 | Same fixture | Undisbursed award ₹2,00,000 |
| FIN-04 | Posted and superseded expense entries | Count only eligible posted current entries |
| FIN-05 | Allocation revision | Use current revision only; preserve prior value |
| FIN-06 | Duplicate invoice number | Generate review candidate, do not erase row |
| FIN-07 | Expense outside grant/project period | Explainable out-of-period finding |
| FIN-08 | Missing evidence under configured applicable rule | Evidence-missing finding only when required |
| FIN-09 | Valid unusual high-value expense | Do not auto-label fraud or suppress valid entry |
| FIN-10 | Same ruleset + same input fingerprint | Repeatable outputs; no duplicate logical review case |
| FIN-11 | Invalid decimal/date/currency | Structured validation failure |
| FIN-12 | Missing reported value vs actual zero | Distinct API/UX representation |

Store expected values as decimal strings, not floats. Assert rule version, input links and source metadata where relevant.

## 5. P0 product acceptance suite

| ID | Scenario | Required outcome |
|---|---|---|
| AT-01 | NGO A requests NGO B ledger | Denied; no existence/data leak (`test_phase14_full_p0_42_step_workflow_end_to_end`, `restore_platform.py` RLS check — VERIFIED P14) |
| AT-02 | Reviewer opens case outside assignment | Denied (`test_security_revocation_rls_and_db_role_immutability`, `test_phase14_...` — VERIFIED P11/P14) |
| AT-03 | Unsupported evidence file | Rejected with permitted formats (`test_file_validation.py`, `test_phase7_documents.py` — VERIFIED P7/P14) |
| AT-04 | CSV invalid amount | Row-specific validation error (`test_at04_invalid_rows_multi_error_formula_export_and_zero_commit` VERIFIED P9/P14) |
| AT-05 | Repeated committed import | No duplicate expenditures (`test_golden_50k_import_calculations_provenance_correction_and_idempotency` VERIFIED P9/P14) |
| AT-06 | Duplicate invoice | Rule-driven explainable finding (`test_all_rules_at06_rule01_to_rule05_end_to_end` + `test_phase14_...` VERIFIED P10/P14) |
| AT-07 | Grant balance calculation | Matches exact golden values (`test_at07_...` + `test_phase14_...` VERIFIED P10/P14) |
| AT-08 | Reviewer requests clarification | Correct NGO can view/reply (`test_at08_...` + `test_phase14_...` VERIFIED P11/P14) |
| AT-09 | Reviewer records final decision | Event/audit history retained (`test_at09_...` + `test_phase14_...` VERIFIED P11/P14) |
| AT-10 | Posted expense corrected | Original remains traceable (`test_concurrent_corrections_...` + `test_phase14_...` VERIFIED P8/P14) |
| AT-11 | Citizen searches published NGOs | Only current published results (`test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `phase13.test.tsx`, Chrome CDP Workflow A — VERIFIED P13) |
| AT-12 | Citizen attempts private download | Access denied (`test_at11_to_at16_...` `401`/`403` + Chrome CDP Workflow E `401` on `/documents` — VERIFIED P13) |
| AT-13 | Draft disclosure exists | Not publicly visible (`test_golden_disclosure_...` P12 + `test_at11_to_at16_...` P13 + Chrome CDP Workflow E `404` — VERIFIED P12/P13) |
| AT-14 | Moderator approves disclosure | New current public snapshot (`test_golden_disclosure_...` P12 + `test_at11_to_at16_...` P13 + Chrome CDP Workflow B/D approve/retract — VERIFIED P12/P13) |
| AT-15 | Public source amount missing | “Not available”, never fabricated zero (`test_build_enhanced_public_profile_...`, `test_at11_to_at16_...`, `phase13.test.tsx` — VERIFIED P13) |
| AT-16 | FCRA not assessed | No unsupported compliance finding (`test_build_enhanced_public_profile_...`, `test_at11_to_at16_...`, `phase13.test.tsx` — VERIFIED P13) |

The PRD includes AI-specific AT-17 and AT-18 for P1; run them only when those features are approved/implemented.

## 6. Database and migration tests

- Fresh schema creation; mandatory extensions; all 23 MVP tables and approved constraints.
- Unique email (case-insensitive), active role memberships, one current allocation and one published snapshot per NGO.
- Same-organization scoped FK for expense/grant/project/evidence/source/reviewer/publication relationships.
- Invalid currency, negative ordinary spend/receipt, inverted date ranges, invalid statuses, invalid source row references.
- Append-only audit/review events and immutable document/published snapshot versions.
- Atomic rollback on partial import, budget revision, expense correction, review transition and publication approval.
- Migration upgrade with representative fixtures; safe pre-migration backup; no destructive reset.
- RLS tests executed as **ordinary application DB role**, never as privileged schema owner.

## 7. Authentication and authorization tests

| Case | Expected |
|---|---|
| Anonymous calls private API | 401 or intentionally concealed 404 |
| Bad credential | Generic 401; no account existence hint |
| Expired or disabled account | 401/403; no protected data |
| NGO Admin attempts finance-only write | Rejected unless explicitly approved |
| NGO Finance attempts role assignment | Rejected |
| NGO A passes NGO B UUID to create/read | Denied at API and DB |
| Reviewer accesses grant outside scope | Denied |
| Reviewer attempts edit finance | Denied |
| Moderator attempts direct private ledger | Denied |
| Platform admin attempts private evidence without scope | Denied |
| Revoked membership or reviewer assignment | Access revoked on next request |
| CSRF invalid/missing for cookie-based write | Rejected |
| Authentication/rate abuse | 429 with safe response |

Check that pagination totals, search responses and timing do not inadvertently reveal private records. Test frontend hiding actions but never treat it as backend proof.

## 8. Evidence/upload tests

- Valid PDF/JPEG/PNG, MIME and signature mismatch, malformed file, excessive size, empty file, malicious filename.
- Checksum calculated and preserved; version 2 does not overwrite version 1.
- Correct org and reviewer can view authorized file; citizen and other NGO cannot.
- Storage temporarily unavailable does not report successful upload.
- Missing private object produces safe unavailable response without leaking storage key.
- Evidence link exactly one target; cross-NGO target rejected.
- Source record observation date, source status and reporting period retained.

## 9. API contract tests

- All P0 routes defined in `API.md`; correct method, authentication requirement and content type.
- JSON money as decimal strings, timestamps as ISO 8601, UUID validity, null semantics.
- Error envelope with stable `error.code`, safe `message`, `request_id`.
- Page 1 default size 20; page_size max 100; stable tie ordering; whitelisted filters/sorts only.
- Request retry behavior: import idempotency, reconciliation same fingerprint, correction concurrency and disclosure stale update (409/412).
- No password hash, API secret, private storage key, raw case note or internal-only field in public response.

## 10. Review workflow state tests

- One case per finding (`UNIQUE(finding_id)` idempotency verified in `test_case_creation_idempotency_and_scoped_assignment`).
- Valid transitions & multi-round clarification (`test_review_state_machine.py` 50 unit tests + `test_at08_clarification_workflow_evidence_and_internal_note_isolation` + live TCP HTTP restart E2E).
- Missing clarification message, internal note, NGO reply, or final rationale rejected (`422 VALIDATION_ERROR`).
- NGO response may only attach its own verified non-quarantined document version; internal `note` events excluded from NGO APIs.
- Stale `expected_version` / concurrent `asyncio.gather` decision returns `409 STATE_CONFLICT`; terminal states (`resolved`, `unsubstantiated`, `escalated`) lock `closed_at` and reject all post-terminal mutations.
- Case status/event, optional `EvidenceLink`, and `AuditEvent` commit atomically (`test_at09_terminal_decisions_concurrency_rollback_and_historical_preservation`); `REVOKE UPDATE, DELETE ON review_events` & `REVOKE DELETE ON review_cases` verified as `trustsetu_app`.
- Performance benchmark (`test_review_queue_and_detail_performance_benchmark`): 200 review cases queue pagination & detail query measured `< 1.5s` / `< 1.0s`.

## 11. Publication and JANVISHWAS tests

- Draft/submitted/returned data is private (`404` on `/public/ngos/{id}` & omitted from search); published only after `PUBLICATION_MODERATOR` approval (`AT-13`, `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`).
- Approved items carry frozen `public_source_name`, `public_source_status`, `public_source_date`, optional SSRF-validated `public_source_url`, and reporting period bounds.
- Disclosed monetary items validate against `accounting/calculations.py` (`Decimal` exact math excluding `draft` spend); missing expenditures render as `disclosure_availability` / `"Not available"`, never zero.
- Deny-by-default allowlist + regex scanner reject PAN, Aadhaar, IFSC, bank accounts, `storage_key`, signed URLs, reviewer internal notes, and fraud/trustworthiness scores (`422`, `test_disclosure_policy_and_state.py` 35 unit tests).
- Atomic v2 approval supersedes v1 (`public_snapshots_one_published_uq`), `asyncio.gather` concurrency guard yields `[200, 409]`, rollback preserves prior published version, and PostgreSQL immutability triggers + `REVOKE DELETE` hold under `trustsetu_app` (`test_postgresql_rls_immutability_triggers_and_revoke_delete`).
- Retraction with mandatory written reason immediately removes profile from public search/detail (`AT-14`, `404`), synchronously invalidates `PublicSnapshotCache`, and emits `ETag` + `Cache-Control: public, max-age=0, must-revalidate` so browser reloads immediately see removal (`Chrome CDP Workflow D`).
- Phase 13 (`T-13.1`–`T-13.6`) unit (`test_janvishwas_portal_unit.py`, 11 tests), PostgreSQL integration + uncached `100`-published/`150`-total benchmark (`test_phase13_janvishwas.py`, 3 tests: `p50 17.3ms / p95 23.7–26.5ms`), Vitest (`phase13.test.tsx`, 4 tests), and headless Chrome CDP E2E (`Workflows A, B, D, E, F` across `320px–1440px`) verified **PASS** (`212` backend pytest, `43` Vitest). Full MVP E2E & backup/restore drill (Phase 14 `T-14.4`–`T-14.8`) remain scheduled next.

## 12. Frontend/accessibility tests

- All P0 screens have loading, empty, error, validation and success states.
- Keyboard navigation, visible focus, label/error associations and dialog focus management.
- Mobile stacking, horizontal table overflow where necessary, usable navigation.
- Charts have labels, exact INR terminology, reporting date/source and equivalent text/table representation.
- Disabled/hidden actions align with backend role but never bypass authorization.
- Use `DESIGN.md` contrast and no color-only statuses.

## 13. Reliability, performance and recovery

- **Provisional PRD goal:** p95 ordinary read APIs below 500ms under documented light load; measure and report real results, do not claim a pass without measurement.
- Test CSV validation failure, DB unavailable, storage unavailable, interrupted upload, reconciliation failed status, publication transaction rollback, repeated actions and bounded retry.
- Verify backup restoration of PostgreSQL **and** private evidence objects; check FK links, financial totals, roles, cases and published snapshots after restore.
- Test log redaction, no secrets in error responses and correlation IDs for failures.

## 14. P1/P2 AI tests (Phase 15.2 ProofExtract Synthetic Executed; Production Gated)

Use `MODEL.md`, `DATA_PIPELINE.md`, `AI_API.md` and `MLOPS.md`: OCR extraction with manual correction, exact template explanation, approved public Q&A citation correctness and abstention, cross-org retrieval rejection, prompt injection, provider timeout, model version integrity and offline anomaly false-positive burden. Never report invented accuracy scores or deploy without an approved dataset/validation gate.

- **Phase 15.2 ProofExtract (Verified on Synthetic Data):** 88 `ml/tests/` pytest assertions (`test_proofextract_pipeline.py` incl. real RapidOCR CPU inference, ONNX SHA-256 tamper rejection, fail-closed timeouts, arithmetic mismatch abstention, and zero ground-truth leakage), 3/3 PostgreSQL + MinIO + subprocess integration tests (`test_phase15_2_proofextract.py`), 5 synthetic benchmarks (`benchmark_results.json`, `--max-per-slice 10`), and 45 Vitest frontend tests (`phase15_2.test.tsx`). See `PROOFEXTRACT_EVALUATION_REPORT.md`.
- **Phase 15.3 ExplainMyAlert (Verified Deterministic + Adversarial Validator; Live LLM `NOT_RUN` under `D-19`):** `98/98` ML pytest tests (`test_explainmyalert.py` `10/10`), `140`-case synthetic V2 evaluation (`EXPLAINMYALERT_EVALUATION_REPORT.md`: `1.0` Decimal match, `1.0` citation precision/recall, `5/5` adversarial probes rejected via fallback), `test_phase15_3_explainmyalert.py` live PG/RLS integration, `218/218` backend pytest, and `47/47` Vitest (`phase15_3.test.tsx`). AskJANVISHWAS and AnomalyLab remain pending Phase 15.4+.

## 15. Release gate and evidence format

For each executed suite capture: Git revision, environment, database migration revision, fixture version, command, date, pass/fail count, known failures, responsible reviewer. Record **not run** rather than pretending success.

**MVP release requires:** all AT-01–AT-16, financial golden tests, negative security and RLS tests, document privacy, import and publication rollback, accessible public journey, fresh startup, OpenAPI match and backup restore verification. No real pilot until privacy/retention/hosting approval.

---

## Phase 15.4 Verification Scope — AskJANVISHWAS (2026-11-29)

- **ML Evaluation & Unit Suites:** `360`-case benchmark (`askjanvishwas_v2.json`, Status/Intent acc `1.0`, Recall@5 `1.0`, MRR `0.9763`, Exp D/F Passed, Exp E `BLOCKED / NOT_RUN`), ONNX model comparison & 100/1000 NGO scale benchmarks (`ml/reports/askjanvishwas/askjanvishwas_eval_report.json`), and `ml/tests/test_askjanvishwas.py` (`105/105` total ML pytest passed).
- **Backend & Frontend Integration:** `services/api/tests/integration/test_phase15_4_askjanvishwas.py` passed cleanly (`218/219` full backend pytest; only `test_phase15_2_scanned_png_rapidocr_end_to_end` hit host Windows `[WinError 5] Access is denied` in `subprocess.run`), `mypy` (`0` errors on AskJANVISHWAS module), `apps/web/src/test/phase15_4.test.tsx` (`50/50` Vitest, `eslint` `0` warnings, `tsc && vite build` `813` modules), `scripts/security_check.py` (`7/7`), and `scripts/verify_api_live.py` (`10/10`, `87` OpenAPI paths). Live browser E2E was skipped (`chrome_devtools` MCP unavailable in session).


---

## Phase 15.7 Verification & Test Summary (2026-12-02)

- **Backend (`services/api/tests`):** **235 passed, 0 failed, 0 skipped** (`242.16s`), including `test_ai_governance.py` (`7/7`), `test_phase15_7_full_integration.py` (`7/7`: AI Ops RBAC/rollback/PG trigger, P1 milestones & CSV formula escaping, MinIO artifact roundtrip/tamper, AI-disabled finance continuity, failure fallbacks, 6-role negative auth matrix, Golden `₹12L/₹10L/₹7.6L` lifecycle), `test_models.py` (`30` domain tables), and `test_phase15_2_scanned_png_rapidocr_end_to_end`.
- **ML (`ml/tests`):** **121 passed, 0 failed, 0 skipped** (`87.11s`), including `test_mlops_phase15_7_concurrency.py` (`2/2`) and `test_mlops_phase15_6.py` (`7/7`).
- **Frontend (`apps/web`):** **53 passed across 13 Vitest files** (incl. `phase15_7.test.tsx` `3/3`), `0` TSC errors, `0` ESLint warnings, Vite `814` modules built (`9.06s`).
- **Browser, DR & Security:** Headless Edge CDP (`5/5` journeys, `0` HTTP 500s / console errors), `verify_api_live.py` (`10/10`, `96` OpenAPI paths), `security_check.py` (`7/7`, `656` files), `verify_clean_install.py` (`31` tables, `0014`), and `restore_platform.py` (`RESTORE_DRILL_PASSED`, `46` objects).

---

## Phase 16 Verification & Test Summary (2026-12-02)

- **Backend (`services/api/tests`):** **244 passed, 0 failed, 0 skipped** (`201.73s`), including `test_phase16_integrations_unit.py` (`7/7`: SSRF allowlist & production synthetic guard, circuit breaker, GrantTrace Decimal variance, HMAC webhook tamper/replay, audit secret redaction), `test_phase16_integrations_e2e.py` (`2/2`: ephemeral `127.0.0.1` synthetic HTTP server lifecycle, `fetch_document` MinIO SHA-256 verification, `API_RETRIEVED` disclosure -> JANVISHWAS -> AskJANVISHWAS -> outbox -> retraction), and `test_models.py` (`36` ORM tables). `mypy src`: `0` issues across `133` files.
- **ML (`ml/tests`):** **121 passed, 0 failed, 0 skipped** (`120.65s`).
- **Frontend (`apps/web`):** **56 passed across 14 Vitest files** (`0` failed, `0` skipped, incl. `Phase16Integrations.test.tsx`), `0` TSC errors, `0` ESLint warnings, Vite `816` modules built (`14.46s`).
- **Browser, Benchmark, Clean Install & DR:** Headless Edge CDP (`3/3` journeys, `5` screenshots, `0` HTTP 500s / console errors), `bench_phase16.py` (`100` sequential reqs, `p50 384.07 ms`, `p95 514.91 ms`, `0` errors), `verify_api_live.py` (`10/10`, `110` OpenAPI paths), `verify_clean_install.py` (`37` tables, `2` views, `0017` head), and `restore_platform.py` (`RESTORE_DRILL_PASSED`, `60` MinIO objects, `33.395s`, `rls_cross_tenant_rows=0`). See `INTEGRATION_E2E_VERIFICATION_REPORT.md` & `INTEGRATION_LOAD_TEST_REPORT.md`.

---

## Pilot Step 04 Security & Tenant Isolation Verification (2026-12-27)

- **Step 04 Isolation Suites (`8` files, `22/22` passed in `56.81s`):** Verified `test_tenant_isolation.py` (`3`), `test_role_permissions.py` (`4`), `test_reviewer_scope.py` (`3`), `test_financial_isolation.py` (`2`), `test_storage_isolation.py` (`3`), `test_public_data_isolation.py` (`3`), `test_synthetic_seeding.py` (`2`), and `test_audit_integrity.py` (`2`) against `trustsetu_full_pytest` and MinIO (`private-evidence`).
- **Full Regression & Governance Suites:** Backend **`279/279` passed** (`166` unit + `113` integration, `308.39s`), `mypy src` **`0/144`**, ML **`121/121` passed** (`206.40s`), `security_check.py` **`7/7` (`801` files)**, `verify_tenant_isolation.bat` **`8/8` (`trustsetu_step04_20261227`)**, `verify_infra.bat` (`EXIT=0`), `verify_database.bat dev/test` (`EXIT=0`), and `0` mutations on primary `trustsetu` (`19,161` rows). See `docs/pilot/SECURITY_TEST_RESULTS.md`.

## Pilot Step 05 Backend Recovery & Full Runtime Verification (2026-12-28)

- **Ordered Runtime & E2E Scripts:** Executed `verify_infra.bat` (`EXIT=0`), `verify_database.bat dev` (`EXIT=0`), `verify_database.bat test` (`EXIT=0`), `verify_tenant_isolation.bat` (`8/8` passed, exact INR `760000.00`), `verify_backend.bat` (`8/8` passed, `/public/ngos=200 (data=1)`, `125` OpenAPI paths / `154` operations), and `verify_backend.bat --isolated-e2e` (`21/21` passed against `trustsetu_step04_20261227`, `84` seeded rows restored cleanly via `try/finally`).
- **Windows File-Lock & FastAPI Runtime Fixes:** Resolved `BUG-05-01`..`05` (`selector_loop_factory`, HTTP `500` `X-Request-ID`/security headers, `TYPE_CHECKING` `ReconciliationInputSnapshot`, `APP_ENV="production"` OpenAPI gating, and `verify_backend.py` `CREATE_NEW_PROCESS_GROUP` + `taskkill /T /F` + bounded `WinError 32` cleanup retries), verified by `tests/unit/test_step05_windows_cleanup.py` (`2/2` passed in `7.16s`).
- **Full Regression & Safety Gates:** Backend pytest **`285/285` passed** (`0` failed, `0` skipped, `72` warnings in `228.91s`, `61%` coverage across `12,518` statements; `168/168` unit in `14.22s`), `mypy src` **`0/144`**, `ruff check src tests --select F821` (`0` errors), ML pytest **`121/121` passed** (`101.51s`) + `step05_verify_ml_artifacts.py`, Frontend Vitest **`68/68` passed across `17` files** (`18.36s`), `tsc --noEmit` (`0`), `eslint . --max-warnings 0` (`0`), `vite build` (`830` modules in `12.82s`), `security_check.py` **`7/7` (`810` files)**, pre-test coordinated PG+MinIO backup verified (`backup_20261228T050340Z`, `102` objects, `1,971,147` bytes PG dump, `562` `pg_restore` TOC lines), `0` mutations on primary `trustsetu` (`47` tables, `19,161` rows), and read-only browser smoke on `/`, `/ngos`, `/ask`, `/login` (HTTP `200`, `0` console errors; `OBS-05-01` external Swagger CDN blocked by strict `CORP` in browser sandbox). See `docs/pilot/STEP_05_BACKEND_REPORT.md` and `docs/pilot/BACKEND_TEST_RESULTS.md`.
