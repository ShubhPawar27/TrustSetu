# CHANGELOG.md — TrustSetu360 × JANVISHWAS

All notable changes to this project are documented here.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).  
Versions will follow SemVer once MVP is stable.

---

## [0.20.3] — Pilot Stabilization Step 05: Backend Recovery, Windows Cleanup & Full Runtime Verification

### Fixed & Verified — 2026-12-28
- Fixed `BUG-05-01`..`04` in `services/api/src/trustsetu/main.py`, `services/api/src/trustsetu/modules/reconciliation/rules/base.py`, `start_backend.bat`, and `run_project.bat`: `selector_loop_factory()`, HTTP `500` `X-Request-ID`/security headers, `TYPE_CHECKING` `ReconciliationInputSnapshot`, and OpenAPI/Docs disabled (`None`) when `APP_ENV="production"`.
- Fixed `BUG-05-05` in `scripts/verify_backend.py` Windows process/handle cleanup (`CREATE_NEW_PROCESS_GROUP`, `_terminate_proc` via `taskkill /PID {pid} /T /F`, nested handle closing, bounded `cleanup_temp_file()` lock retries re-raising non-lock `OSError`, synchronous `_execute_e2e_subprocesses()` + `try/finally` `trustsetu_step04_20261227` cleanup, and `/public/ngos` `data` envelope check), covered by `services/api/tests/unit/test_step05_windows_cleanup.py` (`2/2` passed in `7.16s`).
- Created verified pre-test coordinated PG+MinIO backup (`backups/backup_20261228T050340Z`, `102` objects, `1,971,147` bytes PG dump, `562` `pg_restore` TOC lines), restored live Uvicorn dev server on `http://127.0.0.1:8000`, and preserved primary `trustsetu` (`47` tables, `19,161` rows, `0` mutations).
- Passed all ordered Step 05 checks and full regressions: `verify_infra.bat` (`0`), `verify_database.bat dev/test` (`0`), `verify_tenant_isolation.bat` (`8/8`), `verify_backend.bat` (`8/8`, `125` OpenAPI paths / `154` operations), `verify_backend.bat --isolated-e2e` (`21/21`), backend pytest (`285/285` passed, `168/168` unit), ML pytest (`121/121`) + `step05_verify_ml_artifacts.py`, Frontend Vitest (`68/68` across `17` files), `tsc --noEmit` (`0`), `eslint . --max-warnings 0` (`0`), `vite build` (`830` modules), `mypy src` (`0/144`), `ruff check --select F821` (`0`), `security_check.py` (`7/7`, `810` files), and read-only browser smoke (`OBS-05-01` recorded).
- Added/updated `docs/pilot/` (`STEP_05_BACKEND_REPORT.md`, `API_VERIFICATION_MATRIX.md`, `BACKEND_TEST_RESULTS.md`, `BACKEND_BUG_REPORT.md`, `STATUS.md`), `docs/API.md`, `docs/SECURITY.md`, `docs/TEST_PLAN.md`, `TASKS.md`, `TRACEABILITY_MATRIX.md`, and `RELEASE_READINESS.md`.

---

## [0.20.2] — Pilot Stabilization Step 04: Multi-Tenant Data Isolation, RBAC, Synthetic Seeding & Security Verification

### Changed & Verified — 2026-12-27

- **Authorization & Tenant-Isolation Fixes (`BUG-04-01` through `BUG-04-04`):**
  - Added shared `active_membership_filters()` in `services/api/src/trustsetu/core/permissions.py` enforcing `revoked_at IS NULL`, `invitation_status == "active"`, and unexpired `invitation_expires_at` consistently across `core/permissions.py`, `auth/router.py`, `organizations/router.py`, `disclosures/router.py`, and `review_cases/router.py` (`BUG-04-01`).
  - Restricted `get_organization_profile_summary` org-wide `funding_overview` access strictly to organization-scoped reviewers (`scope_type == "organization"`, `BUG-04-02`).
  - Added `_version_is_in_reviewer_scope(...)` verification to ProofExtract extraction endpoints in `modules/proofextract/router.py` (`BUG-04-03`) and grant-scope enforcement to `submit_observation_human_review` in `modules/integrations/router.py` (`BUG-04-04`).
- **Isolated Synthetic Seeding & Reusable Isolation Verification Tooling:**
  - Created `scripts/seed_step04_synthetic.py` (`trustsetu_step04_*` / `trustsetu_full_pytest` fail-closed guard, atomic mid-TX failure rollback, idempotent `84 -> 0` re-seeding, ephemeral per-process passwords, DB-isolated `step04-test/<target_db>/` MinIO prefixes) and `scripts/verify_tenant_isolation.py` + `verify_tenant_isolation.bat` (`8/8` checks on `trustsetu_step04_20261227`).
  - Added `8` Step 04 integration suites under `services/api/tests/integration/` (`test_tenant_isolation.py`, `test_role_permissions.py`, `test_reviewer_scope.py`, `test_financial_isolation.py`, `test_storage_isolation.py`, `test_public_data_isolation.py`, `test_synthetic_seeding.py`, `test_audit_integrity.py`) passing **`22/22`**.
  - Verified **`279/279` backend pytest passed** (`166` unit + `113` integration, `308.39s`), **`121/121` ML pytest passed** (`206.40s`), `mypy src` **`0/144`**, `security_check.py` **`7/7` (`801` files)**, `verify_infra.bat` (`EXIT=0`), `verify_database.bat dev/test` (`EXIT=0`), and `0` mutations on primary `trustsetu` DB (`19,161` rows preserved). Published Step 04 reports under `docs/pilot/`.

---

## [0.20.1] — Pilot Stabilization Step 03: Database Migration, Schema, RLS & Integration Verification

### Changed & Verified — 2026-12-26

- **Database Schema & Alembic Stabilization (`0019 (head)`):**
  - Updated `services/api/alembic/env.py` to import `trustsetu.models` so all `46` ORM domain models match PostgreSQL `public` schema (`47` base tables incl. `alembic_version`).
  - Added fail-closed DB target safety check in `services/api/tests/conftest.py` refusing to run tests against `trustsetu`, `postgres`, or blank database names.
  - Added `scripts/verify_database.py` and `verify_database.bat` for non-destructive read-only inspection of PostgreSQL server/extensions, Alembic head, ORM parity, `PK/FK/UQ/CHECK/Indexes`, `33` RLS tables (`13` `FORCE RLS`), and restricted role `trustsetu_app`.
- **Phase 17.1 Hardening Test Stabilization & Full Backend Verification:**
  - Repaired `services/api/tests/integration/test_phase17_1_hardening.py` to use `AsyncSessionLocal`, `ASGITransport(base_url="https://test")`, `_login()` with `X-CSRF-Token`, IATI real-world `409 SOURCE_REVIEW_REQUIRED` vs `synthetic_demo` commit verification, `ORG2_ID` synthetic RLS probe, and `try...finally` cleanup.
  - Verified **`257/257` backend pytest passed** (`0` failed, `0` skipped, `129.93s`) against `trustsetu_full_pytest`, `mypy src` **`0` errors** (`144` files), `compileall` `0` errors, clean `0001 -> 0019` migration + idempotent re-run, `12/12` negative constraint rejections, concurrent receipt uniqueness + rollback atomicity, `pg_dump` + isolated `pg_restore` drill, `verify_database.bat dev` (`EXIT=0`), `verify_infra.bat` (`EXIT=0`), and `0` mutations on primary `trustsetu` DB (`19,161` rows preserved). Added Step 03 reports under `docs/pilot/`.

---

## [0.19.0] — Phase 16 Government & Third-Party API Integration Engineering & Governance

### Added — 2026-12-02

- **Official Portal Discovery & Policy-Gated Provider Registry (`DEFAULT_PROVIDER_CATALOG`):**
  - Classified real `.gov.in` / `.nic.in` sources (`ngo_darpan`, `fcra_online`, `e_anudaan`, `mca21` = `NO_PUBLIC_API`; `pfms`, `gstn_gsp` = `GOVERNMENT_APPROVAL_REQUIRED`; `api_setu`, `entity_locker` = `ACCESS_PENDING`; `data_gov_in` = `API_KEY_REQUIRED`; `synthetic_gov_sandbox` = `SYNTHETIC_CONTRACT_ONLY` blocked in `production`).
  - Preserved `PRD Decision D-16` (`None for MVP`) & `D-17`–`D-22` (`Production AI: NO-GO`) as fail-closed until institutional sign-off.
- **Database Migrations (`0015`–`0017`) & Privacy/Audit Hardening:**
  - `0015_phase16_external_integrations.py`: Added `integration_providers`, `organization_external_references`, `integration_sync_runs`, `external_source_observations`, `integration_webhook_events`, `notification_outbox`, plus PostgreSQL RLS isolation policies.
  - `0016_phase16_snapshot_source_status.py` & `0017_phase16_org_fk_set_null.py`: Added `API_RETRIEVED` to `public_snapshot_items.source_status` constraints (`public_field_policy.py`) and `ON DELETE SET NULL` on nullable integration `organization_id` FKs.
  - Updated `core/audit.py` with recursive secret redaction (`webhook_secret`, `signing_secret`, `client_secret`, `oauth_token`, etc.) and `core/database.py` with `set_integration_admin_rls_context`.
- **Integration Backend Modules (`services/api/src/trustsetu/modules/integrations/`):**
  - Added SSRF allowlist & private-IP guard (`ssrf.py`), HMAC-SHA256 webhook verification & replay deduplication (`webhooks.py`), bounded HTTP client (`http_client.py`), circuit-breaker & rate-limit policy engine (`policies/engine.py`), read-only GrantTrace Decimal comparison (`matching/reconciler.py` — never auto-mutates `grants`, `funding_receipts`, or `expenditures`), idempotent `notification_outbox` (`notifications/service.py` — `captured_local` email / `blocked_disabled` SMS), workflow notification hooks (`publication_service.py`, `review_cases/service.py`), and `14` new OpenAPI endpoints (`110` paths total).
- **Frontend Governance & NGO Provenance UI:**
  - Added `/admin/integrations` (`AdminIntegrationsPage.tsx`, `AdminShell.tsx`), `ExternalIntegrationPanel.tsx` in `SourcesPage.tsx`, `API_RETRIEVED` / `NOT_APPLICABLE` badges (`SourceBadge.tsx`, `SourceStatusLabel.tsx`), and `Phase16Integrations.test.tsx`.
- **Verification & Governance Deliverables:**
  - `services/api/tests` **244/244 passed** (`201.73s`), `ml/tests` **121/121 passed** (`120.65s`), `apps/web` **56/56 Vitest** (`14` files, `816` Vite modules built in `14.46s`, `0` TSC/ESLint errors), `mypy` **0 errors** (`133` backend files), `verify_api_live.py` **10/10** (`110` paths), `bench_phase16.py` (`100` reqs, `p50 384.07 ms`, `p95 514.91 ms`, `0` errors), headless Edge CDP **3/3 journeys** (`0` HTTP 500s/console errors), `verify_clean_install.py` (`37` tables, `2` views, `0017` head), and DR drill (`RESTORE_DRILL_PASSED`, `60` MinIO objects, `33.395s`), plus `20` Phase 16 reports & runbooks.

---

## [0.18.0] — Phase 15.7 Full-Stack AI/ML Integration, P1 Features & Governance

### Added — 2026-12-02

- **Centralized Fail-Closed AI Governance & Transactional Model Registry:**
  - Added `services/api/src/trustsetu/modules/ai_governance/` (`policy.py` evaluating all `10` capabilities individually with non-overridable `PENDING_DECISIONS` `D-17`–`D-22`, `telemetry.py` bounded-cardinality metrics, `registry_repo.py` pessimistic `SELECT ... FOR UPDATE` transactions, `router.py` `/api/v1/admin/ai-ops/{overview, models/{id}/verify, models/{id}/rollback, metrics}` restricted strictly to `PLATFORM_ADMIN`).
  - Added Alembic migration `0013_model_registry.py` (`ml_model_versions`, immutable trigger-protected `ml_model_events`), `ml_model_versions` / `ml_model_events` ORM models, and `ml/src/ml/mlops/io_utils.py` cross-thread/cross-process `lock_for()`, atomic temp+`fsync`+`os.replace`, and SHA-256 hash-chained `lifecycle_events.jsonl`.
  - Added `/admin/ai-ops` (`AiOperationsPage.tsx`) in `AdminShell.tsx` showing `Production AI: NO-GO`, safety posture, `D-17`–`D-22`, 10-capability matrix, registered models, SHA-256 verification, staging rollback modal, and operational telemetry.
- **Full-Stack AI Integration & Runtime Hardening:**
  - Wired `assert_capability_allowed()` and telemetry across `proofextract`, `explainmyalert`, and `askjanvishwas`; fixed missing `import time` in `proofextract/service.py`; added optional `numpy` guard in `ml/src/ml/retrieval/embeddings.py` so pure-Python BM25/structured Q&A runs cleanly inside `services/api/.venv`; added explicit `SelectorEventLoop` `__main__` runner in `services/api/src/trustsetu/main.py` fixing Windows Uvicorn async PostgreSQL `500` errors.
  - Added `bbox` bounding-box display in `ProofExtractPanel.tsx` and Hindi/Marathi verified-English fallback notice in `AskAssistantPanel.tsx`.
- **Approved P1 Features (`US-17 / FR-05.6` & `REV-06`):**
  - Alembic migration `0014_phase15_7_project_milestones.py` (`project_milestones` table, `project_milestones_org_isolation` RLS, composite org FKs) + CRUD routes in `modules/projects/router.py` + `ProjectDetailPage.tsx` milestones card & modal.
  - Added `services/api/src/trustsetu/modules/reporting/router.py` exporting CSV & JSON reports for Grants, Projects, and Review Cases (`sanitize_csv_cell` formula-injection neutralization, exact Decimal totals, non-certification disclaimer) + UI export buttons (`GrantDetailPage`, `ProjectDetailPage`, `CaseDetailPage`).
  - Explicitly kept `US-16` Donor Portal (`PRD §25 D-05` Pending vs `DECISIONS.md` `D-05`), `PUB-08`, and live production AI (`D-17`–`D-22`) deferred / blocked.
- **Verification:** `ml/tests` **121/121 passed** (`87.11s`), `services/api/tests` **235/235 passed** (`242.16s` incl. RapidOCR PNG E2E & `test_phase15_7_full_integration.py` `7/7`), `apps/web` **53/53 Vitest** (`13` files, `814` Vite modules built in `9.06s`, `0` ESLint/TSC errors), `mypy` **0 errors** (`102` backend + `21` MLOps files), `verify_api_live.py` **10/10** (`96` OpenAPI paths), `security_check.py` **7/7** (`656` files), `verify_clean_install.py` (`31` tables, `2` views, `0014`), `backup_platform.py` + `restore_platform.py` (`RESTORE_DRILL_PASSED`, `46` objects, `36.958s`), and real headless Edge CDP E2E (`5/5` journeys, `0` HTTP 500s / console errors).

---

## [0.17.0] — Phase 15.6 Complete MLOps Engineering (Offline / Governance-Gated)

### Added — 2026-11-30

- **Phase 15.6 MLOps Package (`ml/src/ml/mlops/`):**
  - Implemented `config.py`, `security.py` (RBAC, `D-17` synthetic-only guard, safe serialization, path traversal protection, secret redaction), `tracking.py` (`ExperimentTrackerV2` with run comparison & spool recovery), `dataset_registry.py`, `artifact_store.py` (`LocalPrivateArtifactStore` & `MinIOArtifactStore`), `model_registry.py` (9-state lifecycle state machine + append-only `lifecycle_events.jsonl`), `model_cards.py`, `evaluation_gates.py`, `promotion.py`, `serving.py` (`ControlledModelServer` with circuit breaker & deterministic fallback), `rollback.py`, `monitoring.py` (bounded-cardinality Prometheus metrics), `drift.py` (PSI/KS/JSD/Wasserstein), `degradation.py`, `alerts.py`, `retraining.py`, `retention.py`, and `backup_restore.py`.
  - Added `ml/configs/mlops/default.yaml`, `ml/configs/release_policies/*.json`, `ml/src/ml/scripts/mlops_cli.py`, `ml/src/ml/scripts/run_mlops_e2e_benchmark.py`, `.github/workflows/ai_mlops_ci.yml`, `infrastructure/monitoring/prometheus.mlops.yml`, `infrastructure/monitoring/grafana_mlops_dashboard.json`, and `infrastructure/mlops/docker-compose.mlops.yml`.
  - **Verification:** `ml/tests` **117/117 passed** (`test_mlops_phase15_6.py` 7/7), `services/api/tests` **221/221 passed**, `apps/web` Vitest **50/50 passed**, `tsc --noEmit` / ESLint / `vite build` (813 modules) passed, `mypy` on `ml/src/ml/mlops` **0 errors**, `security_check.py` **7/7 passed** (614 files), Golden MLOps E2E + DR drill (**24/24** files restored). `D-17`–`D-22` remain Pending (`NO-GO` for production AI).

---

## [0.16.0] — Phase 15.5 AnomalyLab Offline Financial Anomaly Research (Synthetic Only / Prod NO-GO)

### Added — 2026-11-30

- **Offline AnomalyLab Package (`ml/src/ml/anomaly/`):**
  - Added `dataset_profiles.py` (`small` `1,000` / `medium` `9,300` / `standard` `92,600` posted transactions; 4-class labeling `ordinary`/`injected_anomaly`/`legitimate_unusual`/`unknown`; org-grouped 70/15/15 + time-forward splitting), `eda.py` (`5` Matplotlib PNG plots + `eda_summary.json`), `features_v2.py` (`16` causal features `F01`–`F16` + train-only `SimpleImputer`/`RobustScaler`), `baselines.py` (`Z-score`/`IQR`/`MAD`), `models.py` (`IsolationForest` 16-trial search + 3-seed stability, `LOF`, `OneClassSVM`, `MLPRegressor` Autoencoder, validation threshold selection), `explainability.py`, `error_analysis.py`, `artifacts.py` (SHA-256 verified `joblib` bundle), `inference.py` (CSV/Parquet/JSON batch scoring), `mlops.py` (PSI/KS drift check), and `ml/src/ml/scripts/anomalylab_cli.py`.
  - **Verification (`exp_15_5_001`):** `IsolationForest` (`n_estimators=300, max_samples=512, max_features=0.75`) achieved held-out AP `0.3296`, F1 `0.4602`, ROC-AUC `0.8022` (`0.125` `legitimate_unusual` FPR); `110/110` ML pytest (`test_anomalylab_phase15_5.py` `5/5`), `reload_max_abs_diff=0.0`, `D-17`/`D-21` remain Pending (zero production deployment).

---

## [0.15.0] — Phase 15.4 AskJANVISHWAS Public Knowledge Retrieval & Citizen AI Assistant

### Added — 2026-11-29

**Phase 15.4 — AskJANVISHWAS ONNX Embeddings, Hybrid RRF Retrieval, Grounding Validators & Citizen AI UI (`T-15.4.1`–`T-15.4.6`)**
*(Strictly grounded in currently `published` JANVISHWAS public snapshots; optional live LLM remains `DisabledProvider` default (`ASKJANVISHWAS_LLM_ENABLED=False`) and production activation remains gated on `D-19`/`D-20`.)*
- **ML Retrieval, Embeddings & Grounding (`ml/src/ml/retrieval/`):**
  - Installed CPU-only `fastembed==0.9.1` alongside `onnxruntime==1.32.0` (zero PyTorch); cached and SHA-256 checksummed `BAAI/bge-small-en-v1.5` (MIT, 384d) and `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (Apache-2.0, 384d, explicit L2 normalization) in `ml/artifacts/askjanvishwas/model_manifest.json` (`ml/requirements.lock`).
  - Added `contracts.py`, `corpus_builder.py` (`24` published synthetic NGOs -> `262` chunks, `6` non-published excluded), `query_parser.py` (`17` intents, EN/HI/MR, FY parser, non-guessing entity resolver, private/SQLi/injection defense), `embeddings.py` (`ONNXEmbeddingEngine`, `BM25KeywordRetriever`, `LocalCosineVectorIndex`, `HybridRetriever` RRF), `prompts.py` (`15.4.0`), `validators.py` (citation/numeric/anti-accusatory/live-publication checks), `answer_engine.py`, `eval_v2.py` (`360`-case `askjanvishwas_v2.json`), and `ml/src/ml/scripts/askjanvishwas_cli.py`.
  - Evaluated `Experiments A–D` & `Experiment F`: Status accuracy `1.0`, Intent accuracy `1.0`, Recall@5 `1.0`, MRR `0.9763`, Retraction accuracy `1.0` (`p50=19.61 ms`, `p95=37.75 ms`); `Experiment E` (live LLM) reported `BLOCKED / NOT_RUN` (`D-19`/`D-20`).
- **Backend Public Assistant & Lifecycle Synchronization (`services/api/src/trustsetu/modules/askjanvishwas/`):**
  - Exposed `POST /api/v1/public/ngos/{organization_id}/questions` (`AI_API.md §6`), `POST /api/v1/public/questions`, and `DELETE /api/v1/public/conversations/{conversation_id}` (`87` total OpenAPI paths), enforcing `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False` (`503` in production), `30/min` rate limits (`429 + Retry-After`), post-generation live DB publication recheck, and `no-store` headers.
  - Wired synchronous vector-index & session invalidation into `disclosures/publication_service.py` on approval and retraction.
- **Citizen Frontend UI (`apps/web/src/features/askjanvishwas/`):**
  - Added `/ask` route (`AskJanvishwasPage.tsx`), navigation link in `PublicShell.tsx`, reusable multi-turn `AskAssistantPanel.tsx` (EN/HI/MR toggle, disambiguation choices, INR facts, `[CIT-xx]` citations), and `#section-ask` embedded panel in `NgoTransparencyProfilePage.tsx`.
- **Verification & Stabilization (2026-11-30 — Phase 15.4 Stabilization):**
  - Diagnosed and fixed `services/api/src/trustsetu/modules/proofextract/worker_adapter.py` (`sys._base_executable`, bounded transient `PermissionError` backoff retries, structured `WORKER_LAUNCH_DENIED`/`WORKER_LAUNCH_FAILED` fallback) + added `tests/unit/test_proofextract_worker_adapter.py`; full backend regression now passes **`221/221`** (including `test_phase15_2_scanned_png_rapidocr_end_to_end`).
  - Optimized 1,000-NGO (`10,916` chunks) retrieval in `ml/src/ml/retrieval/embeddings.py` (ONNX warmup, inverted BM25 postings/IDF/`heapq.nlargest`, zero-copy contiguous matmul + `np.argpartition` + OpenBLAS `build()` warmup, precomputed org/state/sector indexes), reducing `eval_v2` 1,000-NGO `p95` from `580.99 ms` to **`86.58 ms`** (`24.86 ms` org-filtered; profiler `41.92 ms` unfiltered / `21.29 ms` org-filtered).
  - Expanded `eval_v2.py` to `384` cases with strictly separated metrics for English (`n=336`, MRR `0.998`), Hindi (`n=24`, MRR `0.5476`, R@5 `1.0`), and Marathi (`n=24`, MRR `0.6429`, R@5 `1.0`) plus separate 10 EN / 6 HI / 6 MR dense model probes.
  - Executed real headless Chrome CDP E2E (`phase15_4_cdp_e2e.mjs`) against live `:5173` + `:8000` (funding answers, citation links, follow-ups, private denial, live `v1 -> v2 -> retract`, keyboard navigation, `320px`/`375px`/`1440px` checks); documented results in `PHASE_15_4_STABILIZATION_REPORT.md` while keeping `D-19`/`D-20` pending and `Experiment E` `BLOCKED / NOT_RUN`.

---

## [0.14.0] — Phase 15.3 ExplainMyAlert Evidence-Grounded Explanations (Deterministic Baseline / LLM Gated)

### Added — 2026-11-28

**Phase 15.3 — ExplainMyAlert Context Builder, Rule Templates (`RULE-01`–`RULE-06`), Grounding Validators & Reviewer Integration (`T-15.3.1`–`T-15.3.6`)**
*(Deterministic engine operates offline without external API keys; `AI_PROVIDER="disabled"`, `EXPLAINMYALERT_LLM_ENABLED=False`, and `EXPLAINMYALERT_ALLOW_LLM_IN_PRODUCTION=False` remain enforced by default pending `D-17`/`D-19`.)*
- **ML Explanation Engine (`ml/src/ml/explanation/`):**
  - Added `contracts.py`, `context_builder.py`, `templates.py` (`RULE-01`–`RULE-06`, `en`/`hi`/`mr`, `TEMPLATE_VERSION=15.3.0`), `prompts.py` (`PROMPT_VERSION=15.3.0`, SHA-256 `7859b7aa...`, `INJECTION_PATTERNS`), `providers.py` (`DisabledProvider` default), `validators.py` (Decimal exactness, `REF-*` membership, ISO date bounds, anti-accusatory & anti-URL/storage-key checks), `engine.py`, `eval_v2.py`, and CLI `ml/src/ml/scripts/explainmyalert_cli.py`.
  - Generated `140`-case V2 evaluation suite (`explain_my_alert_v2.json`, SHA-256 `e8f9425f...`): Experiment A `1.0000` numerical/citation match (`p50=0.6671 ms`, `p95=1.1993 ms`), Experiment B live LLM `BLOCKED / NOT_RUN` (`D-19`), Experiment C `5/5` adversarial probe rejection & safe fallback.
- **Database, Backend & Frontend:**
  - Migration `0012_phase15_3_explainmyalert.py` (`finding_explanations` table, composite org FK to `findings`, `FORCE ROW LEVEL SECURITY`, `REVOKE UPDATE, DELETE` on `trustsetu_app`; `27` total ORM tables).
  - Module `services/api/src/trustsetu/modules/explainmyalert/` exposing 4 endpoints (`GET/POST .../explanation`, `GET .../versions`, `POST /inputs/explain-validation`; `84` documented OpenAPI paths), grant-scoped Reviewer auth, idempotent caching, and stale-snapshot preservation.
  - Added `ExplainMyAlertPanel.tsx` & `ExplainMyAlertParts.tsx` integrated into `FindingDetailPage.tsx` and `CaseDetailPage.tsx` (editable reviewer question prefill without automatic submission).
- **Verification:** `98/98` ML pytest, `218/218` backend pytest (incl. Golden `₹12L/₹10L/₹7.6L` `RULE-05` `₹10,000.00` diff), `0` `mypy` errors (`88` files), `47/47` Vitest (`811` built Vite modules), `10/10` live API smoke, `7/7` security audit.

---

## [0.13.0] — Phase 15.2 ProofExtract Document Intelligence (Synthetic / Production-Gated)

### Added — 2026-11-27

**Phase 15.2 — ProofExtract Document Intelligence, CPU RapidOCR + Native PDF, Benchmarking & Gated Integration (`T-15.2.1`–`T-15.2.8`)**
*(Controlled synthetic R&D implementation; defaults `AI_PROVIDER="disabled"`, `PROOFEXTRACT_ENABLED=False`, `PROOFEXTRACT_ALLOW_IN_PRODUCTION=False`, and `APP_ENV="production"` hard-blocked `503` pending `D-17`/`D-18`.)*
- **Isolated CPU OCR & PDF Stack (`ml/.venv`):**
  - Installed `rapidocr-onnxruntime==1.2.3` (`ch_PP-OCRv3` ONNX via `onnxruntime==1.32.0`, Apache-2.0), `opencv-python==5.1.0.95`, `pypdfium2==5.15.2`, `pdfplumber==0.11.11`, and `pdfminer.six==20260107`; recorded SHA-256 digests in `ml/artifacts/proofextract/model_manifest.json` (`ml/requirements.lock`).
- **Modular ProofExtract Package (`ml/src/ml/document_ai/`):**
  - Implemented `file_guard.py`, `classifier.py`, `native_pdf.py`, `cv_preprocessing.py` (`raw`, `contrast_deskew`, `binarize_clean`), `ocr_engine.py`, `layout_analyzer.py`, `normalization.py`, `field_extractor.py`, `validator.py`, `confidence.py`, `pipeline.py`, `worker.py`, `dataset_expander.py`, `benchmark.py`, and `ml/scripts/proofextract_cli.py`.
  - Expanded dataset to `500` template-grouped synthetic documents (`350` dev / `150` unseen test) + Golden Synthetic Invoice (`SYN-INV-2026-001`, `2026-11-20`, `INR 45000.00`).
  - Executed controlled benchmarks `Experiments A–E` (`--max-per-slice 10`, `OMP_NUM_THREADS=2`): `native_pdf` `0.9870` F1 / `0.90` Doc EM (`p50=52.50 ms`), `binarize_clean` RapidOCR `0.9459` F1 / `0.90` Doc EM (`p50=5740.93 ms`).
- **PostgreSQL, Backend & Frontend Integration:**
  - Migration `0011_phase15_2_proofextract.py` adding `document_extractions` and append-only `document_extraction_corrections` (`FORCE ROW LEVEL SECURITY` + `REVOKE UPDATE, DELETE` on `trustsetu_app`; `26` total ORM tables).
  - Stripped-environment subprocess launcher (`worker_adapter.py`) + 5 gated endpoints in `modules/proofextract/router.py` (`81` OpenAPI `/api/v1` paths) creating only human-confirmed `status='draft'` expenditures + `EvidenceLink` while preserving immutable `extracted_fields`.
  - Added `ProofExtractPanel.tsx` inside `DocumentDetailPage.tsx` and verified `mypy` (`0` errors / `82` files), `88/88` ML pytest, `3/3` Phase 15.2 PG/MinIO integration tests (`217/217` total backend pytest), and `45/45` Vitest (`809` built Vite modules).

---

## [0.12.0] — Phase 15.1 AI/ML Data Engineering & Evaluation Foundation

### Added — 2026-11-27

**Phase 15.1 — AI/ML Data Engineering, Synthetic Dataset Generation, Feature Engineering, Dataset Versioning & Evaluation Infrastructure (`T-15.1.1`–`T-15.1.8`)**
*(Strictly offline synthetic R&D foundation in `ml/`; core `services/api` keeps `AI_PROVIDER="disabled"`, zero models trained or deployed, and real NGO data processing remains blocked pending `D-17`–`D-21`.)*
- **Isolated ML Package & Environment (`ml/`):**
  - Created `ml/pyproject.toml`, `ml/requirements.txt`, `ml/requirements.lock`, `ml/.gitignore`, and `ml/README.md` with CPU-only Python 3.13 dependencies (no TensorFlow, PyTorch, Transformers, or external LLM SDKs).
  - Added `.github/workflows/security_scan.yml` proposing Ubuntu CI scans (`gitleaks`, `semgrep`, `pip-audit`, `npm audit`, `trivy`) for scanners unavailable locally on Windows.
- **Canonical Contracts & Synthetic Generators (`ml/src/ml/contracts/`, `ml/src/ml/generators/`, `ml/configs/`):**
  - Implemented 13 Pydantic v2 schemas in `schemas.py` enforcing UUID validation, exact `Decimal` INR precision, `SHA-256` digests, and `is_synthetic=True`.
  - Implemented `NGOGenerator`, `FinancialGenerator`, `CorrectionGenerator`, `AnomalyInjector`, `DocumentGenerator` (watermarked `"SYNTHETIC TEST DOCUMENT"` vector & simulated-scan PDFs), `AnnotationGenerator`, and `golden_fixture.py` (`1200000.00 / 1000000.00 / 760000.00`).
  - Generated both `small` (`100` NGOs, `3,934` expenditures) and `large` (`1,000` NGOs, `5,000` projects, `10,000` grants, `20,000` receipts, `30,000` allocations, `108,064` expenditures) datasets plus `100` synthetic PDFs & annotations.
- **Preprocessing, Feature Engineering, Splitting & Validation (`ml/src/ml/preprocessing/`, `document_ai/`, `features/`, `pipelines/`):**
  - Built `FinancialPreprocessor` (`108,064/108,064` valid on `large`), `document_ai/preprocessor.py` (`100/100` PDFs rendered grayscale normalized PNGs), 12-feature `FeatureEngineer` (`F01`–`F12`, train-only `fit()`, causal cutoffs, explicit `None`), `OrgGroupedSplitter`/`DocumentTemplateSplitter` (`0` overlap verified), and fail-closed `FinancialDatasetValidator`.
- **Evaluation Datasets, Metric Suites & Registry (`ml/src/ml/retrieval/`, `explanation/`, `anomaly/`, `evaluation/`, `experiments/`, `registry/`):**
  - Built `PublicCorpusBuilder` (`25/40` published corpus + `200` AskJANVISHWAS Q&A cases), `ExplainMyAlertDatasetBuilder` (`27` cases covering `RULE-01`–`RULE-06` + adversarial cases), `AnomalyResearchDatasetBuilder` (`3,646` org-grouped rows), metric suites across all capabilities, `ManifestRegistry`, `ExperimentTracker`, and 11-command CLI `ml/src/ml/scripts/pipeline.py`.
- **Verification & Documentation:**
  - `ml/` pytest suite passed **79/79**; core `services/api/` pytest & `security_check.py` re-verified intact; authored `14` new Phase 15.1 reports and reconciled AI/project tracking docs.

---

## [0.11.0] — Phase 14 Stabilization and Controlled Synthetic Release

### Added & Fixed — 2026-11-27

**Phase 14 — Whole-System Stabilization, Backup/Restore Drill & Release Verification (`T-14.1`–`T-14.8`)**
*(Engineering release candidate approved strictly for controlled synthetic-data demonstrations; real government/public pilot remains NO-GO pending `PRE_PILOT_BLOCKERS.md` & `docs/DECISIONS.md` approvals.)*
- **Observability, Readiness & Operational Safety (`services/api/src/trustsetu/`):**
  - Added `core/observability.py` (`RequestIdLogFilter`, `JsonLogFormatter`, `OperationalMetrics`, `bind_request_id`/`reset_request_id`) and fixed `Settings.configure_logging()` in `core/config.py` so `APP_ENV=production` JSON logging safely injects `request_id` without crashing non-request loggers.
  - Added `GET /ready` in `main.py` checking PostgreSQL (`SELECT 1`) and object storage (`health_check()`), failing closed with HTTP `503` without leaking credentials, DB URLs, or storage keys.
  - Added `GET /api/v1/admin/metrics` (`PLATFORM_ADMIN`-only) in `modules/admin/router.py` exposing sanitized aggregate counters and failure tallies across imports, reconciliation, publication, and storage.
- **Type Safety, Query Scale & Frontend Hygiene:**
  - Fixed `79` strict `mypy` errors across `76` backend Python files (`Success: no issues found in 76 source files`).
  - Optimized GrantTrace 10,000-row evaluation in `modules/reconciliation/input_snapshot.py` via column projections and SQL `JOIN` (`6360.05 ms` / `30.22 MB` → **`4352.21 ms` / `19.33 MB`**).
  - Added `apps/web/eslint.config.js` (`--max-warnings 0`), resolved conditional React Hook bugs in `NgoDashboard.tsx` and `OrganizationProfile.tsx`, and eliminated silent catch swallows in `ExpendituresPage.tsx` and `ExpenditureDetailPage.tsx`.
- **Reproducible Packaging, Clean Install, & Disaster Recovery (`scripts/`, Docker, CI):**
  - Fixed `scripts/seed_demo.py` snapshot creation order (`draft` → flush items → `published`) to comply with `0009` triggers on empty databases; added `scripts/seed_golden_extended.py` and `datasets/synthetic/csv_import_sample.csv`.
  - Standardized `apps/web/Dockerfile` (+ `nginx.conf`), `.github/workflows/ci.yml`, `Makefile`, `run_tests.bat`, `run_pytest.bat`, and `run_frontend_checks.bat` (`--pool=vmThreads`) on `npm` / `package-lock.json`; added MinIO healthcheck in `docker-compose.yml`, non-root `appuser` + `HEALTHCHECK` in `services/api/Dockerfile`, and pinned `services/api/requirements.lock`.
  - Added `scripts/verify_clean_install.py`, `scripts/backup_platform.py`, and `scripts/restore_platform.py` (guarding `STORAGE_BUCKET`, `trustsetu-evidence`, and `private-evidence`).
- **Verification & Documentation:**
  - `pytest tests/ -q` → **214 passed, 0 failed** (`130.23s`, incl. 42-step `test_phase14_release_verification.py`); `mypy src/trustsetu` → **0 errors (`76` files)**; `scripts/security_check.py` → **7/7 passed (`280` files)**; `npm run lint && npm run type-check && npm run build` → **0 errors/warnings (`808` modules)**; `vitest run --pool=vmThreads` → **9 files, 43 passed**; `verify_api_live.py` → **10/10 passed (`77` OpenAPI `/api/v1` routes + `/health` + `/ready`)**; headless Chrome CDP Workflow C (`v1` → `v2` → retract) + all 6 workspaces (`320–1440px`) → **0 overflow, 0 console/page/5xx errors**; `verify_clean_install.py` → **`CLEAN_INSTALL_VERIFICATION_PASSED`**; `backup_platform.py` + `restore_platform.py --allow-missing-db-objects` → **`RESTORE_DRILL_PASSED` (`23.168s`, `rls_cross_tenant_rows=0`)**.
  - Reconciled `ROLE_PERMISSION_MATRIX.md`, `docs/API.md`, `TASKS.md`, `TRACEABILITY_MATRIX.md`, `RELEASE_READINESS.md`, `README.md`, `docs/*`, and authored all `15` Phase 14 verification/operational reports.

---

## [0.10.0] — Phase 13 JANVISHWAS Public Portal

### Added & Fixed — 2026-11-27

**Phase 13 — JANVISHWAS Public Portal (`T-13.1`–`T-13.6`, `FR-09.1`–`FR-09.6`, `FR-10.1`–`FR-10.7`, `US-10`–`US-12`, `AT-11`–`AT-16`)**
- **Database Migration (`0010_phase13_janvishwas_public_portal.py`):**
  - Enabled `pg_trgm`, added partial `status = 'published'` indexes (`public_snapshots_pub_published_at_idx`, `public_snapshots_pub_geo_sector_idx`, GIN trigram `public_snapshots_pub_name_trgm_idx`) and `public_snapshot_items_snapshot_created_idx`.
  - Created allowlisted `WITH (security_invoker = true)` views `v_janvishwas_published_ngos` and `v_janvishwas_published_items` plus least-privilege `janvishwas_public` database role restricted to `SELECT` on published snapshot tables and views.
- **Backend Public Portal & Security Hardening (`core/`, `main.py`, `modules/disclosures/cache_invalidation.py`, `modules/janvishwas/`):**
  - Split public citizen routes into modular `modules/janvishwas/` (`schemas.py`, `public_projection.py`, `search.py`, `repository.py`, `service.py`, `router.py`) exposing `GET /public/ngos`, `GET /public/ngos/facets`, and `GET /public/ngos/{organization_id}`.
  - Enforced `extra="forbid"` public schemas, recursive `assert_no_private_fields()` outbound guard, parameterized `ILIKE` wildcard escaping, strict `sort` (`recent`, `name_asc`) & `page` (`1..1000`) validation, provisional sliding-window rate limits (`60/min` search/facets, `120/min` detail with `Retry-After` on `429`), `TRUST_PROXY_HEADERS=False` IP resolution, security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `X-Robots-Tag: noindex, nofollow` when `ENABLE_PUBLIC_INDEXING=False`), and `Cache-Control: public, max-age=0, must-revalidate` + `ETag` for immediate browser retraction visibility.
- **Frontend JANVISHWAS Portal (`apps/web/src/features/janvishwas/`, `PublicShell.tsx`, `index.html`, `lib/api.ts`):**
  - Built `JanvishwasHomePage.tsx` (`/`), `NgoDirectoryPage.tsx` (`/ngos`), and `NgoTransparencyProfilePage.tsx` (`/ngos/:organizationId`) with 14 modular components (`PublicNgoCard`, `PublicSearchFilters`, `PublicFinancialSummary`, `PublicFundingChart`, `PublicExpenditureChart`, `AccessibleChartTable`, `PublishedProjectCard`, `DisclosureAvailabilityIndicator`, `SourceReferencePanel`, `SourceStatusLabel`, `ReportingPeriodLabel`, `PublicationTimestamp`, `PublicEmptyState`, `PublicErrorState`), semantic landmarks, `#main-content` skip link, `noindex` meta tag, explicit `₹0.00` vs `"Not available"` semantics, and neutral FCRA indicators.
- **Verification & Documentation:**
  - `alembic upgrade head` -> `0010 (head)`; `pytest tests/ -v` -> **212 passed, 0 failed** (`156.03s`, incl. 11 unit in `test_janvishwas_portal_unit.py` & 3 integration in `test_phase13_janvishwas.py` with uncached benchmark `p50 17.3ms / p95 23.7–26.5ms`); `tsc --noEmit` & `npm run build` -> **0 errors, 808 modules (`12.33s`)**; `vitest.mjs run` -> **9 files, 43 passed, 0 failed (`33.45s`)**; `security_check.py` -> **7/7 passed (`266` files)**; `verify_api_live.py` -> **10/10 passed (`76` OpenAPI paths)**; real headless Chrome CDP E2E passed Workflows A/B/D/E/F (`320px–1440px`, 0 overflow, 0 console/page/5xx errors).
  - Created `PHASE_13_COMPLETION_REPORT.md`, `JANVISHWAS_PUBLIC_API_GUIDE.md`, `JANVISHWAS_PUBLIC_USER_GUIDE.md`, `PUBLIC_PORTAL_SECURITY_REPORT.md`, `ACCESSIBILITY_REPORT.md`, `PUBLIC_PORTAL_PERFORMANCE_REPORT.md`, and updated governance/reference docs.

---

## [0.9.0] — Phase 12 Controlled Disclosure and Moderation

### Added — 2026-11-26

**Phase 12 — Controlled Disclosure and Moderation (`T-12.1`–`T-12.7`, `FR-11.1`–`FR-11.6`, `FR-12.6`, `US-09`)**
- **Database Migration (`0009_phase12_disclosures.py`, `models/review_publication.py`):**
  - Added `source_records_org_id_uq`, `public_snapshots.version`, `moderation_reason`, `retracted_by`, `public_snapshots_org_id_uq`, period/nonblank/lifecycle consistency constraints, scoped composite FKs on `public_snapshot_items`, item-type allowlist & `INR` non-negative check constraints, PostgreSQL immutability triggers (`trg_public_snapshots_immutability`, `trg_public_snapshot_items_immutability`), dual-mode RLS (`public_snapshots_isolation`, `public_snapshot_items_isolation`), and `REVOKE DELETE ON public_snapshots FROM trustsetu_app`.
- **Controlled Disclosure & Moderation Engine (`modules/disclosures/`, `modules/janvishwas/router.py`):**
  - Implemented deny-by-default public allowlist & PII/SSRF/storage-key scanner (`public_field_policy.py`), explicit state machine (`state_machine.py`), authoritative source provenance freeze (`provenance.py`), exact Decimal validation against `accounting/calculations.py` (`validation.py`), thread-safe bounded `PublicSnapshotCache` (`cache_invalidation.py`), shared `build_public_profile_projection` & org-locked atomic publication (`publication_service.py`), zero-N+1 repository with version diffing (`repository.py`), and `API.md §10` REST routes (`router.py`).
  - Updated `modules/janvishwas/router.py` to consume `build_public_profile_projection`, `set_public_rls`, `PublicSnapshotCache`, and `ETag` + `Cache-Control: public, max-age=30, must-revalidate`.
- **Frontend NGO Disclosure & Moderator Workspaces (`apps/web/src/`):**
  - Added `DisclosuresPage.tsx` (`NGO-11`), `DisclosureDetailPage.tsx` (`NGO-12` with eligible facts builder, privacy checks & exact JANVISHWAS public preview), `ModerationQueuePage.tsx` (`ADM-01`), `ModerationDetailPage.tsx` (`ADM-02` with live diff, approve, return & retract flows), `ModeratorShell.tsx`, `PublicSnapshotPreview.tsx`, and `DisclosureStatusBadge.tsx`.
- **Verification & Documentation:**
  - `alembic upgrade head` -> `0009 (head)`; `pytest tests/ -v` -> **198 passed, 0 failed** (incl. 35 unit tests in `test_disclosure_policy_and_state.py` & 5 integration tests in `test_phase12_disclosures.py`); `tsc --noEmit` -> 0 errors; `vitest.mjs run` -> **8 files, 39 passed, 0 failed** (incl. 5 Phase 12 UI tests in `phase12.test.tsx`); `npm run build` -> **791 modules** (`19.32s`); `scripts/security_check.py` -> **7/7 passed** (`236` files); `scripts/verify_api_live.py` -> **10/10 passed** (`75` OpenAPI paths); live TCP HTTP + server restart persistence passed.
  - Created `PHASE_12_COMPLETION_REPORT.md`, `DISCLOSURE_WORKFLOW.md`, `PUBLIC_FIELD_ALLOWLIST.md`, `PUBLICATION_STATE_TRANSITION_MATRIX.md`, `PUBLICATION_PRIVACY_ASSESSMENT.md`, and updated governance docs.

---

## [0.8.0] — Phase 11 Reviewer Cases and Clarification

### Added — 2026-11-26

**Phase 11 — Reviewer Cases and Clarification (`T-11.1`–`T-11.8`, `FR-01.5`, `FR-08.1`–`FR-08.8`, `FR-12.5`, `US-07`, `US-08`)**
- **Database Migration (`0008_phase11_review_cases.py`, `models/review_publication.py`):**
  - Added `review_cases.version`, `review_case_closed_at_consistency`, `review_cases_org_finding_fk`, `review_events.parent_event_id`, `review_events_org_id_uq`, scoped composite FKs, `review_event_message_required_check`, timeline indexes, dual-mode RLS on `review_cases` & `review_events` (`app.current_org_id` or reviewer-owned `app.current_user_id`), and `REVOKE DELETE ON review_cases` / `REVOKE UPDATE, DELETE ON review_events` from `trustsetu_app`.
- **Review Case Workflow Engine (`modules/review_cases/`, `modules/documents/router.py`, `modules/reconciliation/`):**
  - Implemented explicit state machine (`state_machine.py`), active org/grant/project scope verifier (`permissions.py`), idempotent case creator + `PLATFORM_ADMIN` assignment (`assignment_service.py`, `D-05`), zero-N+1 repository (`repository.py`), transactional workflow service (`service.py`), and REST router (`router.py` exposing `API.md §9` + `/review/workload`, `/review/cases`, `/review/cases/{case_id}/assign`, `/admin/review-cases`, `/organizations/{org_id}/findings/{finding_id}/review-case`).
  - Integrated case-attached `EvidenceLink` (`review_case_id`) and `ReviewEvent.document_version_id` authorized streaming in `modules/documents/router.py`, plus `review_case_id` / `review_case_status` enrichment on `FindingDto` and `FindingDetailDto`.
  - Isolated internal reviewer `note` events cleanly from all NGO endpoints and enforced `409 STATE_CONFLICT` terminal immutability + `SELECT ... FOR UPDATE` + optimistic version checks.
- **Frontend Workspaces (`apps/web/src/`):**
  - Added `ReviewerDashboard.tsx` (`REV-01`), `CaseQueue.tsx` (`REV-02`), `CaseDetailPage.tsx` (`REV-03`/`04`/`05` with inline document preview & decision confirmation dialogs), `ClarificationsPage.tsx`, `ClarificationDetailPage.tsx` (`NGO-10` with inline upload & existing document attachment), `ReviewCaseBadge.tsx`, and Platform Admin case assignment table in `AdminDashboard.tsx`.
- **Verification & Documentation:**
  - `alembic upgrade head` -> `0008 (head)`; `pytest tests/ -v` -> **158 passed, 0 failed** (incl. 50 unit tests in `test_review_state_machine.py` & 5 integration tests in `test_phase11_review_cases.py`); `tsc --noEmit` -> 0 errors; `vitest.mjs run --pool=vmThreads` -> **7 files, 34 passed, 0 failed**; `npm run build` -> **784 modules**; `scripts/security_check.py` -> **7/7 passed** (209 files); `scripts/verify_api_live.py` -> **10/10 passed** (64 OpenAPI paths); live TCP HTTP subprocess E2E + server restart persistence passed.
  - Created `PHASE_11_COMPLETION_REPORT.md`, `REVIEW_WORKFLOW.md`, `REVIEW_STATE_TRANSITION_MATRIX.md`, and updated project docs.

---

## [0.7.0] — Phase 10 GrantTrace Deterministic Reconciliation

### Added — 2026-11-25

**Phase 10 — GrantTrace Deterministic Reconciliation (`T-10.1`–`T-10.11`, `FR-07.1`–`FR-07.6`, `US-06`)**
- **Database Migration (`0007_phase10_granttrace.py`, `models/finance.py`):**
  - Added `reported_balances` minimal table (`D-P10-01`) with composite `(organization_id, grant_id)` FK to `grants`, balance type check, and non-negative check.
  - Added `(organization_id, id)` unique constraints on `rule_runs`, `findings`, `reported_balances`, `finding_records_unique_target_uq` duplicate-link guard, query-derived indexes, PostgreSQL Row-Level Security (`*_org_isolation` using `app.current_org_id`), and `REVOKE DELETE` from `trustsetu_app`.
- **Deterministic Reconciliation Engine (`modules/reconciliation/`):**
  - Built `fingerprints.py` (canonical SHA-256 `input_fingerprint` & `finding_fingerprint`), `input_snapshot.py` (batched SQL snapshot with zero N+1 queries and `REPEATABLE READ` support), `registry.py` (`RULESET_VERSION = "1.0.0"`, `D-P10-03`), `engine.py`, `repository.py`, `service.py` (reuses equivalent completed runs with `200 reused=true`, blocks overlapping runs with `409`, recovers cleanly to `failed` with zero partial findings and audit trail), and `router.py` (`POST/GET .../reconciliations`, `GET .../reconciliations/summary`, `GET .../reconciliations/{run_id}`, `GET .../findings`, `GET .../findings/{finding_id}`, `GET/POST .../reported-balances`; `5/10 min` org rate limit, grant-scoped reviewer reads).
  - Implemented `RULE-01` (Duplicate Invoice Reference), `RULE-02` (Budget Category Overspend), `RULE-03` (Out-of-Period Expenditure), `RULE-04` (Missing Required Evidence — evaluates only when configured, distinguishing `absent`/`quarantined`/`present`/`storage_unavailable`), `RULE-05` (Balance Mismatch reusing `accounting/calculations.py`), and `RULE-06` (Invalid Transactions enforced at ingestion, `D-P10-02`).
- **Frontend GrantTrace Workflows (`apps/web/src/`):**
  - Added `ReconciliationPage.tsx` (org grant overview + grant reconciliation workspace, `Stale Evaluation` indicator, reported balances modal, filterable findings, read-only on `/review` routes) and `FindingDetailPage.tsx` (mandatory neutral disclaimer, calculation details, supporting record links).
  - Updated `GrantDetailPage.tsx`, `NgoDashboard.tsx`, `NgoShell.tsx`, `ReviewerShell.tsx`, `App.tsx`, and `lib/api.ts`.
- **Verification & Documentation:**
  - `alembic current` -> `0007 (head)`; `pytest tests/ -v` -> **103 passed, 0 failed** (3 `test_fingerprints.py`, 7 `test_granttrace_engine.py`, 2 `test_models.py`, 5 `test_phase10_reconciliation.py` incl. AT-06/AT-07, RLS, recovery & 100/1,000/10,000-row benchmarks + all Phase 1–9 tests); `tsc --noEmit` -> 0 errors; `vitest --pool=vmThreads` -> **6 files, 30 passed, 0 failed**; `npm run build` -> **779 modules**; `security_check.py` -> **7/7 passed** (192 files); `verify_api_live.py` -> **10/10 passed** (53 OpenAPI paths); live TCP HTTP E2E + server restart persistence passed.
  - Created `PHASE_10_COMPLETION_REPORT.md`, `GRANTTRACE_RULE_CATALOG.md`, `GRANTTRACE_EVALUATION_REPORT.md`, and updated all governance docs.

---

## [0.6.0] — Phase 9 CSV Preview, Validation and Commit

### Added — 2026-11-25

**Phase 9 — Bulk Expenditure CSV Import (`T-9.1`–`T-9.6`, `FR-06.2`–`FR-06.4`, `FR-06.8`, `US-04`)**
- **Database Migration (`0006_phase9_csv_imports.py`, `models/finance.py`):**
  - Hardened `import_batches` with `import_batches_storage_key_uq`, non-negative `valid_rows`/`invalid_rows` checks, `total_rows = valid_rows + invalid_rows` consistency check, `file_sha256` hex constraint, nonblank filename/idempotency constraints, `import_batch_committed_check`, lookup indexes (`import_batches_org_status_idx`, `import_batches_org_sha256_idx`), Row-Level Security (`import_batches_org_isolation`), and `REVOKE DELETE ON import_batches FROM trustsetu_app`.
- **Private Storage, CSV Parser & Validation Engine (`core/config.py`, `core/file_validation.py`, `core/object_storage.py`, `modules/accounting/csv_import.py`):**
  - Added configurable CSV import bounds (`MAX_CSV_IMPORT_SIZE_BYTES=5242880`, `MAX_CSV_IMPORT_ROWS=2000`, `MAX_CSV_FIELD_LENGTH=2000`, `MAX_CSV_VALIDATION_ERRORS_STORED=500`), `build_import_object_key`, and `read_and_validate_csv_upload` enforcing `.csv` extension, bounded streaming size, empty/binary rejection, UTF-8 / UTF-8 BOM decoding, SHA-256 checksum, and deployment malware-scan policy.
  - Built deterministic CSV parser (`parse_csv_import_text`, logical `source_row_number` starting at `2` after header `1`), column alias mapper rejecting forbidden authority columns (`organization_id`, `created_by`, `status`), batch org-scoped grant/project resolver (zero N+1 queries), exact `Decimal` `NUMERIC(18,2)` `INR` > 0 & ISO `YYYY-MM-DD` validation, intra-file duplicate row guard (retaining distinct duplicate-looking `invoice_reference` candidates for GrantTrace), bounded error storage, and formula-injection-protected CSV error export (`neutralize_csv_formula`).
- **Backend APIs & Provenance (`modules/accounting/imports_router.py`, `modules/accounting/router.py`, `main.py`):**
  - Implemented `GET /organizations/{org_id}/imports/contract`, `GET .../imports/template`, `POST/GET .../imports`, `GET .../imports/{import_id}` (with paginated preview), `GET .../imports/{import_id}/errors/export`, `POST .../imports/{import_id}/validate`, and `POST .../imports/{import_id}/commit` (`SELECT ... FOR UPDATE NOWAIT`, live checksum + grant/project revalidation, atomic bulk `posted` expenditure creation per `D-P9-01`, full rollback on error, Level 1 upload idempotency, Level 2 committed SHA-256 duplicate protection, Level 4 commit idempotent replay, 10/10-min rate limits, and append-only audit events without exposing `storage_key` or CSV contents).
  - Enriched `GET /expenditures` and `GET /expenditures/{id}` with `import_batch_filename`, `import_committed_at`, and `origin_import_*` fields preserving source provenance across historical correction chains.
- **Frontend 5-Step Import UI & Provenance (`apps/web/src/`):**
  - Added `ImportsPage.tsx` (5-step Upload → Preview → Validate → Review & Commit → Results wizard + filterable Import History), updated `ExpenditureDetailPage.tsx` (CSV Source Provenance panel), `ExpendituresPage.tsx`, `NgoShell.tsx`, `ReviewerShell.tsx`, `App.tsx`, and `lib/api.ts`.
- **Verification:**
  - `alembic current` -> `0006 (head)`; `pytest -v` -> **88 passed, 0 failed** (includes 5 unit tests in `test_csv_import.py` and 6 live PostgreSQL + MinIO integration tests in `test_phase9_csv_imports.py` covering Golden ₹8,10,000.00, AT-04/AT-05, concurrency, rollback, RLS/`trustsetu_app`, and 100/1,000-row benchmarks); `tsc --noEmit` -> 0 errors; `vitest run` -> **5 files, 27 passed, 0 failed**; `vite build` -> 777 modules; `security_check.py` -> 7/7 passed (168 files); `verify_api_live.py` -> 10/10 passed (47 OpenAPI paths); live HTTP E2E + server restart persistence verified. See `PHASE_9_COMPLETION_REPORT.md`.

---

## [0.5.0] — Phase 8 Expenditure Ledger and Historical Corrections

### Added — 2026-11-25

**Phase 8 — Expenditure Ledger & Historical Corrections (`T-8.1`–`T-8.6`)**
- **Database Migration (`0005_phase8_expenditures.py`, `models/finance.py`):**
  - Added `idempotency_key` and `correction_reason` columns to `expenditures`, nonblank checks, `expenditure_import_consistency_check`, `expenditure_correction_reason_required`, composite `(organization_id, id)` uniqueness on `import_batches`, composite scoped FKs (`expenditures_org_supersedes_fk`, `expenditures_org_import_batch_fk`), partial unique indexes (`expenditures_org_supersedes_uq`, `expenditures_org_idem_uq`), and status/grant/project/date query indexes.
  - Enabled PostgreSQL Row-Level Security (`expenditures_org_isolation`) on `expenditures` and revoked `DELETE` from `trustsetu_app`.
- **Financial Calculations & Backend APIs (`modules/accounting/`, `modules/documents/router.py`):**
  - Extended `calculations.py` with `GrantFinancialMetrics.posted_expenditure_count`, `award_utilization_pct`, `received_utilization_pct`, and `get_organization_financial_summary` breakdowns per grant, project, and budget-vs-actual category (counting `posted` rows only; preserving negative overspent/overdrawn balances without clamping).
  - Implemented `GET/POST /organizations/{org_id}/expenditures`, `GET/PATCH /organizations/{org_id}/expenditures/{expenditure_id}` (draft-only edits plus `draft -> posted`/`void`; `409 STATE_CONFLICT` on `posted`/`superseded`/`void`), and `POST /organizations/{org_id}/expenditures/{expenditure_id}/corrections` (atomic `SELECT ... FOR UPDATE` replacement preserving original row & evidence, optional `carry_forward_evidence`, full `correction_chain`, and `expenditure.created`/`updated`/`posted`/`voided`/`corrected` audit events).
  - Extended `modules/documents/router.py` reviewer scope resolution so grant/project-scoped reviewers can view and download evidence attached to in-scope expenditures while write mutations return `403`.
- **Frontend Expenditure Workspace (`apps/web/src/`):**
  - Added `ExpendituresPage.tsx` (status/grant/project/category/date/search filters, pagination, Record Expenditure modal) and `ExpenditureDetailPage.tsx` (summary, linked evidence panel via `EntityEvidenceSection.tsx`, Draft Edit / Post / Void actions, and Historical Correction workflow + linked correction chain).
  - Updated `NgoDashboard.tsx` (live `recognized_expenditure`, `remaining_award`, `remaining_received_funds`, grant utilization & project breakdown), `GrantDetailPage.tsx` (posted spend + utilization metrics), `NgoShell.tsx`, `ReviewerShell.tsx`, `App.tsx`, and `lib/api.ts`.
- **Verification:**
  - `alembic current` -> `0005 (head)` on live PostgreSQL 16 + MinIO; `pytest -v` -> **77 passed, 0 failed** (including 4 `test_calculations.py` unit tests and 6 `test_phase8_expenditures.py` live PG/MinIO integration tests covering the Golden Community Water fixture `₹12,00,000.00` awarded / `₹10,00,000.00` received / `₹7,60,000.00` spend and `₹50,000.00 -> ₹45,000.00` correction `₹7,55,000.00`, concurrency/rollback, RLS/`trustsetu_app`, and reviewer scope).
  - `tsc --noEmit` -> 0 errors; `vitest run` -> **4 files, 24 passed, 0 failed**; `vite build` -> clean (`dist/`, 776 modules); `scripts/security_check.py` -> **7/7 checks passed** (160 files scanned, 0 secrets); `scripts/verify_api_live.py` -> **10/10 checks passed** (40 OpenAPI paths); live HTTP E2E + server restart persistence verified against `:8000` and `:5173`. See `PHASE_8_COMPLETION_REPORT.md`.

---

## [0.4.0] — Phase 7 Private Documents, Immutable Versions, Evidence Links & Sources

### Added — 2026-11-25

**Phase 7 — Private Documents, Versions & Provenance (`T-4.5`, `T-7.1`–`T-7.7`)**
- **Infrastructure & Object Storage (`core/object_storage.py`, `docker-compose.yml`):**
  - Updated `docker-compose.yml` `minio` service to `cgr.dev/chainguard/minio:latest` on ports `9000`/`9001` with healthcheck.
  - Added S3-compatible `PrivateObjectStorage` adapter (`boto3` with bounded timeouts, standard retries, SSE-S3 encryption for `s3`, private bucket initialization for `minio`, opaque `build_object_key` omitting user filenames, and orphan cleanup via `delete_object_safe`).
- **File Validation & Malware Screening Policy (`core/file_validation.py`, `core/config.py`):**
  - Enforced chunked `MAX_UPLOAD_SIZE_BYTES`, zero-byte rejection, magic-byte signature validation (`application/pdf`, `image/jpeg`, `image/png`), `pypdf` structural parsing & rejection of `/JavaScript`/`/JS`/`/Launch`/`/RichMedia`, `Pillow` image decode verification, filename traversal sanitization, and SHA-256 checksum computation.
  - Added `MALWARE_SCAN_POLICY` (`disabled` marks `scan_status="not_scanned"`, never falsely `"clean"`; `clamav_required` executes ClamAV `INSTREAM` scan and fails closed with `503`/`403` when unreachable or infected).
- **Database Migration (`0004_phase7_documents_sources.py`):**
  - Added `processing_status`, `scan_status`, `scanned_at` to `document_versions`; `notes` to `source_records`; composite `(organization_id, id)` uniqueness on `funding_receipts`, `expenditures`, `review_cases`, `documents`, `document_versions`.
  - Added composite scoped foreign keys across `document_versions`, `evidence_links` (all 5 targets), and `source_records`; added partial unique indexes preventing duplicate evidence links; enabled PostgreSQL RLS (`*_org_isolation`) and revoked `DELETE`/`UPDATE` on immutable evidence tables for `trustsetu_app`.
- **Backend API (`modules/documents/router.py`):**
  - Implemented `GET/POST /organizations/{org_id}/documents`, `GET /documents/{doc_id}`, `GET/POST /documents/{doc_id}/versions` (`SELECT ... FOR UPDATE` row locking + orphan cleanup on DB rollback), `GET /documents/{doc_id}/versions/{ver_id}/download` (`Cache-Control: private, no-store, max-age=0`, `X-Content-Type-Options: nosniff`, `X-Document-Sha256`, reviewer grant/project evidence-link scoping), `GET/POST /evidence-links`, and `GET/POST /sources` / `GET /sources/{source_id}` (NGO vs. Reviewer `source_status` guard + SSRF-safe URL validation), plus sliding-window upload rate limiting and audit logging without leaking `storage_key`.
- **Frontend Components & Pages (`apps/web/src/`):**
  - Added `FileUpload.tsx` (completing `T-4.5`), `DocumentViewerModal.tsx` (authorized blob preview with `URL.revokeObjectURL` cleanup and honest scan badges), `EntityEvidenceSection.tsx`, `DocumentsPage.tsx`, `DocumentDetailPage.tsx`, and `SourcesPage.tsx`; wired evidence panels into `ProjectDetailPage.tsx` and `GrantDetailPage.tsx` (Grant Evidence tab + Funding Receipt evidence modal) and updated `NgoShell.tsx`, `ReviewerShell.tsx`, and `App.tsx`.
- **Verification:**
  - 70 backend tests passing (`pytest`: 17 unit file validation/SSRF + 11 live PostgreSQL & MinIO Phase 7 tests + 42 regression tests).
  - 21 frontend tests passing (`vitest`), `tsc --noEmit` 0 errors, `vite build` clean (`dist/`), `security_check.py` 7/7 passed, `verify_api_live.py` 10/10 passed, and live browser E2E walkthrough verified with reload persistence.

---

## [0.3.0] — Phase 4 Design System & Phase 6 Projects, Grants, Receipts & Budget Allocations

### Added — 2026-11-25

**Phase 4 — Design System & Role-Specific Shells (`apps/web/src/`)**
- Added shared UI primitives conforming to `DESIGN.md`: `Button.tsx`, `FormField.tsx` (`Input`, `Textarea`, `Select` with INR currency prefix and accessible errors), `Card.tsx`, `Alert.tsx`, `DataTable.tsx`, `Pagination.tsx`, `Modal.tsx`, `FinancialMetricTile.tsx`, `FinancialChart.tsx` (Recharts bar charts with toggleable equivalent data table).
- Upgraded `NgoShell.tsx`, `AdminShell.tsx`, and `ReviewerShell.tsx` to responsive layouts with `64px` topbar, `248px` collapsible mobile-ready sidebar, active organization switcher, and role-based post-login redirects (`LoginPage.tsx`, `PrivateRoute.tsx` 403 view).
- Enforced server-side double-submit CSRF validation middleware (`verify_csrf_middleware` in `main.py`) for all cookie-authenticated mutations and replenished `X-CSRF-Token` on `GET /auth/me`.

**Phase 6 — Projects, Grants, Funding Receipts & Budget Allocations**
- **Database Migration (`0003_phase6_finance_domain.py`):**
  - Added `operational_area`, `objectives`, `status` (`planned`/`active`/`completed`/`suspended`/`closed`) and nonblank constraints to `projects`.
  - Added `sanction_reference` (partial unique per org), `reporting_period`, `status` (`draft`/`active`/`completed`/`closed`) to `grants`.
  - Added `funding_source_reference`, `idempotency_key` (partial unique per grant), and composite scoped FK `(organization_id, grant_id)` to `funding_receipts`.
  - Added `effective_date`, `notes`, `revision_number` uniqueness, and composite scoped FKs to `budget_allocations` and `expenditures`.
  - Enabled PostgreSQL Row-Level Security (`ENABLE ROW LEVEL SECURITY` + `*_org_isolation` policies) on `projects`, `grants`, `funding_receipts`, and `budget_allocations`; hardened `trustsetu_app` role (`REVOKE DELETE` on `funding_receipts`, `budget_allocations`, `audit_events`, `review_events`).
- **Centralized Financial Calculation Service (`modules/accounting/calculations.py`):**
  - Exact `Decimal` INR arithmetic distinguishing `award_amount`, `funds_received`, `total_allocated`, `undisbursed_award`, `unallocated_award`, and unrecorded (`None`) vs recorded `recognized_expenditure`.
- **Backend APIs:**
  - `modules/projects/router.py`: `GET/POST /organizations/{id}/projects`, `GET/PATCH /organizations/{id}/projects/{pid}`, `GET /organizations/{id}/projects/{pid}/allocations`.
  - `modules/grants/router.py`: `GET/POST /organizations/{id}/grants`, `GET/PATCH /organizations/{id}/grants/{gid}`, `GET/POST /organizations/{id}/grants/{gid}/receipts` (with idempotency), `GET/POST /organizations/{id}/grants/{gid}/allocations`, `GET /organizations/{id}/allocations/{aid}/history`, `POST /organizations/{id}/allocations/{aid}/revisions` (concurrency-safe via `SELECT ... FOR UPDATE`).
  - `modules/organizations/router.py`: `GET /organizations/{id}/financial-summary`, `GET /organizations/{id}/audit-events`.
- **Frontend NGO Financial Workflows:**
  - `ProjectsPage.tsx`, `ProjectDetailPage.tsx`, `GrantsPage.tsx`, `GrantDetailPage.tsx` (Overview, Funding Receipts tab, Budget Allocations tab + Revision + History modal), and data-driven `NgoDashboard.tsx`.
- **Verification:**
  - 42 backend tests passing (`pytest` against live PostgreSQL 16 including `trustsetu_app` RLS tests and `asyncio.gather` concurrency tests).
  - 16 frontend Vitest unit & component tests passing; `tsc --noEmit` 0 errors; `vite build` clean; `security_check.py` 0 secrets; live browser E2E walkthrough verified.

---

## [0.2.0] — Phase 2 Identity, Access Control & Organization Management Complete

### Added — 2026-11-24

**Phase 2 — Identity Foundation, RBAC, Onboarding, Governance (T-2.1 through T-5.6)**

- **Database & Schema Enhancements (Alembic 0002):**
  - Added brute-force protection columns to `users`: `failed_login_attempts`, `locked_until`, `last_login_at`.
  - Added password reset columns to `users`: `password_reset_token` (unique), `password_reset_expires`.
  - Added invitation flow columns to `organization_memberships`: `invited_by`, `invitation_token` (unique), `invitation_expires_at`, `invitation_status` (check constraint for `pending`, `active`, `expired`, `revoked`).
  - Added specialized indexes for membership lookups, reviewer scopes, and audit entity filtering.
- **Enhanced Authentication & Security (`modules/auth/router.py`):**
  - Implemented 5-attempt brute-force rate limiting locking accounts for 15 minutes (`429 ACCOUNT_LOCKED`).
  - Implemented password change endpoint (`POST /auth/change-password`) requiring current password verification.
  - Implemented password recovery flow (`POST /auth/request-password-reset`, `POST /auth/reset-password`) using single-use secure tokens.
  - Sanitized identity response in `_build_identity` strictly omitting password hashes and internal credentials.
- **Organization & Membership Management (`modules/organizations/router.py`):**
  - Platform Admin NGO creation endpoint (`POST /organizations`) binding the first NGO_ADMIN in an atomic transaction.
  - Organization listing endpoint (`GET /organizations`) scoped to accessible organizations.
  - Concealment of unauthorized NGO resources using `404 Resource Not Found` (prevents cross-tenant existence enumeration).
  - Role-protected organization update endpoint (`PATCH /organizations/{id}`) restricted to NGO_ADMIN.
  - Team membership management (`GET /organizations/{id}/members`, `POST /organizations/{id}/members`, `DELETE /organizations/{id}/members/{id}`).
  - Enforced business invariant: **Last NGO Administrator cannot be revoked** (`409 STATE_CONFLICT`).
- **Platform Administration & Governance (`modules/admin/router.py`):**
  - Platform Admin user account provisioning (`POST /admin/users`) with optional password or cryptographically random generation.
  - User status activation and deactivation (`PATCH /admin/users/{id}/status`), preventing Platform Admin self-deactivation.
  - Platform role assignment and revocation (`POST/DELETE /admin/users/{id}/platform-roles`), preventing self-revocation of the last `PLATFORM_ADMIN`.
  - Reviewer assignment management (`POST/DELETE /admin/reviewer-assignments`) with strict scope consistency validation.
- **Append-Only Audit Logging (`core/audit.py`):**
  - Immutable audit trail recording all identity events (`user.login`, `user.login_failed`, `user.logout`, `user.provisioned`, `user.status_changed`, `org.created`, `org.updated`, `member.invited`, `member.assigned`, `member.revoked`, `role.assigned`, `role.revoked`, `reviewer.assigned`, `reviewer.revoked`).
  - Strict payload sanitization redacting passwords, hashes, and secrets.
- **Frontend Workflows & Screens (`apps/web`):**
  - `OrganizationProfile.tsx`: Complete profile viewer and editor with live API binding and validation.
  - `MembersPage.tsx`: Full team management table, member invitation modal, and role revocation with last-admin safeguards.
  - `AdminDashboard.tsx`: Comprehensive multi-tab governance control plane for user accounts, NGO onboarding, platform roles, and reviewer assignments.
  - `PasswordResetPage.tsx`: Dual-mode password recovery interface.
  - Updated `App.tsx` routes and `NgoShell.tsx` navigation links.
  - All 8 Vitest unit tests passing; zero TypeScript compilation errors (`tsc --noEmit` exit 0).
- **Automated Verification:**
  - 32 backend tests (25 Phase 1 + 7 Phase 2 integration tests) passing 100% against live PostgreSQL.
  - Phase 2 security checklist passed with zero critical vulnerabilities.

---

## [0.1.0] — Phase 1 Development & Runtime Foundation Complete

### Added — 2026-11-24

**Phase 1 — Development/Runtime Foundation (T-1.1 through T-1.11)**

- **Infrastructure & Containerization:**
  - Configured `docker-compose.yml` for PostgreSQL 16 Alpine and MinIO S3-compatible storage.
  - Created `infrastructure/db/init.sql` with restricted runtime role `trustsetu_app` (`NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT`).
  - Verified Docker Engine and Docker Compose; started and verified healthy `trustsetu360-db-1` on port 5432.
- **Database Architecture & Alembic Migrations:**
  - Implemented all 23 P0 SQLAlchemy 2.0 ORM models in `src/trustsetu/models/` (`identity.py`, `finance.py`, `evidence.py`, `review_publication.py`).
  - Authored and applied initial Alembic migration `0001_initial_schema.py` creating all 23 tables in PostgreSQL.
  - Configured `asyncio.WindowsSelectorEventLoopPolicy()` for psycopg3 on Windows.
- **Fictional Development Seeder:**
  - Authored `datasets/synthetic/` CSV fixtures and `scripts/seed_demo.py`.
  - Implemented golden fixture matching PRD §8.7 and DATABASE.md §7:
    - Award: ₹12,00,000.00
    - Received: ₹10,00,000.00
    - Posted Spend: ₹7,60,000.00
    - Derived: Remaining Award ₹4,40,000.00 | Remaining Received ₹2,40,000.00 | Undisbursed ₹2,00,000.00
  - Verified idempotency: repeated execution skips cleanly with zero duplicate records.
- **Backend API Foundation (FastAPI):**
  - Application entry in `src/trustsetu/main.py` with lifespan event handlers and connection pooling.
  - Strict structured exception handling (`AppError`, `RequestValidationError`, `Exception`) conforming to `API.md` §1.1.
  - Correlation ID middleware (`X-Request-ID`) attached to every request and response.
  - CORS middleware configured with explicit origin allowlist.
  - Authentication router (`/api/v1/auth/login`, `/api/v1/auth/logout`, `/api/v1/auth/me`) with HttpOnly Secure session cookies and CSRF token propagation.
  - Public JANVISHWAS transparency router (`/api/v1/public/ngos`, `/api/v1/public/ngos/{id}`) with published snapshot scoping.
  - Health endpoint (`/health`) and OpenAPI schema (`/api/v1/openapi.json`, `/api/v1/docs`).
- **Frontend Architecture (React 18 + Vite + TypeScript):**
  - Modern frontend foundation in `apps/web/` using Tailwind CSS design tokens from `DESIGN.md`.
  - Route shells (`PublicShell`, `NgoShell`, `ReviewerShell`, `AdminShell`).
  - Route guards (`PrivateRoute`) and navigation flows.
  - Page components: `NgoDirectory`, `NgoTransparency`, `LoginPage`, `NgoDashboard`.
  - Vitest test suite and type definitions in `src/vite-env.d.ts`.
- **Verification & Automated Testing:**
  - Backend pytest suite: 25 tests passing (17 unit + 8 PostgreSQL integration tests).
  - Vitest frontend suite: 7/7 unit tests passing.
  - TypeScript type check (`tsc --noEmit`): 0 errors.
  - Vite production build (`vite build`): compiled in 6.46s to `apps/web/dist/`.
  - Live smoke verification script (`scripts/verify_api_live.py`): 10/10 checks passing.
  - Automated security audit script (`scripts/security_check.py`): 5/5 checks passing (zero secret leaks).

---

## [Unreleased] — Phase 0 Audit and Foundation

### Added — 2026-11-24

**Phase 0 — Repository and Documentation Audit (T-0.1 through T-0.5)**

- Completed read-only audit of repository. No application code found; repository contains documentation only.
- Read and reconciled all source-of-truth documents:
  - `docs/PRD.md` (1966 lines, P0–P2 requirements documented)
  - `docs/ARCHITECTURE.md` (proposed draft, pending approval)
  - `docs/DATABASE.md` (23 P0 tables, financial contract, RLS design)
  - `docs/API.md` (REST contracts, error codes, pagination, rate limits)
  - `docs/DESIGN.md` (design tokens, component inventory, screen list)
  - `docs/IMPLEMENTATION_PLAN.md` (15 phases, golden demo requirements)
  - `docs/DECISIONS.md` (22 decisions, 7 scope confirmations, 15 pending)
  - `docs/SECURITY.md` (threat model, 12-point acceptance suite)
  - `docs/reference/MASTER_PROJECT_BLUEPRINT.md`
  - `docs/reference/PROJECT_STRUCTURE.md`
- Created `TASKS.md` — 80 tasks across 15 phases tracking all P0 work.
- Created `CHANGELOG.md` (this file).
- Created `TRACEABILITY_MATRIX.md` — PRD ↔ DB ↔ API ↔ UI mapping.
- Created `RELEASE_READINESS.md` — gate checklist for MVP.
- Created `docs/DECISIONS.md` entries updated with engineering decisions resolved at audit.

**Key findings from audit:**
- Repository has zero application code — full implementation is required.
- Architecture (FastAPI + PostgreSQL + React + MinIO) is proposed and consistent with PRD.
- Stack decision D-02 is internally consistent; proceeding with FastAPI/Python/PostgreSQL/React/TypeScript.
- Authentication decision D-03: implementing cookie-based `HttpOnly Secure SameSite=Lax` sessions with CSRF protection.
- Object storage D-08: MinIO for local development (S3-compatible); provider for deployment to be decided (D-22).
- Financial correction D-10: immutable posted records, superseding entries, historical chain preserved.
- Currency D-11: INR only, `NUMERIC(18,2)`, decimal JSON strings.
- No real personal data will be used until D-12 (retention policy) and D-17 (real data access) are resolved.
- 22 decisions remain pending approval; none block P0 engineering work per analysis.

### Changed
- Nothing changed (no prior implementation).

### Security
- No secrets, credentials, or sensitive data present in repository.

---

## Planned releases

| Milestone | Target phases | Expected content |
|---|---|---|
| v0.1.0-alpha | 1–3 | Running stack, database, authentication |
| v0.2.0-alpha | 4–6 | NGO profile, grants, design system |
| v0.3.0-alpha | 7–9 | Documents, expenditure, CSV import |
| v0.4.0-alpha | 10–11 | Reconciliation, reviewer cases |
| v0.5.0-alpha | 12–13 | Disclosure approval, JANVISHWAS public portal |
| v1.0.0-MVP | 14 | Stabilized, verified, full P0 demo |
