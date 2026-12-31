# P0 ACCEPTANCE TEST REPORT — TrustSetu360 × JANVISHWAS (Phase 14)

**Date:** 2026-11-27 · **Scope:** PRD `AT-01`–`AT-16`, Phase 14 42-Step E2E, & Live Browser Verification (`T-14.4`)

---

## 1. Execution Summary (Post-Final Code Edit)

| Verification Suite | Command / Mechanism | Result | Scope & Timing |
|---|---|---|---|
| **Backend Automated Suite** | `python -m pytest tests/ -q --tb=short` | **214 passed, 0 failed** (`72` deprecation warnings from `httpx`) | Full unit + PostgreSQL/MinIO integration + 42-step Phase 14 E2E (`130.23s`) |
| **Static Type Analysis** | `python -m mypy src/trustsetu` | **0 issues in 76 source files** | All backend source modules |
| **Security & Privilege Audit** | `python scripts/security_check.py` | **7/7 checks PASSED** | `280` files scanned, DB role `trustsetu_app` verified |
| **Frontend Lint / Types / Build** | `npm run lint && npm run type-check && npm run build` | **0 errors, 0 warnings** (`808` modules, `11.96s`) | ESLint v9, `tsc --noEmit`, Vite bundle |
| **Frontend Component Tests** | `npx vitest run --pool=vmThreads` | **9 test files, 43 tests passed** (`41.12s`) | Components + Phases 7–13 UI tests |
| **Live API Smoke Verification** | `python scripts/verify_api_live.py` | **10/10 checks PASSED** (`77` OpenAPI routes) | Live HTTP against `:8000` |
| **Headless Chromium CDP Audit** | `node phase14_browser_audit.mjs` (Workflow C + 6 Workspaces) | **PASS** (`0` console errors, `0` page exceptions, `0` HTTP 5xx) | Live `:5173` + `:8000` interactive browser flow |
| **Clean Install Verification** | `python scripts/verify_clean_install.py` | **PASS** (`24` domain tables, `2` views, `0010 head`) | Isolated clean DB + idempotent seed + prod safety block |
| **Backup & Restore DR Drill** | `backup_platform.py` + `restore_platform.py --allow-missing-db-objects` | **PASS** (`RESTORE_DRILL_PASSED`, `23.168s`) | Isolated `trustsetu_restore_drill` DB & MinIO bucket |

*(Note: `semgrep`, `gitleaks`, `pip-audit`, `trivy`, `k6`, and local `ruff.exe` were unavailable in this Windows workstation environment and are recorded accurately as `NOT_RUN`.)*

---

## 2. Acceptance Criteria Verification (`AT-01` – `AT-16`)

| ID | Acceptance Scenario | Verified Outcome & Direct Test Evidence | Status |
|---|---|---|---|
| **AT-01** | NGO A requests NGO B ledger | Denied with HTTP `404`/`403` + PostgreSQL RLS cross-tenant isolation (`test_tenant_isolation_membership`, `test_phase14_full_p0_42_step_workflow_end_to_end`, `restore_platform.py` `rls_cross_tenant_rows=0`) | **PASS** |
| **AT-02** | Reviewer opens case outside assignment | Denied with HTTP `403 ACCESS_DENIED` (`test_security_revocation_rls_and_db_role_immutability`, `test_phase14_full_p0_42_step_workflow_end_to_end`) | **PASS** |
| **AT-03** | Unsupported evidence file | Spoofed MIME, empty/oversized, active-JS PDF rejected (`415`/`422`/`413`) in `test_file_validation.py` & `test_rejects_invalid_spoofed_oversized_empty_and_js_pdf_uploads` | **PASS** |
| **AT-04** | CSV invalid amount | Row-specific validation errors returned + 0 committed rows (`test_at04_invalid_rows_multi_error_formula_export_and_zero_commit`) | **PASS** |
| **AT-05** | Repeated committed import | Idempotent key replay (`200`) / duplicate SHA-256 rejected (`409`) (`test_golden_50k_import_calculations_provenance_correction_and_idempotency`) | **PASS** |
| **AT-06** | Duplicate invoice | GrantTrace `RULE-01` deterministic finding generated without erasing rows (`test_all_rules_at06_rule01_to_rule05_end_to_end`, `test_phase14_full_p0_42_step_workflow_end_to_end`) | **PASS** |
| **AT-07** | Grant balance calculation | Exact Golden math `₹12,00,000.00` awarded, `₹10,00,000.00` received, `₹7,60,000.00` recognized spend, `₹4,40,000.00` remaining award, `₹2,40,000.00` remaining received, `₹2,00,000.00` undisbursed (`test_golden_financial_arithmetic`, `test_at07_...`, `test_phase14_...`) | **PASS** |
| **AT-08** | Reviewer requests clarification | Reviewer requests clarification; scoped NGO Admin views/responds + attaches evidence; internal `note` excluded (`test_at08_...`, `test_phase14_...`) | **PASS** |
| **AT-09** | Reviewer records final decision | Terminal state (`resolved`/`unsubstantiated`/`escalated`) locks `closed_at`, retains immutable `review_events` + `audit_events` (`test_at09_...`, `test_phase14_...`) | **PASS** |
| **AT-10** | Posted expense corrected | Original marked `superseded`; superseding entry preserves history (`test_concurrent_corrections_duplicate_prevention_and_rollback`, `test_phase14_...`) | **PASS** |
| **AT-11** | Citizen searches published NGOs | Search/facets return only `status='published'` snapshots (`test_at11_to_at16_...`, `verify_api_live.py`, Workflow C) | **PASS** |
| **AT-12** | Citizen attempts private download | Anonymous download/private endpoint fails with `401 AUTH_REQUIRED` (`test_at11_to_at16_...`) | **PASS** |
| **AT-13** | Draft disclosure exists | Returns `404` on `/api/v1/public/ngos/{org_id}` (`verify_api_live.py` Check 10, `test_at11_to_at16_...`, Workflow C) | **PASS** |
| **AT-14** | Moderator approves disclosure | Atomic v1 -> v2 supersession (`workflow_c_v2_public.png`), and retraction removes immediately (`404`) (`test_phase14_...`, Workflow C) | **PASS** |
| **AT-15** | Public source amount missing | Renders `"Not available"` instead of `"0"` (`phase13.test.tsx`, `workflow_c_v2_public.png`) | **PASS** |
| **AT-16** | FCRA not assessed | Neutral notice displayed without unsupported compliance verdict (`phase13.test.tsx`, `test_build_enhanced_public_profile_...`) | **PASS** |

---

## 3. Explicit Headless Chromium Browser Workflow C (`phase14_browser_audit.mjs`)

Executed end-to-end against live `http://localhost:5173` and `http://127.0.0.1:8000` with temporary synthetic org `Phase14 Workflow C Trust` (cleaned afterward via `prep_workflow_c.py cleanup`):
1. Anonymous citizen confirmed live **Snapshot v1** (`"Initial v1 Expenditure Item"`) on `/ngos/33333333-3333-4333-8333-333333333333`.
2. Signed in as NGO Admin (`p14wf@p14test.org`), created **Snapshot v2** draft via UI modal, added `"Updated v2 Expenditure Item"` (`350000.00`), verified public preview, submitted for moderation, signed out.
3. Signed in as Publication Moderator (`moderator@janvishwas.org`), inspected `"Comparison vs Live Published Snapshot"` against v1, approved and published v2, signed out.
4. Anonymous citizen queried `/ngos?search=Phase14` and `/ngos/33333333-3333-4333-8333-333333333333`, confirming **ONLY `Snapshot v2`** and `"Updated v2 Expenditure Item"` rendered (`hasV2Item: true, hasV1Item: false, hasV2Badge: true`), while undisclosed grant/received fields rendered `"Not available"`.
5. Moderator retracted v2 (`"Phase 14 Workflow C live retraction test."`), and anonymous reload confirmed public removal (`Updated v2 Expenditure Item` absent).
6. Captured `0` console errors, `0` uncaught exceptions, and `0` HTTP `>=500` responses.
