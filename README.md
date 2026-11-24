# TrustSetu360 × JANVISHWAS

**An Explainable AI-Assisted NGO Accountability, Financial Transparency, Government Review and Public Information Platform**

> **Status:** Active development — Phase 1 of 14  
> **Stage:** Research prototype with production-ready security posture  
> **Stack:** Python FastAPI · PostgreSQL 16+ · React 18 TypeScript · MinIO

---

## Overview

TrustSetu360 connects NGO identity, funding, expenditure, projects and supporting evidence through secure digital workflows, explainable validation and accessible public transparency.

**JANVISHWAS** (Module 2 of NITI-SETU) is integrated as the public-facing NGO information and transparency module.

**Core workflow:** NGO onboarding → Evidence collection → Grant and expenditure recording → Financial validation → Explainable findings → Authorized review → Approved transparency publication.

---

## Project Documentation

| Document | Purpose |
|---|---|
| [`docs/PRD.md`](docs/PRD.md) | Product scope, roles, requirements and priorities |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Technology stack and component boundaries |
| [`docs/DATABASE.md`](docs/DATABASE.md) | Schema, transactions, RLS, migration constraints |
| [`docs/API.md`](docs/API.md) | Route, schema, error, auth and pagination contracts |
| [`docs/DESIGN.md`](docs/DESIGN.md) | Interface patterns and accessibility |
| [`docs/SECURITY.md`](docs/SECURITY.md) | Threat model and security requirements |
| [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) | Dependency-ordered delivery phases |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Unresolved and approved architectural decisions |
| [`AGENTS.md`](AGENTS.md) | Coding and change discipline rules |
| [`TASKS.md`](TASKS.md) | Task tracking register |
| [`CHANGELOG.md`](CHANGELOG.md) | Change history |
| [`TRACEABILITY_MATRIX.md`](TRACEABILITY_MATRIX.md) | PRD ↔ DB ↔ API ↔ UI mapping |
| [`RELEASE_READINESS.md`](RELEASE_READINESS.md) | MVP gate checklist |

---

## Prerequisites

- Docker Desktop (with Compose v2)
- Node.js 20+ and pnpm 9+
- Python 3.11+ (for local dev without Docker)
- Git

---

## Quick Start (Docker)

```bash
# 1. Clone
git clone <repo-url> trustsetu360
cd trustsetu360

# 2. Configure environment
cp .env.example .env
# Edit .env — change SESSION_SECRET and storage credentials

# 3. Start all services
make dev

# 4. Run database migrations
make migrate

# 5. Seed synthetic demo data
make seed

# 6. Open application
# API docs:  http://localhost:8000/api/v1/docs
# Frontend:  http://localhost:5173
# MinIO console: http://localhost:9001 (minioadmin / minioadmin)
```

---

## Available Commands

```bash
make dev          # Start Docker stack (API, DB, MinIO, frontend)
make migrate      # Run Alembic database migrations
make seed         # Load fictional demo data (dev only)
make test         # Run all tests (unit + integration + API contract)
make test-api     # Backend tests only
make test-web     # Frontend tests only
make lint         # Lint + type-check (ruff, mypy, eslint, tsc)
make build        # Production build
make clean        # Remove Docker volumes and build artifacts
```

---

## Project Structure

```
trustsetu360/
├── apps/web/           # React + TypeScript frontend
│   ├── src/
│   │   ├── app/        # Routes, providers and layouts
│   │   ├── pages/      # Public, NGO, Reviewer, Moderator, Admin pages
│   │   ├── features/   # Domain feature slices
│   │   ├── components/ # Shared design-system components
│   │   └── lib/        # API client, permissions, utilities
│   └── tests/
├── services/api/       # Python FastAPI backend (modular monolith)
│   ├── alembic/        # Database migrations
│   └── src/trustsetu/
│       ├── core/       # Config, security, permissions, database, audit
│       ├── modules/    # Domain modules (auth, organizations, grants…)
│       └── rules/      # Deterministic reconciliation rules
├── datasets/synthetic/ # Fictional demo data (clearly labelled)
├── scripts/            # Seed, verify, restore scripts
├── docs/               # All project documentation
└── AGENTS.md           # Coding-agent policy
```

---

## Security Notes

- **No secrets in Git.** Use `.env` (not committed).
- **Synthetic data only** until `docs/DECISIONS.md` D-12, D-17 and D-22 are resolved.
- **No government APIs** are integrated or required for MVP.
- **Backend is authoritative** for all authorization. Frontend role checks are usability-only.

---

## Development Principles

1. Backend is source of truth for permissions — never trust frontend role flags.
2. Financial amounts use `NUMERIC(18,2)` in DB and decimal strings in API — never floats.
3. Posted records are immutable — corrections create superseding entries.
4. Findings are review candidates — never fraud conclusions.
5. Public JANVISHWAS reads only approved published snapshots.
6. AI features (P1/P2) require explicit approval before implementation.

---

## Contributing

Read [`AGENTS.md`](AGENTS.md) in full before modifying any file. The per-task checklist in §14 applies to every change.

---

## License

TBD — pending project owner decision.
