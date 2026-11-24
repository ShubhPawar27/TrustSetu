# CHANGELOG.md — TrustSetu360 × JANVISHWAS

All notable changes to this project are documented here.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).  
Versions will follow SemVer once MVP is stable.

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
