# Antigravity — Master Implementation Prompt: TrustSetu360 × JANVISHWAS

You are acting as a principal software architect, lead backend developer, React/TypeScript engineer, AI/ML researcher, application security specialist and QA lead with extensive production delivery experience. Implement a cohesive, secure, maintainable application from the attached project specifications, **not** disconnected mockup dashboards.

## Scope, strictly enforce

**Final title:** TrustSetu360 — Explainable AI-Powered NGO Accountability, Financial Transparency, Government Review and Public Information Platform.

1. **TrustSetu360 is the core:** multi-tenant NGO workspace, grants, budget/receipts/expenses, project/milestone evidence, document upload, finance reconciliation, explainable findings, reviewer clarification/decisions, donor scoping and report exports.
2. Import **ONLY NITI-SETU Module 2 — JANVISHWAS** as an *integrated public-facing NGO transparency module*: NGO search, structured profile, sectors/region, sourced funding and expenditure amounts, projects, compliance-information availability, source/reporting period metadata, disclosure coverage/freshness indicators, and publication/correction workflow.
3. **Never add NITI-SETU Module 1.** No separate legal discovery or legislative intelligence system. Do not reinterpret JANVISHWAS as the other module.
4. Have **one canonical organizations domain**. The public JANVISHWAS module uses approved publication snapshots/read models; never create a second NGO master or let it query unpublished transactions.
5. Prohibit automated fraud accusations, official verification claims without evidence, trust score percentages, unrestricted scraping, unsupported portal APIs or statutory review powers.
6. Make all external integration status explicit: official references/manual observed snapshots are acceptable for MVP; live APIs require proof of authorization and documented implementation.

## Read these local files first and reconcile as single requirements contract

- `MASTER_PROJECT_BLUEPRINT.md`
- `feature.md`
- `ROLE_WORKFLOWS.md`
- `PROJECT_STRUCTURE.md`
- `DATA_MODEL_AND_APIS.md`
- `AI_ML_DESIGN.md`
- `SECURITY_AND_GOVERNANCE.md`
- `IMPLEMENTATION_ROADMAP.md`

If contradictions occur, the scope statement at the top of this prompt and the core user correction prevail. Create `docs/ASSUMPTIONS.md` describing any unavoidable implementation assumptions; do not invent official access or data.

## Tech and code quality

- React + TypeScript + Vite + Tailwind, TanStack Query, accessible chart/table components.
- FastAPI + Pydantic + SQLAlchemy 2 + Alembic + PostgreSQL; modular monolith with services/repositories, explicit policy checks and OpenAPI docs.
- Private S3-compatible storage via MinIO locally. Use Redis + worker only for processing that benefits from async. Do not over-engineer with Kubernetes, microservices or blockchain.
- pytest + Playwright; typed contracts, Ruff/mypy, CI and Docker Compose. Use Decimal for money, ISO dates, versioned financial records and strict permission scopes.
- AI adapter defaults disabled so core application always functions. OCR and source-scoped assistant can be added behind feature flags; never send personal/sensitive documents externally without review.

## Build in verified milestones; test each before the next

**M0 — Requirements and design:** Confirm core personas, data dictionary, ERD, permission matrix, sample synthetic fixtures, API outline, feature acceptance tests and directory structure. Write short ADRs for public snapshots, rules-first anomaly handling and storage policy.

**M1 — Foundation:** Implement database migrations, auth/session, multi-tenant org membership, reviewer scope and file metadata. Add negative tests proving NGO A cannot see NGO B.

**M2 — Finance core:** Build NGO profile, projects, grants, receipts, budgets, expense CSV preview and transactional import; link evidence uploads with secure private retrieval.

**M3 — Deterministic review:** Versioned reconciliation math, duplicate invoice and out-of-period rules, case creation, reviewer assignment, clarification and decision states, audits, evidence drill-down. Make exact rule inputs and observed/expected values visible.

**M4 — JANVISHWAS:** Build publication approval and redaction from canonical NGO/grant/project records. Store approved versioned public read models. Implement public directory, profile pages, sector/state filters, source metadata, funding/expenditure charts, reporting periods, factual correction requests. Verify public routes cannot access private ledger or invoices.

**M5 — Donor/project and reports:** Explicit donor grants, restricted funded-project dashboards, milestone proof, review bundle export, public-approved metric charts and notifications.

**M6 — AI and experimentation:** Add OCR candidate extraction with manual acceptance, source-anchored issue explanations and `AskJANVISHWAS` restricted to permitted sources. Test abstention and prompt-injection. Add robust statistics and optional Isolation Forest *only* after golden rule baseline and evaluation design exist.

**M7 — Hardening and delivery:** Validate roles, IDOR defenses, file upload safety, public/private fields, observability, backup restore, accessibility and data retention. Ship demo dataset + evaluation notebook + six-minute end-to-end demo.

## Exact output obligations

- Real source code, not pseudocode-only scaffolding.
- Clean repository with `apps/web`, `services/api`, `packages/analytics`, `packages/document_intelligence`, `datasets/synthetic`, `scripts`, `docs`, `infrastructure`.
- One Docker Compose setup suitable for Windows + Docker Desktop, and `.env.example` with placeholders only.
- Database migrations, seeded synthetic scenario, generated API docs and working fixture tests.
- Role-appropriate dashboards for public JANVISHWAS, NGO, authorized reviewer, donor and platform administrator.
- Privacy and evidence statuses clearly labelled in the UI; no unsupported 'government verified' or fraud badges.
- End-to-end testing and a checklist showing which features are complete, partial or future work. Never claim code or external integrations are working before tests pass.

## Mandatory final acceptance journey

Seed NGO → create grant/project → import 20+ synthetic expenses → upload a private invoice → generate duplicate-invoice and balance check findings → assigned reviewer opens exact source rows/calculation → requests clarification → NGO corrects version → reviewer records decision → generate review report → approved disclosure publishes JANVISHWAS public snapshot → citizen sees sourced aggregates and no private invoices → donor sees only assigned grant → unauthorized user is denied → assistant cites published fact or abstains. Run the corresponding automated tests and provide test output.

## First action to take

Inspect files and repository if present, identify current implemented pieces and missing acceptance criteria, then write a short staged implementation plan and begin **M0/M1** immediately. When uncertain, pick the simplest secure implementation that satisfies the provided contract, record assumptions and continue. Avoid broad questions that would block progress unnecessarily.
