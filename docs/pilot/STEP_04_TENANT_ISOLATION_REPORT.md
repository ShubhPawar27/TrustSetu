# STEP 04 — Multi-Tenant Data Isolation, RBAC, Synthetic Seeding, Financial Integrity & Security Verification Report

**Project:** TrustSetu360 × JANVISHWAS  
**Project Root:** `d:\Projects\TrustSetu360`  
**Date:** 2026-12-27  
**Migration Revision:** `0019 (head)` (`47` base tables, `33` RLS policies / `13` `FORCE RLS`)  
**Gate Outcome:** `STEP 04: PASS`

---

## 1. Executive Security & Isolation Summary

Step 04 completed end-to-end backend, database, object storage, public transparency, financial arithmetic, AI isolation, and audit verification across two newly created independent synthetic NGO ecosystems (`Community Water Access Initiative` and `Rural Education Development Foundation`) and `14` role/edge-case test accounts in strict isolation from the primary development database (`trustsetu`). Four real authorization gaps (`BUG-04-01` through `BUG-04-04`) were identified via code audit and patched prior to running full regression suites (`279/279` backend tests, `121/121` ML tests, `mypy 0/144`, `security_check.py 7/7`, and `verify_tenant_isolation.bat 8/8`).

---

## 2. Protected Development Data Preservation (`trustsetu`)

- Primary `trustsetu` database was NEVER dropped, truncated, or mutated during Step 04.
- **Before Baseline (`Step 03` / Pre-Step 04):** `47` base tables, **`19,161` total rows** (`organizations=343`, `grants=1,151`, `funding_receipts=3,648`, `expenditures=3,608`, `documents=501`, `audit_events=652`, `users=5`, `public_snapshots=1`).
- **After Step 04 Verification:** `47` base tables, **`19,161` total rows** (`0` row differences across all `47` tables).
- Zero `NYAYASETU` implementations exist anywhere in the codebase (`0` references).

---

## 3. Isolated Database & Environment Target Boundary

- All Step 04 persistent verification scripts ([seed_step04_synthetic.py](file:///d:/Projects/TrustSetu360/scripts/seed_step04_synthetic.py), [verify_tenant_isolation.py](file:///d:/Projects/TrustSetu360/scripts/verify_tenant_isolation.py)) target `trustsetu_step04_20261227` (`alembic upgrade head` -> `0019`, `init.sql`-equivalent `trustsetu_app` grants) with a fail-closed `validate_isolated_target()` guard refusing `trustsetu`, `postgres`, blank names, or `APP_ENV=production`.
- The automated `pytest` suite targets `trustsetu_full_pytest` (enforced by [conftest.py](file:///d:/Projects/TrustSetu360/services/api/tests/conftest.py)), and every Step 04 test suite purges its own deterministic UUID fixtures and `step04-test/trustsetu_full_pytest/` MinIO objects in fixture `finally` teardown so canonical `2`-org/`5`-user assertions pass cleanly alongside all `8` new suites.

---

## 4. User Role & Edge-State Inventory

Covered in detail in [ROLE_PERMISSION_MATRIX.md](file:///d:/Projects/TrustSetu360/docs/pilot/ROLE_PERMISSION_MATRIX.md):
- Tenant roles: `NGO_ADMIN`, `NGO_FINANCE`, Multi-Org (`NGO_ADMIN` in Org A + `NGO_FINANCE` in Org B).
- Scoped reviewer roles: `REVIEWER` (`scope_type='organization'`), `REVIEWER` (`scope_type='grant'`), `REVIEWER` (`scope_type='project'`).
- Platform governance roles: `PUBLICATION_MODERATOR`, `PLATFORM_ADMIN` (neither receives blanket private finance access).
- Edge security states: `disabled` user account, `revoked` membership (`revoked_at IS NOT NULL`), `expired` membership (`invitation_status='expired'`, `invitation_expires_at` past due), unauthenticated Citizen/Anonymous, and DB roles `trustsetu_app` & `janvishwas_public`.

---

## 5. `ROLE PERMISSIONS` Matrix

| Role / State | Org Read / Write Finance | Manage Org Members | Review Cases & Notes | Approve / Retract Disclosure | Admin / AI-Ops / Assignments | Public JANVISHWAS Read | MinIO Private Doc Download |
|---|---|---|---|---|---|---|---|
| `NGO_ADMIN` | Own Read (`200`) / No Finance Write via Org Admin unless Finance | Own Org (`200` / `409` last admin) | Own Scoped Cases (Internal `note` redacted) | Draft / Submit Only (`403` approve) | `403` | Approved `real_world` Only | Own Org (`200`) / Cross-Org (`404`) |
| `NGO_FINANCE` | Own Read & Write (`200`/`201`) / Cross-Org (`404`) | `403` | Own Cases (`note` redacted) | `403` approve | `403` | Approved `real_world` Only | Own Org (`200`) / Cross-Org (`404`) |
| `REVIEWER` (Org Scope) | Own Assigned Org Read (`200`) / Write (`403`) | `403` | Assigned Cases + Internal `note` (`200`) | `403` approve | `403` | Approved `real_world` Only | Assigned Org Docs (`200`) / Other Org (`403`/`404`) |
| `REVIEWER` (Grant / Project Scope) | Assigned Entity Read (`200`) / Unassigned (`403`) / Org Summary (`403` `BUG-04-02`) | `403` | Exclusive to `assigned_reviewer_user_id` (`403` hijack) | `403` | `403` | Approved `real_world` Only | Linked Scope Docs Only (`200` / `403` out-of-scope) |
| `PUBLICATION_MODERATOR` | Denied (`403`/`404`) | `403` | Denied (`403`/`404`) | Approve / Return / Retract (`200`) | `403` | Approved `real_world` Only | Denied (`403`/`404`) |
| `PLATFORM_ADMIN` | Denied (`403`/`404`) | `403` (except initial org provision) | Assign Only (`403` case read/actions) | `403` | Full Platform Admin (`200`/`201`) | Approved `real_world` Only | Denied (`403`/`404`) |
| `disabled` / `revoked` / `expired` | Denied (`401` login / `403`/`404`) | `403`/`404` | `403`/`404` | `403`/`404` | `403`/`404` | Approved `real_world` Only | `403`/`404` |
| `Citizen / Anonymous` | `401` | `401` | `401` | `401` | `401` | `200` (`real_world` published) / `404` (`draft`/`retracted`/`synthetic_demo`) | `401` API / `403` MinIO direct HTTP |

---

## 6. Security Bugs Identified & Fixed in Step 04

1. **`BUG-04-01` (High):** `require_active_ngo_member`, `authorize_org_financial_read`/`write`, `organizations/router.py`, `disclosures/router.py`, `review_cases/router.py`, and `auth/router.py` inconsistently checked `invitation_status == "active"` and omitted `invitation_expires_at` checks. Unified into `active_membership_filters()` in [permissions.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/core/permissions.py) enforcing `revoked_at IS NULL`, `invitation_status == "active"`, and `invitation_expires_at IS NULL OR > now`.
2. **`BUG-04-02` (High):** `get_organization_profile_summary` in [organizations/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/organizations/router.py) leaked org-wide `funding_overview` to grant/project-scoped reviewers. Restricted to `scope_type == "organization"` for `REVIEWER` (`403 access_denied` otherwise).
3. **`BUG-04-03` (High):** `list_document_version_extractions` and `get_document_extraction` in [proofextract/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/proofextract/router.py) lacked `_version_is_in_reviewer_scope(...)` checks for `REVIEWER`. Added scope validation on both routes (`403` for out-of-scope versions).
4. **`BUG-04-04` (Medium-High):** `submit_observation_human_review` in [integrations/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/integrations/router.py) allowed a scoped `REVIEWER` lacking org-wide scope to review out-of-scope `ExternalSourceObservation` rows. Added explicit grant-scope check (`403 access_denied`).

---

## 7. Multi-Tenant Organization Isolation

Verified across `18` private endpoints: Org A admin/finance receive `200` on Org A records and `404 RESOURCE_NOT_FOUND` (matching non-existent UUID responses) on all Org B endpoints and vice versa (`A <-> B` symmetric isolation). Cross-org FK injection in expenditure creation and `extra="forbid"` body `organization_id` override tampering are rejected (`400`/`403`/`404`/`422`). Multi-Org user switches seamlessly across Org A and Org B until Org B membership revocation, after which Org B immediately returns `403`/`404` while Org A remains `200`.

---

## 8. `TENANT ISOLATION` Table

| Isolation Dimension | Positive Control Verified | Negative Attack / Cross-Tenant Probe | HTTP / DB Outcome | Test Evidence |
|---|---|---|---|---|
| Org A <-> Org B API Routes (`18` endpoints) | Org A & B read own profile, grants, receipts, allocations, expenditures | Org A Finance/Admin probes Org B private URLs; missing UUID probe | `404` concealment (zero Org B leakage) | `test_tenant_isolation.py` |
| Cross-Org FK & Body Override | Same-org `grant_id` / `project_id` accepted | Org B expenditure with Org A `grant_id`; payload with `organization_id=OrgA` | `400/403/404` & `422` (`extra="forbid"`) | `test_tenant_isolation.py` |
| Multi-Org Switch & Instant Revocation | `multiorg_user` reads Org A (`200`) & Org B (`200`) | Org B Admin revokes `multiorg_user` -> re-query Org B vs Org A | Org B `403`/`404`, Org A `200` | `test_tenant_isolation.py` |
| PostgreSQL RLS (`trustsetu_app`) & Pool Reuse | `app.current_org_id=OrgA` returns `2` Org A grants | `1/0` failed TX -> rollback -> new TX without GUC (`grants` query) | `count == 0` (`no stale context leak`) | `test_role_permissions.py` |
| Scoped Reviewer Boundaries | `rev_granta1` reads `grant_a1`, `finding_a1`, reviews `source_a1` (`200`) | `rev_granta1` queries `grant_a2`, `finding_a2`, `profile-summary`, `ext_a2`, `obs_a2`, `case_a1` (other reviewer) | All denied `403` | `test_reviewer_scope.py` |
| Reviewer Revocation | Assigned `rev_granta1` reads Grant A1 (`200`) | `DELETE /admin/reviewer-assignments/{id}` -> immediate retry | Immediate `403`/`404`; events retained | `test_reviewer_scope.py` |
| MinIO Evidence & Direct S3 Access | Authorized Org A download (`200`, SHA-256 match, `nosniff`) | Direct MinIO HTTP GET without sig; Org B download; `rev_granta1` on `doc_a2` | MinIO `403`, Unauth `401`, Org B `404`, Scoped `403` | `test_storage_isolation.py` |
| JANVISHWAS & `janvishwas_public` Role | Approved `real_world` snapshot `200` | `synthetic_demo` published `snap_a1`, `draft`, `returned`, `retracted`; `janvishwas_public` query on `expenditures` | All non-live/synthetic `404`; DB role `ProgrammingError` | `test_public_data_isolation.py` |

---

## 9. PostgreSQL Row-Level Security & Least-Privilege Runtime Role

- Verified `pg_roles` for `trustsetu_app`: `rolsuper=False`, `rolbypassrls=False`, `row_security=on`.
- Verified `33` RLS policies (`13` with `FORCE ROW LEVEL SECURITY`) across tenant tables (`verify_database.bat dev/test` `EXIT=0`).
- Verified pooled connection recovery (`test_postgres_rls_pooled_connection_reset_and_failed_tx_rollback`): setting `app.current_org_id` via `set_config(..., true)` (transaction-local) followed by an intentional error + `rollback()` resets RLS context to empty (`0` rows returned in the next transaction without explicit context).
- Verified `janvishwas_public` receives `ProgrammingError` (`permission denied`) on `expenditures`, `grants`, `funding_receipts`, `audit_events`, `review_events`, and `users`.

---

## 10. Scoped Reviewer Boundaries & Internal Note Privacy

- Org-wide Org A reviewer inspects `case_a1` including internal `note` event (`INTERNAL_REVIEWER_NOTE_CONFIDENTIAL_DO_NOT_EXPOSE_TO_NGO`), while Org A Admin `GET /organizations/{org_a}/review-cases/{case_a1}` redacts internal `note` events cleanly.
- Verified `reviewer_proj_a1` (`proj_a1` only) and `reviewer_grant_a1` (`grant_a1` only) pass `200` within scope, cannot hijack cases assigned to `reviewer_orga` (`403`), and are blocked (`403`) on out-of-scope entities, org-wide `profile-summary` (`BUG-04-02`), ProofExtract (`BUG-04-03`), and integration observation reviews (`BUG-04-04`), with instant revocation on `DELETE /admin/reviewer-assignments/{id}`.

---

## 11. Separation of Duties

Confirmed strictly in code & runtime tests:
- `PLATFORM_ADMIN` manages users, statuses, platform roles, reviewer assignments, `/admin/metrics`, and `/admin/ai-ops/overview`, and is blocked (`403`/`404`) on private NGO financial ledgers, private evidence downloads, review decisions, and disclosure approvals.
- `PUBLICATION_MODERATOR` moderates `/moderation/disclosures` and is blocked (`403`/`404`) on private NGO financial ledgers, private evidence downloads, and `/admin/*`.
- `NGO_FINANCE` and `NGO_ADMIN` cannot self-approve disclosures (`403`) or assign platform roles (`403`).

---

## 12. Synthetic Data Architecture & Seeding

Documented in [SYNTHETIC_DATA_REPORT.md](file:///d:/Projects/TrustSetu360/docs/pilot/SYNTHETIC_DATA_REPORT.md): [seed_step04_synthetic.py](file:///d:/Projects/TrustSetu360/scripts/seed_step04_synthetic.py) uses deterministic `uuid5` keys (`STEP04_NS`), isolated MinIO key prefixes `step04-test/<target_db>/orgs/...`, atomic mid-transaction rollback on errors, and repeat-safe idempotency (`inserted=84 -> 0` on re-run).

---

## 13. `SYNTHETIC SEEDING` Summary (`trustsetu_step04_20261227`)

| Entity Group | Tables Covered | Run 1 Inserted | Run 2 Inserted | Final Row Count | Cleanup / Safety Status |
|---|---|---|---|---|---|
| Identity & Access | `users`, `platform_roles`, `organizations`, `organization_memberships`, `reviewer_assignments`, `organization_registrations` | `33` (`14+2+2+9+4+2`) | `0` (`33` existing) | `33` (`14` users, `2` orgs, `9` memberships, `4` reviewer scopes) | Ephemeral bcrypt hashes; `APP_ENV=production` & `trustsetu` refused |
| Finance & Projects | `projects`, `grants`, `funding_receipts`, `budget_allocations`, `expenditures` | **`20`** (`3+3+4+2+8`) | `0` (`20` existing) | `20` (`3` grants, `4` receipts, `2` allocs, `8` expenditures) | Exact `NUMERIC(18,2)`, `synthetic_demo` tagged |
| Evidence & Provenance | `documents`, `document_versions`, `evidence_links`, `source_records` | **`12`** (`3+3+3+3`) | `0` (`12` existing) | `12` (+ `3` private PDFs in MinIO `step04-test/`) | Zero `storage_key` API exposure |
| GrantTrace & Review | `rule_runs`, `findings`, `finding_records`, `review_cases`, `review_events` | **`14`** (`3+3+2+3+3`) | `0` (`14` existing) | `14` (`3` cases, `1` confidential `note` event) | `review_events` immutable for `trustsetu_app` |
| Disclosures & Audit | `public_snapshots`, `public_snapshot_items`, `audit_events` | **`5`** snapshots/items (`4+1`) | `0` (`5` existing) | `5` snapshots/items + `16` run `audit_events` | `synthetic_demo` published snapshot `404` on JANVISHWAS |
| **Total Seeded Entities** | **All `22` `TRACKED_TABLES`** | **`84`** | **`0`** (**`84` idempotent**) | **`84`** domain rows (`+ 16` audit events) | Atomic simulated rollback leaves `0` partial rows |

---

## 14. Financial Integrity & Precision Verification

Verified across `get_organization_financial_summary` (direct service verification AND live HTTP `GET /organizations/{id}/financial-summary`), decimal validator tests (`422` on `"12.345"`, `"-100.00"`, `"0.00"`), historical correction preservation (`status='superseded'` + `supersedes_expenditure_id`), and DB privilege denial (`trustsetu_app` cannot `DELETE` from `expenditures`, `funding_receipts`, or `grants`).

---

## 15. `FINANCIAL VERIFICATION` Summary (INR `Decimal` Precision)

| Metric | Organization A (`Community Water Access Initiative`) | Organization B (`Rural Education Development Foundation`) | Calculation Source & Check |
|---|---|---|---|
| `award_amount` (`total_awarded`) | **`1200000.00`** (`Grant A1` `1200000.00` + `Grant A2` standby reserve `0.00`) | **`1500000.00`** | Authoritative `grants.award_amount` `NUMERIC(18,2)` |
| `funds_received` (`total_received`) | **`1000000.00`** (`600000.00 + 400000.00`) | **`1100000.00`** (`700000.00 + 400000.00`) | Sum of `funding_receipts.amount` |
| `recognized_expenditure` | **`760000.00`** (`3` posted: `300k + 260k + 200k`; excludes `50k` draft & `100k` superseded) | **`650000.00`** (`2` posted: `400k + 250k`; excludes `35k` draft) | Sum of eligible `posted` expenditures (`0` floats) |
| `remaining_award` | **`440000.00`** (`1200000.00 - 760000.00`) | **`850000.00`** (`1500000.00 - 650000.00`) | `award_amount - recognized_expenditure` |
| `remaining_received_funds` | **`240000.00`** (`1000000.00 - 760000.00`) | **`450000.00`** (`1100000.00 - 650000.00`) | `funds_received - recognized_expenditure` |
| `undisbursed_award` | **`200000.00`** (`1200000.00 - 1000000.00`) | **`400000.00`** (`1500000.00 - 1100000.00`) | `award_amount - funds_received` |

---

## 16. Private MinIO Object Storage & Evidence Isolation

- Verified `private-evidence` bucket privacy (`NoSuchBucketPolicy` via `verify_infra.bat`).
- Direct unauthenticated HTTP `GET` to `http://127.0.0.1:9000/private-evidence/step04-test/.../evidence_a1.pdf` returned **`403 Forbidden`**.
- Upload->download roundtrip verified exact `SHA-256` checksum matching, `X-Content-Type-Options: nosniff`, and zero leakage of `storage_key` across upload/list/detail endpoints.
- Cross-org read/download returned `404`; unauthenticated API returned `401`; grant-scoped reviewer downloaded linked `doc_a1` (`200`) and received `403` on out-of-scope `doc_a2`.

---

## 17. Public JANVISHWAS Disclosure Separation & Synthetic Exclusion

- Even when `snap_a1` carried `status='published'` with `environment_scope='synthetic_demo'`, JANVISHWAS returned `404` on `/public/ngos/{org_a}` and omitted it from public search.
- Lifecycle test on an isolated `real_world` fixture confirmed `draft`, `submitted`, and `returned` snapshots return `404`, approved disclosure shows only public snapshot items with `source_name`/`source_status` (zero private email/ledger/internal notes), and moderator retraction returns `404` immediately.

---

## 18. AI/ML Capability & Governance Isolation

- Verified `AI_PROVIDER="disabled"`, `PROOFEXTRACT_ENABLED=False`, `EXPLAINMYALERT_LLM_ENABLED=False`, `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False`, and `EXTERNAL_INTEGRATIONS_ENABLED=False` remain intact.
- Cross-tenant ProofExtract & ExplainMyAlert requests fail (`403`/`404`); `/admin/ai-ops/overview` is restricted strictly to `PLATFORM_ADMIN` (`403` for NGO roles/moderators).
- Offline `ml/` suite executed (`121/121` passed) with zero training/promotion of production models (`D-17`–`D-22` remain Pending).

---

## 19. External Integration & Provider Classification Safety

Verified `GET /api/v1/organizations/{org_a}/integrations/providers` returns provider metadata cleanly with zero spoofed `PRODUCTION_VERIFIED` status (`EXTERNAL_INTEGRATIONS_ENABLED=False`).

---

## 20. Append-Only Audit Log Integrity, Correlation & Redaction

- Verified `5` bad password attempts trigger brute-force lockout (`429 ACCOUNT_LOCKED`).
- Verified `request_id` correlation between API JSON responses (`expenditure.posted`) and `/organizations/{org_id}/audit-events`.
- Verified `_sanitize_payload` redacts sensitive keys (`password`, `password_hash`, `access_token`, `secret_key`, `storage_key` -> `"[REDACTED]"`), zero plaintext test passwords appear in DB audit responses, denied writes (`403`) do not emit forged success events, and `trustsetu_app` receives `ProgrammingError` on `UPDATE`/`DELETE` against `audit_events` and `review_events`.

---

## 21. Verification Suite Results

Details in [SECURITY_TEST_RESULTS.md](file:///d:/Projects/TrustSetu360/docs/pilot/SECURITY_TEST_RESULTS.md):
- Backend static types (`mypy src`): `0` errors across `144` files (`EXIT=0`).
- Full backend `pytest` (`unit + integration` on `trustsetu_full_pytest`): **`279 passed, 0 failed, 0 skipped`** (`166` unit + `113` integration, `72` httpx warnings, `308.39s`).
- Dedicated Step 04 isolation suites (`8` files): **`22 passed, 0 failed, 0 skipped`** (`56.81s`).
- ML `pytest`: **`121 passed, 0 failed, 0 skipped`** (`206.40s`).
- Repository security scan (`scripts/security_check.py`): **`7/7 PASSED`** (`805` files scanned).
- Operational scripts: `verify_infra.bat` (`EXIT=0`), `verify_database.bat dev` (`EXIT=0`), `verify_database.bat test` (`EXIT=0`), `verify_tenant_isolation.bat` (**`8/8 PASSED`**, `EXIT=0`).

---

## 22. `TEST SUMMARY` Table

| Test Suite / Check Command | Tests Passed | Tests Failed | Tests Skipped | Duration | Environment / Target | Exit Code |
|---|---|---|---|---|---|---|
| Step 04 Tenant & Security Integration (`8` files) | `22` | `0` | `0` | `56.81s` | `trustsetu_full_pytest` + MinIO | `0` |
| Full Backend Suite (`services/api` `pytest -v`) | `279` (`166` unit + `113` int) | `0` | `0` | `308.39s` | `trustsetu_full_pytest` + MinIO | `0` |
| ML & Governance Suite (`ml` `pytest -v`) | `121` | `0` | `0` | `206.40s` | `ml/.venv` offline CPU | `0` |
| Backend Type Check (`mypy src`) | `144` files | `0` | `—` | `—` | `services/api/src` | `0` |
| Static & Policy Security Audit (`security_check.py`) | `7/7` (`805` files) | `0` | `0` | `—` | Repo + PG `trustsetu` | `0` |
| Tenant Isolation Verifier (`verify_tenant_isolation.bat`) | `8/8` checks | `0` | `0` | `—` | `trustsetu_step04_20261227` + MinIO | `0` |
| Infra & DB Health (`verify_infra` + `verify_database` dev/test) | All OK | `0` | `0` | `—` | `trustsetu` (`dev`) & `trustsetu_full_pytest` (`test`) | `0` |

---

## 23. `BUG REGISTER` Table

| Bug ID | Severity | Location | Root Cause | Fix Applied | Regression Verification | Status |
|---|---|---|---|---|---|---|
| `BUG-04-01` | High | [permissions.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/core/permissions.py), [organizations/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/organizations/router.py), [disclosures/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/disclosures/router.py), [review_cases/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/review_cases/router.py), [auth/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/auth/router.py) | `require_active_ngo_member` omitted `invitation_status=='active'` & `invitation_expires_at`; other membership checks omitted expiry check | Added shared `active_membership_filters()` enforcing `revoked_at IS NULL`, `invitation_status == "active"`, and unexpired `invitation_expires_at` across all 5 modules | `test_role_permissions.py::test_disabled_revoked_and_expired_users_blocked`, `verify_tenant_isolation.bat` | **CLOSED** |
| `BUG-04-02` | High | [organizations/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/organizations/router.py) (`get_organization_profile_summary`) | Allowed grant/project-scoped reviewers to read org-wide `funding_overview` | Required `any(a.scope_type == "organization" ...)` for `REVIEWER`, returning `403 access_denied` otherwise | `test_reviewer_scope.py::test_project_and_grant_scoped_reviewer_boundaries_and_bug_fixes`, `verify_tenant_isolation.bat` | **CLOSED** |
| `BUG-04-03` | High | [proofextract/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/proofextract/router.py) (`list_document_version_extractions`, `get_document_extraction`) | Missing `_version_is_in_reviewer_scope(...)` validation when caller role was `REVIEWER` | Added `_version_is_in_reviewer_scope(...)` check on both extraction read routes (`403 access_denied` out-of-scope) | `test_reviewer_scope.py::test_project_and_grant_scoped_reviewer_boundaries_and_bug_fixes` | **CLOSED** |
| `BUG-04-04` | Medium-High | [integrations/router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/integrations/router.py) (`submit_observation_human_review`) | Allowed scoped `REVIEWER` without org-wide scope to submit human review on unlinked/out-of-scope observations | Enforced grant/org assignment match for `REVIEWER` before permitting observation review (`403 access_denied`) | `test_reviewer_scope.py::test_project_and_grant_scoped_reviewer_boundaries_and_bug_fixes` | **CLOSED** |

---

## 24. Reusable Verification Tooling Added

- [seed_step04_synthetic.py](file:///d:/Projects/TrustSetu360/scripts/seed_step04_synthetic.py): Fail-closed isolated synthetic seeder + idempotent runner + safe cleanup (`purge_step04_fixtures`) with DB-scoped MinIO prefixes.
- [verify_tenant_isolation.py](file:///d:/Projects/TrustSetu360/scripts/verify_tenant_isolation.py) & [verify_tenant_isolation.bat](file:///d:/Projects/TrustSetu360/verify_tenant_isolation.bat): One-command non-destructive isolation verifier (`8/8` checks on `trustsetu_step04_20261227`).

---

## 25. Gate Determination & Next-Step Readiness

All Step 04 tenant isolation, RBAC, PostgreSQL RLS, scoped reviewer, MinIO privacy, JANVISHWAS public separation, synthetic seeding safety, Decimal financial integrity, and audit immutability checks passed cleanly after all edits (`0` errors, `0` mutations to primary `trustsetu` data). Docker PostgreSQL (`trustsetu360-db-1`) and MinIO (`trustsetu360-minio-1`) remain healthy and online for Step 05.

**`STEP 04: PASS`**
