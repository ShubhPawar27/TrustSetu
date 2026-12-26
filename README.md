# TrustSetu360 × JANVISHWAS

**An Explainable AI-Assisted NGO Accountability, Financial Transparency, Government Review and Public Information Platform**

> **Status:** Phases 0–16 Complete (`v0.19.0-synthetic` — Controlled Synthetic & Integration Governance Baseline)  
> **Stage:** External Integrations & Governance Integrated (`244/244` Backend, `121/121` ML, `56/56` Vitest, `110` OpenAPI paths, `37` DB tables / `0017`); Live Govt Integrations & Production AI / Real NGO Pilot remain **`NO-GO`** pending `D-01`–`D-22` (`PRE_PILOT_BLOCKERS.md`, `PRODUCTION_AI_BLOCKERS.md`)  
> **Stack:** Python FastAPI · PostgreSQL 16+ · React 18 TypeScript · MinIO · CPU ONNX / MLOps (`ml/`)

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
| [`GRANTTRACE_RULE_CATALOG.md`](GRANTTRACE_RULE_CATALOG.md) | Deterministic reconciliation rule specifications (`RULE-01`–`RULE-06`) |
| [`GRANTTRACE_EVALUATION_REPORT.md`](GRANTTRACE_EVALUATION_REPORT.md) | Phase 10 golden math, rule verification & performance benchmark results |
| [`PHASE_10_COMPLETION_REPORT.md`](PHASE_10_COMPLETION_REPORT.md) | Phase 10 GrantTrace completion & verification evidence |
| [`PHASE_11_COMPLETION_REPORT.md`](PHASE_11_COMPLETION_REPORT.md) | Phase 11 Reviewer Cases & Clarification completion evidence |
| [`REVIEW_WORKFLOW.md`](REVIEW_WORKFLOW.md) | Reviewer & NGO clarification lifecycle and isolation rules |
| [`REVIEW_STATE_TRANSITION_MATRIX.md`](REVIEW_STATE_TRANSITION_MATRIX.md) | Authoritative review case state-transition & error contract |
| [`PHASE_12_COMPLETION_REPORT.md`](PHASE_12_COMPLETION_REPORT.md) | Phase 12 Controlled Disclosure & Moderation completion evidence |
| [`DISCLOSURE_WORKFLOW.md`](DISCLOSURE_WORKFLOW.md) | Controlled disclosure lifecycle, preview parity & governance boundaries |
| [`PUBLIC_FIELD_ALLOWLIST.md`](PUBLIC_FIELD_ALLOWLIST.md) | Deny-by-default public field allowlist, PII scanner & SSRF rules (`D-07`) |
| [`PUBLICATION_STATE_TRANSITION_MATRIX.md`](PUBLICATION_STATE_TRANSITION_MATRIX.md) | Publication snapshot state transitions, DB triggers & error contracts |
| [`PUBLICATION_PRIVACY_ASSESSMENT.md`](PUBLICATION_PRIVACY_ASSESSMENT.md) | Phase 12 privacy threat model, mitigations & open pre-pilot gates |
| [`PHASE_13_COMPLETION_REPORT.md`](PHASE_13_COMPLETION_REPORT.md) | Phase 13 JANVISHWAS Public Portal completion & verification evidence |
| [`JANVISHWAS_PUBLIC_API_GUIDE.md`](JANVISHWAS_PUBLIC_API_GUIDE.md) | Public `/api/v1/public/ngos*` contract, headers & caching semantics |
| [`JANVISHWAS_PUBLIC_USER_GUIDE.md`](JANVISHWAS_PUBLIC_USER_GUIDE.md) | Public discovery, transparency profile & accessibility guide |
| [`PUBLIC_PORTAL_SECURITY_REPORT.md`](PUBLIC_PORTAL_SECURITY_REPORT.md) | Public portal RLS, `janvishwas_public` DB role, allowlist & rate-limit audit |
| [`ACCESSIBILITY_REPORT.md`](ACCESSIBILITY_REPORT.md) | All-6-workspace landmark, keyboard, chart table & responsive audit (`320–1440px`) |
| [`PUBLIC_PORTAL_PERFORMANCE_REPORT.md`](PUBLIC_PORTAL_PERFORMANCE_REPORT.md) | `0010` partial/trigram indexes & uncached benchmark measurements (<500ms budget) |
| [`PHASE_14_COMPLETION_REPORT.md`](PHASE_14_COMPLETION_REPORT.md) | Phase 14 stabilization evidence & 4 release readiness decisions (`v0.11.0`) |
| [`CLEAN_INSTALLATION_GUIDE.md`](CLEAN_INSTALLATION_GUIDE.md) | Reproducible clean DB setup & `verify_clean_install.py` drill |
| [`BACKUP_RESTORE_REPORT.md`](BACKUP_RESTORE_REPORT.md) | Coordinated PostgreSQL + MinIO backup/restore verification report |
| [`DISASTER_RECOVERY_RUNBOOK.md`](DISASTER_RECOVERY_RUNBOOK.md) | Operational backup, isolated drill & recovery runbook |
| [`SECURITY_ASSESSMENT.md`](SECURITY_ASSESSMENT.md) | Security verification, `npm audit` findings & unrun scanner transparency |
| [`PRE_PILOT_BLOCKERS.md`](PRE_PILOT_BLOCKERS.md) | Mandatory technical & governance blockers before real pilot launch |
| [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md) | P0 boundaries, dev single-worker limits & deferred non-blocking findings |
| [`AI_READINESS_REPORT.md`](AI_READINESS_REPORT.md) | Zero-AI P0 baseline & Phase 15 readiness assessment |
| [`PHASE_15_2_COMPLETION_REPORT.md`](PHASE_15_2_COMPLETION_REPORT.md) | Phase 15.2 ProofExtract synthetic baseline completion & verification |
| [`PROOFEXTRACT_EVALUATION_REPORT.md`](PROOFEXTRACT_EVALUATION_REPORT.md) | RapidOCR CPU & native PDF benchmarks (`Experiments A–E`, synthetic only) |
| [`PROOFEXTRACT_MODEL_CARD.md`](PROOFEXTRACT_MODEL_CARD.md) | ProofExtract model versions, licenses, SHA-256 weights & known limits |
| [`PROOFEXTRACT_SECURITY_REPORT.md`](PROOFEXTRACT_SECURITY_REPORT.md) | Governance gates (`D-17`/`D-18`), stripped-env worker isolation & RLS |
| [`PROOFEXTRACT_API_GUIDE.md`](PROOFEXTRACT_API_GUIDE.md) | Gated ProofExtract endpoints & human-confirmed draft contract |
| [`PROOFEXTRACT_USER_GUIDE.md`](PROOFEXTRACT_USER_GUIDE.md) | NGO Finance UI guide for document extraction review & draft prefill |
| [`PHASE_15_3_COMPLETION_REPORT.md`](PHASE_15_3_COMPLETION_REPORT.md) | Phase 15.3 ExplainMyAlert deterministic grounding & integration report |
| [`EXPLAINMYALERT_EVALUATION_REPORT.md`](EXPLAINMYALERT_EVALUATION_REPORT.md) | ExplainMyAlert V2 (`140`-case) & adversarial fallback benchmarks |
| [`EXPLAINMYALERT_GROUNDING_REPORT.md`](EXPLAINMYALERT_GROUNDING_REPORT.md) | Numerical, citation, date & anti-accusation grounding controls |
| [`EXPLAINMYALERT_SECURITY_REPORT.md`](EXPLAINMYALERT_SECURITY_REPORT.md) | Finding/grant scope, `0012` RLS/REVOKE, & `D-19` LLM gate audit |
| [`EXPLAINMYALERT_API_GUIDE.md`](EXPLAINMYALERT_API_GUIDE.md) | ExplainMyAlert `/explanation*` & `/inputs/explain-validation` APIs |
| [`EXPLAINMYALERT_USER_GUIDE.md`](EXPLAINMYALERT_USER_GUIDE.md) | NGO & Reviewer guide for grounded explanations & clarification assist |
| [`PHASE_15_7_COMPLETION_REPORT.md`](PHASE_15_7_COMPLETION_REPORT.md) | Phase 15.7 Full-Stack AI Integration, P1 Milestones/Exports & System Verification |
| [`FULL_AI_INTEGRATION_REPORT.md`](FULL_AI_INTEGRATION_REPORT.md) | End-to-end integration boundaries across ProofExtract, ExplainMyAlert, AskJANVISHWAS & AnomalyLab |
| [`AI_CAPABILITY_MATRIX.md`](AI_CAPABILITY_MATRIX.md) | 10-capability fail-closed policy matrix (`policy.py`) |
| [`PRODUCTION_AI_BLOCKERS.md`](PRODUCTION_AI_BLOCKERS.md) | Open governance/legal/infrastructure blockers (`D-17`–`D-22`, `PRD §25 D-05`) |
| [`EXTERNAL_INTEGRATION_READINESS.md`](EXTERNAL_INTEGRATION_READINESS.md) | External services, ClamAV, SMTP, LLM, DB & MinIO readiness |
| [`PHASE_16_COMPLETION_REPORT.md`](PHASE_16_COMPLETION_REPORT.md) | Phase 16 Government & Third-Party API Integration completion & verification report |
| [`GOVERNMENT_API_DISCOVERY_REPORT.md`](GOVERNMENT_API_DISCOVERY_REPORT.md) | Verified `.gov.in` / `.nic.in` portal discovery & `NO_PUBLIC_API`/`ACCESS_PENDING` taxonomy |
| [`INTEGRATION_ARCHITECTURE.md`](INTEGRATION_ARCHITECTURE.md) | Policy-gated integration adapters, SSRF guard, circuit breakers & outbox architecture |
| [`INTEGRATION_E2E_VERIFICATION_REPORT.md`](INTEGRATION_E2E_VERIFICATION_REPORT.md) | Phase 16 backend synthetic HTTP, headless Edge CDP, clean-install (`0017`) & DR verification |
| [`INTEGRATION_LOAD_TEST_REPORT.md`](INTEGRATION_LOAD_TEST_REPORT.md) | Phase 16 bounded HTTP + policy + GrantTrace comparison synthetic benchmark |
| [`PHASE_17_READINESS.md`](PHASE_17_READINESS.md) | Phase 17 production hardening & onboarding readiness handoff (`D-16` / `D-17`–`D-22` gated) |

---

## Prerequisites

- Docker Desktop (with Compose v2)
- Node.js 20+ and npm (`apps/web/package-lock.json`)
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
6. AI features (P1/P2) require explicit approval before production activation:
   - Phase 15.2 (`ProofExtract`), Phase 15.3 (`ExplainMyAlert`), and Phase 15.4 (`AskJANVISHWAS` at `/ask` & `/api/v1/public/ngos/{org_id}/questions`) are implemented with fail-closed deterministic baselines and strict governance flags (`D-17`–`D-20` pending; live LLM `DisabledProvider` by default). Phase 15.5 (`AnomalyLab`) has not started.

---

## Contributing

Read [`AGENTS.md`](AGENTS.md) in full before modifying any file. The per-task checklist in §14 applies to every change.

---

## License

TBD — pending project owner decision.
"# TrustSetu" 
