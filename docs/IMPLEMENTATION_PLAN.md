# IMPLEMENTATION_PLAN.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Proposed, not implemented · **Date:** 23 November 2026

## 1. Planning contract

Deliver a complete **P0** vertical workflow: canonical NGO registration → grant/project/receipt/budget → expenditure and private evidence → CSV import → deterministic GrantTrace rules → assigned reviewer clarification/decision → NGO disclosure draft → moderator approval → public JANVISHWAS profile. The system must work with synthetic data and without AI or government APIs. P1/P2 AI and donor functions require separate approval.

**Read before coding:** `PRD.md`, approved `ARCHITECTURE.md`, `DATABASE.md`, `API.md`, `DESIGN.md`, `AGENTS.md`, this plan. In this documentation bundle, `ARCHITECTURE.md` is explicitly only a proposed draft. Paths below are **likely** paths based on the project-kit blueprint; inspect actual repository and reuse its layout. Stop affected tasks for unresolved security/financial/disclosure decisions; do unrelated verified work where safe.

## 2. Dependency sequence

```mermaid
flowchart LR
 A[0 Audit and decisions] --> B[1 Runtime foundation]
 B --> C[2 Identity DB/RLS]
 C --> D[3 Auth and permissions]
 D --> E[4 UI shells]
 D --> F[5 NGO and team]
 F --> G[6 Project / grant / receipts / budgets]
 F --> H[7 Private documents]
 G --> I[8 Expenditure]
 H --> I
 I --> J[9 CSV imports]
 J --> K[10 Reconciliation]
 K --> L[11 Reviewer cases]
 H --> L
 K --> M[12 Publication approval]
 M --> N[13 Public JANVISHWAS]
 L --> O[14 MVP verification]
 N --> O
 O -. approval .-> P[15 P1/P2 AI + donor]
```

## 3. Phase details

### Phase 0 — Repository and documentation audit

**Goal:** Establish actual baseline before changes.

**Independently verifiable tasks:**

- **0.1** Inspect Git status, files, frontend/backend modules, dependency lockfiles, migrations, test commands and CI; record existing functionality.
- **0.2** Open all project source files from repository; verify actual `ARCHITECTURE.md` against proposed draft, identify conflicts/absences.
- **0.3** Map PRD P0 requirements to screens, API routes, tables and tests; identify which already exist.
- **0.4** Resolve blockers: authentication/session revocation, first NGO admin, reviewer authority, source/disclosure eligibility, privacy/retention, exact finance correction behavior.
- **0.5** Produce a reviewed execution backlog and baseline test report.

**Likely files/modules:** root docs, README, app manifests, current backend/frontend/test/config tree; no application-code modifications.

**Dependencies:** repository and project documents.

**DB/API changes:** none.

**Tests:** existing test/build baseline, documentation contract consistency review.

**Exit:** verified inventory, approved or clearly blocked decisions, no overwritten uncommitted work.

### Phase 1 — Development/runtime foundation

**Goal:** Reliable local stack, build and test entry points.

**Tasks:**

- **1.1** Reuse or establish approved frontend/backend module boundary, package manifests and environment example.
- **1.2** Configure backend app entry, structured errors, request ID, environment validation, OpenAPI prefix `/api/v1`.
- **1.3** Configure frontend routing, API client, global styling and error/loading primitives.
- **1.4** Configure approved PostgreSQL/private storage for local use; ensure no public production DB port or embedded secrets.
- **1.5** Document run, migration, test, lint/type-check and build commands; add minimal CI if absent and approved.

**Likely modules:** `apps/web`, `services/api/src/trustsetu/core`, `docker-compose.yml`, `.env.example`, README, CI config (or existing equivalents).

**Prereq:** Phase 0.

**DB/API:** connection and migration framework only; internal health check if deployment needs it.

**Tests:** clean startup, config rejection on missing keys, DB connection, API docs, frontend build/test entry.

**Exit:** a clean clone can start stack and execute basic quality commands.

### Phase 2 — Identity database and tenant security

**Goal:** Canonical organizations/users with validated relationships and scoped access support.

**Tasks:**

- **2.1** Add migrations for users, organizations, memberships, platform roles and reviewer assignments.
- **2.2** Add PK/FK/unique/check constraints and indexes, same-org grant/project scope checks when dependent tables become available.
- **2.3** Configure least-privileged DB roles and transaction-local authorization context for RLS; no bypass privileges.
- **2.4** Create fictional users/two NGO fixtures and negative cross-tenant tests.

**Likely modules:** Alembic migrations, core database/permissions, identity models and test fixtures.

**Prereq:** Phase 1 and approved authentication architecture.

**DB/API:** 5 identity tables; no complete business routes yet.

**Tests:** fresh migration, invalid role, duplicate active membership, revoked assignment, tenant isolation and RLS integration tests.

**Exit:** secure foundation established and automated DB isolation tests pass.

### Phase 3 — Login and server-side permissions

**Goal:** Authorized roles can sign in and access only scoped resources.

**Tasks:**

- **3.1** Implement approved login/logout/current-user contract and secure session expiry.
- **3.2** Implement role and active account/membership/reviewer checks per API.md.
- **3.3** Validate cookie CSRF/origin policies where using cookie sessions; restrict CORS and secrets.
- **3.4** Implement controlled account bootstrap/provisioning as approved; avoid public registration without requirement.
- **3.5** Build login, session expiry and permission-denied UI.

**Likely modules:** `modules/auth`, `core/security.py`, `core/permissions.py`, `features/auth`, app routing.

**Prereq:** Phase 2.

**DB/API:** identity tables; POST `/auth/login`, POST `/auth/logout`, GET `/auth/me`; later admin provisioning endpoints when admin scope implemented.

**Tests:** valid/invalid/disabled/expired/revoked session, CSRF, role denial, NGO A→B, unassigned reviewer.

**Exit:** authenticating and authorized access works end-to-end with negative tests.

### Phase 4 — Design system and role-specific shells

**Goal:** Reusable accessible UI before business pages.

**Tasks:**

- **4.1** Apply `DESIGN.md` tokens/typography/spacing in existing UI system.
- **4.2** Reuse or build buttons, forms, status badges, tables, pagination, alerts, skeleton/empty/error states, chart/table support.
- **4.3** Build authenticated NGO/reviewer/moderation/admin shell and active org context.
- **4.4** Build separate public JANVISHWAS shell; don't imply official certification.

**Likely modules:** `apps/web/src/components`, `app`, `styles`, `lib`, existing shared UI.

**Prereq:** Phases 1 and 3.

**DB/API:** no new tables; frontend consumes `/auth/me`.

**Tests:** component/keyboard/focus, mobile layout, role navigation, visible loading/error states.

**Exit:** stable reusable shells; no duplicate components or client-side authority.

### Phase 5 — NGO profile and team

**Goal:** First complete business vertical slice.

**Tasks:**

- **5.1** Create NGO with first admin membership in one approved bootstrap transaction.
- **5.2** Private profile read/edit with state/district/sector and self-declared registration label.
- **5.3** Team list, assign/revoke NGO_ADMIN and NGO_FINANCE with audit; protect last-admin rule.
- **5.4** Dashboard foundation showing actual organization data, not fictional success metrics.

**Likely modules:** `modules/organizations`, identity permissions, `features/organizations`, NGO dashboard/profile/team pages.

**Prereq:** Phases 3–4.

**DB/API:** organizations/memberships/audit; `/organizations` resource and member endpoints.

**Tests:** create/edit validation, duplicate reference behavior, NGO A/B isolation, membership revoke, audit.

**Exit:** NGO onboarding and team management work and cannot cross organizational boundaries.

### Phase 6 — Projects, grants, receipts and budgets

**Goal:** Accurate funding source records and versioned allocations.

**Tasks:**

- **6.1** Project create/list/detail/edit with date validity.
- **6.2** Grant create/list/detail/edit with exact award amount, INR and period.
- **6.3** Record receipts by grant, compute received sum; never treat award as cash received.
- **6.4** Create current project/category allocation and revision history; transactionally replace current allocation.
- **6.5** Show grant summary separating award, receipt and allocation.

**Likely modules:** `modules/projects`, `modules/grants`, `modules/accounting`, `features/projects`, `features/grants`.

**Prereq:** Phase 5.

**DB/API:** projects, grants, funding_receipts, budget_allocations; matching `/organizations/{id}/projects`, `/grants`, `/receipts`, `/allocations` routes.

**Tests:** invalid dates, decimal precision, unrelated project/grant FK, revision history, exact receipt sums, RLS.

**Exit:** full project/grant/receipt/allocation workflow is correct and auditable.

### Phase 7 — Private documents, versions and sources

**Goal:** Secure evidence that finance/review can cite.

**Tasks:**

- **7.1** Implement authorized private PDF/JPG/JPEG/PNG upload with file validation/limits/checksum.
- **7.2** Persist logical documents and immutable version metadata, with safe download.
- **7.3** Link document version to one eligible business entity; reject cross-NGO references.
- **7.4** Create/list/read timestamped source observations, preserve submitted vs observed status.
- **7.5** Build document list, upload, version history, evidence viewer and empty/error states.

**Likely modules:** `core/object_storage.py`, `modules/documents`, `modules/source_registry`, `features/evidence`.

**Prereq:** Phase 5; phase 6 for grant/project links.

**DB/API:** documents, document_versions, evidence_links, source_records; document/version/download/evidence/source endpoints.

**Tests:** accepted/rejected upload, checksum/version, storage failure, private download, reviewer scope, same-org FK.

**Exit:** uploaded evidence is versioned, private and traceable.

### Phase 8 — Expenditure ledger and historical corrections

**Goal:** Post and report actual expense records.

**Tasks:**

- **8.1** Add expenditure schema with draft/posted/current statuses and scoped grant/project references.
- **8.2** Create and read expenditures with filters/date/category/status and pagination.
- **8.3** Associate invoice/voucher versions with expenses.
- **8.4** Permit draft edits; posted corrections create superseding rows and audit events atomically.
- **8.5** Compute recognized spend and remaining award/received funds using exact decimal arithmetic.

**Likely modules:** `modules/accounting`, `features/expenses`, ledger/detail UI and financial tests.

**Prereq:** Phases 6–7.

**DB/API:** expenditures and evidence relationships; expenditure create/detail/list/draft-update/correction endpoints.

**Tests:** >0 INR, wrong project/grant scope, duplicate candidate retained, posted correction history, exact balances, tenant RLS.

**Exit:** recorded, evidence-linked expense ledger with reliable totals and corrections.

### Phase 9 — CSV preview, validation and commit

**Goal:** Safe import without duplicate or partially corrupted expenses.

**Tasks:**

- **9.1** Store private source CSV and create `import_batches` with checksum/idempotency key.
- **9.2** Parse/match required columns and preview source rows.
- **9.3** Validate amount, currency, date, org-scoped references and duplicate rows; return row-level errors.
- **9.4** Commit only fully validated batch transactionally; record row provenance; retries cannot duplicate records.
- **9.5** Build upload → preview → validate → review → commit UI and status handling.

**Likely modules:** accounting import submodule/job, import batch schema, `features/expenses` import page.

**Prereq:** Phase 8.

**DB/API:** import_batches; upload/list/status/validate/commit endpoints.

**Tests:** malformed/missing columns, invalid amount/date, duplicate import/commit, atomic failure, source row traceability.

**Exit:** repeatable error-aware import; no duplicate posting or partial import.

### Phase 10 — GrantTrace deterministic reconciliation

**Goal:** Explainable versioned finance checks, no AI dependency.

**Tasks:**

- **10.1** Implement exact award/receipt/spend/budget calculation service and golden tests.
- **10.2** Implement independently tested RULE-01 duplicate reference, RULE-02 overspend, RULE-03 out-of-period, RULE-04 missing required evidence, RULE-05 balance mismatch; RULE-06 invalid values in ingestion where appropriate.
- **10.3** Persist rule run ID, ruleset version, input fingerprint, status and supporting record references.
- **10.4** Show findings with neutral summary, observed/expected/difference, source links, dates and rule version.
- **10.5** Reuse equivalent completed evaluations and recover cleanly from failed executions.

**Likely modules:** `modules/reconciliation`, `rules`, accounting calculations, reconciliation page/tests.

**Prereq:** Phases 6–9.

**DB/API:** rule_runs, findings, finding_records; reconciliation run/history/detail/finding endpoints.

**Tests:** every rule positive/negative, ₹12L/₹10L/₹7.6L golden math, reproducibility, false-positive candidate handling, auth.

**Exit:** explainable deterministic findings and exact balances match fixtures.

### Phase 11 — Reviewer cases and clarification

**Goal:** Human-led scoped investigation, immutable decisions.

**Tasks:**

- **11.1** Create one review case per eligible finding and assign within active reviewer scope.
- **11.2** Build reviewer queue, case detail and evidence-history views.
- **11.3** Implement review start and clarification request; show NGO inbox and response with optional document version.
- **11.4** Implement resolved, unsubstantiated and escalated decisions with mandatory rationale.
- **11.5** Commit case transition + event timeline + audit atomically.

**Likely modules:** `modules/review_cases`, `features/reviews`, NGO clarification and reviewer screens.

**Prereq:** Phases 3, 7, 10.

**DB/API:** review_cases, review_events; `/review/cases` and `/organizations/{id}/review-cases` endpoints.

**Tests:** unassigned reviewer denial, NGO private boundaries, invalid status transition, response, close rationale, immutable event history.

**Exit:** full case/clarification/decision flow works under scoped authorization.

### Phase 12 — Controlled disclosure and moderation

**Goal:** Approve safe public facts rather than publishing finance tables.

**Tasks:**

- **12.1** Create/edit disclosure draft and item selection; preview exact publicly visible fields.
- **12.2** Validate provenance, reporting periods, amounts, private-field exclusions and approved source labels.
- **12.3** NGO Admin submits; moderator views only disclosure-safe information and returns or approves.
- **12.4** Publish new immutable snapshot and supersede previous in one transaction; handle concurrency conflicts and retraction.
- **12.5** Write approval/return/retraction audit events; test public cache invalidation.

**Likely modules:** `modules/disclosures`, `modules/janvishwas`, NGO disclosure page, admin moderation UI.

**Prereq:** Phases 5–7 and available finance/source data (Phase 10 for full demonstration).

**DB/API:** public_snapshots, public_snapshot_items, audit; disclosure draft/items/submit and moderation routes.

**Tests:** anonymous cannot read draft, only moderator approve, item source accuracy, one current publication, immutable history, rollback and retract.

**Exit:** publication is secure and versioned; no private data leaks.

### Phase 13 — JANVISHWAS public portal

**Goal:** Anonymous, accurate search and readable NGO transparency profiles.

**Tasks:**

- **13.1** Public search by approved NGO name, state, district and sector with pagination.
- **13.2** Public profile overview and source/reporting labels.
- **13.3** Funding and expenditure summaries/charts with accessible data tables.
- **13.4** Published projects and descriptive transparency indicators, neutral unknown/missing states.
- **13.5** Responsive keyboard-accessible public UI; no official certification or trust score.

**Likely modules:** `modules/janvishwas` public read model, `features/janvishwas`, public pages, shared chart/source components.

**Prereq:** Phase 12.

**DB/API:** read current snapshots only; GET `/public/ngos`, GET `/public/ngos/{organization_id}`; no duplicate NGO DB.

**Tests:** unpublished excluded, filters/pagination, source/date display, no private ledger/doc access, missing≠zero, accessibility.

**Exit:** citizen can search and view an approved source-backed NGO profile.

### Phase 14 — Stabilization and controlled MVP release

**Goal:** Verify all P0 workflows, security, portability and recovery.

**Tasks:**

- **14.1** Seed fictional Community Water Access NGO and complete golden finance fixtures.
- **14.2** Test NGO signup/admin provision → grant → receipt → budget → evidence → posted expense → CSV → reconciliation → case → clarification → decision → disclosure → public profile.
- **14.3** Run tenant/RLS/role/file/public leak security suite and API contract tests.
- **14.4** Test duplicate requests, DB/storage outages, transaction rollback, publication retraction and version history.
- **14.5** Run accessibility/responsive/performance checks; verify backup + private evidence restore.
- **14.6** Reconcile actual API/OpenAPI, DB and README with docs; no unsupported claims or placeholder buttons.

**Likely modules:** all touched modules, tests, synthetic dataset, README, deployment/CI configuration.

**Prereq:** All P0 phases.

**DB/API:** bug fixes and contract alignment only; no speculative new tables/endpoints.

**Tests:** complete `TEST_PLAN.md`, PRD acceptance tests AT-01–AT-16, golden data and restore drill.

**Exit:** repeatable clean installation and complete P0 demo; critical security/integrity tests pass; real pilot requires approvals.

### Phase 15 — Post-MVP AI and donor features (not approved for P0)

**Goal:** Introduce only proven helpful P1/P2 features after P0 stability and privacy/model approvals.

**Tasks:**

- **15.1** ProofExtract: native PDF parsing → optional pretrained OCR → field suggestions with page refs → human confirmation.
- **15.2** ExplainMyAlert: deterministic explanation templates against existing versioned findings; optional LLM only after baseline and privacy review.
- **15.3** AskJANVISHWAS: structured retrieval from current public snapshots, citation validation and abstention; LLM/RAG only if measured improvement.
- **15.4** Donor visibility/milestones: explicit sharing permissions and approved P1 data models.
- **15.5** AnomalyLab: offline baseline robust statistics, optional Isolation Forest on lawful representative de-identified data; no production fraud score.

**Likely modules:** existing `modules/ai_assistant`, `modules/documents`, `modules/janvishwas`, optional Python research modules and approved new migrations only.

**Prereq:** Phase 14 + approval in `DECISIONS.md`; use `AI_IMPLEMENTATION_PLAN.md` for granular tasks.

**DB/API:** only approved P1 schemas and AI routes from `AI_API.md`.

**Tests:** extraction quality, citation correctness/groundedness, auth/prompt injection, failure/latency budgets, human confirmation; offline evaluation for P2.

**Exit:** independently measured improvement, maintained privacy and no AI changes to privileged decisions without human action.

## 4. Golden demonstration requirements

**Synthetic NGO:** Community Water Access Project; grant award ₹12,00,000; received ₹10,00,000; recognized spend ₹7,60,000. Expected remaining award ₹4,40,000; remaining received funds ₹2,40,000; undisbursed award ₹2,00,000. Import fixtures include duplicate invoice reference, out-of-period expense, missing evidence and legitimate unusual expense. This demo is fictional; it cannot prove fraud-detection accuracy.

## 5. Cross-phase acceptance gates

| Gate | Required evidence |
|---|---|
| Security | 401/403/404 behavior; NGO A→B and unassigned reviewer denied |
| Finance | Exact decimal math, posted corrections/history, grant/receipt distinction |
| Evidence | Private versioned upload/download, checksum, linked source provenance |
| Imports | Validated row errors, transaction rollback, repeated commit idempotency |
| Review | Valid case state transitions, clarification, decision rationale and audit |
| Publication | Draft privacy, moderator-only atomic approval, immutable published version, retraction |
| Public | Search/current approved profile only, accurate labels and reporting periods |
| Release | PRD end-to-end workflow, migration from clean DB, backup restore, accessibility |

## 6. First recommended task

**Task 0.1 — Read-only audit of actual Git repository and all source-of-truth documents.** Inspect code, dependencies, Git status, tests, migrations and existing UI. Confirm whether approved `ARCHITECTURE.md` exists, compare it to the explicitly proposed architecture in this package, map already implemented P0 modules and report unresolved decisions. **Do not write application code or train models during this audit.**

---

## 7. Phase 16 Delivery Alignment (2026-12-02)

- Implemented official government API discovery & classification, fail-closed `integrations` subsystem (`0015`–`0017`), SSRF/DNS-rebinding & secret-ref enforcement, bounded HTTP + circuit breaker, synthetic contract testing (`synthetic_gov_sandbox` non-prod only), read-only financial comparison, signed webhooks, `local_capture` notification outbox, Admin Integration Ops (`/admin/integrations`), and NGO/Reviewer source verification UI while holding `D-16` and `D-17`–`D-22` strictly Pending (`Phase 17` pre-deployment hardening prepared).
