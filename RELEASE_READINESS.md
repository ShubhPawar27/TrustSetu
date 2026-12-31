# RELEASE_READINESS.md — TrustSetu360 × JANVISHWAS

**Version:** 2.0 · **Last updated:** 2026-12-02  
**Purpose:** MVP release gate checklist. No feature claimed as complete unless each checkbox is verified with actual evidence (test command + output).

> **Current status:** 🟢 PHASES 0–14 COMPLETE (`v0.11.0`, Synthetic Release Candidate) + 🟡 PHASES 15.7 & 16 Synthetic Governance Integrated + Pilot Steps 00–05 Backend Recovery & Stabilization Verified (`v0.20.3`, **Synthetic Dev/Staging PASS**) — **Live Govt Integrations (`D-16`), Production AI (`D-17`–`D-22`), & Real NGO Pilot remain `NO-GO`**.  
> **Release Decisions:**  
> 1. **Phase 16 Integration Engineering & Pilot Step 05 Backend Verification Gate:** **PASS** (`285/285` backend pytest incl. `168/168` unit & `test_step05_windows_cleanup.py` `2/2`, `121/121` ML pytest, `68/68` Vitest across `17` files, `0` ESLint/TSC/Vite `830`-module build errors, `0` mypy issues across `144` backend source files, `verify_infra.bat` + `verify_database.bat dev/test` exit `0`, `verify_tenant_isolation.bat` `8/8`, `verify_backend.bat` `8/8` / `125` OpenAPI paths / `154` operations, `--isolated-e2e` `21/21`, coordinated PG+MinIO backup `backup_20261228T050340Z` verified, `security_check.py` `7/7` across `810` files, `0` mutations on dev `trustsetu` `19,161` rows, and read-only browser smoke on `/`, `/ngos`, `/ask`, `/login`).  
> 2. **Controlled Synthetic-Data Release:** **GO** (demonstration/research only with synthetic fixtures & `noindex`; `AI_PROVIDER="disabled"`, `PRODUCTION_GOVERNMENT_INTEGRATIONS_GO=False`, `synthetic_gov_sandbox` blocked in `production`).  
> 3. **Real Government Pilot / Live Partner APIs / Public Production AI Launch:** **NO-GO** until governance approvals (`D-01`–`D-15`, `D-16`, `D-17`–`D-22`), partner onboarding letters (`API Setu`/`PFMS`), ClamAV (`D-09`), prod `npm` CVE upgrades, SAST/pentest, and PO reconciliation of `PRD §25 D-05` (`US-16` Donor Portal) close (`PRE_PILOT_BLOCKERS.md`, `PRODUCTION_AI_BLOCKERS.md`).

---

## MVP Release Gates

### Gate 1: Infrastructure and Foundation

| Check | Evidence required | Status |
|---|---|---|
| Docker Compose stack starts cleanly from fresh clone | `docker compose up -d db` healthy; port 5432 active | ✅ PASSED |
| PostgreSQL migrations run successfully | `alembic upgrade head` creates all 23 P0 tables; zero errors | ✅ PASSED |
| Backend API serves OpenAPI docs at `/api/v1/docs` | HTTP 200 response; verified schema at `/api/v1/openapi.json` | ✅ PASSED |
| Frontend builds without TypeScript errors | `npm run type-check` (tsc --noEmit) and `npm run build` exit 0 | ✅ PASSED |
| Backend test suite exists and runs | `pytest services/api/tests` exits 0 (32 passed, 0 failed) | ✅ PASSED |
| Frontend test suite exists and runs | Vitest in worker threads exits 0 (8 passed, 0 failed) | ✅ PASSED |
| `.env.example` present; no secrets in Git | `security_check.py` 120 files inspected; 0 secrets found | ✅ PASSED |

### Gate 2: Security and Authorization

| Check | Evidence required | Status |
|---|---|---|
| Anonymous request to private API returns 401/403 | `GET /api/v1/auth/me` without cookie returns 401 AUTH_REQUIRED | ✅ PASSED |
| NGO A cannot read NGO B data | `test_tenant_isolation_membership` verified org isolation | ✅ PASSED |
| Cross-organization access concealed with 404 | `test_organization_lifecycle_and_permissions` verified 404 on cross-tenant | ✅ PASSED |
| Unassigned reviewer denied access | `require_active_reviewer_scope` raises 403 on missing scope | ✅ PASSED |
| Revoked membership denied | `test_memberships_management_and_last_admin_protection` | ✅ PASSED |
| Disabled account denied | `test_admin_platform_management` (disabled status blocks login) | ✅ PASSED |
| Moderator cannot read private transactions | Server-side role guard strictly denies non-NGO members | ✅ PASSED |
| Citizen reads only published snapshots | `test_public_janvishwas_detail_profile` (draft returns 404) | ✅ PASSED |
| CSRF protection active | Session login sets CSRF token; verified header propagation | ✅ PASSED |
| Rate limiting / Brute-force lockout active | 5 failed attempts locks account for 15 min (429 ACCOUNT_LOCKED) | ✅ PASSED |
| Last NGO Admin protected | `test_memberships_management_and_last_admin_protection` (returns 409) | ✅ PASSED |
| Last Platform Admin protected | `test_admin_platform_management` (returns 409) | ✅ PASSED |
| Secrets absent from frontend bundle | Grep bundle for secret patterns: 0 results | ✅ PASSED |
| Audit records retain history | `test_audit_events_recorded` verifies immutable audit trail | ✅ PASSED |

### Gate 3: Financial Integrity

| Check | Evidence required | Status |
|---|---|---|
| Golden math: ₹12L award, ₹10L received, ₹7.6L spent | `test_golden_financial_arithmetic` passes | ✅ PASSED |
| remaining_award = ₹4,40,000 | Golden test assertion verified against DB | ✅ PASSED |
| remaining_received_funds = ₹2,40,000 | Golden test assertion verified against DB | ✅ PASSED |
| undisbursed_award = ₹2,00,000 | Golden test assertion verified against DB | ✅ PASSED |
| No float arithmetic: NUMERIC(18,2) throughout | Schema inspection + test | ✅ PASSED |
| Posted corrections preserve history | `test_concurrent_corrections_duplicate_prevention_and_rollback` + `test_evidence_preserved_on_original_and_carried_to_replacement_with_reviewer_scope`: superseded row & evidence retained | ✅ PASSED |
| CSV import atomic and idempotent | `test_golden_50k_import_calculations_provenance_correction_and_idempotency` + `test_storage_failure_orphan_cleanup_concurrent_commit_and_db_rollback`: replay safe, concurrent commit safe, zero partial commits | ✅ PASSED |
| Reconciliation reproducible with same inputs | `test_at07_golden_financials_draft_exclusion_reproducibility_and_stale` + `test_fingerprints.py`: same `input_fingerprint` reuses run (`200`, `reused=true`) | ✅ PASSED |
| RULE-01 duplicate invoice detected | `test_all_rules_at06_rule01_to_rule05_end_to_end` + `test_rule01_detects_normalized_duplicates_and_ignores_blanks` | ✅ PASSED |
| RULE-02 budget overspend detected | `test_all_rules_at06_rule01_to_rule05_end_to_end` + `test_rule02_detects_overspend_sums_multi_project_allocations_and_skips_unallocated` | ✅ PASSED |
| RULE-03 out-of-period expense detected | `test_all_rules_at06_rule01_to_rule05_end_to_end` + `test_rule03_checks_inclusive_grant_and_project_boundaries` | ✅ PASSED |
| RULE-04 missing evidence detected | `test_all_rules_at06_rule01_to_rule05_end_to_end` + `test_rule04_distinguishes_absent_present_quarantined_and_storage_outage` | ✅ PASSED |
| RULE-05 balance mismatch detected | `test_all_rules_at06_rule01_to_rule05_end_to_end` + `test_rule05_golden_match_mismatch_and_absent_data` | ✅ PASSED |

### Gate 4: Evidence and Documents

| Check | Evidence required | Status |
|---|---|---|
| Supported file types accepted | `test_upload_pdf_jpg_png_persists_in_minio_and_hides_storage_key`: PDF, JPG, PNG stored in MinIO & downloaded | ✅ PASSED |
| Unsupported types rejected | `test_rejects_invalid_spoofed_oversized_empty_and_js_pdf_uploads`: 415/422/413 verified | ✅ PASSED |
| SHA-256 checksum stored and verifiable | SHA-256 verified on upload, DB, MinIO download & `X-Document-Sha256` header | ✅ PASSED |
| Version history preserved on replacement | `test_replacement_version_preserves_history_and_concurrent_uploads` (`v1`, `v2`, `v3`) | ✅ PASSED |
| Cross-org document link rejected | `test_evidence_links_validation_duplicate_and_cross_org_denial` (404 cross-org, 409 dup, 403 scoped reviewer) | ✅ PASSED |
| Private storage key never in API response | Verified across upload, list, detail, versions, download & audit events | ✅ PASSED |

### Gate 5: Review Workflow

| Check | Evidence required | Status |
|---|---|---|
| Full case lifecycle: new→review→clarify→respond→resolve | `test_at08_clarification_workflow_evidence_and_internal_note_isolation` + live TCP HTTP restart E2E | ✅ PASSED |
| State transitions validate correctly | `test_review_state_machine.py` (50 unit tests): invalid transitions & terminal mutations -> 409 | ✅ PASSED |
| NGO cannot access unassigned/cross-tenant case | `test_security_revocation_rls_and_db_role_immutability` (403 revoked/unassigned, 404 cross-org, RLS verified) | ✅ PASSED |
| NGO response does not modify reviewer decision | `test_at09_terminal_decisions_concurrency_rollback_and_historical_preservation` (response after terminal -> 409; internal notes excluded) | ✅ PASSED |
| Review events are append-only | `REVOKE UPDATE, DELETE ON review_events FROM trustsetu_app` verified in `test_security_revocation_rls_and_db_role_immutability` | ✅ PASSED |
| Decision rationale required | `test_review_state_machine.py` + `test_at09`: blank/missing rationale -> 422 | ✅ PASSED |

### Gate 6: Disclosure and Publication

| Check | Evidence required | Status |
|---|---|---|
| Unapproved draft not publicly visible | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract` (AT-13: draft/submitted/returned -> 404 & omitted from search) + RLS verified | ✅ PASSED |
| Non-moderator cannot approve | `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` + `test_disclosure_policy_and_state.py` (`NGO_ADMIN`, `NGO_FINANCE`, `PLATFORM_ADMIN`, `REVIEWER` -> 403/409) | ✅ PASSED |
| Publication is atomic | `test_concurrent_approvals_race_and_rollback_preserve_single_published` (`asyncio.gather` `[200, 409]` + rollback preserves prior published snapshot) | ✅ PASSED |
| Published snapshot is immutable | `test_postgresql_rls_immutability_triggers_and_revoke_delete` (`trg_public_snapshots_immutability`, `trg_public_snapshot_items_immutability`, `REVOKE DELETE` as `trustsetu_app`) | ✅ PASSED |
| Retraction removes from public view | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract` (AT-14) + live TCP restart E2E (retract -> immediate 404 + cache invalidation) | ✅ PASSED |
| Private storage keys absent from public snapshot | `test_disclosure_policy_and_state.py` + `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` (PII/storage/SSRF blocked with 422; zero `storage_key`) | ✅ PASSED |

### Gate 7: JANVISHWAS Public Portal

| Check | Evidence required | Status |
|---|---|---|
| Anonymous search returns published NGOs only | `test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `janvishwas_public` role & Chrome CDP Workflow A/B/D/E | ✅ PASSED |
| Filters (state, district, sector) work correctly | `test_at11_to_at16_...`, `test_search_param_normalization_and_ilike_escaping`, `phase13.test.tsx`, Chrome CDP Workflow A | ✅ PASSED |
| Pagination works | `test_at11_to_at16_...` (`page=1..3`, `page <= 1000`), `test_phase13_performance_100_published_and_mixed_workload_with_explain` (`212/212` pytest) | ✅ PASSED |
| No-results state displayed | `test_at11_to_at16_...`, `phase13.test.tsx` (`PublicEmptyState`) | ✅ PASSED |
| Public profile shows source metadata | `test_at11_to_at16_...`, `test_build_enhanced_public_profile_distinguishes_zero_missing_and_unassessed_fcra`, `phase13.test.tsx` | ✅ PASSED |
| Missing amounts shown as null/Not available, not zero | `test_build_enhanced_public_profile_...` (`₹0.00` vs absent), `phase13.test.tsx` (`"Not available"`), Chrome CDP Workflow B | ✅ PASSED |
| No private transaction details in public response | `test_assert_no_private_fields_catches_nested_leaks`, `extra="forbid"` DTOs, `v_janvishwas_published_ngos` & `janvishwas_public` privilege tests | ✅ PASSED |
| No NGO fraud/trust score | `test_assert_no_private_fields_catches_nested_leaks`, `PublicNgoDetail` contract, neutral FCRA/disclaimer copy | ✅ PASSED |

### Gate 8: End-to-End Workflow

| Check | Evidence required | Status |
|---|---|---|
| Full P0 journey executable with synthetic data | `test_phase14_full_p0_42_step_workflow_end_to_end` (`pytest` 214/214) + headless Chrome CDP Workflow C (`v1 -> v2 -> retract`) | ✅ PASSED |
| Fresh DB installation works | `scripts/verify_clean_install.py` (`alembic upgrade head` `0010`, `24` tables, `2` views, idempotent seed, `/ready=200`) | ✅ PASSED |
| Backup and restore drill | `backup_platform.py` (`3.358s`, 6 objects) + `restore_platform.py --allow-missing-db-objects` (`23.168s`, `trustsetu_restore_drill`, `rls_cross_tenant_rows=0`, golden math verified, `orgs/test/p10_inv.pdf` test artifact noted) | ✅ PASSED |
| Accessibility: keyboard navigation & semantics | Chrome CDP skip-link (`Tab`/`Enter`), 6-workspace DOM audit (`0` unlabeled inputs, `0` unnamed buttons, `<h1>` & `<main>` present), Vitest `43/43`; manual screen-reader pass tracked pre-pilot | 🟡 AUTOMATED PASSED (Manual AT pending) |
| Accessibility: color contrast | Palette tokens aligned to AA (`DESIGN.md`); dedicated Axe/Lighthouse contrast scoring not available locally | 🟡 PARTIAL (Tooling pending) |
| Mobile layout: 320px breakpoint | Chrome CDP sweep across all `6` workspaces (`320×640`, `375×812`, `768×1024`, `1024×768`, `1440×900` — `0 px` horizontal overflow) | ✅ PASSED |
| API docs match implementation | OpenAPI spec (`77` `/api/v1` paths + `/health`, `/ready`); `docs/API.md` & `ROLE_PERMISSION_MATRIX.md` reconciled cleanly | ✅ PASSED |
| No placeholder buttons for unimplemented features | Codebase audit (`76` Python files, `94` TS/TSX files) & live 6-workspace walkthrough confirmed `0` placeholder buttons | ✅ PASSED |

---

## Decision Gates Before Production/Real-Data Pilot

The following decisions in `DECISIONS.md` must be resolved before accepting real user data or deploying to production:

| Decision | ID | Blocking |
|---|---|---|
| Actual repository/architecture approved | D-01 | Real deployment |
| Authentication provider confirmed | D-03 | Credential security |
| Account/NGO provisioning workflow | D-04 | Onboarding |
| Reviewer assignment authority | D-05 | Legal/governance |
| Publication moderator role confirmed | D-06 | Public release |
| Disclosure eligibility fields | D-07 | Public release |
| Document store provider | D-08 | Evidence security |
| File limits and malware scanning | D-09 | Upload security |
| Financial correction treatment | D-10 | Ledger integrity |
| Retention/deletion policy | D-12 | Privacy compliance |
| Backup policy | D-13 | Operational assurance |
| Rate limits finalized | D-15 | Abuse mitigation |
| Real data access authorized | D-17 | Privacy |
| Hosting/deployment provider | D-22 | Production readiness |

---

## Current Phase Status (Reconciled with IMPLEMENTATION_PLAN.md)

| Original Phase | Corresponding Release Gate | Status | Completed |
|---|---|---|---|
| Phase 0: Audit and Decisions | Baseline | ✅ DONE | 2026-11-24 |
| Phase 1: Runtime Foundation | Gate 1 | ✅ DONE | 2026-11-24 |
| Phase 2: Identity DB & Tenant Security | Gate 2 | ✅ DONE | 2026-11-24 |
| Phase 3: Auth & Server-Side Permissions | Gate 2 | ✅ DONE | 2026-11-24 |
| Phase 4: Design System & Role Shells | Gate 2 / UX Baseline | ✅ DONE | 2026-11-25 |
| Phase 5: NGO Profile & Team | Gate 2 | ✅ DONE | 2026-11-24 |
| Phase 6: Projects, Grants, Receipts, Budgets | Gate 3 (Financial Foundation) | ✅ DONE | 2026-11-25 |
| Phase 7: Documents & Sources | Gate 4 | ✅ DONE | 2026-11-25 |
| Phase 8: Expenditure Ledger | Gate 3 | ✅ DONE | 2026-11-25 |
| Phase 9: CSV Import | Gate 3 | ✅ DONE | 2026-11-25 |
| Phase 10: GrantTrace Reconciliation | Gate 3 | ✅ DONE | 2026-11-25 |
| Phase 11: Review Cases | Gate 5 | ✅ DONE | 2026-11-26 |
| Phase 12: Disclosure & Moderation | Gate 6 | ✅ DONE | 2026-11-26 |
| Phase 13: JANVISHWAS Public Portal | Gate 7 | ✅ DONE | 2026-11-27 |
| Phase 14: Stabilization & E2E | Gate 8 | ✅ DONE | 2026-11-27 |
| Phase 15.1: AI/ML Data Foundation | Gate 15.1 (Synthetic Only) | ✅ DONE | 2026-11-27 |
| Phase 15.2: ProofExtract OCR | Gate 15.2 (Gated D-17/D-18) | ✅ DONE | 2026-11-27 |
| Phase 15.3: ExplainMyAlert | Gate 15.3 (Det; LLM D-19 Gated) | ✅ DONE | 2026-11-28 |
| Phase 15.4: AskJANVISHWAS | Gate 15.4 (Prod D-19/D-20 Gated) | ✅ DONE | 2026-11-29 |
| Phase 15.5: AnomalyLab | Gate 15.5 (Offline Synthetic Only; Prod NO-GO) | ✅ DONE | 2026-11-30 |
| Phase 15.6–15.7: MLOps, Governance & P1 Milestones | Gate 15.7 (Synthetic PASS; Prod NO-GO) | ✅ DONE | 2026-12-02 |
| Phase 16: External Govt API Integrations & Governance | Gate 16 (Synthetic PASS; Live Govt `D-16` NO-GO) | ✅ DONE | 2026-12-02 |
| Pilot Step 03: Database Schema (`0019`), RLS, Precision & Backend Tests | Step 03 Gate (`47` tables, `257/257` pytest, DR drill) | ✅ DONE | 2026-12-26 |
| Pilot Step 04: Multi-Tenant Isolation, RBAC Hardening, Synthetic Seeding & Security | Step 04 Gate (`BUG-04-01`..`04` fixed, `279/279` backend pytest, `121/121` ML pytest, `7/7` security `801` files, `8/8` `verify_tenant_isolation.bat`) | ✅ DONE | 2026-12-27 |
| Pilot Step 05: Backend Recovery, Windows Cleanup & Full Runtime Verification | Step 05 Gate (`BUG-05-01`..`05` fixed, `285/285` backend pytest, `121/121` ML pytest, `68/68` Vitest, `8/8` `verify_backend.bat`, `21/21` `--isolated-e2e`, `7/7` security `810` files, `backup_20261228T050340Z` verified, `0` dev DB mutations) | ✅ DONE | 2026-12-28 |

### Gate 15.5: AnomalyLab Offline Financial Anomaly Research (`exp_15_5_001`)

| Check | Evidence required | Status |
|---|---|---|
| Synthetic profiles, 16 features & zero leakage | `medium` (`9,300` posted: `6,500` train / `1,300` val / `1,500` test), `0` cross-org overlaps, `16` causal features | ✅ PASSED |
| Statistical baselines & ML models (`7` total) | `Z-score`/`IQR`/`MAD`, `IsolationForest` (`AP 0.3296`, `ROC-AUC 0.8022`), `LOF`, `OneClassSVM`, `MLPAutoencoder` | ✅ PASSED |
| Checksummed artifacts, explainability & batch inference | `ml/artifacts/anomalylab/exp_15_5_001/manifest.json` (`reload_max_abs_diff=0.0`), `110/110` ML pytest | ✅ PASSED |
| Production Deployment & Real Data Access | Strictly offline synthetic research only; zero core API hooks or auto-actions | ⛔ NO-GO (`D-17`/`D-21` Pending) |

### Gate 15.4: AskJANVISHWAS Citizen AI Assistant (Controlled Dev/Test Verified; Prod Gated)

| Check | Evidence required | Status |
|---|---|---|
| Published-only isolation & retraction consistency | `test_phase15_4_askjanvishwas.py` (draft/retracted 404, v2 replace, retract invalidation, race guard), Chrome CDP E2E (`v1 -> v2 -> retract`), `RETRACT` `1.0` | ✅ PASSED |
| Retrieval, scale & abstention benchmark (`384` cases EN/HI/MR) | `askjanvishwas_eval_report.json`: EN MRR `0.998`, HI MRR `0.5476`, MR MRR `0.6429` (R@5 `1.0` all 3); `1,000`-NGO `p95` `86.58 ms` (`24.86 ms` org-filtered); Exp F `5/5` probes | ✅ PASSED |
| Live HTTP, Chrome CDP E2E & full regression | `221/221` backend pytest (`0` failed incl. OCR worker), `105/105` ML pytest, `50/50` Vitest, `verify_api_live.py` `10/10` (`87` OpenAPI paths), `security_check.py` `7/7`, real Chrome CDP E2E passed | ✅ PASSED |
| Production LLM & Citizen Rollout Gate | `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False` (`503` in prod) & `ASKJANVISHWAS_LLM_ENABLED=False` (`Experiment E: BLOCKED / NOT_RUN`) | ⛔ GATED (`D-19`/`D-20`) |

### Gate 15.1: AI/ML Data Engineering Foundation (Synthetic Offline Only)

| Check | Evidence required | Status |
|---|---|---|
| Core P0 zero-AI isolation intact | `AI_PROVIDER="disabled"` untouched in `services/api/`; `services/api` pytest + `security_check.py` passing | ✅ PASSED |
| Isolated `ml/` runtime & lockfile | `ml/requirements.txt` & `ml/requirements.lock` (CPU Python 3.13, zero GPU/LLM SDKs) | ✅ PASSED |
| Synthetic datasets generated at scale | `small` (`3,934` exp) & `large` (`1,000` orgs, `5,000` projects, `10,000` grants, `20,000` receipts, `30,000` allocations, `108,064` exp), `100` PDFs + annotations | ✅ PASSED |
| Validation, preprocessing & zero-leakage splits | `validate --dataset all` PASS; `0` org overlaps in `small` & `large` splits; SHA-256 manifests verified | ✅ PASSED |
| Evaluation suites & metric modules | `proofextract`, `explanation`, `retrieval`, `anomaly`, `mlops` metrics + `79/79` pytest passing | ✅ PASSED |
| Real NGO data access | Explicitly **BLOCKED** (`D-17`–`D-21` Pending; no models trained or deployed) | ⛔ BLOCKED (By Policy) |
