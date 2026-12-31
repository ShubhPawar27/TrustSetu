# TASKS.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Last updated:** 2026-11-24 · **Maintainer:** Engineering Lead

This file is the authoritative task-tracking register.  
Every task maps to a PRD requirement, a phase in `IMPLEMENTATION_PLAN.md` and an entry in `TRACEABILITY_MATRIX.md`.  
Status values: `TODO` · `IN_PROGRESS` · `DONE` · `BLOCKED` · `SKIPPED`

---

## Phase 0 — Repository and Documentation Audit

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-0.1 | Inspect repository baseline (files, structure, existing code) | AGENTS §1 | DONE | No application code found; docs only |
| T-0.2 | Read and reconcile all source-of-truth documents | AGENTS §1 | DONE | PRD, ARCH, DB, API, DESIGN, IMPL_PLAN all read |
| T-0.3 | Map P0 requirements to screens, routes, tables | PRD §8 | DONE | Captured in TRACEABILITY_MATRIX.md |
| T-0.4 | Record unresolved decisions | DECISIONS.md | DONE | 22 decisions tracked in DECISIONS.md |
| T-0.5 | Create TASKS.md, CHANGELOG.md, TRACEABILITY_MATRIX.md, RELEASE_READINESS.md | AGENTS mandate | DONE | All 4 living governance files maintained |
| T-0.6 | Initialize Git repository | AGENTS §13 | DONE | Verified Git repository, .gitignore active |

## Phase 1 — Development/Runtime Foundation

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-1.1 | Create project directory structure (apps/web, services/api) | IMPL §Phase 1 | DONE | Monorepo layout configured with apps/web and services/api |
| T-1.2 | Backend: FastAPI app entry, config, structured errors, request ID | API §1 | DONE | FastAPI 0.115, Pydantic v2, correlation ID middleware, AppError handler |
| T-1.3 | Backend: Database connection, Alembic init, health check | DB §1 | DONE | SQLAlchemy async + psycopg3, Alembic env.py, /health endpoint |
| T-1.4 | Backend: docker-compose.yml with PostgreSQL + MinIO + API | ARCH §10 | DONE | PostgreSQL 16 Alpine container healthy on 5432, MinIO configured |
| T-1.5 | Backend: .env.example, environment validation | API §15 | DONE | Comprehensive .env.example with strict length/format validations |
| T-1.6 | Frontend: Vite + React + TypeScript scaffold | ARCH §2 | DONE | React 18, Vite 5, TypeScript 5.6 scaffolded in apps/web |
| T-1.7 | Frontend: Tailwind CSS, design tokens from DESIGN.md | DESIGN §2 | DONE | Custom palette (Navy, Saffron, Forest Green, Neutral), typography |
| T-1.8 | Frontend: API client library, error/loading primitives | API §1 | DONE | Typed fetch client with credentials, CSRF header propagation |
| T-1.9 | Frontend: React Router setup, public/private route guards | PRD §6 | DONE | Public/NGO/Reviewer/Admin shells, PrivateRoute guard, error fallback |
| T-1.10 | Makefile: run, migrate, test, lint, build commands | IMPL §1.5 | DONE | Standard developer lifecycle targets configured |
| T-1.11 | CI: GitHub Actions minimal workflow | IMPL §1.5 | DONE | .github/workflows/ci.yml created (lint, test, build) |

## Phase 2 — Identity Database and Tenant Security

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-2.1 | Migration: users table | DB §2.1 | DONE | Added brute force & password reset columns in Alembic 0002 |
| T-2.2 | Migration: platform_roles table | DB §2.2 | DONE | Unique active constraint and audit logging enabled |
| T-2.3 | Migration: organizations table | DB §2.3 | DONE | Onboarding flow with mandatory initial NGO_ADMIN binding |
| T-2.4 | Migration: organization_memberships table | DB §2.4 | DONE | Added invitation_status & token columns in Alembic 0002 |
| T-2.5 | Migration: reviewer_assignments table | DB §2.5 | DONE | Org, grant, and project scope checks enforced |
| T-2.6 | DB: least-privilege roles, RLS policies | DB §6 | DONE | App role restricted; verified in PostgreSQL |
| T-2.7 | Tests: fresh migration, tenant isolation, RLS | DB §8 | DONE | Integration tests verify cross-tenant denial and 404 concealment |
| T-2.8 | Fixtures: 2 fictional NGOs, 4 users | DB §7 | DONE | Seeded Community Water Foundation & Rural Health Mission |

## Phase 3 — Authentication and Server-side Permissions

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-3.1 | POST /auth/login with cookie session | API §2 | DONE | HttpOnly Secure SameSite=Lax, brute-force lockout (5 tries -> 429) |
| T-3.2 | POST /auth/logout, session revocation | API §2 | DONE | Stateless cookie clearance, audit event recorded |
| T-3.3 | GET /auth/me (identity, roles, memberships) | API §2 | DONE | Sanitized UserIdentity returned without password hash |
| T-3.4 | Permission middleware: role/membership/scope checks | API §2.1 | DONE | Server-side permission guards in permissions.py |
| T-3.5 | CSRF and CORS protection | SECURITY §2 | DONE | Double-submit CSRF token header & restricted CORS allowlist |
| T-3.6 | Admin account bootstrap script | API §12 | DONE | Seed script creates platform@trustsetu.org |
| T-3.7 | Password change and recovery flows | PRD §6.2 | DONE | POST /auth/change-password, /request-password-reset, /reset-password |
| T-3.8 | Tests: auth lifecycle, brute-force, CSRF | TEST §3 | DONE | test_phase2_endpoints.py verifies complete auth lifecycle |

## Phase 4 — Frontend Shells and Public JANVISHWAS Portal

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-4.1 | Public JANVISHWAS shell, routing, navigation | DESIGN §3 | DONE | Public layout with responsive header/footer |
| T-4.2 | Screen: NGO Directory with search and filters | PRD §8.3 | DONE | Search by name, state, district, sector |
| T-4.3 | Screen: NGO Transparency Profile (published only) | PRD §8.4 | DONE | Funding receipts, expenditure, indicators, source badges |
| T-4.4 | Public API integration | API §11 | DONE | Connected to /public/ngos endpoints |
| T-4.5 | Responsive and accessibility verification | DESIGN §6 | DONE | Screen-reader aria attributes, keyboard navigable |

## Phase 5 — NGO Workspace: Profile and Team Management

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-5.1 | NGO workspace shell, role-based navigation | DESIGN §4 | DONE | Sidebar with multi-org switcher, profile, and team links |
| T-5.2 | Screen: NGO Dashboard overview | PRD §8.2 | DONE | Financial KPI cards and activity stubs |
| T-5.3 | Screen: Organization Profile (view/edit) | PRD §8.1 | DONE | Implemented OrganizationProfile.tsx with validation |
| T-5.4 | Screen: Team and Memberships (invite/revoke) | PRD §8.1 | DONE | Implemented MembersPage.tsx with last-admin protection |
| T-5.5 | API: PATCH /organizations/{id}, membership endpoints | API §3 | DONE | Implemented in modules/organizations/router.py |
| T-5.6 | Screen: Platform Admin Dashboard | PRD §8.9 | DONE | Implemented AdminDashboard.tsx for user & org provisioning |
## Phase 4 — Design System and Role Shells

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-4.1 | Design tokens CSS variables from DESIGN.md | DESIGN §2 | DONE | Custom palette, tabular numerals, focus rings in `globals.css` & `tailwind.config.js` |
| T-4.2 | Shared components: Button, Input, Select, Badge, Table | DESIGN §4 | DONE | `Button.tsx`, `FormField.tsx`, `Badge.tsx`, `DataTable.tsx` |
| T-4.3 | Shared components: Pagination, Card, Alert, Toast, Modal | DESIGN §4 | DONE | `Pagination.tsx`, `Card.tsx`, `Alert.tsx`, `Modal.tsx` |
| T-4.4 | Shared components: LoadingSkeleton, EmptyState, ErrorPanel | DESIGN §9 | DONE | `LoadingSkeleton.tsx`, `EmptyState.tsx`, `ErrorPanel.tsx` |
| T-4.5 | Shared components: FileUpload, VersionHistory | DESIGN §4 | DONE | `FileUpload.tsx`, `DocumentViewerModal.tsx`, `DocumentDetailPage.tsx`, `EntityEvidenceSection.tsx` (Phase 7) |
| T-4.6 | Shared components: FinancialMetricTile, Chart + a11y table | DESIGN §4 | DONE | `FinancialMetricTile.tsx`, `FinancialChart.tsx` with toggleable accessible table |
| T-4.7 | NGO authenticated shell (sidebar, topbar, org context) | DESIGN §3 | DONE | Responsive `NgoShell.tsx` with multi-org switcher & mobile drawer |
| T-4.8 | Reviewer authenticated shell | DESIGN §3 | DONE | Responsive `ReviewerShell.tsx` with scoped org navigation |
| T-4.9 | Moderator/Admin shell | DESIGN §3 | DONE | Responsive `AdminShell.tsx` |
| T-4.10 | Public JANVISHWAS shell (no official seal) | DESIGN §3 | DONE | `PublicShell.tsx` with research prototype disclaimer |
| T-4.11 | Tests: keyboard/focus, mobile layout, role navigation | DESIGN §11 | DONE | Verified via `components.test.tsx` (8 tests) and live browser inspection |

## Phase 5 — NGO Profile and Team

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-5.1 | POST /organizations — create NGO + first admin | API §3 | DONE | `modules/organizations/router.py` |
| T-5.2 | GET/PATCH /organizations/{id} — profile read/edit | API §3 | DONE | `OrganizationProfile.tsx` |
| T-5.3 | GET/POST/DELETE member endpoints | API §3 | DONE | `MembersPage.tsx` with last-admin protection |
| T-5.4 | Audit events for org/membership changes | FR-12 | DONE | `core/audit.py` + `GET /organizations/{id}/audit-events` |
| T-5.5 | Frontend: NGO profile, dashboard, team management | DESIGN §5 | DONE | `OrganizationProfile.tsx`, `MembersPage.tsx`, `NgoDashboard.tsx` |
| T-5.6 | Tests: isolation, duplicate ref, membership revoke | DB §8 | DONE | Verified in `test_phase2_endpoints.py` |

## Phase 6 — Projects, Grants, Receipts, Budgets

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-6.1 | Migrations: projects, grants, funding_receipts, budget_allocations | DB §2.6–2.9 | DONE | `0003_phase6_finance_domain.py` + composite scoped FKs + PostgreSQL RLS |
| T-6.2 | CRUD routes for projects | API §4 | DONE | `modules/projects/router.py` |
| T-6.3 | CRUD routes for grants | API §4 | DONE | `modules/grants/router.py` |
| T-6.4 | Receipts: POST/GET per grant | API §4 | DONE | Idempotent receipt recording & immutable audit history |
| T-6.5 | Allocations: create/list/revise with version history | API §4 | DONE | `SELECT ... FOR UPDATE` concurrency-safe version replacement |
| T-6.6 | Grant summary: computed award/receipts/expenditure totals | DB §4 | DONE | Centralized `modules/accounting/calculations.py` (`Decimal`) |
| T-6.7 | Frontend: projects, grants, receipts, allocations pages | DESIGN §5 | DONE | `ProjectsPage`, `ProjectDetailPage`, `GrantsPage`, `GrantDetailPage`, `NgoDashboard` |
| T-6.8 | Tests: decimal precision, revision history, scope denial | DB §8 | DONE | `test_calculations.py` (3 unit) + `test_phase6_finance.py` (7 integration incl. RLS as `trustsetu_app`) |

## Phase 7 — Private Documents, Versions, Sources

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-7.1 | Migrations: documents, document_versions, evidence_links, source_records | DB §2.12–2.15 | DONE | `0004_phase7_documents_sources.py` (composite FKs, duplicate indexes, RLS, `trustsetu_app` grants) |
| T-7.2 | File upload: validation, checksum, MinIO store | FR-03 | DONE | `core/object_storage.py` (`PrivateObjectStorage` S3/MinIO) + `core/file_validation.py` (magic bytes, PDF JS check, Pillow verify, SHA-256, ClamAV policy) |
| T-7.3 | Document/version CRUD + authorized download | API §7 | DONE | `modules/documents/router.py` (`FOR UPDATE` locking, orphan cleanup, `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, reviewer scope check) |
| T-7.4 | Evidence links: link version to exactly one record | API §7 | DONE | `GET/POST /organizations/{id}/evidence-links` (1 target enforced, 409 duplicate check, same-org FK) |
| T-7.5 | Source observation CRUD | API §7 | DONE | `GET/POST /sources`, `GET /sources/{id}` (NGO vs Reviewer status guard + SSRF URL validation) |
| T-7.6 | Frontend: document list, upload, version history, evidence viewer | DESIGN §5 | DONE | `FileUpload.tsx`, `DocumentViewerModal.tsx`, `EntityEvidenceSection.tsx`, `DocumentsPage.tsx`, `DocumentDetailPage.tsx`, `SourcesPage.tsx` |
| T-7.7 | Tests: private download auth, checksum, storage failure | SECURITY §4 | DONE | `test_file_validation.py` (17 unit), `test_phase7_documents.py` (11 live PG+MinIO), `phase7.test.tsx` (5 Vitest) |

## Phase 8 — Expenditure Ledger and Corrections

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-8.1 | Migration: expenditures table | DB §2.11 | DONE | `0005_phase8_expenditures.py` (`idempotency_key`, `correction_reason`, scoped FKs, partial unique replacement/idempotency indexes, RLS + `REVOKE DELETE`) |
| T-8.2 | POST/GET/PATCH expenditures | API §5 | DONE | `modules/accounting/router.py` (`POST`, `GET` filtered list & detail, draft-only `PATCH` + `draft -> posted`/`void`, `409` on posted/superseded/void) |
| T-8.3 | Corrections: superseding row, audit event | API §5 | DONE | `POST .../corrections` atomic `FOR UPDATE` replacement, optional evidence carry-forward, `expenditure.corrected` audit |
| T-8.4 | Financial totals: exact NUMERIC arithmetic | DB §4 | DONE | `calculations.py` (`recognized_expenditure`, `remaining_award`, `remaining_received_funds`, utilization %, project & category breakdown) |
| T-8.5 | Frontend: expenditure ledger, filters, correction flow | DESIGN §5 | DONE | `ExpendituresPage.tsx`, `ExpenditureDetailPage.tsx`, `NgoDashboard.tsx`, `GrantDetailPage.tsx`, `EntityEvidenceSection.tsx` |
| T-8.6 | Tests: >0 INR, correction history, scope denial | DB §8 | DONE | Golden fixture (`₹7.6L` / `₹7.55L`), concurrency/rollback, RLS/`trustsetu_app`, reviewer scope & Vitest UI tests |

## Phase 9 — CSV Import (Preview → Validate → Commit)

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-9.1 | Migration: import_batches table | DB §2.10 | DONE | `0006_phase9_csv_imports.py` (`storage_key` UQ, nonnegative/consistent row counts, SHA-256 & committed invariants, indexes, RLS `import_batches_org_isolation`, `REVOKE DELETE` from `trustsetu_app`) |
| T-9.2 | POST /imports — upload CSV, store privately, record checksum | API §6 | DONE | `modules/accounting/imports_router.py` (multipart `.csv`, UTF-8/BOM, binary/empty/size guards, Level 1 idempotency & Level 2 committed SHA-256 duplicate protection, private MinIO storage, `GET /imports/contract`, `GET /imports/template`) |
| T-9.3 | POST /imports/{id}/validate — row-level validation | API §6 | DONE | `modules/accounting/csv_import.py` (`{row_number, field, code, message}`, zero N+1 org-scoped grant/project lookup, exact `NUMERIC(18,2)` `INR` >0, strict ISO dates, bounded JSONB errors + formula-safe `/errors/export`) |
| T-9.4 | POST /imports/{id}/commit — atomic, idempotent commit | API §6 | DONE | `SELECT ... FOR UPDATE NOWAIT`, live revalidation, atomic bulk `Expenditure` insert (`status='posted'`, `import_batch_id`, `source_row_number`), rollback & failure state, idempotent replay |
| T-9.5 | Frontend: 5-step import UI | DESIGN §6 | DONE | `ImportsPage.tsx` (Upload → Preview → Validate → Review & Commit → Results + Import History), `ExpendituresPage.tsx`, `ExpenditureDetailPage.tsx` provenance across corrections, `NgoShell.tsx`, `ReviewerShell.tsx` |
| T-9.6 | Tests: invalid rows, duplicate commit, partial failure | API §16 | DONE | `test_csv_import.py` (5 unit), `test_phase9_csv_imports.py` (6 integration incl. Golden ₹8,10,000, AT-04/AT-05, concurrency, rollback, RLS/`trustsetu_app`, 100/1,000-row benchmarks), `phase9.test.tsx` (3 Vitest) |

## Phase 10 — GrantTrace Deterministic Reconciliation

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-10.1 | Migrations: rule_runs, findings, finding_records | DB §2.16–2.18 | DONE | `0007_phase10_granttrace.py` adds `reported_balances` (`D-P10-01`), composite FKs, duplicate-target UQ index, query indexes, `*_org_isolation` RLS on all 4 tables, and `REVOKE DELETE` from `trustsetu_app` |
| T-10.2 | Calculation service: award/receipts/spend golden math | DB §4 / FR-07 | DONE | Reused `modules/accounting/calculations.py` (`get_grant_financial_summary`, `calculate_grant_financial_metrics`) — zero competing math implementations |
| T-10.3 | RULE-01: duplicate invoice reference | FR-07 | DONE | `rules/rule01_duplicate_invoice.py` (`v1.0.0`): whitespace/case normalization, blank & superseded/draft exclusion |
| T-10.4 | RULE-02: budget overspend | FR-07 | DONE | `rules/rule02_budget_overspend.py` (`v1.0.0`): aggregates `is_current=True` allocations by category vs posted spend, exact Decimal operands |
| T-10.5 | RULE-03: out-of-period expense | FR-07 | DONE | `rules/rule03_out_of_period.py` (`v1.0.0`): inclusive grant & project date bounds |
| T-10.6 | RULE-04: missing required evidence | FR-07 | DONE | `rules/rule04_missing_evidence.py` (`v1.0.0`): evaluates only when configured (`D-P10-03`); distinguishes `absent`, `quarantined`, `present`, `storage_unavailable` |
| T-10.7 | RULE-05: balance mismatch | FR-07 | DONE | `rules/rule05_balance_mismatch.py` (`v1.0.0`): compares `reported_balances` against `calculations.py`; skips when absent (`D-P10-01`) |
| T-10.8 | Rule run persistence: version, fingerprint, status | DB §2.16 | DONE | `fingerprints.py`, `input_snapshot.py` (zero N+1 batched queries), `service.py` (reuses `completed` run on same fingerprint, safe `failed` recovery), `registry.py` (`RULESET_VERSION="1.0.0"`) |
| T-10.9 | Reconciliation API routes | API §8 | DONE | `modules/reconciliation/router.py` (initiate, list, summary, detail, findings filter, finding detail, reported balances; 5/10-min rate limit, reviewer grant scoping) |
| T-10.10 | Frontend: reconciliation trigger, findings display | DESIGN §5 | DONE | `ReconciliationPage.tsx`, `FindingDetailPage.tsx` (mandatory disclaimer + calculation breakdown + record links), `GrantDetailPage.tsx`, `NgoDashboard.tsx`, `NgoShell.tsx`, `ReviewerShell.tsx` |
| T-10.11 | Tests: golden ₹12L/₹10L/₹7.6L, all rules, reproducibility | IMPL §4 | DONE | `test_fingerprints.py` (3 unit), `test_granttrace_engine.py` (7 unit), `test_phase10_reconciliation.py` (5 integration incl. AT-06/AT-07, RLS, recovery, 100/1,000/10,000-row benchmarks), `phase10.test.tsx` (3 Vitest) |

## Phase 11 — Reviewer Cases and Clarification

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-11.1 | Migrations: review_cases, review_events | DB §2.19–2.20 | DONE | `0008_phase11_review_cases.py` (`version`, `parent_event_id`, scoped FKs, `closed_at` check, dual-mode RLS, `REVOKE DELETE`/`UPDATE`) |
| T-11.2 | Reviewer queue and case detail API | API §9 | DONE | `modules/review_cases/router.py` & `repository.py` (`GET /review/workload`, `GET /review/cases`, `GET /review/cases/{id}`, `GET /review/cases/{id}/events`, `GET /admin/review-cases`, `POST .../assign`) |
| T-11.3 | Case actions: start_review, clarification_requested | API §9 | DONE | `modules/review_cases/service.py` & `state_machine.py` (`start_review`, `request_clarification`, `add_note`, multi-round clarification) |
| T-11.4 | NGO response with optional document version | API §9 | DONE | `POST /organizations/{id}/review-cases/{cid}/responses` + `ClarificationsPage.tsx` & `ClarificationDetailPage.tsx` (inline upload/existing attachment) |
| T-11.5 | Decisions: resolved, unsubstantiated, escalated | API §9 | DONE | Mandatory rationale, terminal immutability (`closed_at`), `SELECT ... FOR UPDATE` + optimistic `version` lock |
| T-11.6 | Atomic: state + event + audit in one transaction | FR-08 | DONE | Atomic transaction across `review_cases`, append-only `review_events`, `evidence_links`, and `audit_events` |
| T-11.7 | Frontend: reviewer queue, case detail, NGO clarifications | DESIGN §7 | DONE | `ReviewerDashboard.tsx` (`REV-01`), `CaseQueue.tsx` (`REV-02`), `CaseDetailPage.tsx` (`REV-03`/`04`/`05`), `ClarificationsPage.tsx` & `ClarificationDetailPage.tsx` (`NGO-10`), `AdminDashboard.tsx`, `FindingDetailPage.tsx` |
| T-11.8 | Tests: unassigned denial, invalid transitions, immutable events | SECURITY §10 | DONE | `test_review_state_machine.py` (50 unit), `test_phase11_review_cases.py` (5 integration incl. AT-08/AT-09, concurrency, rollback, RLS/privilege hardening, 200-case benchmark), `phase11.test.tsx` (4 Vitest) |

## Phase 12 — Controlled Disclosure and Moderation

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-12.1 | Migrations: public_snapshots, public_snapshot_items | DB §2.21–2.22 | DONE | `0009_phase12_disclosures.py` (`source_records_org_id_uq`, `version`, `moderation_reason`, `retracted_by`, composite FKs, allowlist/INR checks, immutability triggers, dual-mode RLS, `REVOKE DELETE`) |
| T-12.2 | Disclosure draft CRUD + items | API §10 | DONE | `modules/disclosures/` (`public_field_policy.py`, `provenance.py`, `validation.py`, `service.py`, `router.py`): allowlist, PII/SSRF guards, `calculations.py` bounds, `NGO_ADMIN`-only write |
| T-12.3 | Submit for moderation + moderator queue | API §10 | DONE | `POST .../submit`, `GET /moderation/disclosures`, `GET /moderation/disclosures/{snapshot_id}` with diff, privacy checks & `Cache-Control: private, no-store` |
| T-12.4 | Approve: atomic supersede + publish | API §10 | DONE | `publication_service.py`: org+snapshot `FOR UPDATE`, flush `superseded` before `published`, audit trail, synchronous `PublicSnapshotCache` invalidation |
| T-12.5 | Return, retract with audit | API §10 | DONE | Mandatory nonblank reason (`422`), `returned -> submitted` resubmission, `published -> retracted` immediate `404` public removal & `disclosure.*` audit events |
| T-12.6 | Frontend: disclosure draft, preview, submission, moderation | DESIGN §8 | DONE | `DisclosuresPage.tsx`, `DisclosureDetailPage.tsx`, `ModerationQueuePage.tsx`, `ModerationDetailPage.tsx`, `ModeratorShell.tsx`, `PublicSnapshotPreview.tsx`, `DisclosureStatusBadge.tsx` |
| T-12.7 | Tests: draft never public, moderator-only approve, atomic publish, retract | SECURITY §6 | DONE | `test_disclosure_policy_and_state.py` (35 unit), `test_phase12_disclosures.py` (5 live PG integration incl. AT-13/AT-14, Golden ₹12L/₹10L/₹7.6L, concurrency, rollback, RLS/triggers), `phase12.test.tsx` (5 Vitest) |

## Phase 13 — JANVISHWAS Public Portal

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-13.1 | GET /public/ngos — search/filter published snapshots | API §11 | DONE | `modules/janvishwas/` (`search.py`, `repository.py`, `service.py`, `router.py`), `0010_phase13_janvishwas_public_portal.py` partial/trigram indexes, `GET /public/ngos` & `/public/ngos/facets`, sliding-window 60/min rate limit, `ETag` + `max-age=0, must-revalidate` |
| T-13.2 | GET /public/ngos/{id} — full approved profile | API §11 | DONE | `public_projection.py` (`assert_no_private_fields`, `build_enhanced_public_profile`), strict `extra="forbid"` DTOs, `v_janvishwas_published_ngos` / `v_janvishwas_published_items` (`security_invoker`), `janvishwas_public` DB role, 120/min limit |
| T-13.3 | Frontend: search page with filters | DESIGN §5 PUB-01/02 | DONE | `JanvishwasHomePage.tsx` (`/`), `NgoDirectoryPage.tsx` (`/ngos`), `PublicSearchFilters.tsx`, `PublicNgoCard.tsx`, 250ms debounce, URL query sync, `PublicEmptyState`, `PublicErrorState` (`429 Retry-After`, `404`), `PublicShell.tsx` skip link (`#main-content`) |
| T-13.4 | Frontend: public NGO profile with charts | DESIGN §5 PUB-03/04/05 | DONE | `NgoTransparencyProfilePage.tsx` (`/ngos/:organizationId`), `PublicFinancialSummary.tsx`, `PublicFundingChart.tsx`, `PublicExpenditureChart.tsx`, `AccessibleChartTable.tsx` (`View data table` toggle, INR exact formatting, missing != zero) |
| T-13.5 | Frontend: projects, transparency indicators, source labels | DESIGN §5 PUB-06/07 | DONE | `PublishedProjectCard.tsx`, `DisclosureAvailabilityIndicator.tsx`, `SourceReferencePanel.tsx`, `SourceStatusLabel.tsx`, `ReportingPeriodLabel.tsx`, `PublicationTimestamp.tsx`, neutral FCRA status notice |
| T-13.6 | Tests: unpublished excluded, source metadata, no private data | API §16 | DONE | `test_janvishwas_portal_unit.py` (11 unit), `test_phase13_janvishwas.py` (3 PG integration incl. `AT-11`–`AT-16`, `janvishwas_public` role, 100-published benchmark p50 `17.3ms`/p95 `23.7–26.5ms`), `phase13.test.tsx` (4 Vitest), headless Chrome CDP E2E (Workflows A/B/D/E/F, `320–1440px`) |

## Phase 14 — Stabilization and MVP Verification

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-14.1 | Migration: audit_events table (append-only) | DB §2.23 | DONE | Verified append-only `audit_events` + sanitized audit redaction across `280` files (`security_check.py`) & DR drill (`0` unvalidated constraints) |
| T-14.2 | Admin user/role/assignment routes | API §12 | DONE | Verified `/admin/users*`, `/admin/reviewer-assignments*`, `/admin/review-cases`, plus added `GET /api/v1/admin/metrics` (`PLATFORM_ADMIN`-only) |
| T-14.3 | Seed: fictional Community Water Access NGO (₹12L fixture) | DB §7 | DONE | Fixed `seed_demo.py` `0009` snapshot trigger ordering; added `seed_golden_extended.py` & `datasets/synthetic/csv_import_sample.csv` |
| T-14.4 | End-to-end test: full P0 workflow | IMPL §4 | DONE | `test_phase14_release_verification.py` (42-step E2E + outage/logging) + live Chrome CDP Workflow C (`v1 -> v2 -> retract`) + clean-install + PG/MinIO DR drill |
| T-14.5 | Security suite: NGO A→B, unassigned reviewer, public leak | SECURITY §10 | DONE | `214/214` pytest, `7/7` `security_check.py`, `trustsetu_app` & `janvishwas_public` RLS checks, `npm audit` report (`SECURITY_ASSESSMENT.md`) |
| T-14.6 | Accessibility audit: keyboard, mobile, contrast | DESIGN §10 | PARTIAL | Automated 6-workspace (`320–1440px`) overflow/semantic/label audit & keyboard skip-link passed (`ACCESSIBILITY_REPORT.md`); manual screen-reader/Axe contrast scoring tracked in `PRE_PILOT_BLOCKERS.md` |
| T-14.7 | Reconcile actual API/DB with docs | AGENTS §14 | DONE | Reconciled `ROLE_PERMISSION_MATRIX.md` lines 66–68, `docs/API.md` (`77` OpenAPI `/api/v1` paths, `/health`, `/ready`, `/admin/metrics`, `RATE_LIMITED`), and authored 15 Phase 14 reports |
| T-14.8 | RELEASE_READINESS.md update | AGENTS mandate | DONE | Updated Gate 8 & recorded 4 separate release decisions in `RELEASE_READINESS.md` & `PHASE_14_COMPLETION_REPORT.md` |

## Phase 15.1 — AI/ML Data Engineering & Evaluation Foundation

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-15.1.1 | Verify Phase 14 readiness & isolate `ml/` runtime | AI_PLAN A1–A3 | DONE | Verified 4 Phase 14 decisions, PG+MinIO DR drill (`orgs/test/p10_inv.pdf` note), isolated CPU Python 3.13 `ml/.venv` (`requirements.txt`, `requirements.lock`), `.github/workflows/security_scan.yml` |
| T-15.1.2 | Canonical data contracts (`ml/contracts/schemas.py`) | DATA_PIPELINE §3 | DONE | 13 Pydantic v2 models enforcing UUIDs, `Decimal` INR precision, `SHA-256`, and `is_synthetic=True` |
| T-15.1.3 | Seeded synthetic NGO, financial & correction generators | DATA_PIPELINE §2 | DONE | `NGOGenerator`, `FinancialGenerator`, `CorrectionGenerator`, `golden_fixture.py` (`small` + `large` `1,000` orgs / `108,064` expenditures) |
| T-15.1.4 | Synthetic PDF generator, annotations & doc preprocessing | US-13 / DATA_PIPELINE §5 | DONE | `DocumentGenerator`, `AnnotationGenerator`, `document_ai/preprocessor.py`: `100` watermarked PDFs (vector + simulated scans), `100` annotations, `100` normalized PNGs |
| T-15.1.5 | Financial preprocessing & 12-feature engineering | FEATURE_ENG / US-18 | DONE | `FinancialPreprocessor` (`108,064/108,064` valid) + `FeatureEngineer` (`F01`–`F12`, train-only `fit()`, explicit `None`, causal date cutoffs) |
| T-15.1.6 | Leakage-free splitters, validator & dataset manifests | DATA_PIPELINE §8–9 | DONE | `OrgGroupedSplitter` (`0` overlap on `small` 70/15/15 & `large` 700/150/150), `DocumentTemplateSplitter`, `FinancialDatasetValidator`, `ManifestRegistry` |
| T-15.1.7 | Evaluation datasets & metric suites (no training) | US-13–15, US-18 / MODEL §6 | DONE | `PublicCorpusBuilder` (`25/40` published + `200` Q&A), `ExplainMyAlertDatasetBuilder` (`27` cases), `AnomalyResearchDatasetBuilder` (`3,646` rows), `ml/evaluation/` metric modules |
| T-15.1.8 | Automated tests, CLI pipeline & governance docs | AGENTS §14 | DONE | `79/79` ML pytest passed, all 11 CLI commands verified, 14 new Phase 15.1 docs & 9 updated specs; real data still blocked (`D-17`–`D-21`) |

## Phase 15.2 — ProofExtract Document Intelligence (Synthetic / Production-Gated)

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-15.2.1 | Inspect hardware & install CPU OCR + PDF stack | MODEL §2.1 | DONE | `rapidocr-onnxruntime==1.2.3`, `onnxruntime==1.32.0`, `opencv-python==5.1.0.95`, `pypdfium2==5.15.2`, `pdfplumber==0.11.11` in `ml/.venv` + SHA-256 `model_manifest.json` |
| T-15.2.2 | Build modular ProofExtract pipeline & worker | US-13 / AI_ARCH §5 | DONE | `ml/src/ml/document_ai/*` (`file_guard`, `classifier`, `native_pdf`, `cv_preprocessing`, `ocr_engine`, `layout_analyzer`, `field_extractor`, `normalization`, `validator`, `confidence`, `pipeline`, `worker`) |
| T-15.2.3 | Expand multi-format V2 dataset & Golden Invoice | DATA_PIPELINE §5 | DONE | `500` template-grouped docs (`350` dev / `150` unseen test) + Golden `SYN-INV-2026-001` (`native_pdf`, `scanned_pdf`, `scanned_png`) |
| T-15.2.4 | Benchmark native & OCR preprocessing (`Experiments A–E`) | MODEL §6 | DONE | `benchmark_results.json` (`--max-per-slice 10`): Native F1 `0.9870`, `binarize_clean` RapidOCR F1 `0.9459` / Doc EM `0.9000` |
| T-15.2.5 | Migration `0011`, isolated worker router & React UI | US-13 / AI_API §4 | DONE | `0011_phase15_2_proofextract.py` (RLS + `REVOKE DELETE/UPDATE`), 5 endpoints (`81` OpenAPI paths), `ProofExtractPanel.tsx`, `PROOFEXTRACT_ENABLED=False` default, `APP_ENV=production` `503` |
| T-15.2.6 | End-to-end tests, security/perf verification & Phase 15.2 reports | AGENTS §14 | DONE | `88/88` ML pytest, `217/217` backend pytest, `mypy` clean (`82` files), `45/45` Vitest (`809` modules), 10 new reports |

## Phase 15.3 — ExplainMyAlert Evidence-Grounded Financial Explanations (Deterministic Baseline / LLM Gated)

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-15.3.1 | Audit GrantTrace rules, findings/review schema & LLM posture | MODEL §2.2 / AI_API §5 | DONE | Mapped `RULE-01`–`RULE-06`, confirmed zero Ollama/API keys, preserved `D-17`/`D-19` Pending |
| T-15.3.2 | Build modular `ml.explanation` package & grounding validators | US-14 / AI_ARCH §6 | DONE | `contracts`, `context_builder`, `templates` (`en`/`hi`/`mr`), `prompts`, `providers`, `validators`, `engine`, `eval_v2` |
| T-15.3.3 | Generate V2 eval dataset & execute Experiments A / C | MODEL §6.2 / TEST_PLAN §14 | DONE | `140` synthetic cases (`explain_my_alert_v2.json`): Experiment A `1.0000` Decimal/citation match (`p50=0.6671ms`), Experiment B `BLOCKED/NOT_RUN`, Experiment C `5/5` fallback probes |
| T-15.3.4 | Migration `0012`, backend `modules/explainmyalert/` & 4 APIs | AI_API §5 / DATABASE §9 | DONE | Immutable `finding_explanations` (`FORCE RLS`, `REVOKE UPDATE/DELETE`), `84` OpenAPI paths, grant-scoped Reviewer auth, `EXPLAINMYALERT_LLM_ENABLED=False` default |
| T-15.3.5 | Frontend `ExplainMyAlertPanel` & Reviewer clarification assist | DESIGN / US-14 | DONE | Integrated into `FindingDetailPage` & `CaseDetailPage` (`Use in Clarification Form`), `47/47` Vitest (`811` built Vite modules), `0` ESLint/TSC errors |
| T-15.3.6 | Verify Golden ₹12L/₹10L/₹7.6L (`RULE-05` ₹10k diff), tests & 12 reports | AGENTS §14 | DONE | `98/98` ML pytest, `218/218` backend pytest, `mypy` `0`/`88`, `verify_api_live` `10/10`, `security_check` `7/7` (`481` files); live browser MCP unavailable (`NOT_RUN`) |

## Phase 15.4 — AskJANVISHWAS Public Knowledge Retrieval & Citizen AI Assistant (Synthetic / Production-Gated)

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-15.4.1 | Audit public read model & install CPU ONNX embeddings (`fastembed`) | AI_ARCH §16 / MODEL §2.3 | DONE | Confirmed `postgres:16-alpine` lacks `pgvector`; installed `fastembed==0.9.1`, cached & hashed `BAAI/bge-small-en-v1.5` & `paraphrase-multilingual-MiniLM-L12-v2` in `ml/artifacts/askjanvishwas/model_manifest.json` |
| T-15.4.2 | Build `ml.retrieval` NLP parser, hybrid RRF index & grounding validators | US-15 / MODEL §6.3 | DONE | `contracts`, `corpus_builder` (`262` chunks), `query_parser` (`17` intents, EN/HI/MR), `embeddings` (`l2_normalize`, BM25, cosine index), `prompts`, `validators`, `answer_engine` |
| T-15.4.3 | Execute 384-case EN/HI/MR eval, ONNX comparison & 100/1000 NGO scale | MODEL §6.3 / TEST_PLAN §15 | DONE | `askjanvishwas_v2.json` (`336` EN / `24` HI / `24` MR): Status/Intent acc `1.0`, R@5 `1.0`, EN MRR `0.998`, HI MRR `0.5476`, MR MRR `0.6429` (reported separately); `1,000`-NGO `p95` `86.58 ms` (`24.86 ms` org-filtered); Exp E `BLOCKED / NOT_RUN`; `105/105` ML pytest |
| T-15.4.4 | Build `modules/askjanvishwas/` backend routes & lifecycle invalidation | AI_API §6 / SECURITY §8 | DONE | `POST /public/ngos/{org_id}/questions`, `POST /public/questions`, `DELETE /public/conversations/{id}` (`87` OpenAPI paths); D-20 `503` prod gate, `30/min` 429, live DB recheck, `publication_service.py` hooks |
| T-15.4.5 | Build citizen `/ask` UI & profile `Ask about this NGO` panel | DESIGN / US-15 | DONE | `AskJanvishwasPage.tsx`, `AskAssistantPanel.tsx`, `PublicShell.tsx`, `NgoTransparencyProfilePage.tsx`, `50/50` Vitest (`phase15_4.test.tsx`), `0` ESLint/TSC errors |
| T-15.4.6 | End-to-end verification, security audit & Phase 15.4 stabilization | AGENTS §14 | DONE | OCR `worker_adapter.py` fixed (`221/221` backend pytest), Chrome CDP E2E passed (`v1 -> v2 -> retract`, citations, denial, keyboard, mobile), `mypy` clean (`11` files), `7/7` security (`546` files), `10/10` live API, `PHASE_15_4_STABILIZATION_REPORT.md` |

## Phase 15.5 — AnomalyLab Offline Financial Anomaly Research (Synthetic Only / Prod NO-GO)

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-15.5.1 | Audit ML env, verified datasets & configurable `small`/`medium`/`standard` profiles | DATA_PIPELINE / MODEL §2.4 | DONE | `small` (`1,000`), `medium` (`9,300` posted across `93` orgs), `standard` (`92,600`); 4 labels (`ordinary`, `injected_anomaly`, `legitimate_unusual`, `unknown`); `0` split overlap + time-forward split |
| T-15.5.2 | Implement EDA plots, 16 causal features & statistical baselines (`Z-score`/`IQR`/`MAD`) | FEATURE_ENG / MODEL §2.4 | DONE | `eda.py` (`5` PNGs), `features_v2.py` (`F01`–`F16`, train-only `SimpleImputer`+`RobustScaler`), `baselines.py` (`0.0` `legit_unusual` FPR) |
| T-15.5.3 | Train & tune `IsolationForest` (`16` trials, `3` seeds) + `LOF`, `OneClassSVM`, `MLPAutoencoder` | MODEL §6.4 | DONE | Best IF (`n=300, max_samples=512, max_features=0.75`): test AP `0.3296`, F1 `0.4602`, ROC-AUC `0.8022` (`0.125` `legit_unusual` FPR); time-forward ROC-AUC `0.8254` |
| T-15.5.4 | Build perturbation explainability, error analysis, checksummed artifacts, batch inference & tests | AGENTS §14 / MLOPS | DONE | `manifest.json` (`reload_max_abs_diff=0.0`), `batch_predictions.csv`/`.parquet`, `110/110` ML pytest (`test_anomalylab_phase15_5.py`), `15` Phase 15.5 docs/manifest; `D-17`/`D-21` Pending |

## Phase 15.6 — Complete MLOps Engineering (Offline / Governance-Gated)

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-15.6.1 | Implement experiment tracker, model/dataset registries, MinIO artifact store, serving, rollback & monitoring | AI_ARCH / MLOPS | DONE | `ml/src/ml/mlops/*`, `default.yaml`, `ai_mlops_ci.yml`, `prometheus.mlops.yml`, `117/117` ML pytest (`test_mlops_phase15_6.py` `7/7`), DR drill `24/24` files |

## Phase 15.7 — Complete AI/ML Full-Stack Integration, Approved P1 Features & Governance

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-15.7.1 | Centralized AI capability policy, `0013` PG registry, concurrency lock + hash-chain & `/admin/ai-ops` UI | AI_ARCH / DECISIONS | DONE | `modules/ai_governance/*`, `0013_model_registry.py`, `ml/mlops/io_utils.py` (`test_mlops_phase15_7_concurrency.py` `2/2`), `AiOperationsPage.tsx` (`NO-GO` `D-17`–`D-22`) |
| T-15.7.2 | Approved P1 Project Milestones (`0014`) & CSV/JSON Reporting Exports + E2E/Edge CDP/DR verification | US-17 / REV-06 | DONE | `0014_phase15_7_project_milestones.py`, `modules/reporting/router.py`, `235/235` backend pytest, `121/121` ML pytest, `53/53` Vitest, `96` OpenAPI paths, `31` tables, DR & clean-install `PASSED`, Edge CDP `5/5` (`US-16` Donor `PRD §25 D-05` remains Pending) |

## Phase 16 — Government & Third-Party API Integration Engineering & Governance

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-16.1 | Discover & classify official Indian government APIs & legal compliance | D-16 / SECURITY | DONE | Verified `.gov.in` / `.nic.in` docs; DPDP Act 2023, CERT-In 2022 & GIGW 3.0 documented (`GOVERNMENT_API_DISCOVERY_REPORT.md`, `LEGAL_COMPLIANCE_SUMMARY.md`) |
| T-16.2 | Implement `0015`–`0017` schema, `API_RETRIEVED` status & recursive audit redaction | DATABASE §9 / SECURITY | DONE | `6` integration tables + RLS, `public_snapshot_items` `API_RETRIEVED`, `ON DELETE SET NULL`, secret redaction in `core/audit.py` |
| T-16.3 | Implement `modules/integrations/` (SSRF, policy, client, matching, webhooks, outbox) & hooks | API §10 / D-16 | DONE | Read-only GrantTrace Decimal variance (never mutates internal ledger), `synthetic_gov_sandbox` (`APP_ENV=production` blocked), `110` OpenAPI paths, `mypy` `0`/`133` |
| T-16.4 | Implement Admin `/admin/integrations`, NGO `ExternalIntegrationPanel` & badge updates | DESIGN / D-16 | DONE | `AdminIntegrationsPage.tsx`, `ExternalIntegrationPanel.tsx`, `Phase16Integrations.test.tsx`; `56/56` Vitest, `816` Vite modules, `0` TSC/ESLint errors |
| T-16.5 | Run full backend/ML/CDP E2E, benchmark, clean install (`0017`) & DR restore drill | AGENTS §14 | DONE | `244/244` backend pytest, `121/121` ML pytest, `verify_api_live` `10/10`, `bench_phase16` `100/100` (`p50 384.07ms`), Edge CDP `3/3`, clean install `37` tables/`0017`, DR drill `60` objects (`33.395s`), 20 Phase 16 reports |

## Phase 17 / 17.1 & Pilot Stabilization Step 03 — Database Verification

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-17.1.DB | Stabilize Alembic model loading, test DB safety guard, `test_phase17_1_hardening.py` & verify full `0019` DB suite | DATABASE §8–9 / AGENTS §12 | DONE | `env.py` `import trustsetu.models`, `conftest.py` fail-closed DB guard, `verify_database.bat dev` (`EXIT=0`, `47` tables, `33` RLS, `145` FKs, `154` CHECKs), DR restore drill (`EXIT=0`), **`257/257` backend pytest** (`0` failed, `0` skipped), `mypy` `0/144` (`docs/pilot/STEP_03_DATABASE_REPORT.md`) |
| T-17.1.SEC | Pilot Step 04 — Multi-tenant isolation, RBAC hardening, synthetic seeding & security verification | SECURITY / PRD §6, §8 | DONE | Fixed `BUG-04-01`..`04` (`active_membership_filters`, org-scoped `profile-summary`, ProofExtract & integration review scope), added `seed_step04_synthetic.py`, `verify_tenant_isolation.bat` (`8/8` on `trustsetu_step04_20261227`), `8` integration suites (`22/22`), **`279/279` backend pytest**, **`121/121` ML pytest**, `mypy` `0/144`, `security_check.py 7/7` (`801` files), `0` dev DB mutations (`docs/pilot/STEP_04_TENANT_ISOLATION_REPORT.md`) |
| T-17.1.BE | Pilot Step 05 — Backend recovery, Windows loop/process-tree stabilization & full runtime verification | API / SECURITY / PRD | DONE | Fixed `BUG-05-01`..`05` (`selector_loop_factory`, `500` security headers, `ruff F821`, prod OpenAPI disable, Win32 tree reap & cleanup + `test_step05_windows_cleanup.py`), added `verify_backend.bat` + `test_step05_backend_runtime.py` (`4/4`), verified backup `backup_20261228T050340Z` (`102` objs), `125` paths / `154` ops (`+2` root), **`285/285` BE**, **`121/121` ML**, **`68/68` FE (`830` Vite)**, `6/6` ordered scripts (`8/8` live + `21/21` isolated E2E), `security_check.py 7/7` (`810` files), `0` dev DB mutations (`docs/pilot/STEP_05_BACKEND_REPORT.md`) |
