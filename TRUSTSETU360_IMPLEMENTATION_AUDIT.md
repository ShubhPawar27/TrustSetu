# TrustSetu360 × JANVISHWAS implementation audit

**5 December 2026 · Working tree evaluation · Verified P0 score 88.75/100**

The synthetic financial workflow passed from account provisioning to publication, supersession and retraction of a disclosure. The API persisted finance and review records in PostgreSQL and retrieved the exact uploaded evidence bytes from MinIO. This is credible evidence for a 70% engineering demonstration. The release cannot yet inherit all of those assurances: the default API database identity and the absence of a clean, browser-tested release are material differences between the test setup and deployment.

**Contents** · [Scope and architecture](#scope-and-architecture) · [Acceptance score](#acceptance-score) · [Module findings](#module-findings) · [Frontend](#frontend) · [Backend and API](#backend-and-api) · [Database](#database) · [Finance and end-to-end verification](#finance-and-end-to-end-verification) · [Security](#security) · [Execution record](#execution-record) · [Roadmaps and viva](#roadmaps-and-viva) · [Master summary](#master-summary)

## Scope and architecture

NGO administrators maintain one organizational identity. Finance users record grant ceilings, actual receipts, allocations, eligible spending and evidence. GrantTrace identifies discrepancies. Assigned reviewers investigate and retain the explanation and decision. A moderator controls what reaches the anonymous JANVISHWAS directory. An institutional reviewer’s private evidence and a citizen’s published sources follow different access paths.

Review boundary: current tracked, modified and untracked project files. Automated text/structural inventory covered 464 code/style/SQL files and 205 Markdown files. The count measures files read into the inventory, not manual line-by-line review. Detailed inspection and execution concentrated on registered routes, mounted pages, calculations, migrations and acceptance tests. Private evidence, backups, environment values, dependency caches and real-world imports were excluded. File paths below are repository-relative.

The authoritative functional requirements are in docs/PRD.md, FR-01–10 and US-01–12 for P0. docs/DATABASE.md, API.md, DESIGN.md, SECURITY.md and TEST_PLAN.md supply relational, HTTP, interface and negative-permission expectations. docs/FEATURE.md and IMPLEMENTATION_PLAN.md organize delivery. docs/AI_API.md, AI_IMPLEMENTATION_PLAN.md, AI_ML_ARCHITECTURE.md, MODEL.md, MLOPS.md and DATA_PIPELINE.md describe later capabilities. docs/reference/PROJECT_STRUCTURE.md and seven companion reference guides are proposals. README.md, AGENTS.md, TRACEABILITY_MATRIX.md and the phase, readiness, security and evaluation reports supply leads; historical pass labels received no fresh execution credit. The two named Zero-to-Hero guides were not located by filename.

docs/DECISIONS.md §1 confirms S-01–07. Scope includes deterministic reconciliation and approved public snapshots. P1 US-13–17 covers OCR, explanations, cited public Q&A, donor sharing and milestones. P2 US-18 covers research prioritization. Legal services, public NGO scoring, autonomous adverse action and mandatory government connectivity are excluded. §2 still lists D-01–22 as pending, including authentication/provisioning, reviewer authority, disclosure eligibility, storage/scanning, retention, restore targets, real data and external providers. Later phase decisions record development behavior. Product owner and security/operations leads need to record pilot approvals. docs/ARCHITECTURE.md describes a proposal even though this checkout contains a modular monolith.

Concrete discrepancies: docs/API.md §8 describes ruleset 1.0.0 with six rules while reconciliation/registry.py still labels a ten-rule registry 1.0.0 (finance owner must approve replay semantics). docs/DECISIONS.md D-16 originally names localization while docs/API.md §18 cites D-16 for providers (PO must disambiguate provider approval). AGENTS.md §6 specifies INR MVP while accounting/calculations.py now contains multi-currency reporting. Finance owner must approve aggregation by currency and conversion provenance before extending the MVP claim.

```mermaid
flowchart LR
    NGO[NGO React workspace] --> API[FastAPI and permission checks]
    Reviewer[Reviewer workspace] --> API
    Mod[Moderator workspace] --> API
    API --> DB[(PostgreSQL / RLS)]
    API --> Store[(Private MinIO / S3)]
    DB --> Rules[GrantTrace]
    Rules --> Cases[Findings and human review]
    Cases --> API
    API --> Snap[Approved public snapshot]
    Snap --> Public[Public directory and profile]
    Snap --> QA[Public question answering]
```

```text
apps/web/src/      App.tsx, role shells, pages, lib/api.ts, feature hooks, reusable controls, tests
services/api/      FastAPI app, SQLAlchemy models, core security/storage, 18 domain packages, pytest
  alembic/versions/  0001–0019, PostgreSQL schema, policies, grants, triggers and public views
infrastructure/    db/init.sql, monitoring and ML operations configuration
ml/                Python pipelines, synthetic datasets, saved offline artifacts, evaluations, tests
datasets/synthetic/ Example CSV and document fixtures
scripts/           Demo seeds, verification, backup/restore, staging and ingestion utilities
docs/reference/    Design history alongside governing contracts under docs/
.github/workflows/ CI, security scan and ML checks
docker-compose.yml PostgreSQL, object storage, API, web development services
```

The web manifest specifies React 18, TypeScript, Vite, React Router, TanStack Query, Axios, Tailwind and Recharts. Backend handlers use FastAPI/Pydantic, async SQLAlchemy, psycopg, Alembic and Decimal. PostgreSQL 16 and an S3-compatible MinIO server ran in dedicated loopback containers. The UI uses cookie sessions and a CSRF header. Shared components include FileUpload, DataTable, FinancialChart, EntityEvidenceSection, PublicSnapshotPreview and DocumentViewerModal. ML runs locally through separate dependencies. No external provider was contacted for audit data.

The audit ran against branch `feature/phase-2-identity-ngo` at base commit `94ae5d8` with extensive local changes. All disposable audit containers were stopped after verification. No commit was made.

## Acceptance score

| Milestone | Weight | Mandatory gates in order | Passed / total | Completion | Contribution | Evidence or outstanding gate |
| --- | --- | --- | --- | --- | --- | --- |
| Authentication and tenant security | 10% | Authenticated lifecycle and disabled account · API assignment and tenant denial · Restricted role RLS in isolation · Least-privilege DB credential on normal Compose API | 3/4 | 75% | 7.50 | P2/6/7/11 tests. Compose API uses bootstrap owner. |
| NGO profiles and team | 5% | Create canonical identity · Profile update and readback · Team invite and revoke with last-admin guard · Multi-membership browser context switch | 3/4 | 75% | 3.75 | P2 lifecycle and membership tests. Browser switching unobserved. |
| Grants and receipts | 10% | Create and retrieve award · Validate amount and sanction reference · Multiple persisted receipts and safe retry · Source-based summary with exact golden balances | 4/4 | 100% | 10.00 | P6 and P14 |
| Projects and budgets | 10% | Create and update project with dates · Same-tenant grant/project relation · Revise allocation with concurrency guard · Read current and historical allocations | 4/4 | 100% | 10.00 | P6 project, allocation and relationship tests |
| Expenditure ledger | 10% | Draft entry and edit · Post/void eligibility · Correction with historical evidence · Retry/concurrent rollback and tenant isolation | 4/4 | 100% | 10.00 | P8 |
| Private evidence | 5% | Content and size validation · Persist and download exact version bytes · Scope and quarantine checks · Version history and failed-write cleanup | 4/4 | 100% | 5.00 | P7 and P14 |
| CSV import | 5% | Parse and preview scoped data · Report invalid rows · Atomic commit and provenance · Duplicate/concurrent retry semantics | 4/4 | 100% | 5.00 | P9 |
| GrantTrace | 10% | Six original rule policies exercised · Exact finance and linked findings · Same-input reuse and changed-input stale state · New rule semantics invalidate earlier versioned runs | 3/4 | 75% | 7.50 | P10 + registry.py. Ten registered rules retain the six-rule version. No upgrade/replay test supplied for this transition. |
| Basic human review | 5% | Create case from finding · Scope reviewer assignment · Queue and detail · Access revocation and historical access restrictions | 4/4 | 100% | 5.00 | P11 |
| Clarification and closure | 5% | Request clarification · Reply with linked evidence · Reasoned terminal outcome · Append-only events and internal-note isolation | 4/4 | 100% | 5.00 | P11 and P14 |
| Disclosure moderation | 10% | Draft and private preview policy · Submission and return · Approve and supersede atomically · Retract with immediate invalidation | 4/4 | 100% | 10.00 | P12 and P14 |
| JANVISHWAS portal | 10% | Published-only anonymous search and facets · Profile source/period and unknown values · Published chart data and accessible text representation · Live mobile/keyboard browser journey | 3/4 | 75% | 7.50 | P13 and Vitest. Live responsive interaction unobserved. |
| Final testing and release | 5% | Synthetic full chain in real DB/storage · Build/type/lint and component suite · Reproducible clean release from versioned source · Restore and deploy the release with production controls | 2/4 | 50% | 2.50 | P14 and frontend commands. Dirty working tree, no release restore or deployed browser test. |

**88.75% verified P0 completion.** Each row uses four equally weighted outcome groups. Verified gates appear first. Each unverified gate earns zero. Domain CRUD, tenant control, backend workflow and release-level browser/operational evidence are credited in separate rows. This is an engineering lower bound for this rubric, not an examiner grade. Gap to 70% = 0.00 points. Gap to 100% = 11.25 points.

## Module findings

Each module has its own acceptance denominator. The functional inventory also includes optional checks the examiner requested. COMPLETE on a feature is bounded to the component/API or algorithm exercised by the named suite; UI entries identify the integration point in source. A whole-module pass requires all stated mandatory outcomes. P1/P2 completion and optional criteria are scored separately from P0. Paths under modules/ below resolve to services/api/src/trustsetu/modules/.

### 01 · Authentication and Authorization

**PARTIAL · P0 · FR-01 / G-08**

**Purpose and original requirements.** Give each person a scoped session and enforce it at every private boundary. Login and credential handling. Required outcomes include scoped authorization, default least privilege.

**Current implementation, existing functionality and working flow.** A provisioned user signs in, receives a scoped identity, changes credentials and signs out. Authorization rechecks active user and membership.

**Implementation evidence.** Entry points include `login`, `logout`, `get_me`, `change_password` in services/api/src/trustsetu/modules/auth/router.py. Page or component: LoginPage, PrivateRoute. Persistence: users platform_roles organization_memberships reviewer_assignments. Test reference: `services/api/tests/integration/test_phase2_endpoints.py`. Executed examples include `test_admin_platform_management`, `test_audit_events_recorded`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Login | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Logout | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Session management | P0 | see entry above | domain handler | users | limited | partial evidence | PARTIAL | P2 |
| Password security | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Current user API | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Role-based access control | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Protected frontend routes | P0 | see entry above | domain handler | users | limited | not verified | IMPLEMENTED_UNVERIFIED | P2 |
| Protected backend routes | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| User provisioning | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Account activation and deactivation | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Organization-based authorization | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Reviewer scope authorization | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Unauthorized access prevention | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |

**Missing functionality, limitations and next action.** Cookie removal is verified. Immediate server-side revocation of a copied signed session is absent from logout. Decide session invalidation and run the API with a restricted role.

**Dependencies.** Identity, role grants, CSRF middleware. **Complexity.** High. **Verified completion.** 2/3 mandatory outcomes (67%). Outcomes in the purpose line are ordered with verified gates first.

### 02 · NGO Organization Management

**PARTIAL · P0 · FR-02 / US-01**

**Purpose and original requirements.** Keep one canonical NGO identity while staff, roles and profile details change. Organization/profile persistence. Required outcomes include team management, real multi-org switch.

**Current implementation, existing functionality and working flow.** Platform staff provision an account and organization. The NGO admin edits details and manages members, including the last-admin safeguard.

**Implementation evidence.** Entry points include `create_organization`, `list_organizations`, `get_organization`, `get_organization_profile_summary` in services/api/src/trustsetu/modules/organizations/router.py. Page or component: OrganizationProfile, MembersPage, NgoShell. Persistence: organizations organization_memberships. Test reference: `services/api/tests/integration/test_phase2_endpoints.py`. Executed examples include `test_admin_platform_management`, `test_audit_events_recorded`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NGO onboarding | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| Canonical NGO identity | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| NGO profile creation | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| Profile editing | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| Organization details | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| Registration references | P0 | see entry above | domain handler | organizations | limited | not verified | IMPLEMENTED_UNVERIFIED | P2 |
| State, district and sector information | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| NGO workspace | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| Organization membership | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| Multiple NGO context management | P0 | see entry above | domain handler | organizations | limited | not verified | IMPLEMENTED_UNVERIFIED | P2 |
| Team management | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |
| Tenant isolation | P0 | see entry above | domain handler | organizations | exercised | PASS | COMPLETE | P2 |

**Missing functionality, limitations and next action.** Switching between two legitimate memberships in a real browser needs a persisted selection and a cross-tenant navigation test.

**Dependencies.** Auth and memberships. **Complexity.** Medium. **Verified completion.** 2/3 mandatory outcomes (67%). Outcomes in the purpose line are ordered with verified gates first.

### 03 · Grant Management

**COMPLETE · P0 · FR-04 / US-03**

**Purpose and original requirements.** Record the award ceiling, source and period against which utilization can be assessed. Award CRUD. Required outcomes include source-reference validation, project relation, grant summary.

**Current implementation, existing functionality and working flow.** Finance creates a dated award with a funding source and sanction reference. The grant detail recomputes balances from source rows.

**Implementation evidence.** Relevant symbols include `create_grant`, `list_grants`, `update_grant`, `get_grant`. Handler source: services/api/src/trustsetu/modules/grants/router.py. Page or component: GrantsPage, GrantDetailPage. Persistence: grants projects audit_events. Test reference: `services/api/tests/integration/test_phase6_finance.py`. Executed examples include `test_budget_allocation_revisions_history_and_concurrency`, `test_cross_organization_relationships_authorization_and_csrf`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Grant creation | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant listing | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant details | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant editing where permitted | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Funding source information | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Award amount | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant period | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant reference | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant financial summary | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant-to-project relationship | P0 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant lifecycle | P0 | see entry above | domain handler | grants | limited | not verified | IMPLEMENTED_UNVERIFIED | P6 |
| Grant history | P0 | see entry above | domain handler | grants | limited | partial evidence | PARTIAL | P6 |

**Missing functionality, limitations and next action.** Audit events provide change evidence. A user-facing grant revision timeline needs a separate product decision.

**Dependencies.** Organization, project, Decimal helpers. **Complexity.** Medium. **Verified completion.** 4/4 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 04 · Funding Receipt Management

**COMPLETE · P0 · FR-04 / US-03**

**Purpose and original requirements.** Distinguish promised funding from cash tranches the NGO records as received. Tranche creation. Required outcomes include amount validation, idempotent retry, aggregate and history.

**Current implementation, existing functionality and working flow.** Record two tranches against one grant. Re-reading the grant exposes the receipt total and undisbursed award. An idempotency key protects repeated submission.

**Implementation evidence.** Relevant symbols include `create_funding_receipt`, `list_funding_receipts`, `get_grant_financial_summary`. Receipt calculations also use modules/accounting/calculations.py. Handler source: services/api/src/trustsetu/modules/grants/router.py. Page or component: GrantDetailPage. Persistence: funding_receipts grants evidence_links. Test reference: `services/api/tests/integration/test_phase6_finance.py`. Executed examples include `test_budget_allocation_revisions_history_and_concurrency`, `test_cross_organization_relationships_authorization_and_csrf`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Receipt creation | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Multiple receipts per grant | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Receipt references | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Receipt date | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Funding source information | P0 | see entry above | domain handler | funding_receipts | limited | not verified | IMPLEMENTED_UNVERIFIED | P6 |
| Receipt evidence | P0 | see entry above | domain handler | funding_receipts | limited | not verified | IMPLEMENTED_UNVERIFIED | P6 |
| Total received amount | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Undisbursed grant calculation | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Receipt history | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Validation of funding amounts | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |
| Actual database persistence | P0 | see entry above | domain handler | funding_receipts | exercised | PASS | COMPLETE | P6 |

**Missing functionality, limitations and next action.** Receipt history is a list of recorded tranches. Bank verification and upstream disbursement confirmation require independent sources.

**Dependencies.** Grant, private evidence and org scope. **Complexity.** Medium. **Verified completion.** 4/4 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 05 · Project Management

**COMPLETE · P0 · FR-05 / US-17**

**Purpose and original requirements.** Relate project activity to grants, approved periods and spending. Dated project CRUD. Required outcomes include grant mapping, scoped summary.

**Current implementation, existing functionality and working flow.** Create a dated project, link allocations and spending, and retrieve the scoped detail. The P1 route adds milestone records.

**Implementation evidence.** Relevant symbols include `create_project`, `update_project`, `list_project_allocations`, `create_project_milestone`. Handler source: services/api/src/trustsetu/modules/projects/router.py. Page or component: ProjectsPage, ProjectDetailPage. Persistence: projects budget_allocations expenditures project_milestones. Test reference: `services/api/tests/integration/test_phase6_finance.py`. Executed examples include `test_budget_allocation_revisions_history_and_concurrency`, `test_cross_organization_relationships_authorization_and_csrf`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Project creation | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project listing | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project details | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project editing | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project objectives | P0 | see entry above | domain handler | projects | limited | not verified | IMPLEMENTED_UNVERIFIED | P6 |
| Project dates | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Sector classification | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project-to-grant relationships | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project expenditure | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project financial summary | P0 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P6 |
| Project documents | P0 | see entry above | domain handler | projects | limited | not verified | IMPLEMENTED_UNVERIFIED | P6 |
| Project milestones, if implemented | P1 | see entry above | domain handler | projects | exercised | PASS | COMPLETE | P15.7 milestone/export |

**Missing functionality, limitations and next action.** Verify objectives, documents and milestones together in the project detail UI. Project utilization denominators must follow approved allocations.

**Dependencies.** Organization, grants and evidence. **Complexity.** Medium. **Verified completion.** 3/3 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 06 · Budget Allocation Management

**COMPLETE · P0 · FR-05**

**Purpose and original requirements.** Preserve approved category and project allocations across revisions. Category allocation. Required outcomes include revision history, current allocation vs posted spend.

**Current implementation, existing functionality and working flow.** Create a categorized allocation, revise it, then read history. The active revision feeds both summaries and GrantTrace.

**Implementation evidence.** Relevant symbols include `create_budget_allocation`, `revise_budget_allocation`, `get_allocation_history`. Handler source: services/api/src/trustsetu/modules/grants/router.py. Page or component: GrantDetailPage, ProjectDetailPage. Persistence: budget_allocations projects grants. Test reference: `services/api/tests/integration/test_phase6_finance.py`. Executed examples include `test_budget_allocation_revisions_history_and_concurrency`, `test_cross_organization_relationships_authorization_and_csrf`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Budget creation | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |
| Grant-wise allocation | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |
| Project-wise allocation | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |
| Category-wise allocation | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |
| Budget revision | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |
| Budget revision history | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |
| Budget utilization | P0 | see entry above | domain handler | budget_allocations | limited | partial evidence | PARTIAL | P6 |
| Remaining allocation | P0 | see entry above | domain handler | budget_allocations | limited | not verified | IMPLEMENTED_UNVERIFIED | P6 |
| Budget overspending detection | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |
| Budget versus actual expenditure | P0 | see entry above | domain handler | budget_allocations | exercised | PASS | COMPLETE | P6 |

**Missing functionality, limitations and next action.** D-P6-02 leaves the award ceiling policy open. Surface over-allocation without adding a new hard cap until approved.

**Dependencies.** Project, grant and reconciliation. **Complexity.** Medium. **Verified completion.** 3/3 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 07 · Expenditure Ledger

**PARTIAL · P0 · FR-06 / US-05 / AT-10**

**Purpose and original requirements.** Trace each eligible rupee from entry through correction without erasing history. Draft-post-void. Required outcomes include preserved correction, tenant controls, filtered ledger UI.

**Current implementation, existing functionality and working flow.** Create a draft, post, link evidence and correct the posting. Original and replacement remain addressable. Only posted entries affect recognized spend.

**Implementation evidence.** Relevant symbols include `create_expenditure`, `update_draft_expenditure`, `correct_posted_expenditure`, `export_expenditures`. Handler source: services/api/src/trustsetu/modules/accounting/router.py. Page or component: ExpendituresPage, ExpenditureDetailPage. Persistence: expenditures document_versions evidence_links audit_events. Test reference: `services/api/tests/integration/test_phase8_expenditures.py`. Executed examples include `test_concurrent_corrections_duplicate_prevention_and_rollback`, `test_cross_tenant_concealment_rls_and_audit_trail`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Manual expense creation | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Expense listing | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Expense details | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Invoice reference | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Transaction reference | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Grant mapping | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Project mapping | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Expense category | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Expense date | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Expense amount | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Draft expenditure | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Posted expenditure | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Corrected expenditure | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Superseded expenditure | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Void expenditure | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Search and filtering | P0 | see entry above | domain handler | expenditures | limited | not verified | IMPLEMENTED_UNVERIFIED | P8 |
| Evidence attachment | P0 | see entry above | domain handler | expenditures | exercised | PASS | COMPLETE | P8 |
| Ledger export, if implemented | P0 | see entry above | domain handler | expenditures | limited | not verified | IMPLEMENTED_UNVERIFIED | P8 |

**Missing functionality, limitations and next action.** Exercise the later export route in the normal finance UI with currency and period filters.

**Dependencies.** Grant, project, evidence. **Complexity.** High. **Verified completion.** 3/4 mandatory outcomes (75%). Outcomes in the purpose line are ordered with verified gates first.

### 08 · CSV Import

**PARTIAL · P0 · US-04 / AT-04–05**

**Purpose and original requirements.** Post a reviewed batch exactly once while giving the finance user actionable row errors. Validation. Required outcomes include explicit all-or-nothing commit, idempotency, batch review UI.

**Current implementation, existing functionality and working flow.** Upload UTF-8 CSV, inspect scoped row validation, and explicitly commit. A repeated commit preserves the posted count.

**Implementation evidence.** Relevant symbols include `upload_csv_import`, `validate_csv_import`, `commit_csv_import`, `export_import_validation_errors`. Handler source: services/api/src/trustsetu/modules/accounting/imports_router.py. Page or component: ImportsPage. Persistence: import_batches expenditures. Test reference: `services/api/tests/integration/test_phase9_csv_imports.py`. Executed examples include `test_at04_invalid_rows_multi_error_formula_export_and_zero_commit`, `test_auth_cross_tenant_reviewer_rls_rate_limit_and_audit`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CSV template | P0 | see entry above | domain handler | import_batches | limited | not verified | IMPLEMENTED_UNVERIFIED | P9 |
| File upload | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| CSV parsing | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Header validation | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Data preview | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Field validation | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Date validation | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Amount validation | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Duplicate detection | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Row-level errors | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Import review | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Import commit | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Batch history | P0 | see entry above | domain handler | import_batches | limited | not verified | IMPLEMENTED_UNVERIFIED | P9 |
| Database transaction handling | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Duplicate commit prevention | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |
| Error report generation | P0 | see entry above | domain handler | import_batches | exercised | PASS | COMPLETE | P9 |

**Missing functionality, limitations and next action.** Retain the invalid-batch CSV and concurrent retry scenario as viva fixtures. Error output and private source objects have distinct access requirements.

**Dependencies.** Private object storage, ledger, grants/projects. **Complexity.** High. **Verified completion.** 3/4 mandatory outcomes (75%). Outcomes in the purpose line are ordered with verified gates first.

### 09 · Document and Evidence Management

**COMPLETE · P0 · FR-03 / US-02,05**

**Purpose and original requirements.** Let reviewers inspect the specific private document version supporting a financial fact. Versioned private storage. Required outcomes include scoped retrieval, evidence linkage, verified bytes.

**Current implementation, existing functionality and working flow.** Upload a PDF or image, attach its version to a finance record, and download authorized bytes. Replacement preserves previous digest and history.

**Implementation evidence.** Entry points include `list_documents`, `upload_document`, `get_document_detail`, `list_document_versions` in services/api/src/trustsetu/modules/documents/router.py. Page or component: DocumentsPage, DocumentDetailPage, SourcesPage. Persistence: documents document_versions evidence_links source_records. Test reference: `services/api/tests/integration/test_phase7_documents.py`. Executed examples include `test_audit_events_recorded_without_leaking_storage_key`, `test_evidence_links_validation_duplicate_and_cross_org_denial`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PDF upload | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Image upload | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| File type validation | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| File size validation | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Private file storage | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Document metadata | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| SHA-256 checksum | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Document versioning | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Evidence links | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Grant evidence | P0 | see entry above | domain handler | documents | limited | not verified | IMPLEMENTED_UNVERIFIED | P7 |
| Receipt evidence | P0 | see entry above | domain handler | documents | limited | not verified | IMPLEMENTED_UNVERIFIED | P7 |
| Expense evidence | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Authorized file access | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Document download | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Missing evidence detection | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| Source tracking | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |
| File integrity verification | P0 | see entry above | domain handler | documents | exercised | PASS | COMPLETE | P7 |

**Missing functionality, limitations and next action.** Pilot malware scanning and retention require operations sign-off. Tests cover quarantine and unavailable scanner handling.

**Dependencies.** Storage, transaction cleanup, scoped target records. **Complexity.** High. **Verified completion.** 4/4 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 10 · GrantTrace Reconciliation Engine

**PARTIAL · P0 · FR-07 / US-06 / AT-06–07**

**Purpose and original requirements.** Produce reproducible, evidence-linked discrepancies that a human can investigate. Golden sums. Required outcomes include six rule policies, scoped findings, compatible cross-version rerun.

**Current implementation, existing functionality and working flow.** Collect a scoped snapshot, fingerprint inputs, run rules, persist findings and inspect the supporting records. Equivalent input reuses a completed run.

**Implementation evidence.** Entry points include `initiate_reconciliation`, `get_org_reconciliation_summary`, `list_reconciliations`, `get_reconciliation_run` in services/api/src/trustsetu/modules/reconciliation/router.py. Page or component: ReconciliationPage, FindingDetailPage. Persistence: rule_runs findings finding_records reported_balances. Test reference: `services/api/tests/integration/test_phase10_reconciliation.py`. Executed examples include `test_all_rules_at06_rule01_to_rule05_end_to_end`, `test_at07_golden_financials_draft_exclusion_reproducibility_and_stale`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Financial reconciliation execution | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| All six documented deterministic rules | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| RULE-01 through RULE-06 | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Rule definitions and implementation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Exact financial calculations | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Grant award calculation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Total received calculation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Recognized expenditure calculation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Remaining award calculation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Remaining received funds calculation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Undisbursed award calculation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Duplicate invoice candidates | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Budget variance | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Financial period validation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Missing evidence findings | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Reported balance mismatch | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Invalid financial values | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Rule versioning | P0 | see entry above | domain handler | rule_runs | limited | partial evidence | PARTIAL | P10 |
| Input fingerprinting | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Reconciliation run history | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Finding generation | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Finding-to-record relationships | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |
| Repeated run handling | P0 | see entry above | domain handler | rule_runs | exercised | PASS | COMPLETE | P10 |

**Missing functionality, limitations and next action.** Ten rules share the earlier global version. Test an upgrade against an existing six-rule run, and version changes that alter results.

**Dependencies.** Posted ledger, allocations, evidence, reported balances. **Complexity.** High. **Verified completion.** 3/4 mandatory outcomes (75%). Outcomes in the purpose line are ordered with verified gates first.

### 11 · Human Review and Clarification

**COMPLETE · P0 · FR-08 / US-07–08**

**Purpose and original requirements.** Give an assigned reviewer and the NGO a traceable clarification and decision process. Scoped case. Required outcomes include clarification, human decision, immutable history.

**Current implementation, existing functionality and working flow.** Open a case from a finding, assign an authorized reviewer, request clarification, attach an NGO response, record a reasoned decision and retain event history.

**Implementation evidence.** Entry points include `get_reviewer_workload_endpoint`, `list_reviewer_cases`, `get_reviewer_case_detail`, `perform_reviewer_case_action` in services/api/src/trustsetu/modules/review_cases/router.py. Page or component: CaseQueue, CaseDetailPage, ClarificationDetailPage. Persistence: reviewer_assignments review_cases review_events evidence_links. Test reference: `services/api/tests/integration/test_phase11_review_cases.py`. Executed examples include `test_at08_clarification_workflow_evidence_and_internal_note_isolation`, `test_at09_terminal_decisions_concurrency_rollback_and_historical_preservation`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer dashboard | P0 | see entry above | domain handler | reviewer_assignments | limited | partial evidence | PARTIAL | P11 |
| Reviewer assignment | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Organization, grant and project scope | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Finding-to-case conversion | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Review case listing | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Case details | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Related financial records | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Supporting evidence | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Clarification request | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| NGO clarification response | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Additional evidence submission | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Review status transitions | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Reviewer decision | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Decision rationale | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Case history | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Append-only review events | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Case closure | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |
| Unauthorized reviewer access prevention | P0 | see entry above | domain handler | reviewer_assignments | exercised | PASS | COMPLETE | P11 |

**Missing functionality, limitations and next action.** Keep revoked reviewers, internal notes, terminal decisions and stale concurrent transitions in the acceptance suite.

**Dependencies.** Finding, reviewer assignment, evidence. **Complexity.** High. **Verified completion.** 4/4 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 12 · Public Disclosure Management

**COMPLETE · P0 · US-09 / AT-13–14**

**Purpose and original requirements.** Control which sourced facts become public and which version is current. Draft privacy. Required outcomes include return and approve, supersede and retract, leakage prevention.

**Current implementation, existing functionality and working flow.** NGO selects eligible facts; moderator returns or approves. A second publication supersedes the first and retraction removes public visibility.

**Implementation evidence.** Entry points include `list_org_disclosures`, `get_disclosure_eligible_facts`, `create_org_disclosure`, `get_org_disclosure_detail` in services/api/src/trustsetu/modules/disclosures/router.py. Page or component: DisclosureDetailPage, ModerationDetailPage. Persistence: public_snapshots public_snapshot_items source_records. Test reference: `services/api/tests/integration/test_phase12_disclosures.py`. Executed examples include `test_concurrent_approvals_race_and_rollback_preserve_single_published`, `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Disclosure draft creation | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Public-safe field selection | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Reporting period | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Source metadata | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Public preview | P0 | see entry above | domain handler | public_snapshots | limited | partial evidence | PARTIAL | P12 |
| Disclosure submission | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Moderator review | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Approval | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Return for correction | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Publication | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Publication snapshot versioning | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Previous snapshot supersession | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Publication retraction | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |
| Public/private data separation | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P12 |

**Missing functionality, limitations and next action.** Decide field eligibility and moderation authority for pilot use. Verify the actual deployed cache path after retraction.

**Dependencies.** Provenance, human moderator, public projection. **Complexity.** High. **Verified completion.** 4/4 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 13 · JANVISHWAS Public Portal

**PARTIAL · P0 · FR-09–10 / US-10–12**

**Purpose and original requirements.** Help citizens find NGOs and interpret published spending with dates and sources. Approved search. Required outcomes include public projection, honest missing values, live accessible chart.

**Current implementation, existing functionality and working flow.** Anonymous callers search published organizations, filter by geography and sector, and inspect source-backed financial and project sections.

**Implementation evidence.** Entry points include `search_public_ngos`, `get_public_portal_analytics`, `get_public_ngo_facets`, `get_public_ngo_profile` in services/api/src/trustsetu/modules/janvishwas/router.py. Page or component: NgoDirectoryPage, NgoTransparencyProfilePage. Persistence: public_snapshots public_snapshot_items. Test reference: `services/api/tests/integration/test_phase13_janvishwas.py`. Executed examples include `test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `test_phase13_performance_100_published_and_mixed_workload_with_explain`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Public homepage | P0 | see entry above | domain handler | public_snapshots | limited | partial evidence | PARTIAL | P13 |
| NGO search | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| NGO directory | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| State-wise filtering | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| District-wise filtering | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Sector-wise filtering | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| NGO public profile | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Approved funding information | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Approved expenditure information | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Published project information | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Financial charts | P0 | see entry above | domain handler | public_snapshots | limited | partial evidence | PARTIAL | P13 |
| Reporting period | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Source references | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Transparency information | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Published snapshot retrieval | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Anonymous access | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |
| Protection against private data exposure | P0 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P13 |

**Missing functionality, limitations and next action.** Keyboard and mobile chart navigation still require a live-browser acceptance pass. Preserve missing data and unassessed status.

**Dependencies.** Published snapshots, public views, cache invalidation. **Complexity.** High. **Verified completion.** 3/4 mandatory outcomes (75%). Outcomes in the purpose line are ordered with verified gates first.

### 14 · Administration and Audit

**COMPLETE · P0 · FR-01 / G-08**

**Purpose and original requirements.** Manage identities and assignments and retain a scoped history of sensitive changes. Provision and deactivate. Required outcomes include revoke role or assignment, private access restriction, audit.

**Current implementation, existing functionality and working flow.** Platform admin provisions a user, grants or revokes roles/assignments, and can see operational metrics. NGO membership changes are separately authorized.

**Implementation evidence.** Entry points include `list_users`, `provision_user`, `get_user`, `update_user_status` in services/api/src/trustsetu/modules/admin/router.py. Page or component: AdminDashboard, MembersPage. Persistence: users platform_roles reviewer_assignments audit_events. Test reference: `services/api/tests/integration/test_phase2_endpoints.py`. Executed examples include `test_admin_platform_management`, `test_audit_events_recorded`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Platform administrator dashboard | P0 | see entry above | domain handler | users | limited | partial evidence | PARTIAL | P2 |
| User provisioning | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| User management | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Role assignments | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Role revocation | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Reviewer assignments | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| NGO membership administration | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Audit event generation | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Audit history | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Critical operation tracking | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Permission management | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |
| Administrative access restrictions | P0 | see entry above | domain handler | users | exercised | PASS | COMPLETE | P2 |

**Missing functionality, limitations and next action.** Keep platform administration separate from private ledger rights when switching the deployment connection role.

**Dependencies.** Auth, audit and org membership. **Complexity.** High. **Verified completion.** 4/4 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 15 · Financial Analytics and Reporting

**PARTIAL · P0 + P1 · FR-04–07, US-11 and P1 exports**

**Purpose and original requirements.** Explain awarded, received, allocated and spent money to operational users. Exact grant summaries. Required outcomes include category and project reporting, scoped export, mixed-currency breakdown integrity.

**Current implementation, existing functionality and working flow.** Grant and organization queries compute exact summaries, utilization and category/project breakdowns. Authorized CSV/JSON exports exist for grant, project and reviewer cases.

**Implementation evidence.** Entry points include `export_grant_summary_report`, `export_project_report`, `export_reviewer_case_report` in services/api/src/trustsetu/modules/reporting/router.py. Page or component: NgoDashboard, FinancialChart, GrantDetailPage. Persistence: grants funding_receipts budget_allocations expenditures. Test reference: `services/api/tests/integration/test_phase6_finance.py`. Executed examples include `test_budget_allocation_revisions_history_and_concurrency`, `test_cross_organization_relationships_authorization_and_csrf`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Total awarded funding | P0 + P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Total received funding | P0 + P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Total recognized expenditure | P0 + P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Remaining funds | P0 + P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Grant utilization | P0 + P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Project utilization | P0 + P1 | see entry above | domain handler | grants | limited | partial evidence | PARTIAL | P6 |
| Monthly expenditure trends | P0 + P1 | — | — | — | — | not verified | NOT_IMPLEMENTED | P6 |
| Category-wise expenditure | P0 + P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Funding source analysis | P0 + P1 | see entry above | domain handler | grants | limited | partial evidence | PARTIAL | P6 |
| Budget variance | P0 + P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P6 |
| Financial year filters | P0 + P1 | see entry above | domain handler | grants | limited | partial evidence | PARTIAL | P6 |
| Dashboard charts | P0 + P1 | see entry above | domain handler | grants | limited | partial evidence | PARTIAL | P6 |
| CSV reports | P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P15.7 milestone/export |
| PDF reports | P1 | — | — | — | — | not verified | NOT_IMPLEMENTED | P6 |
| Financial summary downloads | P1 | see entry above | domain handler | grants | exercised | PASS | COMPLETE | P15.7 milestone/export |

**Missing functionality, limitations and next action.** No PDF report implementation found in the reporting router. Mixed-currency organization totals are suppressed, but project and category accumulators lack currency buckets. Confirm with a mixed-currency project fixture.

**Dependencies.** Eligible ledger, allocation revisions, report scope. **Complexity.** Medium. **Verified completion.** 3/4 mandatory outcomes (75%). Outcomes in the purpose line are ordered with verified gates first.

### 16 · Notification and Activity Management

**PARTIAL · Extension · Post-MVP operations**

**Purpose and original requirements.** Notify the right participant about an event while preserving tenant boundaries. Capture. Required outcomes include delivery, read status, deadlines.

**Current implementation, existing functionality and working flow.** Workflow code captures a masked, idempotent notification in a transaction. The integration admin can inspect operations. Demo unread state lives in React memory.

**Implementation evidence.** Entry points include `get_admin_integrations_overview`, `list_integration_providers`, `update_integration_provider`, `check_integration_provider_health` in services/api/src/trustsetu/modules/integrations/router.py. Page or component: AdminIntegrationsPage, DemoWorkspace. Persistence: notification_outbox review_events audit_events. Test reference: `services/api/tests/integration/test_phase16_integrations_e2e.py`. Executed examples include `test_phase16_disclosure_janvishwas_askjanvishwas_and_timeout`, `test_phase16_synthetic_e2e_governance_reconciliation_webhooks_and_notifications`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Financial alerts | Extension | see entry above | domain handler | notification_outbox | limited | partial evidence | PARTIAL | P16 |
| Finding notifications | Extension | see entry above | domain handler | notification_outbox | limited | not verified | IMPLEMENTED_UNVERIFIED | P16 |
| Clarification notifications | Extension | see entry above | domain handler | notification_outbox | limited | not verified | IMPLEMENTED_UNVERIFIED | P16 |
| Evidence reminders | Extension | — | — | — | — | not verified | NOT_IMPLEMENTED | P16 |
| Publication notifications | Extension | see entry above | domain handler | notification_outbox | limited | not verified | IMPLEMENTED_UNVERIFIED | P16 |
| Deadline reminders | Extension | — | — | — | — | not verified | NOT_IMPLEMENTED | P16 |
| Notification history | Extension | see entry above | domain handler | notification_outbox | limited | not verified | BACKEND_ONLY | P16 |
| Read/unread status | Extension | demo memory | — | — | limited | not verified | MOCK_DATA | P16 |
| Activity timeline | Extension | see entry above | domain handler | notification_outbox | limited | partial evidence | PARTIAL | P16 |
| User-specific notifications | Extension | — | — | — | — | not verified | NOT_IMPLEMENTED | P16 |

**Missing functionality, limitations and next action.** A delivered individual inbox, subscription rules, read receipts, reminders and deadline scheduling require product scope and delivery infrastructure.

**Dependencies.** Integration provider policy, event stream, recipient authorization. **Complexity.** Medium. **Verified completion.** 1/4 mandatory outcomes (25%). Outcomes in the purpose line are ordered with verified gates first.

### 17 · ProofExtract

**PARTIAL · P1 · P1 US-13**

**Purpose and original requirements.** Reduce invoice transcription effort while retaining human control of financial postings. Extract. Required outcomes include human correction, create draft, representative validation.

**Current implementation, existing functionality and working flow.** A synthetic version enters the local extraction worker. A human reviews suggested fields and can create a draft expense. PNG OCR and a PDF fixture exercise the pinned worker.

**Implementation evidence.** Entry points include `start_document_extraction`, `list_document_version_extractions`, `get_document_extraction`, `submit_extraction_review` in services/api/src/trustsetu/modules/proofextract/router.py. Page or component: ProofExtractPanel in DocumentDetailPage. Persistence: document_extractions document_extraction_corrections document_versions. Test reference: `services/api/tests/integration/test_phase15_2_proofextract.py`. Executed examples include `test_phase15_2_end_to_end_synthetic_extraction_review_draft_and_isolation`, `test_phase15_2_production_gate_and_disabled_default`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PDF text extraction | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| OCR processing | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Invoice number extraction | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Invoice date extraction | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Amount extraction | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Field suggestions | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Source references | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Human confirmation | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Extraction error handling | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Actual model or OCR library integration | P1 | see entry above | domain handler | document_extractions | exercised | PASS | COMPLETE | P15_2 |
| Extraction evaluation | P1 | see entry above | domain handler | document_extractions | limited | partial evidence | PARTIAL | P15_2 |

**Missing functionality, limitations and next action.** Verify representative, consented document layouts, worker limits and operational approval. The fixture covers specific fields and templates.

**Dependencies.** Private document version, local OCR worker, finance draft. **Complexity.** High. **Verified completion.** 3/4 mandatory outcomes (75%). Outcomes in the purpose line are ordered with verified gates first.

### 18 · ExplainMyAlert

**COMPLETE · P1 · P1 US-14 / AT-17**

**Purpose and original requirements.** Explain a finding in plain language using its actual calculation and records. Grounded template. Required outcomes include scoped retrieval, human-readable output.

**Current implementation, existing functionality and working flow.** A scoped user asks for an explanation of a deterministic finding. Templates describe the amounts and linked records; saved explanations retain provenance.

**Implementation evidence.** Entry points include `get_finding_explanation`, `generate_finding_explanation`, `list_finding_explanations_history`, `explain_input_validation_error` in services/api/src/trustsetu/modules/explainmyalert/router.py. Page or component: components/explainmyalert. Persistence: finding_explanations findings finding_records. Test reference: `services/api/tests/integration/test_phase15_3_explainmyalert.py`. Executed examples include `test_phase15_3_golden_explainmyalert_workflow_and_security`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Finding explanation generation | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |
| Financial calculation explanations | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |
| Related evidence retrieval | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |
| Source-grounded explanations | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |
| Template-based explanations | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |
| LLM integration, if any | P1 | — | — | — | — | not verified | DEFERRED | P15_3 |
| Unsupported claim prevention | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |
| Authorization enforcement | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |
| Human-readable output | P1 | see entry above | domain handler | finding_explanations | exercised | PASS | COMPLETE | P15_3 |

**Missing functionality, limitations and next action.** LLM mode has a separate provider approval gate. Measure unsupported-claim and abstention rates on independently labeled examples before extending it.

**Dependencies.** GrantTrace findings, evidence scope. **Complexity.** Medium. **Verified completion.** 3/3 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 19 · AskJANVISHWAS

**COMPLETE · P1 · P1 US-15 / AT-17–18**

**Purpose and original requirements.** Answer citizen questions from current published facts and cite or abstain. Published retrieval. Required outcomes include citation, abstention, retraction handling.

**Current implementation, existing functionality and working flow.** A public question resolves against published information with sources. Unsupported topics abstain. Lifecycle tests cover invalidation and access restrictions.

**Implementation evidence.** Entry points include `ask_ngo_question_endpoint`, `ask_public_assistant_endpoint`, `clear_public_conversation_endpoint` in services/api/src/trustsetu/modules/askjanvishwas/router.py. Page or component: AskJanvishwasPage. Persistence: public_snapshots public_snapshot_items. Test reference: `services/api/tests/integration/test_phase15_4_askjanvishwas.py`. Executed examples include `test_phase15_4_askjanvishwas_end_to_end_and_security`.

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Public question-answer interface | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Question processing | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Approved public data retrieval | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Structured query or RAG pipeline | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| LLM integration, if any | P1 | — | — | — | — | not verified | DEFERRED | P15_4 |
| Source citations | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Answer grounding | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Conversation handling | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Unsupported question handling | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Public-only data access | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |
| Private data protection | P1 | see entry above | domain handler | public_snapshots | exercised | PASS | COMPLETE | P15_4 |

**Missing functionality, limitations and next action.** External LLM and production deployment have separate gates. Confirm freshness and separation when multiple serving processes are used.

**Dependencies.** Current public projection, retrieval/citation validation. **Complexity.** High. **Verified completion.** 4/4 mandatory outcomes (100%). Outcomes in the purpose line are ordered with verified gates first.

### 20 · AnomalyLab

**PARTIAL · P2 · P2 US-18**

**Purpose and original requirements.** Study unusual transactions offline and measure error rates before considering operational use. Synthetic features. Required outcomes include saved inference, fresh reproduction of training and evaluation.

**Current implementation, existing functionality and working flow.** Generate synthetic profiles, compute features, evaluate baselines and run a saved Isolation Forest on a batch. The research output is an unusual-pattern candidate.

**Implementation evidence.** Page or component: Offline ML tests and saved artifact. Persistence: offline synthetic datasets and model artifacts. Test reference: `ml/tests/test_anomalylab_phase15_5.py`. 

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dataset availability | P2 | offline | research pipeline | — | exercised | PASS | COMPLETE | ML saved-inference suite |
| Synthetic data generation | P2 | offline | research pipeline | — | exercised | PASS | COMPLETE | ML saved-inference suite |
| Data preprocessing | P2 | offline | research pipeline | — | exercised | PASS | COMPLETE | ML saved-inference suite |
| Feature engineering | P2 | offline | research pipeline | — | exercised | PASS | COMPLETE | ML saved-inference suite |
| Statistical anomaly detection | P2 | offline | research pipeline | — | exercised | PASS | COMPLETE | ML saved-inference suite |
| Isolation Forest or other documented models | P2 | offline | research pipeline | — | exercised | PASS | COMPLETE | ML saved-inference suite |
| Training pipeline | P2 | offline | research pipeline | — | limited | not verified | IMPLEMENTED_UNVERIFIED | ML saved-inference suite |
| Inference pipeline | P2 | offline | research pipeline | — | exercised | PASS | COMPLETE | ML saved-inference suite |
| Evaluation | P2 | offline | research pipeline | — | limited | partial evidence | PARTIAL | ML saved-inference suite |
| Reproducibility | P2 | offline | research pipeline | — | limited | partial evidence | PARTIAL | ML saved-inference suite |
| Model limitations | P2 | offline | research pipeline | — | limited | partial evidence | PARTIAL | ML saved-inference suite |
| Model-to-application integration | P2 | offline | — | — | — | not verified | DEFERRED | ML saved-inference suite |

**Missing functionality, limitations and next action.** No authorized reviewer-facing research scoring workflow was verified. Synthetic validation cannot estimate real NGO misconduct or deployment accuracy.

**Dependencies.** Synthetic split, feature schema, saved model and preprocessing. **Complexity.** High. **Verified completion.** 2/3 mandatory outcomes (67%). Outcomes in the purpose line are ordered with verified gates first.

### 21 · Donor and CSR Workspace

**DEFERRED · P1 · P1 US-16**

**Purpose and original requirements.** Give a donor explicitly authorized visibility into shared grants with a revocable scope. Scoped donor login. Required outcomes include authorized report, revoke access.

**Current implementation, existing functionality and working flow.** Citizens can read published snapshots. A separate authenticated donor journey was not found.

**Implementation evidence.** Page or component: No donor shell identified. Persistence: donors (reference data only). Test reference: `App.tsx and router inventory`. 

| Feature | Priority | Frontend | Backend | DB context | Integration | Test result | Final status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Donor access | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |
| Grant-specific sharing | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |
| Project financial visibility | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |
| Utilization reporting | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |
| Donor dashboard | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |
| Scoped permissions | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |
| Disclosure sharing | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |
| Access revocation | P1 | — | — | — | — | not verified | DEFERRED | role/route inventory |

**Missing functionality, limitations and next action.** Define a revocable grant-scoped sharing policy, then build the donor view using existing finance summaries and audit events.

**Dependencies.** Consent, explicit scoped entitlement, grant reporting. **Complexity.** High. **Verified completion.** 0/3 mandatory outcomes (0%). Outcomes in the purpose line are ordered with verified gates first.

### Additional implemented domains

Public data-source discovery and multiformat ingestion have separate staged upload, preview, manual, commit, rollback and errors routes. models/ingestion.py and migrations 0018–0019 add source identity, registration/address data, schemes, funding agencies, installments and external financial adjustments. These tables do not establish live government approval. integrations contains provider consent, signed webhooks, observation review and an outbox. ai_governance provides model verification, rollback and metrics. Phase 15.7 and 16 exercised synthetic integration, including failure handling. No real-world ingest, external provider or production backup was initiated.

## Frontend

App.tsx mounts 54 route patterns. Several NGO pages are also mounted under a reviewer shell. The counts below preserve route aliases. Page-local API method names or the hook owner identify wiring. “Source” means the component exists and type-checks. The 68 Vitest checks run in jsdom with mocked calls in many suites. A persisted API journey was exercised separately; a live browser action on each screen remains unverified.

| Page | Route | Component file | UI complete | API connected in source | Data origin | Action evidence limit | Live page status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DemoWorkspace | `/demo/*` | `apps/web/src/features/demo/DemoWorkspace.tsx` | source | — | sample | session-local | MOCK_DATA |
| JanvishwasHomePage | `/` | `apps/web/src/features/janvishwas/pages/JanvishwasHomePage.tsx` | source | publicApi.getAnalytics | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| NgoDirectoryPage | `/ngos` | `apps/web/src/features/janvishwas/pages/NgoDirectoryPage.tsx` | source | usePublicNgoSearch + facets | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| NgoTransparencyProfilePage | `/ngos/:organizationId` | `apps/web/src/features/janvishwas/pages/NgoTransparencyProfilePage.tsx` | source | public profile hook | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| PortalGuide | `/guide` | `apps/web/src/pages/public/PortalGuide.tsx` | source | — | editorial | navigation | FRONTEND_ONLY |
| DisclosurePrivacy | `/privacy` | `apps/web/src/pages/public/PortalGuide.tsx` | source | — | editorial | navigation | FRONTEND_ONLY |
| NotFoundPage | `*` | `apps/web/src/pages/public/PortalGuide.tsx` | source | — | editorial | navigation | FRONTEND_ONLY |
| AskJanvishwasPage | `/ask` | `apps/web/src/features/askjanvishwas/pages/AskJanvishwasPage.tsx` | source | assistant feature hooks | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| LoginPage | `/login` | `apps/web/src/pages/auth/LoginPage.tsx` | source | AuthProvider login | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| PasswordResetPage | `/reset-password` | `apps/web/src/pages/auth/PasswordResetPage.tsx` | source | authApi.requestPasswordReset / authApi.resetPassword | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| NgoDashboard | `/dashboard` | `apps/web/src/pages/ngo/NgoDashboard.tsx` | source | organizationsApi.financialSummary / organizationsApi.listAuditEvents | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| NgoDashboard | `/dashboard/:organizationId` | `apps/web/src/pages/ngo/NgoDashboard.tsx` | source | organizationsApi.financialSummary / organizationsApi.listAuditEvents | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| OrganizationProfile | `/dashboard/profile` | `apps/web/src/pages/ngo/OrganizationProfile.tsx` | source | organizationsApi.get / organizationsApi.getProfileSummary / organizationsApi.update | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| OrganizationProfile | `/dashboard/:organizationId/profile` | `apps/web/src/pages/ngo/OrganizationProfile.tsx` | source | organizationsApi.get / organizationsApi.getProfileSummary / organizationsApi.update | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| MembersPage | `/dashboard/members` | `apps/web/src/pages/ngo/MembersPage.tsx` | source | organizationsApi.inviteMember / organizationsApi.listMembers / organizationsApi.revokeMember | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| MembersPage | `/dashboard/:organizationId/members` | `apps/web/src/pages/ngo/MembersPage.tsx` | source | organizationsApi.inviteMember / organizationsApi.listMembers / organizationsApi.revokeMember | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ProjectsPage | `/dashboard/:organizationId/projects` | `apps/web/src/pages/ngo/ProjectsPage.tsx` | source | projectsApi.create / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ProjectDetailPage | `/dashboard/:organizationId/projects/:projectId` | `apps/web/src/pages/ngo/ProjectDetailPage.tsx` | source | milestonesApi.create / milestonesApi.list / projectsApi.get / projectsApi.update / reportsApi.downloadCsv | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| GrantsPage | `/dashboard/:organizationId/grants` | `apps/web/src/pages/ngo/GrantsPage.tsx` | source | grantsApi.create / grantsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| GrantDetailPage | `/dashboard/:organizationId/grants/:grantId` | `apps/web/src/pages/ngo/GrantDetailPage.tsx` | source | allocationsApi.create / allocationsApi.history / allocationsApi.listForGrant / allocationsApi.revise / grantsApi.get | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ReconciliationPage | `/dashboard/:organizationId/reconciliations` | `apps/web/src/pages/ngo/ReconciliationPage.tsx` | source | grantsApi.get / grantsApi.list / reconciliationApi.createReportedBalance / reconciliationApi.getOrgSummary / reconciliationApi.initiate | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ReconciliationPage | `/dashboard/:organizationId/grants/:grantId/reconciliations` | `apps/web/src/pages/ngo/ReconciliationPage.tsx` | source | grantsApi.get / grantsApi.list / reconciliationApi.createReportedBalance / reconciliationApi.getOrgSummary / reconciliationApi.initiate | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| FindingDetailPage | `/dashboard/:organizationId/reconciliations/:runId/findings/:findingId` | `apps/web/src/pages/ngo/FindingDetailPage.tsx` | source | reconciliationApi.createCaseForFinding / reconciliationApi.getFinding | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ClarificationsPage | `/dashboard/:organizationId/clarifications` | `apps/web/src/pages/ngo/ClarificationsPage.tsx` | source | ngoClarificationsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ClarificationDetailPage | `/dashboard/:organizationId/clarifications/:caseId` | `apps/web/src/pages/ngo/ClarificationDetailPage.tsx` | source | documentsApi.list / documentsApi.upload / ngoClarificationsApi.getDetail / ngoClarificationsApi.submitResponse | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ExpendituresPage | `/dashboard/:organizationId/expenditures` | `apps/web/src/pages/ngo/ExpendituresPage.tsx` | source | expendituresApi.create / expendituresApi.exportCsv / expendituresApi.list / grantsApi.list / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ExpenditureDetailPage | `/dashboard/:organizationId/expenditures/:expenditureId` | `apps/web/src/pages/ngo/ExpenditureDetailPage.tsx` | source | expendituresApi.correct / expendituresApi.get / expendituresApi.updateDraft / grantsApi.list / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ImportsPage | `/dashboard/:organizationId/imports` | `apps/web/src/pages/ngo/ImportsPage.tsx` | source | importsApi.commit / importsApi.downloadTemplate / importsApi.exportErrorsCsv / importsApi.get / importsApi.getContract | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| DocumentsPage | `/dashboard/:organizationId/documents` | `apps/web/src/pages/ngo/DocumentsPage.tsx` | source | documentsApi.list / documentsApi.upload | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| DocumentDetailPage | `/dashboard/:organizationId/documents/:documentId` | `apps/web/src/pages/ngo/DocumentDetailPage.tsx` | source | documentsApi.get / documentsApi.uploadVersion / evidenceLinksApi.create / grantsApi.list / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| SourcesPage | `/dashboard/:organizationId/sources` | `apps/web/src/pages/ngo/SourcesPage.tsx` | source | documentsApi.list / sourcesApi.create / sourcesApi.list / sourcesApi.review | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| DisclosuresPage | `/dashboard/:organizationId/disclosures` | `apps/web/src/pages/ngo/DisclosuresPage.tsx` | source | disclosuresApi.create / disclosuresApi.getEligibleFacts / disclosuresApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| DisclosureDetailPage | `/dashboard/:organizationId/disclosures/:snapshotId` | `apps/web/src/pages/ngo/DisclosureDetailPage.tsx` | source | disclosuresApi.addItem / disclosuresApi.deleteItem / disclosuresApi.getDetail / disclosuresApi.getEligibleFacts / disclosuresApi.submit | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ReviewerDashboard | `/review/dashboard` | `apps/web/src/pages/reviewer/ReviewerDashboard.tsx` | source | reviewCasesApi.getWorkload / reviewCasesApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| CaseQueue | `/review/cases` | `apps/web/src/pages/reviewer/CaseQueue.tsx` | source | reviewCasesApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| CaseDetailPage | `/review/cases/:caseId` | `apps/web/src/pages/reviewer/CaseDetailPage.tsx` | source | reportsApi.downloadCsv / reviewCasesApi.executeAction / reviewCasesApi.getDetail | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ProjectsPage | `/review/organizations/:organizationId/projects` | `apps/web/src/pages/ngo/ProjectsPage.tsx` | source | projectsApi.create / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ProjectDetailPage | `/review/organizations/:organizationId/projects/:projectId` | `apps/web/src/pages/ngo/ProjectDetailPage.tsx` | source | milestonesApi.create / milestonesApi.list / projectsApi.get / projectsApi.update / reportsApi.downloadCsv | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| GrantsPage | `/review/organizations/:organizationId/grants` | `apps/web/src/pages/ngo/GrantsPage.tsx` | source | grantsApi.create / grantsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| GrantDetailPage | `/review/organizations/:organizationId/grants/:grantId` | `apps/web/src/pages/ngo/GrantDetailPage.tsx` | source | allocationsApi.create / allocationsApi.history / allocationsApi.listForGrant / allocationsApi.revise / grantsApi.get | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ReconciliationPage | `/review/organizations/:organizationId/reconciliations` | `apps/web/src/pages/ngo/ReconciliationPage.tsx` | source | grantsApi.get / grantsApi.list / reconciliationApi.createReportedBalance / reconciliationApi.getOrgSummary / reconciliationApi.initiate | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ReconciliationPage | `/review/organizations/:organizationId/grants/:grantId/reconciliations` | `apps/web/src/pages/ngo/ReconciliationPage.tsx` | source | grantsApi.get / grantsApi.list / reconciliationApi.createReportedBalance / reconciliationApi.getOrgSummary / reconciliationApi.initiate | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| FindingDetailPage | `/review/organizations/:organizationId/reconciliations/:runId/findings/:findingId` | `apps/web/src/pages/ngo/FindingDetailPage.tsx` | source | reconciliationApi.createCaseForFinding / reconciliationApi.getFinding | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ExpendituresPage | `/review/organizations/:organizationId/expenditures` | `apps/web/src/pages/ngo/ExpendituresPage.tsx` | source | expendituresApi.create / expendituresApi.exportCsv / expendituresApi.list / grantsApi.list / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ExpenditureDetailPage | `/review/organizations/:organizationId/expenditures/:expenditureId` | `apps/web/src/pages/ngo/ExpenditureDetailPage.tsx` | source | expendituresApi.correct / expendituresApi.get / expendituresApi.updateDraft / grantsApi.list / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ImportsPage | `/review/organizations/:organizationId/imports` | `apps/web/src/pages/ngo/ImportsPage.tsx` | source | importsApi.commit / importsApi.downloadTemplate / importsApi.exportErrorsCsv / importsApi.get / importsApi.getContract | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| DocumentsPage | `/review/organizations/:organizationId/documents` | `apps/web/src/pages/ngo/DocumentsPage.tsx` | source | documentsApi.list / documentsApi.upload | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| DocumentDetailPage | `/review/organizations/:organizationId/documents/:documentId` | `apps/web/src/pages/ngo/DocumentDetailPage.tsx` | source | documentsApi.get / documentsApi.uploadVersion / evidenceLinksApi.create / grantsApi.list / projectsApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| SourcesPage | `/review/organizations/:organizationId/sources` | `apps/web/src/pages/ngo/SourcesPage.tsx` | source | documentsApi.list / sourcesApi.create / sourcesApi.list / sourcesApi.review | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| AdminDashboard | `/admin` | `apps/web/src/pages/admin/AdminDashboard.tsx` | source | adminApi.assignPlatformRole / adminApi.createReviewerAssignment / adminApi.listReviewerAssignments / adminApi.listUsers / adminApi.provisionUser | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| AiOperationsPage | `/admin/ai-ops` | `apps/web/src/pages/admin/AiOperationsPage.tsx` | source | aiOpsApi.getOverview / aiOpsApi.rollbackModel / aiOpsApi.verifyModel | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| AdminIntegrationsPage | `/admin/integrations` | `apps/web/src/pages/admin/AdminIntegrationsPage.tsx` | source | dataSourcesApi.list / ingestionApi.listAdminBatches / ingestionApi.syncAdminPublicSource / integrationsApi.checkAdminProviderHealth / integrationsApi.dispatchAdminNotification | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ModerationQueuePage | `/moderation/disclosures` | `apps/web/src/pages/moderator/ModerationQueuePage.tsx` | source | moderationApi.list | API response | component tests only | IMPLEMENTED_UNVERIFIED |
| ModerationDetailPage | `/moderation/disclosures/:snapshotId` | `apps/web/src/pages/moderator/ModerationDetailPage.tsx` | source | moderationApi.approve / moderationApi.getDetail / moderationApi.retract / moderationApi.returnSnapshot | API response | component tests only | IMPLEMENTED_UNVERIFIED |

**Forms and states.** GrantDetailPage submits receipt and allocation forms. ImportsPage exposes template, validation preview, explicit commit and export. ExpenditureDetailPage separates correction from draft editing. The public search hook uses filters and pagination. Public profiles and FinancialChart handle reporting periods and missing values. Role shells and PrivateRoute limit navigation; backend denial remains authoritative. PageErrorBoundary, Suspense, form errors, loading buttons and empty results have component coverage. Native file selection, keyboard focus, visual chart contrast, mobile widths and authenticated browser navigation remain open.

**Disconnected and local-only surfaces.** /demo/* uses initialRecords, useState, a sample document list, local event history and a boolean notification preference. Its add/edit, upload-like sample action, unread state, dashboard totals and reports reset with the component. Guide/privacy/404 are informational. No other dead button was confirmed by execution. Recharts zero-width and jsdom scroll/network warnings during a passing suite leave real layout and navigation unverified. The actual NGO dashboard calls organizationsApi.financialSummary and listAuditEvents.

## Backend and API

143 distinct documented method/path signatures in docs/API.md after expanding combined verbs, tenant-relative shorthand and parameter aliases. 154 versioned handlers plus /health and /ready. 110 versioned handlers returned 2xx in a passing, response-traced synthetic test. An untraced handler can still work. 0 documented signatures lack a match. OpenAPI itself also responded in the unit suite. Framework documentation routes are excluded. Contract and client comparisons are method-sensitive.

The table gives the observed status codes in passing tests, including expected denials. A 2xx means that operation was observed, not that all paths passed. Data access lists directly named ORM entities or delegated operations. Client matching detects a literal or template in the Axios client, not necessarily a mounted button. “No match” identifies candidates for backend-only use or an indirect caller. Review against the page table before removing any route.

### Accounting

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/{org_id}/expenditures` | session | authorize_org_financial_read | EvidenceLink, Expenditure, Grant, ImportBatch | 200,401,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/router.py:400` list_expenditures |
| POST | `/api/v1/organizations/{org_id}/expenditures` | session | authorize_org_financial_write | Expenditure | 200,201,403,409,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/router.py:636` create_expenditure |
| GET | `/api/v1/organizations/{org_id}/expenditures/export` | session | authorize_org_financial_read | Expenditure | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/accounting/router.py:754` export_expenditures |
| GET | `/api/v1/organizations/{org_id}/expenditures/{expenditure_id}` | session | authorize_org_financial_read | Expenditure, Grant, ImportBatch, Project | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/router.py:820` get_expenditure_detail |
| PATCH | `/api/v1/organizations/{org_id}/expenditures/{expenditure_id}` | session | authorize_org_financial_write | EvidenceLink, Expenditure | 200,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/router.py:963` update_draft_expenditure |
| POST | `/api/v1/organizations/{org_id}/expenditures/{expenditure_id}/corrections` | session | authorize_org_financial_write | EvidenceLink, Expenditure | 201,409,500 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/accounting/router.py:1078` correct_posted_expenditure |
| GET | `/api/v1/organizations/{org_id}/imports/contract` | session | authorize_org_financial_read | Grant, Project | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:235` get_csv_import_contract |
| GET | `/api/v1/organizations/{org_id}/imports/template` | session | authorize_org_financial_read | download_csv_import_template | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:299` download_csv_import_template |
| POST | `/api/v1/organizations/{org_id}/imports` | session | authorize_org_financial_write | ImportBatch | 200,201,403,409,413,415,422,429,503 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:323` upload_csv_import |
| GET | `/api/v1/organizations/{org_id}/imports` | session | authorize_org_financial_read | Expenditure, ImportBatch, User | 200,401,403,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:496` list_csv_imports |
| GET | `/api/v1/organizations/{org_id}/imports/{import_id}` | session | authorize_org_financial_read | Expenditure, ImportBatch, User | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:571` get_csv_import_detail |
| GET | `/api/v1/organizations/{org_id}/imports/{import_id}/errors/export` | session | authorize_org_financial_read | ImportBatch | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:667` export_import_validation_errors |
| POST | `/api/v1/organizations/{org_id}/imports/{import_id}/validate` | session | authorize_org_financial_write | ImportBatch | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:706` validate_csv_import |
| POST | `/api/v1/organizations/{org_id}/imports/{import_id}/commit` | session | authorize_org_financial_write | Expenditure, ImportBatch | 200,409,500 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/accounting/imports_router.py:823` commit_csv_import |

### Admin

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/admin/users` | session | require_platform_role | User | 200,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/admin/router.py:151` list_users |
| POST | `/api/v1/admin/users` | session | require_platform_role | User | 201 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/admin/router.py:170` provision_user |
| GET | `/api/v1/admin/users/{user_id}` | session | require_platform_role | Organization, OrganizationMembership, PlatformRole, User | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/admin/router.py:230` get_user |
| PATCH | `/api/v1/admin/users/{user_id}/status` | session | require_platform_role | User | 200,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/admin/router.py:282` update_user_status |
| POST | `/api/v1/admin/users/{user_id}/platform-roles` | session | require_platform_role | PlatformRole, User | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/admin/router.py:330` assign_platform_role |
| DELETE | `/api/v1/admin/users/{user_id}/platform-roles/{role_id}` | session | require_platform_role | PlatformRole | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/admin/router.py:386` revoke_platform_role |
| GET | `/api/v1/admin/reviewer-assignments` | session | require_platform_role | ReviewerAssignment | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/admin/router.py:443` list_reviewer_assignments |
| POST | `/api/v1/admin/reviewer-assignments` | session | require_platform_role | Organization, ReviewerAssignment, User | 201 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/admin/router.py:465` create_reviewer_assignment |
| DELETE | `/api/v1/admin/reviewer-assignments/{assignment_id}` | session | require_platform_role | ReviewerAssignment | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/admin/router.py:553` revoke_reviewer_assignment |
| GET | `/api/v1/admin/metrics` | session | require_platform_role | get_platform_metrics | 200,401,403 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/admin/router.py:592` get_platform_metrics |

### Ai Governance

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/admin/ai-ops/overview` | session | check_artifacts, require_authenticated, require_platform_role | get_ai_ops_overview | 200,401,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/ai_governance/router.py:52` get_ai_ops_overview |
| POST | `/api/v1/admin/ai-ops/models/{model_id}/verify` | session | require_authenticated, require_platform_role | verify_registered_model | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/ai_governance/router.py:99` verify_registered_model |
| POST | `/api/v1/admin/ai-ops/models/{model_id}/rollback` | session | require_authenticated, require_platform_role | rollback_registered_model | 200,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/ai_governance/router.py:133` rollback_registered_model |
| GET | `/api/v1/admin/ai-ops/metrics` | session | require_authenticated, require_platform_role | export_ai_prometheus_metrics | 200 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/ai_governance/router.py:172` export_ai_prometheus_metrics |

### Askjanvishwas

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/public/ngos/{organization_id}/questions` | anonymous | published projection | ask_ngo_question_endpoint | 200,404,429,503 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/askjanvishwas/router.py:33` ask_ngo_question_endpoint |
| POST | `/api/v1/public/questions` | anonymous | published projection | ask_public_assistant_endpoint | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/askjanvishwas/router.py:60` ask_public_assistant_endpoint |
| DELETE | `/api/v1/public/conversations/{conversation_id}` | anonymous | published projection | clear_public_conversation_endpoint | 200 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/askjanvishwas/router.py:85` clear_public_conversation_endpoint |

### Auth

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/auth/login` | anonymous | input / service policy | User | 200,401,429 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/auth/router.py:288` login |
| POST | `/api/v1/auth/logout` | session | identity/service checks | logout | 204 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/auth/router.py:386` logout |
| GET | `/api/v1/auth/me` | session | identity/service checks | get_me | 200,401 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/auth/router.py:424` get_me |
| POST | `/api/v1/auth/change-password` | session | identity/service checks | change_password | 200,400 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/auth/router.py:440` change_password |
| POST | `/api/v1/auth/request-password-reset` | anonymous | input / service policy | User | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/auth/router.py:481` request_password_reset |
| POST | `/api/v1/auth/reset-password` | anonymous | input / service policy | User | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/auth/router.py:527` reset_password |

### Disclosures

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/{org_id}/disclosures` | session | identity/service checks | list_org_disclosures | 200,401,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:156` list_org_disclosures |
| GET | `/api/v1/organizations/{org_id}/disclosures/eligible-facts` | session | identity/service checks | get_disclosure_eligible_facts | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:192` get_disclosure_eligible_facts |
| POST | `/api/v1/organizations/{org_id}/disclosures` | session | identity/service checks | create_org_disclosure | 201,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:213` create_org_disclosure |
| GET | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}` | session | identity/service checks | PublicSnapshot | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:238` get_org_disclosure_detail |
| PATCH | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}` | session | identity/service checks | patch_org_disclosure | 409,422 | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/disclosures/router.py:267` patch_org_disclosure |
| POST | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/items` | session | identity/service checks | add_org_disclosure_item | 201,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:294` add_org_disclosure_item |
| PATCH | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}` | session | identity/service checks | patch_org_disclosure_item | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/disclosures/router.py:320` patch_org_disclosure_item |
| DELETE | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}` | session | identity/service checks | delete_org_disclosure_item | not traced | IMPLEMENTED_UNVERIFIED | no match | `services/api/src/trustsetu/modules/disclosures/router.py:348` delete_org_disclosure_item |
| POST | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/submit` | session | identity/service checks | submit_org_disclosure | 200,403,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:374` submit_org_disclosure |
| GET | `/api/v1/moderation/disclosures` | session | require_platform_role | list_moderation_disclosures | 200,401,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:407` list_moderation_disclosures |
| GET | `/api/v1/moderation/disclosures/{snapshot_id}` | session | require_platform_role | PublicSnapshot | 200,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:450` get_moderation_disclosure_detail |
| POST | `/api/v1/moderation/disclosures/{snapshot_id}/approve` | session | require_platform_role | approve_moderation_disclosure | 200,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:480` approve_moderation_disclosure |
| POST | `/api/v1/moderation/disclosures/{snapshot_id}/return` | session | require_platform_role | return_moderation_disclosure | 200,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:511` return_moderation_disclosure |
| POST | `/api/v1/moderation/disclosures/{snapshot_id}/retract` | session | require_platform_role | retract_moderation_disclosure | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/disclosures/router.py:541` retract_moderation_disclosure |

### Documents

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/{org_id}/documents` | session | authorize_org_financial_read | Document, DocumentVersion, EvidenceLink | 200,401,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/documents/router.py:680` list_documents |
| POST | `/api/v1/organizations/{org_id}/documents` | session | authorize_org_financial_write | upload_document | 201,403,413,415,422,429,500 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/documents/router.py:829` upload_document |
| GET | `/api/v1/organizations/{org_id}/documents/{document_id}` | session | authorize_org_financial_read | Document, DocumentVersion, EvidenceLink, SourceRecord | 403 | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/documents/router.py:942` get_document_detail |
| GET | `/api/v1/organizations/{org_id}/documents/{document_id}/versions` | session | authorize_org_financial_read | Document, DocumentVersion, EvidenceLink | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/documents/router.py:1037` list_document_versions |
| POST | `/api/v1/organizations/{org_id}/documents/{document_id}/versions` | session | authorize_org_financial_write | Document, DocumentVersion | 201 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/documents/router.py:1097` upload_replacement_version |
| GET | `/api/v1/organizations/{org_id}/documents/{document_id}/versions/{version_id}/download` | session | authorize_org_financial_read | DocumentVersion | 200,401,403,503 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/documents/router.py:1199` download_document_version |
| GET | `/api/v1/organizations/{org_id}/evidence-links` | session | authorize_org_financial_read | DocumentVersion, EvidenceLink | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/documents/router.py:1300` list_evidence_links |
| POST | `/api/v1/organizations/{org_id}/evidence-links` | session | authorize_org_financial_write | DocumentVersion | 201,404,409,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/documents/router.py:1377` create_evidence_link |
| GET | `/api/v1/organizations/{org_id}/sources` | session | authorize_org_financial_read | EvidenceLink, SourceRecord | 401,404 | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/documents/router.py:1465` list_sources |
| POST | `/api/v1/organizations/{org_id}/sources` | session | authorize_org_financial_read | DocumentVersion | 201,403,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/documents/router.py:1529` create_source_record |
| GET | `/api/v1/organizations/{org_id}/sources/{source_id}` | session | authorize_org_financial_read | SourceRecord | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/documents/router.py:1628` get_source_detail |
| PATCH | `/api/v1/organizations/{org_id}/sources/{source_id}/review` | session | authorize_org_financial_read | EvidenceLink, SourceRecord | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/documents/router.py:1674` review_source_record |

### Explainmyalert

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/{organization_id}/findings/{finding_id}/explanation` | session | require_authenticated | get_finding_explanation | 200,401,404,503 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/explainmyalert/router.py:62` get_finding_explanation |
| POST | `/api/v1/organizations/{organization_id}/findings/{finding_id}/explanation` | session | require_authenticated | generate_finding_explanation | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/explainmyalert/router.py:83` generate_finding_explanation |
| GET | `/api/v1/organizations/{organization_id}/findings/{finding_id}/explanation/versions` | session | require_authenticated | list_finding_explanations_history | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/explainmyalert/router.py:107` list_finding_explanations_history |
| POST | `/api/v1/organizations/{organization_id}/inputs/explain-validation` | session | authorize_org_financial_read, require_authenticated | explain_input_validation_error | 200 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/explainmyalert/router.py:125` explain_input_validation_error |

### Grants

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/{org_id}/grants` | session | authorize_org_financial_read | BudgetAllocation, FundingReceipt, Grant | 404 | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/grants/router.py:359` list_grants |
| POST | `/api/v1/organizations/{org_id}/grants` | session | authorize_org_financial_write | Grant, Organization | 201,409,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/grants/router.py:496` create_grant |
| GET | `/api/v1/organizations/{org_id}/grants/{grant_id}` | session | authorize_org_financial_read | Grant | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/grants/router.py:602` get_grant |
| PATCH | `/api/v1/organizations/{org_id}/grants/{grant_id}` | session | authorize_org_financial_write | Grant | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/grants/router.py:634` update_grant |
| GET | `/api/v1/organizations/{org_id}/grants/{grant_id}/installments` | session | authorize_org_financial_read | GrantInstallment | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/grants/router.py:796` list_grant_installments |
| POST | `/api/v1/organizations/{org_id}/grants/{grant_id}/installments` | session | authorize_org_financial_write | Grant | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/grants/router.py:822` create_grant_installment |
| GET | `/api/v1/organizations/{org_id}/grants/{grant_id}/receipts` | session | authorize_org_financial_read | FundingReceipt, Grant | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/grants/router.py:881` list_funding_receipts |
| POST | `/api/v1/organizations/{org_id}/grants/{grant_id}/receipts` | session | authorize_org_financial_write | FundingReceipt, Grant | 200,201,403,409,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/grants/router.py:936` create_funding_receipt |
| GET | `/api/v1/organizations/{org_id}/grants/{grant_id}/allocations` | session | authorize_org_financial_read | BudgetAllocation, Grant, Project | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/grants/router.py:1047` list_grant_allocations |
| POST | `/api/v1/organizations/{org_id}/grants/{grant_id}/allocations` | session | authorize_org_financial_write | BudgetAllocation, Grant, Project | 201,409,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/grants/router.py:1134` create_budget_allocation |
| GET | `/api/v1/organizations/{org_id}/allocations/{allocation_id}/history` | session | authorize_org_financial_read | BudgetAllocation, Project | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/grants/router.py:1246` get_allocation_history |
| POST | `/api/v1/organizations/{org_id}/allocations/{allocation_id}/revisions` | session | authorize_org_financial_write | BudgetAllocation, Project | 201,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/grants/router.py:1299` revise_budget_allocation |

### Ingestion

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/data-sources` | session | ensure_default_data_sources | list_data_sources | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:62` list_data_sources |
| GET | `/api/v1/data-sources/ogd-catalog` | session | identity/service checks | search_ogd_catalog | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:94` search_ogd_catalog |
| POST | `/api/v1/admin/ingestion/sync-public-source` | session | require_platform_role | admin_sync_public_source | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:106` admin_sync_public_source |
| GET | `/api/v1/admin/ingestion/batches` | session | require_platform_role | IngestionBatch | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:125` admin_list_ingestion_batches |
| GET | `/api/v1/organizations/{org_id}/ingestion/batches` | session | authorize_org_financial_read | IngestionBatch, Organization | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:143` list_org_ingestion_batches |
| POST | `/api/v1/organizations/{org_id}/ingestion/upload` | session | authorize_org_financial_write | Organization | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:167` upload_org_ingestion |
| POST | `/api/v1/organizations/{org_id}/ingestion/manual` | session | authorize_org_financial_write | Organization | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:231` manual_org_ingestion |
| POST | `/api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/commit` | session | authorize_org_financial_write | commit_org_ingestion_batch | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:276` commit_org_ingestion_batch |
| POST | `/api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/rollback` | session | authorize_org_financial_write | rollback_org_ingestion_batch | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:296` rollback_org_ingestion_batch |
| GET | `/api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/errors` | session | authorize_org_financial_read | IngestionBatch | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/ingestion/router.py:318` download_org_ingestion_errors |

### Integrations

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/admin/integrations/overview` | session | ensure_default_provider_catalog, require_authenticated, require_platform_role | IntegrationSyncRun, IntegrationWebhookEvent, NotificationOutbox | 200,401,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/integrations/router.py:82` get_admin_integrations_overview |
| GET | `/api/v1/admin/integrations/providers` | session | ensure_default_provider_catalog, require_authenticated, require_platform_role | list_integration_providers | not traced | IMPLEMENTED_UNVERIFIED | no match | `services/api/src/trustsetu/modules/integrations/router.py:148` list_integration_providers |
| PATCH | `/api/v1/admin/integrations/providers/{provider_key}` | session | require_authenticated, require_platform_role | update_integration_provider | 200,400,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/integrations/router.py:164` update_integration_provider |
| POST | `/api/v1/admin/integrations/providers/{provider_key}/health-check` | session | check_integration_provider_health, require_authenticated, require_platform_role | check_integration_provider_health | 200,504 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/integrations/router.py:194` check_integration_provider_health |
| GET | `/api/v1/admin/integrations/metrics` | session | require_authenticated, require_platform_role | get_integration_prometheus_metrics | 200 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/integrations/router.py:221` get_integration_prometheus_metrics |
| POST | `/api/v1/admin/integrations/notifications/dispatch` | session | require_authenticated, require_platform_role | admin_dispatch_notification | 201 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/integrations/router.py:231` admin_dispatch_notification |
| POST | `/api/v1/admin/integrations/providers/{provider_key}/webhooks/inbound` | provider signature | platform admin | ingest_signed_webhook | 200,401,409 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/integrations/router.py:261` ingest_signed_webhook |
| GET | `/api/v1/organizations/{org_id}/integrations/providers` | session | authorize_org_financial_read, ensure_default_provider_catalog, require_authenticated | list_org_available_providers | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/integrations/router.py:303` list_org_available_providers |
| GET | `/api/v1/organizations/{org_id}/integrations/references` | session | authorize_org_financial_read, require_authenticated | OrganizationExternalReference | 401 | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/integrations/router.py:320` list_org_external_references |
| POST | `/api/v1/organizations/{org_id}/integrations/references` | session | authorize_org_financial_write, require_authenticated | create_org_external_reference | 201 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/integrations/router.py:344` create_org_external_reference |
| PATCH | `/api/v1/organizations/{org_id}/integrations/references/{ref_id}/consent` | session | authorize_org_financial_write, require_authenticated | OrganizationExternalReference | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/integrations/router.py:374` update_org_external_consent |
| POST | `/api/v1/organizations/{org_id}/integrations/sync` | session | authorize_org_financial_read, ensure_default_provider_catalog, require_authenticated | trigger_org_integration_sync | 200,403,502,503 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/integrations/router.py:425` trigger_org_integration_sync |
| GET | `/api/v1/organizations/{org_id}/integrations/sync-runs` | session | authorize_org_financial_read, require_authenticated | IntegrationSyncRun | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/integrations/router.py:457` list_org_sync_runs |
| GET | `/api/v1/organizations/{org_id}/integrations/observations` | session | authorize_org_financial_read, require_authenticated | ExternalSourceObservation | 200,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/integrations/router.py:491` list_org_external_observations |
| POST | `/api/v1/organizations/{org_id}/integrations/observations/{observation_id}/review` | session | authorize_org_financial_read, require_authenticated | submit_observation_human_review | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/integrations/router.py:543` submit_observation_human_review |

### Janvishwas

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/public/ngos` | anonymous | published projection | search_public_ngos | 200,422,429 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/janvishwas/router.py:35` search_public_ngos |
| GET | `/api/v1/public/analytics` | anonymous | published projection | get_public_portal_analytics | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/janvishwas/router.py:71` get_public_portal_analytics |
| GET | `/api/v1/public/ngos/facets` | anonymous | published projection | get_public_ngo_facets | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/janvishwas/router.py:83` get_public_ngo_facets |
| GET | `/api/v1/public/ngos/{organization_id}` | anonymous | published projection | get_public_ngo_profile | 200,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/janvishwas/router.py:99` get_public_ngo_profile |

### Operations

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/health` | anonymous | input / service policy | health_check | 200 | COMPLETE (sample) | no match | `services/api/src/trustsetu/main.py:234` health_check |
| GET | `/ready` | anonymous | input / service policy | readiness_check | 200,503 | COMPLETE (sample) | no match | `services/api/src/trustsetu/main.py:239` readiness_check |

### Organizations

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/organizations` | session | require_platform_role | Organization, User | 201,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/organizations/router.py:175` create_organization |
| GET | `/api/v1/organizations` | session | identity/service checks | Organization, OrganizationMembership, PlatformRole, ReviewerAssignment | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/organizations/router.py:269` list_organizations |
| GET | `/api/v1/organizations/{org_id}` | session | identity/service checks | Organization, OrganizationMembership, PlatformRole, ReviewerAssignment | 404 | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/organizations/router.py:335` get_organization |
| GET | `/api/v1/organizations/{org_id}/profile-summary` | session | authorize_org_financial_read | Document, Organization, OrganizationAddress, OrganizationRegistration | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/organizations/router.py:384` get_organization_profile_summary |
| PATCH | `/api/v1/organizations/{org_id}` | session | require_active_ngo_member | Organization | 200,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/organizations/router.py:490` update_organization |
| GET | `/api/v1/organizations/{org_id}/members` | session | require_active_ngo_member | Organization, OrganizationMembership, User | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/organizations/router.py:583` list_members |
| POST | `/api/v1/organizations/{org_id}/members` | session | require_active_ngo_member | Organization, OrganizationMembership, User | 201,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/organizations/router.py:617` invite_member |
| DELETE | `/api/v1/organizations/{org_id}/members/{membership_id}` | session | require_active_ngo_member | Organization, OrganizationMembership | 200,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/organizations/router.py:692` revoke_membership |
| GET | `/api/v1/organizations/{org_id}/financial-summary` | session | authorize_org_financial_read | get_org_financial_summary | 200,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/organizations/router.py:767` get_org_financial_summary |
| GET | `/api/v1/organizations/{org_id}/audit-events` | session | authorize_org_financial_read | AuditEvent, User | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/organizations/router.py:801` list_org_audit_events |

### Projects

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/{org_id}/projects` | session | authorize_org_financial_read | BudgetAllocation, Project | 200,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/projects/router.py:138` list_projects |
| POST | `/api/v1/organizations/{org_id}/projects` | session | authorize_org_financial_write | create_project | 201,403,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/projects/router.py:248` create_project |
| GET | `/api/v1/organizations/{org_id}/projects/{project_id}` | session | authorize_org_financial_read | BudgetAllocation, Grant, Project | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/projects/router.py:304` get_project |
| PATCH | `/api/v1/organizations/{org_id}/projects/{project_id}` | session | authorize_org_financial_write | BudgetAllocation, Project | 200,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/projects/router.py:366` update_project |
| GET | `/api/v1/organizations/{org_id}/projects/{project_id}/allocations` | session | authorize_org_financial_read | BudgetAllocation, Grant, Project | not traced | IMPLEMENTED_UNVERIFIED | no match | `services/api/src/trustsetu/modules/projects/router.py:469` list_project_allocations |
| GET | `/api/v1/organizations/{org_id}/projects/{project_id}/milestones` | session | authorize_org_financial_read | Project, ProjectMilestone | 200,401,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/projects/router.py:617` list_project_milestones |
| POST | `/api/v1/organizations/{org_id}/projects/{project_id}/milestones` | session | authorize_org_financial_write | DocumentVersion, Project | 201,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/projects/router.py:645` create_project_milestone |
| PATCH | `/api/v1/organizations/{org_id}/projects/{project_id}/milestones/{milestone_id}` | session | authorize_org_financial_write | DocumentVersion, ProjectMilestone | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/projects/router.py:712` update_project_milestone |

### Proofextract

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions` | session | authorize_org_financial_write, require_authenticated | start_document_extraction | 200,401,503 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/proofextract/router.py:59` start_document_extraction |
| GET | `/api/v1/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions` | session | authorize_org_financial_read, require_authenticated | list_document_version_extractions | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/proofextract/router.py:83` list_document_version_extractions |
| GET | `/api/v1/organizations/{organization_id}/extractions/{extraction_id}` | session | authorize_org_financial_read, require_authenticated | get_document_extraction | 404 | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/proofextract/router.py:99` get_document_extraction |
| POST | `/api/v1/organizations/{organization_id}/extractions/{extraction_id}/review` | session | authorize_org_financial_write, require_authenticated | submit_extraction_review | 200,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/proofextract/router.py:114` submit_extraction_review |
| POST | `/api/v1/organizations/{organization_id}/extractions/{extraction_id}/create-expenditure-draft` | session | authorize_org_financial_write, require_authenticated | create_draft_expenditure_from_extraction | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/proofextract/router.py:130` create_draft_expenditure_from_extraction |

### Reconciliation

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/organizations/{org_id}/grants/{grant_id}/reconciliations` | session | authorize_org_financial_write | Grant | 200,201,403,404,409,429 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:107` initiate_reconciliation |
| GET | `/api/v1/organizations/{org_id}/reconciliations/summary` | session | authorize_org_financial_read | Grant, RuleRun | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:163` get_org_reconciliation_summary |
| GET | `/api/v1/organizations/{org_id}/grants/{grant_id}/reconciliations` | session | authorize_org_financial_read | Grant | 200,401,403,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:250` list_reconciliations |
| GET | `/api/v1/organizations/{org_id}/reconciliations/{run_id}` | session | authorize_org_financial_read | Grant | 200,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:307` get_reconciliation_run |
| GET | `/api/v1/organizations/{org_id}/reconciliations/{run_id}/findings` | session | authorize_org_financial_read | list_findings | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:365` list_findings |
| GET | `/api/v1/organizations/{org_id}/findings/{finding_id}` | session | authorize_org_financial_read | get_finding | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:409` get_finding |
| POST | `/api/v1/organizations/{org_id}/grants/{grant_id}/reported-balances` | session | authorize_org_financial_write | Grant | 201,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:438` create_reported_balance |
| GET | `/api/v1/organizations/{org_id}/grants/{grant_id}/reported-balances` | session | authorize_org_financial_read | Grant | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/reconciliation/router.py:519` list_reported_balances |

### Reporting

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/{org_id}/grants/{grant_id}/export` | session | authorize_org_financial_read, require_authenticated | Expenditure, FundingReceipt, Grant | 200,401,404 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/reporting/router.py:76` export_grant_summary_report |
| GET | `/api/v1/organizations/{org_id}/projects/{project_id}/export` | session | authorize_org_financial_read, require_authenticated | BudgetAllocation, Expenditure, Project, ProjectMilestone | 200 | COMPLETE (sample) | no match | `services/api/src/trustsetu/modules/reporting/router.py:169` export_project_report |
| GET | `/api/v1/review/cases/{case_id}/export` | session | authorize_reviewer_case_access, require_authenticated | export_reviewer_case_report | not traced | IMPLEMENTED_UNVERIFIED | no match | `services/api/src/trustsetu/modules/reporting/router.py:252` export_reviewer_case_report |

### Review Cases

| Method | Endpoint | Authentication | Authorization or boundary | DB entity / delegated operation | HTTP seen | Operation status | Web client | Handler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/review/workload` | session | review assignment | get_reviewer_workload_endpoint | 200,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:173` get_reviewer_workload_endpoint |
| GET | `/api/v1/review/cases` | session | review assignment | list_reviewer_cases | 200,401,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:197` list_reviewer_cases |
| GET | `/api/v1/review/cases/{case_id}` | session | authorize_reviewer_case_access | get_reviewer_case_detail | 200,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:243` get_reviewer_case_detail |
| POST | `/api/v1/review/cases/{case_id}/actions` | session | authorize_reviewer_case_access | perform_reviewer_case_action | 200,403,409,422 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:273` perform_reviewer_case_action |
| GET | `/api/v1/review/cases/{case_id}/events` | session | authorize_reviewer_case_access | get_reviewer_case_events | not traced | IMPLEMENTED_UNVERIFIED | matched | `services/api/src/trustsetu/modules/review_cases/router.py:315` get_reviewer_case_events |
| POST | `/api/v1/review/cases` | session | review assignment | create_review_case_endpoint | 200,201,403 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:365` create_review_case_endpoint |
| POST | `/api/v1/organizations/{org_id}/findings/{finding_id}/review-case` | session | identity/service checks | create_review_case_for_finding_endpoint | 201 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:396` create_review_case_for_finding_endpoint |
| POST | `/api/v1/review/cases/{case_id}/assign` | session | require_platform_role | assign_reviewer_endpoint | 200,403,409 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:431` assign_reviewer_endpoint |
| GET | `/api/v1/admin/review-cases` | session | require_platform_role | list_admin_review_cases | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:456` list_admin_review_cases |
| GET | `/api/v1/organizations/{org_id}/review-cases` | session | authorize_org_financial_write | list_ngo_review_cases | 200,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:494` list_ngo_review_cases |
| GET | `/api/v1/organizations/{org_id}/review-cases/{case_id}` | session | authorize_org_financial_write | ReviewCase | 200 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:530` get_ngo_review_case_detail |
| POST | `/api/v1/organizations/{org_id}/review-cases/{case_id}/responses` | session | authorize_org_financial_write | submit_ngo_clarification_response | 200,404 | COMPLETE (sample) | matched | `services/api/src/trustsetu/modules/review_cases/router.py:571` submit_ngo_clarification_response |

Several AI operations are documented separately in docs/AI_API.md and the feature-specific API guides. The following handlers fall outside the explicit signatures counted in docs/API.md: `DELETE /public/conversations/{}`, `GET /organizations/{}/disclosures/eligible-facts`, `GET /organizations/{}/documents/{}/versions/{}/extractions`, `GET /organizations/{}/extractions/{}`, `GET /organizations/{}/findings/{}/explanation`, `GET /organizations/{}/findings/{}/explanation/versions`, `POST /organizations/{}/documents/{}/versions/{}/extractions`, `POST /organizations/{}/extractions/{}/create-expenditure-draft`, `POST /organizations/{}/extractions/{}/review`, `POST /organizations/{}/findings/{}/explanation`, `POST /organizations/{}/inputs/explain-validation`, `POST /public/ngos/{}/questions`, `POST /public/questions`. Bodies, error envelopes, pagination and authorization semantics require their own assertions. The Phase 17 parser assertion failed outside an HTTP handler. No broken HTTP handler was established from that assertion. See the security table for deployment-role and validation gaps.

## Database

An empty PostgreSQL 16 database migrated to revision 0019. The final catalog had 46 domain tables plus alembic_version. The 46 ORM mappings matched the domain table names. The 23 requested MVP tables are individually catalog-verified below. Foreign keys come from ORM metadata. “RLS” reports pg_class.relrowsecurity in the fresh database, separate from whether the API login bypasses it. The migration success and catalog probe verify schema presence; the domain tests separately exercised persistence and rollback.

| Expected table | Model source | Migration exists | Fresh DB | Foreign key targets | API use | RLS | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| users | `services/api/src/trustsetu/models/identity.py` | 0001 and subsequent revisions | yes | root | domain API | off | COMPLETE (presence) |
| platform_roles | `services/api/src/trustsetu/models/identity.py` | 0001 and subsequent revisions | yes | users.id | domain API | off | COMPLETE (presence) |
| organizations | `services/api/src/trustsetu/models/identity.py` | 0001 and subsequent revisions | yes | users.id | domain API | off | COMPLETE (presence) |
| organization_memberships | `services/api/src/trustsetu/models/identity.py` | 0001 and subsequent revisions | yes | organizations.id, users.id | domain API | off | COMPLETE (presence) |
| reviewer_assignments | `services/api/src/trustsetu/models/identity.py` | 0001 and subsequent revisions | yes | organizations.id, users.id | domain API | off | COMPLETE (presence) |
| projects | `services/api/src/trustsetu/models/finance.py` | 0001 and subsequent revisions | yes | organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| grants | `services/api/src/trustsetu/models/finance.py` | 0001 and subsequent revisions | yes | donors.id, funding_agencies.id, government_schemes.id, organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| funding_receipts | `services/api/src/trustsetu/models/finance.py` | 0001 and subsequent revisions | yes | grants.id, grants.organization_id, organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| budget_allocations | `services/api/src/trustsetu/models/finance.py` | 0001 and subsequent revisions | yes | budget_allocations.id, budget_allocations.organization_id, grants.id, grants.organization_id, organizations.id, projects.id, projects.organization_id, users.id | domain API | enabled | COMPLETE (presence) |
| import_batches | `services/api/src/trustsetu/models/finance.py` | 0001 and subsequent revisions | yes | organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| expenditures | `services/api/src/trustsetu/models/finance.py` | 0001 and subsequent revisions | yes | expenditures.id, expenditures.organization_id, grants.id, grants.organization_id, import_batches.id, import_batches.organization_id, organizations.id, projects.id, projects.organization_id, users.id | domain API | enabled | COMPLETE (presence) |
| documents | `services/api/src/trustsetu/models/evidence.py` | 0001 and subsequent revisions | yes | organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| document_versions | `services/api/src/trustsetu/models/evidence.py` | 0001 and subsequent revisions | yes | documents.id, documents.organization_id, organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| evidence_links | `services/api/src/trustsetu/models/evidence.py` | 0001 and subsequent revisions | yes | document_versions.id, document_versions.organization_id, expenditures.id, expenditures.organization_id, funding_receipts.id, funding_receipts.organization_id, grants.id, grants.organization_id, organizations.id, projects.id, projects.organization_id, review_cases.id, review_cases.organization_id, users.id | domain API | enabled | COMPLETE (presence) |
| source_records | `services/api/src/trustsetu/models/evidence.py` | 0001 and subsequent revisions | yes | document_versions.id, document_versions.organization_id, organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| rule_runs | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | grants.id, organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| findings | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | organizations.id, rule_runs.id | domain API | enabled | COMPLETE (presence) |
| finding_records | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | findings.id, organizations.id | domain API | enabled | COMPLETE (presence) |
| review_cases | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | findings.id, organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| review_events | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | organizations.id, review_cases.id, review_events.id, users.id | domain API | enabled | COMPLETE (presence) |
| public_snapshots | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | organizations.id, users.id | domain API | enabled | COMPLETE (presence) |
| public_snapshot_items | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | organizations.id, public_snapshots.id, public_snapshots.organization_id, source_records.id, source_records.organization_id | domain API | enabled | COMPLETE (presence) |
| audit_events | `services/api/src/trustsetu/models/review_publication.py` | 0001 and subsequent revisions | yes | organizations.id, users.id | domain API | off | COMPLETE (presence) |

Additional migrated models: `data_sources`, `document_extraction_corrections`, `document_extractions`, `donors`, `external_financial_adjustments`, `external_source_observations`, `finding_explanations`, `funding_agencies`, `government_schemes`, `grant_installments`, `ingestion_batches`, `integration_providers`, `integration_sync_runs`, `integration_webhook_events`, `ml_model_events`, `ml_model_versions`, `notification_outbox`, `organization_addresses`, `organization_external_references`, `organization_registrations`, `project_milestones`, `raw_ingestion_records`, `reported_balances`. No original table is missing. UUID primary keys, organization foreign keys, status/check constraints, grant reference and retry uniqueness, current allocation revisions, and NUMERIC(18,2) finance are represented in the schema. The role bootstrap lives in infrastructure/db/init.sql and must run before migration grants. Inspect migrations 0003–0009 for same-org relationships, immutable versions, spending corrections, append-only events, snapshot status constraints and allowed transitions. Unit metadata and integrated role, concurrency and rollback tests exercise different failure modes.

Operational limitations: backup files already present in this tree were excluded from inspection. A restore to a recovery environment and the retention period of audit or evidence objects were not validated. Fixed total row counts in test_db_and_auth_e2e.py:53 depend on the seed variant. On the extended dataset 11 expenditures were present where the baseline fixture expected seven; the baseline suite passed using the baseline seed. Synthetic seed hooks reject production environments. Preserve the distinction between a successful seed and a deployable dataset.

## Finance and end-to-end verification

| Calculation or rule | Synthetic input | Expected | Actual observed | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| Award / receipts / spending | 1,200,000 award; tranches 600,000 + 400,000; posted 240,000 + 280,000 + 240,000 | 1,200,000 / 1,000,000 / 760,000 | 1200000.00 / 1000000.00 / 760000.00 | PASS | unit/test_calculations.py and P14 |
| remaining_award | award − eligible expense | 440000.00 | 440000.00 | PASS | P14, AT-07 |
| remaining_received_funds | receipts − eligible expense | 240000.00 | 240000.00 | PASS | P14, AT-07 |
| undisbursed_award | award − receipts | 200000.00 | 200000.00 | PASS | P6/P14 |
| Missing versus zero | no posted records; no receipts | spending null; receipts zero | null and 0.00 | PASS | test_missing_expenditure_distinguished_from_zero |
| Decimal precision, negative calculated balances | award 1000; receipts 500.25; spend 600.33 + 500.02 | −100.35 remaining award; −600.10 remaining received | −100.35 / −600.10 | PASS | test_golden_correction_scenario_paise_precision_and_negative_balances |
| Historical correction | replace 50,000 with 45,000 | 755000.00 recognized | 755000.00 | PASS | P8 and golden correction unit case |
| Draft / superseded / void | mutate eligible status | only posted contributes | posted-only assertions held | PASS | P8 and P10 |
| RULE-01 duplicate invoice | normalized matching refs, blank and nonmatching controls | candidate for repeats | candidate; blanks ignored | PASS | test_rule01_detects_normalized_duplicates_and_ignores_blanks |
| RULE-02 budget | posted spend across projects, active allocations by category | flag allocated overspend; skip unallocated | asserted overspend and skip | PASS | unit/test_granttrace_engine.py + P10 |
| RULE-03 period | dates inside, outside and on boundaries | flag only outside configured bounds | inclusive boundaries verified | PASS | P10 + engine unit |
| RULE-04 required evidence | configured/unconfigured; usable, absent, quarantined evidence | apply configured requirement | conditional findings verified | PASS | P10 + engine unit |
| RULE-05 reported balance | matching, conflicting or absent report | exact difference or no comparison | matched, mismatch and missing cases passed | PASS | P10 + engine unit |
| RULE-06 values | invalid date/amount/currency at input | reject before posting | validators rejected invalid rows; evaluate returns empty RuleResult | PASS | D-P10-02, CSV validation and P8/P9 |
| Repeat reconciliation | unchanged/changed inputs and concurrent run | reuse / stale / conflict without partial findings | matching assertions passed | PASS | P10 reproducibility and failure recovery |
| RULE-07–10 extensions | duplicate/excess tranches, reused document, completed grant without certificate, synthetic spend outlier | 2, 1, 1, 1 findings | 2, 1, 1, 1 | PASS | P17 deterministic fixture uses ruleset_version 2.0 in memory |
| Six-to-ten rule upgrade | previously stored six-rule 1.0.0 fingerprint | new semantics force fresh computation | not measured | NOT RUN | registry still declares 1.0.0 |

Remaining received funds is a book calculation. Bank confirmation requires independent bank evidence, reconciliation of timing and an approved source. A finding is an investigation candidate. Neither a deterministic deviation nor an offline model prediction establishes fraud.

### Persisted workflow

services/api/tests/integration/test_phase14_release_verification.py::test_phase14_full_42_step_p0_workflow_db_and_minio passed. HTTPX invoked the mounted ASGI application using real PostgreSQL and MinIO. Each step below names a handler whose method and full path appear in the API inventory. This test creates the project before the grant because the linkage needs an existing project. There was no stopping point in this synthetic API workflow.

| Module / step | Required API handler(s) | Input | Expected persistent result | Actual / test | Blocker |
| --- | --- | --- | --- | --- | --- |
| Admin onboarding | provision_user / create_organization / invite_member | new synthetic admin, finance user and organization | users, organizations, memberships | PASS · P14 assertions held | none |
| Project creation | create_project | project dates, name | projects | PASS · P14 assertions held | none |
| Grant creation | create_grant | project, source, INR 1,200,000 | grants | PASS · P14 assertions held | none |
| Funding receipts | create_funding_receipt | two tranches totalling INR 1,000,000 | funding_receipts | PASS · P14 assertions held | none |
| Budget and revision | create_budget_allocation / revise_budget_allocation | category, effective date and revised allocation | budget_allocations | PASS · P14 assertions held | none |
| Evidence upload and replace | upload_document / upload_replacement_version / download_document_version | synthetic PDF v1 and v2 | documents + document_versions + MinIO | PASS · P14 assertions held | none |
| Ledger posting and correction | create_expenditure / update_draft_expenditure / correct_posted_expenditure | draft, evidence, posting and supersession | expenditures + evidence_links | PASS · P14 assertions held | none |
| CSV import | upload_csv_import / validate_csv_import / commit_csv_import | valid CSV including duplicate invoice candidate | import_batches + posted expenditures | PASS · P14 assertions held | none |
| GrantTrace and finding | initiate_reconciliation / list_findings | grant, eligible ledger and current allocation | rule_runs + findings + finding_records | PASS · P14 assertions held | none |
| Open and assign case | create_review_case_for_finding_endpoint / assign_reviewer_endpoint | finding and scoped reviewer | review_cases + reviewer_assignments | PASS · P14 assertions held | none |
| Clarification request | perform_reviewer_case_action | request message | review_events | PASS · P14 assertions held | none |
| NGO response | submit_ngo_clarification_response | response and evidence | review_events + evidence link | PASS · P14 assertions held | none |
| Reasoned decision | perform_reviewer_case_action | resolved disposition and rationale | case status + review_events | PASS · P14 assertions held | none |
| Disclosure submit | create_org_disclosure / submit_org_disclosure | period and public-safe facts | public_snapshots + items | PASS · P14 assertions held | none |
| Moderator approval | approve_moderation_disclosure | submitted snapshot | published current version | PASS · P14 assertions held | none |
| Public discovery | search_public_ngos / get_public_ngo_profile | anonymous query | read published facts | PASS · P14 assertions held | none |
| Supersession and retraction | approve_moderation_disclosure / retract_moderation_disclosure | version 2, then withdraw | previous superseded; withdrawn public detail returns 404 | PASS · P14 assertions held | none |

Negative paths: tenant A versus B and moderator/private documents passed in P7/P8. P11 verified unassigned or revoked reviewers and internal-note isolation. P12/P13 verified anonymous draft privacy, removal after retraction, and denial of private record access. These tests use synthetic identities and dedicated data. No probe of a production or third-party target was performed.

## Security

| Control | Expected | Actual implementation | Verification | Severity if unresolved | Recommended action |
| --- | --- | --- | --- | --- | --- |
| Authentication and passwords | Strong one-way hash and active user check | bcrypt verify; signed expiring sessions and account lockout | unit security and P2 pass | Medium | Verify production cookie settings and session rotation. |
| Session revocation and recovery | Invalidate sessions and avoid reusable reset secrets | Logout deletes cookie; signed token has no logout denylist. Reset token assigned to user model and looked up directly. | Source; browser logout test passes | High | Hash reset tokens and decide server-side session/version revocation with identity owner. |
| Tenant permissions | Server checks active membership and records | core/permissions.py; organization filters and transaction-local RLS context | P6–P12 cross-org checks passed | High | Keep two-org denial as release gate. |
| Least-privilege database login | Application role subject to RLS | init.sql creates trustsetu_app; docker-compose.yml configures API as bootstrap owner. Explicit restricted-role tests pass. | Code + real PostgreSQL role tests | High | Separate migration and runtime logins; rerun entire journey with production-equivalent grants. |
| Reviewer assignment / elevation | Restrict to active assignment; moderator/admin separate | Assignment service, case permissions, server checks for role grants | P7, P11, P12, P15.7 pass | High | Exercise revocation across long-lived sessions and all storage access paths. |
| CSRF, CORS and rate limiting | Verify origin/token, restrict allowed origins, bound sensitive actions | Signed CSRF header, cookie flags, allowlisted origins and in-process limits | P2, P6, P9, P10 pass; multi-instance not tested | Medium | Verify proxy/TLS configuration and limiter behavior across workers. |
| Input validation / SQL | Validate DTOs; bind values | FastAPI and Pydantic, ORM select and bound RLS parameters | P6/P9/P13 pass; one Phase 17 parser contract failure | Medium | Stabilize safe error contract; repeat invalid-input assertions. |
| XSS and file content | Escape rendered text; reject unsafe evidence | React text rendering, allowlisted public fields, content signatures and parsers | P7 and disclosure tests; browser-level XSS assessment not run | Medium | Retain regression fixtures and validate deployed response headers. |
| Private objects and integrity | No anonymous bytes or internal keys | Version, SHA-256, scoped download, cleanup on failure; optional malware worker | P7/P14 passed | High | Configure required scanning for pilot and test scanner outages. |
| Public/private and AI retrieval | Publish safe allowlisted fields, revoke stale answers | Snapshots, public DB role and live revalidation before public answers | P12/P13/P15.4 passed | High | Run retraction against every deployed replica. |
| Audit, errors and secrets | Append-only sensitive events; safe output | Audit trail, request IDs, safe errors; env files ignored; dev defaults in Compose/seeds | P7, P11, P12, P14 plus git check-ignore | Medium | Rotate deployment credentials, verify retention and backup access. |
| Dependencies and recovery | Pin, scan, verify restore | Lockfiles and CI security workflows exist; MinIO image uses latest | No fresh dependency advisory scan or restore in audit | Medium | Pin image digest; attach a dated scan and measured restore. |

The repository includes development-only credentials in bootstrap and synthetic test code. They must never become pilot credentials. Secret values were excluded from this report. The audit reviewed defensive controls and used existing synthetic tests. It did not assess a deployed environment, scanner efficacy or private production data. All five specifically requested negative permissions are covered in the workflow section.

### AI and research evidence

| Capability | Algorithm, data and library | Executed result | Evaluation and limits |
| --- | --- | --- | --- |
| ProofExtract | Native PDF + pretrained RapidOCR/ONNX, image preprocessing; PDF/PNG fixture → fields and source references | P15.2: gated worker, recognized invoice/date/INR 45000.00, human correction and draft creation | ml/reports/proofextract/benchmark_results.json is historical. No fresh generalization benchmark or fine-tuning. |
| ExplainMyAlert | Rule-specific deterministic templates over finding/record facts; ml/src/ml/explanation | P15.3: scoped golden explanation and security suite passed | ml/reports/explainmyalert contains prior evaluation. No fresh LLM accuracy measurement. |
| AskJANVISHWAS | Published corpus, structured retrieval, optional hybrid lexical/embedding search; index_manager.py and ml/src/ml/retrieval | P15.4: approved-answer, grounding, scope and lifecycle tests passed | Prior evaluation in ml/reports/askjanvishwas. A tested deterministic route does not validate every optional embedding/LLM mode. |
| AnomalyLab | Synthetic profiles, isolated splits, 16 features; robust statistical baseline and sklearn Isolation Forest; stored preprocessing + model | 4 offline tests passed including saved-artifact batch inference. Training/tuning test deselected. | Training evidence: exp_15_5_001 model.joblib, training_config.json and evaluation_metrics.json. Historical synthetic validation n=1,300, 55 positives, precision .4000, recall .2909, F1 .3368. No retraining, real-data score or reviewer-facing inference verified. |

API bridges and gated workers exist in source and passed synthetic exercises. No live hosted model or government connection was necessary. Offline training artifacts demonstrate prior model fitting; this audit measured successful inference on the saved model. Policy, privacy, representative evaluation and operating limits remain separate from P0.

## Execution record

| Command or suite selector | Purpose | Exit | Passed | Failed | Skipped | Result |
| --- | --- | --- | --- | --- | --- | --- |
| npm.cmd run type-check | tsc --noEmit | 0 | 0 | 0 | 0 | pass |
| npm.cmd run lint | ESLint, max warnings 0 | 0 | 0 | 0 | 0 | pass |
| npm.cmd run build -- --outDir <fresh temp directory> | tsc + Vite production bundle | 0 | 0 | 0 | 0 | 829 modules transformed |
| npm.cmd test -- --run | Vitest/jsdom | 0 | 68 | 0 | 0 | 17 files; warnings discussed above |
| python -m alembic upgrade head (twice) | fresh synthetic databases | 0 | 0 | 0 | 0 | 0019 applied; second database used init.sql before migrations |
| python ../../scripts/seed_demo.py; python ../../scripts/seed_golden_extended.py | baseline fixtures in both DBs; extended seed in first only | 0 | 0 | 0 | 0 | fixture counts differ by design |
| python -m pytest -p no:cacheprovider tests/unit -q --tb=line | first backend unit run | 1 | 165 | 1 | 0 | metadata expectation differed by external_financial_adjustments |
| python -m pytest -p no:cacheprovider -q tests/unit | repeat on current working tree; metadata assertion now expects 46 tables | 0 | 166 | 0 | 0 | PASS |
| python -m pytest -p no:cacheprovider -q test_phase14_release_verification.py | initial 42-step persisted journey and readiness/operational checks | 0 | 2 | 0 | 0 | PASS |
| python -m pytest -p no:cacheprovider -q P0 group | isolated DB with role bootstrap | 0 | 57 | 0 | 0 | PASS |
| python -m pytest -p no:cacheprovider -q test_phase14_release_verification.py | repeat with method/path/status callback | 0 | 2 | 0 | 0 | PASS |
| python -m pytest -p no:cacheprovider -q P15.2–4 group | first audit DB lacked restricted role; two fixture errors | 1 | 3 | 2 | 0 | FAIL |
| python -m pytest -p no:cacheprovider -q P15.2–4 + P15.7 + P16 group | correct role bootstrap; synthetic feature, operations and provider checks | 0 | 14 | 0 | 0 | PASS |
| python -m pytest -p no:cacheprovider -q P0 group | repeat with HTTP trace | 0 | 57 | 0 | 0 | PASS |
| python -m pytest -p no:cacheprovider -q test_db_and_auth_e2e.py | extended seed contained 11 expenses; baseline assertion expects seven | 1 | 7 | 1 | 0 | FAIL |
| python -m pytest -p no:cacheprovider -q test_db_and_auth_e2e.py | baseline seed only | 0 | 8 | 0 | 0 | PASS |
| python -m pytest -p no:cacheprovider -q two P17 node IDs below | extra rules pass; parser rejected fixture with different error wording | 1 | 1 | 1 | 0 | FAIL |
| ml/.venv/Scripts/python -m pytest -p no:cacheprovider tests/test_anomalylab_phase15_5.py -k "not training_tuning" -q --tb=line | offline inference and research controls | 0 | 4 | 0 | 0 | 1 deselected |

Commands ran in apps/web, services/api or ml using their installed dependencies. Integration filenames above resolve under services/api/tests/integration. P0 group = test_phase{2,6,7,8,9,10,11,12,13,14}_*.py. P15 groups use test_phase15_{2,3,4,7}_*.py and P16 is test_phase16_integrations_e2e.py. Extra node IDs are test_phase17_real_data_and_ingestion.py::test_granttrace_rules_07_to_10_deterministic_evaluation and test_phase17_1_hardening.py::test_phase17_1_universal_ingestion_negative_security_tests. Instrumented runs added -p traceaudit, --tb=line and a temporary --junitxml destination. The callback recorded only test name, method, route template and status. Counts below deduplicate repeated suites.

Docker ran postgres:16-alpine and cgr.dev/chainguard/minio:latest on loopback with unique container names. A first port reservation was rejected by Windows; the alternate loopback ports worked. DATABASE_URL and TEST_DATABASE_URL pointed only at disposable databases and STORAGE_ENDPOINT at disposable MinIO for integration tests. The first unit run used an unreachable loopback DB by design. No application files were patched. The working tree changed during execution: the initial unit failure involved a previously named table-count test, while the later current-source test expected 46 models and passed. Reproduce against a single revision before sign-off.

The automated execution policy rejected a separate command to launch and manage Uvicorn and a local headless Chrome session. No live-browser result is claimed. Startup evidence covers ASGI imports and /health and /ready, including dependency failure tests. Backups, production migrations, external data transfers and real-data imports were outside the run. No vulnerability scanner or real user data was needed for the verified results.

### Acceptance test index

The following are the actual core and extension test functions executed on the role-bootstrapped database. All passed. This gives a handoff from each module table to the precise test assertions.

`services/api/tests/integration/test_phase10_reconciliation.py` — `test_failed_run_recovery_leaves_no_partial_findings_and_blocks_concurrent_running`, `test_all_rules_at06_rule01_to_rule05_end_to_end`, `test_at07_golden_financials_draft_exclusion_reproducibility_and_stale`, `test_auth_cross_tenant_reviewer_rls_rate_limit_and_audit`, `test_performance_benchmarks_100_1000_10000_rows`.

`services/api/tests/integration/test_phase11_review_cases.py` — `test_at08_clarification_workflow_evidence_and_internal_note_isolation`, `test_at09_terminal_decisions_concurrency_rollback_and_historical_preservation`, `test_case_creation_idempotency_and_scoped_assignment`, `test_review_queue_and_detail_performance_benchmark`, `test_security_revocation_rls_and_db_role_immutability`.

`services/api/tests/integration/test_phase12_disclosures.py` — `test_concurrent_approvals_race_and_rollback_preserve_single_published`, `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`, `test_phase12_moderation_queue_and_public_profile_latency_benchmark`, `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards`, `test_postgresql_rls_immutability_triggers_and_revoke_delete`.

`services/api/tests/integration/test_phase13_janvishwas.py` — `test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `test_phase13_performance_100_published_and_mixed_workload_with_explain`, `test_phase13_sqli_rate_limit_and_janvishwas_public_db_role`.

`services/api/tests/integration/test_phase14_release_verification.py` — `test_phase14_full_42_step_p0_workflow_db_and_minio`, `test_phase14_observability_ready_metrics_prod_logging_and_failure_isolation`.

`services/api/tests/integration/test_phase2_endpoints.py` — `test_admin_platform_management`, `test_audit_events_recorded`, `test_auth_rate_limiting_and_lockout`, `test_memberships_management_and_last_admin_protection`, `test_organization_lifecycle_and_permissions`, `test_password_change_flow`, `test_password_reset_flow`.

`services/api/tests/integration/test_phase6_finance.py` — `test_budget_allocation_revisions_history_and_concurrency`, `test_cross_organization_relationships_authorization_and_csrf`, `test_full_phase6_e2e_workflow_and_audit_trail`, `test_funding_receipts_and_idempotent_duplicate_prevention`, `test_grants_monetary_precision_and_duplicate_sanction_ref`, `test_postgresql_rls_enforcement_as_app_role`, `test_projects_crud_date_validation_and_lifecycle`.

`services/api/tests/integration/test_phase7_documents.py` — `test_orphan_minio_object_cleaned_up_on_db_failure`, `test_quarantined_and_unscanned_policy_blocks_download`, `test_rejects_invalid_spoofed_oversized_empty_and_js_pdf_uploads`, `test_replacement_version_preserves_history_and_concurrent_uploads`, `test_upload_pdf_jpg_png_persists_in_minio_and_hides_storage_key`, `test_evidence_links_validation_duplicate_and_cross_org_denial`, `test_reviewer_grant_scoping_enforced_on_documents_and_downloads`, `test_sources_role_guard_and_ssrf_validation`, `test_unauth_cross_tenant_platform_admin_moderator_and_rate_limit`, `test_audit_events_recorded_without_leaking_storage_key`, `test_postgres_rls_and_least_privilege_grants_as_trustsetu_app`.

`services/api/tests/integration/test_phase8_expenditures.py` — `test_cross_tenant_concealment_rls_and_audit_trail`, `test_evidence_preserved_on_original_and_carried_to_replacement_with_reviewer_scope`, `test_golden_seeded_fixture_and_correction_scenario`, `test_validation_precision_idempotency_and_duplicate_invoice_retention`, `test_concurrent_corrections_duplicate_prevention_and_rollback`, `test_draft_edit_post_void_and_posted_immutability`.

`services/api/tests/integration/test_phase9_csv_imports.py` — `test_golden_50k_import_calculations_provenance_correction_and_idempotency`, `test_auth_cross_tenant_reviewer_rls_rate_limit_and_audit`, `test_performance_benchmarks_100_and_1000_rows`, `test_at04_invalid_rows_multi_error_formula_export_and_zero_commit`, `test_storage_failure_orphan_cleanup_concurrent_commit_and_db_rollback`, `test_upload_rejects_unsupported_empty_oversized_binary_and_non_utf8`.

`services/api/tests/integration/test_phase15_2_proofextract.py` — `test_phase15_2_end_to_end_synthetic_extraction_review_draft_and_isolation`, `test_phase15_2_production_gate_and_disabled_default`, `test_phase15_2_scanned_png_rapidocr_end_to_end`.

`services/api/tests/integration/test_phase15_3_explainmyalert.py` — `test_phase15_3_golden_explainmyalert_workflow_and_security`.

`services/api/tests/integration/test_phase15_4_askjanvishwas.py` — `test_phase15_4_askjanvishwas_end_to_end_and_security`.

`services/api/tests/integration/test_phase15_7_full_integration.py` — `test_phase15_7_ai_ops_governance_rbac_and_transactional_rollback`, `test_phase15_7_core_finance_operational_when_ai_disabled`, `test_phase15_7_end_to_end_golden_synthetic_lifecycle`, `test_phase15_7_failure_handling_and_manual_fallback`, `test_phase15_7_live_minio_artifact_store_roundtrip`, `test_phase15_7_negative_authorization_matrix_comprehensive`, `test_phase15_7_p1_milestones_and_csv_json_exports`.

`services/api/tests/integration/test_phase16_integrations_e2e.py` — `test_phase16_disclosure_janvishwas_askjanvishwas_and_timeout`, `test_phase16_synthetic_e2e_governance_reconciliation_webhooks_and_notifications`.

## Roadmaps and viva

The reported engineering score already clears 70%. A fresh examiner checkout is a different question: extensive untracked code, migrations and tests mean HEAD 94ae5d8 alone is an unreliable delivery package. An examiner who used /demo, a baseline checkout, the wrong seed or an environment missing the private store could reasonably see far less functionality. Their actual reasoning is undocumented. The evidence contradicts the hypotheses that financial logic, PostgreSQL, GrantTrace or reviewer/publication services exist only on paper.

| Task ID | Module | Missing functionality or gap | Reuse | Required change | Depends | Complexity | Acceptance | Priority |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | Release | Assemble a reviewed snapshot of the intended working tree | git status, AGENTS.md, CI | Include all approved source/migrations/tests and exclude private files | none | M | Second checkout matches manifest and builds | P0 |
| A2 | Fixtures | Separate baseline and extended seed assertions | seed_demo.py, seed_golden_extended.py, test_db_and_auth_e2e.py | Name scenarios and assert scoped counts/IDs | A1 | L | Both seeds repeat and checks pass independently | P0 |
| A3 | Input | Resolve parser error-contract mismatch | modules/ingestion/parsers.py, P17.1 line 242 | Agree public-safe error category; keep rejection checks | A1 | L | Negative parser suite passes without weaker validation | Extension |
| A4 | Schema | Pin expected model/catalog contract | models/, test_models.py, 0019 | Compare fresh DB against current registered models | A1 | L | 46 domain models and 23 mandatory tables verified from clean revision | P0 |
| A5 | Security | Separate migration and runtime DB identities | init.sql, docker-compose.yml, core/database.py | Adjust least-privilege grants as needed through migration and use restricted API identity | A4 | H | Full chain passes; runtime cannot bypass cross-org RLS | P0 |
| A6 | Auth | Confirm session invalidation and reset policy | auth/router.py, core/security.py | PO decision, digest reset tokens and add revocation if required; migration may be needed | A5 | M | Revoked/expired tokens rejected and active sessions survive as specified | P0 |
| B1 | Finance | Freeze INR golden scenario | accounting/calculations.py, P6/P8/P9 | Check grant, receipt, revision, correction and import against one shared fixture | A2 | L | 440000.00 / 240000.00 / 200000.00 reproduce | P0 |
| B2 | Reporting | Prevent mixed currency project/category totals | accounting/calculations.py | Group or suppress cross-currency aggregates; update DTO and chart | B1 | M | One project in two currencies never forms an unlabeled sum | Extension |
| B3 | Budget | Approve ceiling and missing-value semantics | DECISIONS D-P6-02, grants/router.py | Record decision; test zero, unknown and overspend | B1 | L | Expected results approved and golden tested | P0 |
| B4 | Storage | Set pilot scanning and retention | core/file_validation.py, object_storage.py | Configure scanner and storage lifecycle; test failed and quarantined bytes | A5 | M | Only scoped safe version downloadable; no orphan after failure | P0 |
| C1 | Rules | Version changed rule semantics | reconciliation/registry.py, fingerprints.py | Bump version on changed behavior; test migration/replay of older runs | B1 | M | Same old input gets new version; unchanged new input reuses run | P0 |
| C2 | Cases | Demonstrate restricted review and response | review_cases/service.py, CaseDetailPage | Run two reviewers and two NGOs through clarification/revocation | C1,A5 | M | Denied actor receives no evidence; case history survives closure | P0 |
| D1 | Organization | Browser test multi-membership selection | NgoShell.tsx, OrganizationProfile | Use two positive memberships and a third denied tenant | A5 | M | Scope changes on all pages without cached prior-tenant data | P0 |
| D2 | Public | Browser-test disclosure lifecycle | publication_service.py, public_projection.py | Drive approval and retraction through mounted pages | C2 | M | Second browser immediately loses retracted data | P0 |
| D3 | Accessibility | Exercise real mobile and keyboard access | FinancialChart.tsx, public features, Modal.tsx | Verify focus, chart alternative and narrow layouts | D2 | M | Directory, profile and dialogs usable with keyboard at mobile width | P0 |
| D4 | End-to-end | Capture financial UI through API and DB | App.tsx, lib/api.ts, P14 suite | Automate one browser journey on dedicated fixture | D1,D2 | H | IDs and exact totals agree across UI, API, DB and storage | P0 |
| E1 | Operations | Add evidence completeness and workload views | documents/, review_cases/, reporting/ | Read-only scoped projections; no new service | D4 | M | Counts match underlying scoped records and age changes with date | Optional |
| E2 | Disclosure | Expose snapshot freshness and public download | janvishwas/, reporting/ | Use approved item data and public provenance only | D2 | M | Withdrawn periods disappear from views/downloads | Optional |
| F1 | Recovery | Restore release to empty deployment | backup_platform.py, restore_platform.py | Use isolated synthetic backup, TLS-like configuration and restricted credentials | A5,B4,D4 | H | Measure restore time, verify bytes, RBAC and retraction | P0 |
| F2 | Evaluation | Package reproducible evidence | docs/TEST_PLAN.md, Traceability matrix, CI | Record revision, commands, role scenarios, failures, approvals and date | F1 | L | Independent operator reproduces acceptance and viva | P0 |

**Conditional milestone arithmetic.** Start at 88.75. Phase A: A5 closes the normal-connection tenant gate (+2.50 → 91.25). Phase B preserves existing credit; projected 91.25. Phase C: a demonstrated older-run upgrade closes GrantTrace (+2.50 → 93.75). Phase D: multi-membership (+1.25) and mobile/keyboard (+2.50) reach 97.50. Phase E earns no P0 points. Phase F: clean reproducibility and restore/deploy close the two open release gates (+2.50 → 100). These are conditional acceptance outcomes. The quickest path to an independently reproducible 70% demonstration is A1–A5, B1, C2, D2 and a repeat of P14, not building a donor portal.

### Optional real-world enhancements

| Proposed feature | Existing module | Role and purpose | Input → processing/output | Frontend/backend/DB reuse and work | Complexity | Priority | Demo and security acceptance |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Evidence completeness | Finance / evidence | Finance officer: find unsupported postings before review | posted rows + evidence_links → scoped missing-evidence list | documents/, RULE-04; add filtered table + GET projection; no schema change | M | first | One missing required version appears exactly once, across no other NGO |
| Grant expiry and fiscal-year view | Grants / reporting | NGO admin: identify grants ending this quarter | grant dates, period, receipt totals → dated list and utilization | grants/router.py + GrantDetailPage; add period/date filters; no schema change | L | second | Boundary dates and unknown end dates display separately |
| Reviewer case aging | Human review | Reviewer: prioritize outstanding clarification | review events → elapsed days by state and assignment | review_cases/workload + dashboard; extend response and list; no schema change | L | first | Revoked scope disappears and closure stops timer |
| Compare reconciliation runs | GrantTrace | Finance user: explain what changed after correction | two same-grant fingerprints and finding records → added/resolved findings | reconciliation/repository.py; read-only compare route and table; no schema change | M | second | Repeat input shows zero changes; old facts remain visible |
| Budget variance export | Finance reporting | Finance officer: prepare audit workpapers | current allocations and posted spend grouped by category and currency → CSV | accounting/calculations.py + reporting/router.py; add export/period control; no new table | M | first | Export equals scoped summary to the paise, handles mixed currencies |
| Funding source breakdown | Financial analytics | NGO admin: distinguish committed versus received by funder | grant sources, receipts → separate currency buckets | reuse organization financial summary; add grouped DTO and chart/text table; no migration | M | second | Amounts agree with constituent grants; unknown source stays explicit |
| Snapshot freshness and download | JANVISHWAS | Citizen: assess the age of disclosed figures | approved period, published date and sources → age and downloadable public facts | public_projection.py + profile; expose public export, cache invalidation; no private joins | M | first | Retracted snapshot vanishes, draft values never appear |
| Audit-preparation timeline | Audit / finance | NGO admin: reconstruct corrections and decisions | scoped audit events + case history → chronological read-only timeline | audit-events + DataTable; filter/export with redaction; no schema change | M | later | Ledger corrections link both records; internal reviewer notes stay private |
| Opt-in reminders and deadline calendar | Outbox | Authorized finance user: track evidence and grant deadlines | due dates + preferences → deduplicated reminder and calendar | notification_outbox; preference/read-state migration, scoped API and inbox | H | later | No duplicate reminder; revoked members stop receiving it |

Each read-only enhancement depends on the underlying module and A5. Reuse existing CSV/JSON export and cited public Q&A before extending them. PDF reports add rendering/verification work and can follow the existing export contract. Donor sharing requires explicit consent, expiry and revocation. Research model promotion requires independent data, rights, a labeled baseline and human oversight. These are separate optional P1/P2 roadmaps.

### External viva

**Demonstrable now.** On a disposable, synthetic instance with init.sql applied before Alembic, run P14 and show the exact grant totals, correction chain, checksum-matched download, finding, clarification, approved public profile and 404 after retraction. Show the restricted-role denial tests with the same release. Use Vitest for component interactions and label them accordingly. The full browser chain and pilot restore are still unverified. Do not use /demo as evidence of persistence.

**Target presentation for a 70% evaluation.** Start as NGO admin, provision the organization and finance membership. Switch to finance, create project, award and two receipts, revise a budget, post and correct one expenditure, then validate/commit a CSV and retrieve a versioned invoice. Read the summary, open the duplicate candidate and switch to the assigned reviewer. Request clarification and record the human outcome. Submit an aggregate snapshot, approve as moderator and show the public profile anonymously. End with a retraction and a scoped CSV export. Mirror each click with a handler name and persistent row ID. Rehearse the browser steps after D1/D2/D4 pass.

| Examiner question | Evidence-based answer |
| --- | --- |
| How do you know the dashboard has a backend? | NgoDashboard calls organizationsApi.financialSummary. P6/P14 persist records and read back exact totals. The /demo dashboard uses local samples. |
| What happens to a corrected invoice? | The ledger supersedes the original and preserves evidence/history. P8 tests verify original/replacement linkage, concurrent corrections and rollback. |
| Why can two balances differ? | An award is a ceiling; receipts are actual tranches. Deducting the same 760000.00 from 1200000.00 and 1000000.00 produces 440000.00 and 240000.00. |
| Can a citizen download a private invoice? | P7/P13 deny private routes. Public output comes from approved snapshot items with allowlisted fields. |
| Is GrantTrace machine learning? | Its six P0 policies are deterministic. The separate offline research model has limited synthetic recall and makes no adjudication. |
| Is this deployed or approved for real NGO data? | Evidence covers a synthetic, isolated run. Runtime credentials, approvals, clean packaging, browser E2E and restore still need release evidence. |

## Master summary

| Project statistic | Measured result and interpretation |
| --- | --- |
| Source and scope | 464 application, test, migration, tooling and style files structurally inspected; 205 Markdown documents indexed. 21 requested module categories; 18 backend domain packages plus separate offline ML and cross-cutting core. |
| Module outcomes | 10 complete against the listed mandatory gates; 10 partial; 1 deferred as whole modules; 0 additional wholly missing in-scope module categories. 11 incomplete including deferred. 20 of 21 categories have substantive code or an offline implementation; donor reference data is excluded. |
| Frontend | 54 mounted outer route patterns; 37 unique mounted page components including the demo root and static pages; 33 unique pages wired directly or via auth/feature hooks. Demo workspace subviews share one local-state entry. |
| API | 154 versioned method/path handlers + 2 operational handlers; 110 distinct versioned operations with observed 2xx in a passing traced test. 143 normalized method/path signatures parsed in docs/API.md, including operational routes. 44 versioned handlers without a traced success. |
| Database | 23/23 MVP models and tables on fresh migration; 46/46 mapped domain tables persisted in PostgreSQL. 47 including alembic_version. |
| Financial rules | 6/6 original policies exercised; five reconciliation-time P0 checks plus input-time validation. Four extension checks also executed. 10 registered rule objects. |
| Tests | 319 distinct executed cases on final comparable fixtures, 318 passed and 1 failed. Across all attempts including diagnostic runs and repeats: 559 executions, 554 passes, 5 failures. One training test deselected. |
| Individual functionality | 281 checklist rows; 225 credited COMPLETE; 56 outstanding/limited/deferred across all priorities. These rows include overlapping rule and finance questions, so do not sum them as a project score. |
| Verified P0 | 88.75% using requested 100-point milestones. The 70% engineering threshold is achieved on this working tree. |

### Readiness denominators

| Metric | Measured fraction | What it measures |
| --- | --- | --- |
| Documentation availability | 14/16 (87.5%) | Named core documents + two named master guides. File presence only; approvals pending. |
| Frontend UI readiness | 33/37 (89.2%) | Mounted unique components with real API or auth/feature-hook wiring. Other entries serve demo or static content. Visual/keyboard acceptance separate. |
| Backend implementation surface | 143/143 (100.0%) | Registered matches to explicit method/path signatures in docs/API.md. Not a correctness score. |
| Database MVP readiness | 23/23 (100%) | Fresh schema presence; runtime login privilege is a separate gate. |
| API integration coverage | 110/154 (71.4%) | Distinct versioned handlers giving 2xx in a passing synthetic test. Client literal method/path matches: 139/154. |
| Verified functional and P0 completion | 88.75/100 | Weighted acceptance table; no P1/P2 penalty. |
| Estimated P0 implementation coverage | 92.50/100 | Same weighted gates: add 1.25 for existing NgoShell selector and 2.50 for responsive/accessibility implementation in the public UI pending live verification. No extra credit for planned ops/release work. |
| Security readiness | 5/8 (62.5%) | Tested control groups: password/identity, server tenant checks, reviewer scope, file access, publication boundaries. Normal restricted DB login, comprehensive session revocation and production operational assurance remain open. |
| Test readiness | 318/319 (99.7%) | Distinct test cases selected here passing on final equivalent fixtures. This is pass rate, not code coverage. |
| P1 enhancements | 3/5 (60%) | US-13 extraction, US-14 explanations and US-15 published Q&A demonstrated on synthetic inputs. US-16 donor sharing missing; US-17 milestone CRUD exists but milestone plus evidence journey not fully demonstrated. |
| P2 research | 2/3 (66.7%) | Synthetic feature preparation and saved-model inference exercised; training plus fresh evaluation reproduction omitted. Reviewer-facing promotion remains outside research completion. |

The 21 module count and the 13 P0 milestones use different denominators. Optional PDF, donor and delivery features are excluded from the P0 weighting. The high API score reflects actual integration work; the withheld points matter for an external examiner reproducing it.

### Ten critical problems and ten corresponding improvements

| Rank | Problem affecting evidence or deployment | High-impact improvement |
| --- | --- | --- |
| 1 | Many implementation files, tests and migrations sit outside the baseline commit | Produce one reviewed clean release manifest and rehearse a second checkout. |
| 2 | Compose connects ordinary API traffic as DB owner | Run all acceptance cases using a restricted runtime role. |
| 3 | No current live browser-to-DB proof for the examiner | Record the P14 journey through actual mounted pages and repeat in CI. |
| 4 | Six- and ten-rule configurations share a global ruleset version | Version semantic changes and regression-test historical reuse. |
| 5 | Baseline and extended seeds produce different counts | Name fixtures explicitly and verify each independently. |
| 6 | Desktop and mobile keyboard acceptance lacks fresh evidence | Test focus, modal behavior, responsive tables and chart text alternatives. |
| 7 | The extended upload parser rejected the fixture with a different message than its test requires | Align safe error classification with the tested API contract. |
| 8 | Mixed currencies can remain combined in project/category detail aggregates | Return currency-specific groupings or unavailable totals. |
| 9 | Logout and recovery lack a verified server-side revocation policy | Decide session versioning and protect stored reset material. |
| 10 | Pilot privacy, retention, scanner and restore decisions remain open | Prove recovery with restricted credentials and obtain explicit sign-off. |

**Top 20 implementation tasks.** Execute the 20 task IDs in the A1–F2 roadmap subject to their listed dependencies. Optional extensions A3/B2/E1/E2 can proceed after the existing workflow is packaged. The highest-value new views are evidence completeness, scoped reviewer aging and public disclosure freshness. Existing exports, grant summaries and project milestones offer the shortest path to broader operational reporting.

**Final verdict.** This checkout demonstrates substantial functional depth: private finance, file persistence, deterministic reconciliation, human review and moderated public disclosure work through real database and storage boundaries. The 42-step synthetic API chain passed, including removal after publication. The demo workspace remains local-state UI. Donor access, real notification delivery, independently validated production AI and a reproducible pilot release remain outside the demonstrated outcome. The engineering evidence supports a 70% evaluation today if the examiner receives this working tree and its fixtures. The first delivery task is packaging that exact version, then proving the same journey under least-privilege credentials and in a real browser.
