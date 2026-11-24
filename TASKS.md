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
| T-2.1 | Migration: users table | DB §2.1 | TODO | |
| T-2.2 | Migration: platform_roles table | DB §2.2 | TODO | |
| T-2.3 | Migration: organizations table | DB §2.3 | TODO | |
| T-2.4 | Migration: organization_memberships table | DB §2.4 | TODO | |
| T-2.5 | Migration: reviewer_assignments table | DB §2.5 | TODO | |
| T-2.6 | DB: least-privilege roles, RLS policies | DB §6 | TODO | |
| T-2.7 | Tests: fresh migration, tenant isolation, RLS | DB §8 | TODO | |
| T-2.8 | Fixtures: 2 fictional NGOs, 4 users | DB §7 | TODO | |

## Phase 3 — Authentication and Server-side Permissions

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-3.1 | POST /auth/login with cookie session | API §2 | TODO | |
| T-3.2 | POST /auth/logout, session revocation | API §2 | TODO | |
| T-3.3 | GET /auth/me (identity, roles, memberships) | API §2 | TODO | |
| T-3.4 | Permission middleware: role/membership/scope checks | API §2.1 | TODO | |
| T-3.5 | CSRF and CORS protection | SECURITY §2 | TODO | |
| T-3.6 | Admin account bootstrap script | API §12 | TODO | |
| T-3.7 | Frontend: login page, session expiry, 403 handling | DESIGN §5 | TODO | |
| T-3.8 | Tests: auth positive/negative/disabled/revoked | DB §8 / API §16 | TODO | |

## Phase 4 — Design System and Role Shells

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-4.1 | Design tokens CSS variables from DESIGN.md | DESIGN §2 | TODO | |
| T-4.2 | Shared components: Button, Input, Select, Badge, Table | DESIGN §4 | TODO | |
| T-4.3 | Shared components: Pagination, Card, Alert, Toast, Modal | DESIGN §4 | TODO | |
| T-4.4 | Shared components: LoadingSkeleton, EmptyState, ErrorPanel | DESIGN §9 | TODO | |
| T-4.5 | Shared components: FileUpload, VersionHistory | DESIGN §4 | TODO | |
| T-4.6 | Shared components: FinancialMetricTile, Chart + a11y table | DESIGN §4 | TODO | |
| T-4.7 | NGO authenticated shell (sidebar, topbar, org context) | DESIGN §3 | TODO | |
| T-4.8 | Reviewer authenticated shell | DESIGN §3 | TODO | |
| T-4.9 | Moderator/Admin shell | DESIGN §3 | TODO | |
| T-4.10 | Public JANVISHWAS shell (no official seal) | DESIGN §3 | TODO | |
| T-4.11 | Tests: keyboard/focus, mobile layout, role navigation | DESIGN §11 | TODO | |

## Phase 5 — NGO Profile and Team

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-5.1 | POST /organizations — create NGO + first admin | API §3 | TODO | |
| T-5.2 | GET/PATCH /organizations/{id} — profile read/edit | API §3 | TODO | |
| T-5.3 | GET/POST/DELETE member endpoints | API §3 | TODO | |
| T-5.4 | Audit events for org/membership changes | FR-12 | TODO | |
| T-5.5 | Frontend: NGO profile, dashboard, team management | DESIGN §5 | TODO | |
| T-5.6 | Tests: isolation, duplicate ref, membership revoke | DB §8 | TODO | |

## Phase 6 — Projects, Grants, Receipts, Budgets

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-6.1 | Migrations: projects, grants, funding_receipts, budget_allocations | DB §2.6–2.9 | TODO | |
| T-6.2 | CRUD routes for projects | API §4 | TODO | |
| T-6.3 | CRUD routes for grants | API §4 | TODO | |
| T-6.4 | Receipts: POST/GET per grant | API §4 | TODO | |
| T-6.5 | Allocations: create/list/revise with version history | API §4 | TODO | |
| T-6.6 | Grant summary: computed award/receipts/expenditure totals | DB §4 | TODO | |
| T-6.7 | Frontend: projects, grants, receipts, allocations pages | DESIGN §5 | TODO | |
| T-6.8 | Tests: decimal precision, revision history, scope denial | DB §8 | TODO | |

## Phase 7 — Private Documents, Versions, Sources

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-7.1 | Migrations: documents, document_versions, evidence_links, source_records | DB §2.12–2.15 | TODO | |
| T-7.2 | File upload: validation, checksum, MinIO store | FR-03 | TODO | |
| T-7.3 | Document/version CRUD + authorized download | API §7 | TODO | |
| T-7.4 | Evidence links: link version to exactly one record | API §7 | TODO | |
| T-7.5 | Source observation CRUD | API §7 | TODO | |
| T-7.6 | Frontend: document list, upload, version history, evidence viewer | DESIGN §5 | TODO | |
| T-7.7 | Tests: private download auth, checksum, storage failure | SECURITY §4 | TODO | |

## Phase 8 — Expenditure Ledger and Corrections

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-8.1 | Migration: expenditures table | DB §2.11 | TODO | |
| T-8.2 | POST/GET/PATCH expenditures | API §5 | TODO | |
| T-8.3 | Corrections: superseding row, audit event | API §5 | TODO | |
| T-8.4 | Financial totals: exact NUMERIC arithmetic | DB §4 | TODO | |
| T-8.5 | Frontend: expenditure ledger, filters, correction flow | DESIGN §5 | TODO | |
| T-8.6 | Tests: >0 INR, correction history, scope denial | DB §8 | TODO | |

## Phase 9 — CSV Import (Preview → Validate → Commit)

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-9.1 | Migration: import_batches table | DB §2.10 | TODO | |
| T-9.2 | POST /imports — upload CSV, store privately, record checksum | API §6 | TODO | |
| T-9.3 | POST /imports/{id}/validate — row-level validation | API §6 | TODO | |
| T-9.4 | POST /imports/{id}/commit — atomic, idempotent commit | API §6 | TODO | |
| T-9.5 | Frontend: 5-step import UI | DESIGN §6 | TODO | |
| T-9.6 | Tests: invalid rows, duplicate commit, partial failure | API §16 | TODO | |

## Phase 10 — GrantTrace Deterministic Reconciliation

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-10.1 | Migrations: rule_runs, findings, finding_records | DB §2.16–2.18 | TODO | |
| T-10.2 | Calculation service: award/receipts/spend golden math | DB §4 / FR-07 | TODO | |
| T-10.3 | RULE-01: duplicate invoice reference | FR-07 | TODO | |
| T-10.4 | RULE-02: budget overspend | FR-07 | TODO | |
| T-10.5 | RULE-03: out-of-period expense | FR-07 | TODO | |
| T-10.6 | RULE-04: missing required evidence | FR-07 | TODO | |
| T-10.7 | RULE-05: balance mismatch | FR-07 | TODO | |
| T-10.8 | Rule run persistence: version, fingerprint, status | DB §2.16 | TODO | |
| T-10.9 | Reconciliation API routes | API §8 | TODO | |
| T-10.10 | Frontend: reconciliation trigger, findings display | DESIGN §5 | TODO | |
| T-10.11 | Tests: golden ₹12L/₹10L/₹7.6L, all rules, reproducibility | IMPL §4 | TODO | |

## Phase 11 — Reviewer Cases and Clarification

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-11.1 | Migrations: review_cases, review_events | DB §2.19–2.20 | TODO | |
| T-11.2 | Reviewer queue and case detail API | API §9 | TODO | |
| T-11.3 | Case actions: start_review, clarification_requested | API §9 | TODO | |
| T-11.4 | NGO response with optional document version | API §9 | TODO | |
| T-11.5 | Decisions: resolved, unsubstantiated, escalated | API §9 | TODO | |
| T-11.6 | Atomic: state + event + audit in one transaction | FR-08 | TODO | |
| T-11.7 | Frontend: reviewer queue, case detail, NGO clarifications | DESIGN §7 | TODO | |
| T-11.8 | Tests: unassigned denial, invalid transitions, immutable events | SECURITY §10 | TODO | |

## Phase 12 — Controlled Disclosure and Moderation

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-12.1 | Migrations: public_snapshots, public_snapshot_items | DB §2.21–2.22 | TODO | |
| T-12.2 | Disclosure draft CRUD + items | API §10 | TODO | |
| T-12.3 | Submit for moderation + moderator queue | API §10 | TODO | |
| T-12.4 | Approve: atomic supersede + publish | API §10 | TODO | |
| T-12.5 | Return, retract with audit | API §10 | TODO | |
| T-12.6 | Frontend: disclosure draft, preview, submission, moderation | DESIGN §8 | TODO | |
| T-12.7 | Tests: draft never public, moderator-only approve, atomic publish, retract | SECURITY §6 | TODO | |

## Phase 13 — JANVISHWAS Public Portal

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-13.1 | GET /public/ngos — search/filter published snapshots | API §11 | TODO | |
| T-13.2 | GET /public/ngos/{id} — full approved profile | API §11 | TODO | |
| T-13.3 | Frontend: search page with filters | DESIGN §5 PUB-01/02 | TODO | |
| T-13.4 | Frontend: public NGO profile with charts | DESIGN §5 PUB-03/04/05 | TODO | |
| T-13.5 | Frontend: projects, transparency indicators, source labels | DESIGN §5 PUB-06/07 | TODO | |
| T-13.6 | Tests: unpublished excluded, source metadata, no private data | API §16 | TODO | |

## Phase 14 — Stabilization and MVP Verification

| ID | Task | PRD Ref | Status | Notes |
|---|---|---|---|---|
| T-14.1 | Migration: audit_events table (append-only) | DB §2.23 | TODO | |
| T-14.2 | Admin user/role/assignment routes | API §12 | TODO | |
| T-14.3 | Seed: fictional Community Water Access NGO (₹12L fixture) | DB §7 | TODO | |
| T-14.4 | End-to-end test: full P0 workflow | IMPL §4 | TODO | |
| T-14.5 | Security suite: NGO A→B, unassigned reviewer, public leak | SECURITY §10 | TODO | |
| T-14.6 | Accessibility audit: keyboard, mobile, contrast | DESIGN §10 | TODO | |
| T-14.7 | Reconcile actual API/DB with docs | AGENTS §14 | TODO | |
| T-14.8 | RELEASE_READINESS.md update | AGENTS mandate | TODO | |
