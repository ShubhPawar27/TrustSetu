# ARCHITECTURE.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** PROPOSED — NOT AN APPROVED ARCHITECTURE · **Date:** 23 November 2026

> **Provenance and approval:** No original `ARCHITECTURE.md` was supplied or found. This is a newly authored architecture proposal based on `PRD.md`, the project kit's `PROJECT_STRUCTURE.md`, and the previously drafted design, database, and API specifications. Review against the actual code repository and approve or replace it before treating it as a source of truth. No existing architecture is being claimed or overwritten.

## 1. Architectural goals

Build one complete, testable P0 application supporting canonical NGO identity, role-scoped private workspaces, evidence-linked finance, deterministic reconciliation, human review, controlled publication, and public JANVISHWAS discovery. The application must operate with synthetic data and without AI providers or government APIs. Keep technology and operational complexity proportionate to an academic/research MVP with a production-oriented security posture.

### Required quality attributes

- **Security:** Server-side authorization; NGO isolation; scoped reviewer access; private documents; approved public snapshots only.
- **Correctness:** PostgreSQL transactions; exact INR arithmetic; evidence provenance; versioned corrections; deterministic rules.
- **Maintainability:** Modular monolith with explicit domain ownership, documented API contracts and migration-controlled schema.
- **Reliability:** No partially committed imports, publications, cases or correction transactions; backup and restore verification.
- **Accessibility:** Responsive web application meeting the design document's accessibility goals.
- **Observability:** Request IDs, sanitized logs, durable audit events and operation status.

## 2. Proposed stack and decision status

| Concern | Proposed default | Why | Approval |
|---|---|---|---|
| Web frontend | React + TypeScript | Typed forms, role-oriented UI | Pending |
| Styling | Existing accessible design-system approach; Tailwind only if already approved | Avoid parallel component/styling systems | Pending |
| Backend | Python + FastAPI | Modular APIs and deterministic Python analytics | Pending |
| Database | PostgreSQL 16+ | ACID transactions, NUMERIC, FK, RLS | Pending |
| Migration tool | Alembic | Migration management with Python stack | Pending |
| Document storage | Private object store | Keep binary evidence outside relational DB | Pending provider |
| Local setup | Docker Compose | Repeatable app, DB and private storage | Pending |
| Authentication | Cookie-based authenticated session (subject to final choice) | Backend-managed authorization | Pending |
| AI | Optional Python modules inside backend after P0 | No AI dependency on MVP | P1/P2 |
| Government APIs | No live integration for MVP | No approved source or credentials | P0 exclusion |

Do not create Kubernetes, independent JANVISHWAS identity service, data warehouse, vector database, model-serving microservice, Kafka, Redis or distributed workflow infrastructure without a measured, approved requirement.

## 3. Context and logical component diagram

```mermaid
flowchart TB
    C[Citizen browser] --> W[React web application]
    N[NGO / Reviewer / Moderator browser] --> W
    W -->|HTTPS JSON / multipart| API[FastAPI /api/v1]
    API --> AUTH[Authentication and authorization]
    AUTH --> ORG[Organization and membership domain]
    AUTH --> FIN[Grants / projects / accounting domain]
    AUTH --> DOC[Evidence / source registry domain]
    AUTH --> REV[Reconciliation and review domain]
    AUTH --> PUB[Disclosure / JANVISHWAS domain]
    ORG --> DB[(PostgreSQL)]
    FIN --> DB
    DOC --> DB
    REV --> DB
    PUB --> DB
    DOC --> OBJ[(Private object storage)]
    REV --> RULES[Versioned deterministic rules]
    PUB -->|Approved snapshot projection| W
    API -. P1 optional .-> AI[AI assistant / OCR adapters]
    AI -->|Authorized reads only| DOC
```

**Trust boundary:** All access decisions happen in the backend. The browser supplies requested identifiers, not authority. JANVISHWAS public reads must use only approved `public_snapshots` and `public_snapshot_items`; private finance tables are never public query sources.

## 4. Domain boundaries

| Domain | Owns | Must not do |
|---|---|---|
| Identity/Access | users, memberships, reviewer assignments, platform roles | Trust UI role flags |
| Organizations | canonical NGO profile and administrative membership workflows | Create duplicate public NGO master |
| Finance | projects, grants, receipts, allocations, expenditures, import batches | Calculate in frontend or mutate posted history silently |
| Evidence | documents, versions, source observations, evidence links, private object access | Publish private storage keys |
| Reconciliation | exact formulas, rule runs, findings and supporting records | Conclude fraud or compliance |
| Reviews | reviewer cases, status transitions, clarification, decisions | Allow NGO to edit reviewer decisions |
| Disclosures/JANVISHWAS | draft review, moderator approval, immutable public snapshots, public read model | Query private ledger anonymously |
| Audit | append-only critical event history | Log credentials or raw private documents |
| Optional AI | extraction suggestions, evidence-grounded responses, offline anomaly research | Auto-write finance or publish/adjudicate |

Use internal function/service calls for domain collaboration, not HTTP calls between modules of the same monolith.

## 5. Data architecture

- PostgreSQL owns canonical structured records and referential integrity.
- Every organization-owned operational record carries `organization_id`; database composite foreign keys and RLS protect tenant boundaries.
- Currency values are `NUMERIC(18,2)` in PostgreSQL and decimal strings in JSON. INR is MVP-only.
- Documents store immutable version metadata, checksums and private storage keys; original binary files remain in object storage.
- Financial corrections create new versions/superseding entries and preserve originals.
- Reconciliation persists rule version, input fingerprint, calculation and findings with relational links to source records.
- Disclosure drafts are separate from published versioned snapshots; public API retrieves only the currently published snapshot.
- Audit events are append-only and scoped for authorized investigation.

Detailed tables, constraints, and RLS policies belong to `DATABASE.md`.

## 6. API and frontend architecture

Use REST under `/api/v1` with JSON envelopes, standard errors, ISO 8601 timestamps and explicit pagination. Multipart endpoints upload CSV/documents. An authenticated web shell includes NGO, reviewer, moderator and administration navigation according to current backend permissions; the public JANVISHWAS shell is separate visually but shares the application and organization ID. UI permission checks are presentation only, never security controls. Exact endpoints and response contracts belong to `API.md`.

## 7. Security model

- Verify authentication on each protected request and revalidate account, membership and reviewer status.
- For cookie authentication, secure `HttpOnly`, `Secure`, appropriate `SameSite`, origin/CSRF checks and explicit expiry/revocation policy.
- Apply operation-specific permissions and PostgreSQL RLS; use trusted transaction-local DB identity if RLS relies on request context.
- A platform admin has identity/assignment powers but no implicit private ledger access.
- A publication moderator can review proposed public-safe disclosure information, not unrestricted private invoices.
- Verify uploaded content type, declared MIME, limits and content safety before making it retrievable.
- All secrets are server-side, use least-privilege credentials, and never appear in public artifacts or logs.

## 8. Primary data journeys

### 8.1 NGO financial flow

Authenticate → verify NGO Finance role → create project/grant → record receipt/allocation → post expenses or validate/commit CSV → link document versions → calculate deterministic totals → persist rule run/findings → record audit events.

### 8.2 Review flow

Verify active reviewer scope → list assigned findings/cases → inspect rule, inputs and authorized evidence → request clarification → NGO submits response/evidence → reviewer records reasoned decision → append timeline/audit event transactionally.

### 8.3 Publication flow

NGO Admin prepares draft snapshot/items → source/privacy checks → submit → Moderator reviews proposed public-safe data → approve in one transaction → supersede previous current snapshot → expose only approved snapshot via anonymous JANVISHWAS API. Retraction removes current public visibility while retaining history.

## 9. Operational behavior

- **Imports:** Store source file privately, validate rows, report row-level errors, commit complete validated batch once. A repeated commit must be idempotent.
- **Reconciliation:** Deterministic inputs and ruleset version; use existing complete run when matching fingerprint; failed runs cannot display as completed.
- **Object storage failure:** Do not mark upload complete without object and metadata consistency; provide safe retry and cleanup.
- **Publication failure:** Roll back transaction; retain prior approved public profile.
- **API error:** Return safe structured error and correlation ID; never raw SQL or credentials.
- **Rate limits:** Apply to login, anonymous search, upload and expensive operations per `API.md`.
- **Backups:** Database and private storage both backed up; restore jointly and verify history/references.
- **Deployment:** Separate development/test/production credentials; apply migrations before serving incompatible requests.

## 10. Deployment boundary

For MVP, deploy browser frontend, monolithic API, PostgreSQL and private object storage as approved. A separate Python worker, object-store implementation, TLS termination and hosting provider require deployment approval. Keep public and private network interfaces separated; backend-only database/storage credentials; narrow CORS origin list; no public database port in production.

## 11. Testing and release gates

- Unit tests: exact finance, rules, state transitions and source handling.
- DB integration: foreign keys, RLS, migration from empty DB, version history.
- API contract: authentication, errors, pagination and idempotency.
- Security: NGO A→B denial, unassigned reviewer, disabled/revoked access, public disclosure isolation, document authorization.
- E2E: synthetic NGO → grant/expense/evidence → finding → clarification → decision → approved public profile.
- Restore drill before accepting real pilot data.

## 12. Explicitly pending decisions

Provider and hosting, finalized authentication/session revocation, onboarding, RLS operational role, storage limits, retention/deletion rules, public publication field eligibility, rate-limit enforcement and RPO/RTO are pending. See `DECISIONS.md`; do not interpret proposals as approval.


---

## Phase 15.7 Architectural Extensions (2026-12-02)

- **AI Governance Control Plane (`services/api/src/trustsetu/modules/ai_governance/`):** Centralized 10-capability fail-closed policy evaluator, bounded-cardinality operational telemetry, transactional PostgreSQL model registry (`0013`), and restricted `PLATFORM_ADMIN` operations UI (`/admin/ai-ops`).
- **P1 Milestones & Reporting Boundaries:** `modules/projects/router.py` (`0014` `project_milestones`) and `modules/reporting/router.py` strictly reuse authoritative `Decimal` calculations and scoped RLS/membership guards.
- **Windows Runtime & Clean Separation:** `services/api/src/trustsetu/main.py` provides an explicit Windows `SelectorEventLoop` `__main__` server loop; `ml/src/ml/retrieval/embeddings.py` guards optional `numpy` cleanly so `services/api/.venv` stays lean without ML wheel bloat.

---

## Phase 16 External Integration Architecture (`modules/integrations/`, 2026-12-02)

- **Modular Subsystem (`services/api/src/trustsetu/modules/integrations/`):** Cleanly organized across `contracts/`, `providers/`, `authentication/`, `policies/`, `clients/`, `security/`, `validation/`, `matching/`, `provenance/`, `synchronization/`, `notifications/`, and `monitoring/`, communicating with core modules via internal service functions and persisting to `0015`–`0017` schema.
- **Fail-Closed External Boundaries:** Live government adapters remain disabled under PRD `D-16` (`FailClosedGovernmentAdapter`); `SyntheticGovAdapter` is blocked when `APP_ENV="production"`; SSRF/DNS-rebinding guards require HTTPS + explicit host allowlists outside synthetic non-prod loopback; external observations never mutate authoritative NGO ledgers. See `../INTEGRATION_ARCHITECTURE.md`.
