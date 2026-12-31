# TrustSetu360 × JANVISHWAS — Markdown Documentation Index

**Bundle prepared:** 23 November 2026

This folder contains **18 project Markdown documents** plus this index, and eight original supporting project-kit Markdown documents under `reference/`. The bundle is documentation-only; it does not contain application source code, trained models or evidence of a production deployment.

## 1. Primary project documents

| File | Purpose | Provenance / authority |
|---|---|---|
| `PRD.md` | Product scope, roles, journeys and acceptance tests | Copied unchanged from user-provided uploaded PRD; product source of truth |
| `FEATURE.md` | Prior project-kit feature scope | Copied from the original `feature.md`; supporting source, subordinate to PRD |
| `DESIGN.md` | Design tokens, screens, components, usability and accessibility | Newly materialized draft based on earlier conversation |
| `ARCHITECTURE.md` | Proposed stack, boundaries, data flows, deployments | **New proposal, not the missing approved original** |
| `DATABASE.md` | 23-table schema, relationships, constraints, RLS, seeds and recovery | Newly materialized draft based on earlier conversation |
| `API.md` | P0 endpoint contracts, auth, errors, pagination, secrets and failure behavior | Newly materialized draft based on earlier conversation |
| `AGENTS.md` | Coding-agent engineering, security, testing and Git rules | Newly materialized draft based on earlier conversation |
| `IMPLEMENTATION_PLAN.md` | 16 dependency-ordered phases with tasks and gates | Newly materialized draft based on earlier conversation |

## 2. AI/ML planning documents

| File | Purpose | Status |
|---|---|---|
| `AI_ML_ARCHITECTURE.md` | P1/P2 AI architecture and data/security boundaries | Existing proposed draft; copied unchanged |
| `MODEL.md` | Baselines, recommended models and evaluation | Existing proposed draft; copied unchanged |
| `DATA_PIPELINE.md` | Data quality, preprocessing, leakage and datasets | Existing proposed draft; copied unchanged |
| `AI_API.md` | P1 AI API extensions and safe retrieval | Existing proposed draft; copied unchanged |
| `MLOPS.md` | Model versioning, monitoring, rollback and release gates | Existing proposed draft; copied unchanged |
| `AI_IMPLEMENTATION_PLAN.md` | AI development phases after the MVP gate | Existing proposed draft; copied unchanged |

## 3. Additional readiness documents

| File | Purpose | Status |
|---|---|---|
| `TEST_PLAN.md` | Functional, financial, security, API, accessibility and recovery tests | New proposed draft |
| `DEPLOYMENT.md` | Environment, local setup, release, backup and recovery | New proposed draft |
| `SECURITY.md` | Tenant isolation, evidence privacy, threat scenarios and release checks | New proposed draft |
| `DECISIONS.md` | Approved scope, unresolved architecture and operational choices | New register; proposal does not imply approval |

## 4. Supporting originals

The `reference/` folder preserves eight earlier JANVISHWAS project-kit files: `ANTIGRAVITY_MASTER_PROMPT.md`, `AI_ML_DESIGN.md`, `DATA_MODEL_AND_APIS.md`, `IMPLEMENTATION_ROADMAP.md`, `MASTER_PROJECT_BLUEPRINT.md`, `PROJECT_STRUCTURE.md`, `ROLE_WORKFLOWS.md`, and `SECURITY_AND_GOVERNANCE.md`.

They are supplementary references, **not alternative authorities** if they conflict with the final approved PRD and architecture.

## 5. Read order for implementation

1. `PRD.md` — Scope and product behavior.
2. `DECISIONS.md` — Confirm unresolved architecture, security and privacy decisions.
3. `ARCHITECTURE.md` — **First replace/approve the proposed draft using the real repository architecture.**
4. `DATABASE.md` and `API.md` — Contracts.
5. `DESIGN.md` — UI/UX system.
6. `AGENTS.md` — Coding conduct.
7. `IMPLEMENTATION_PLAN.md` and `TEST_PLAN.md` — Work order and quality gates.
8. `DEPLOYMENT.md` and `SECURITY.md` — Operations and safety.
9. AI documents — Only after P0 and feature-specific approvals.

## 6. Critical notes

- **No actual `ARCHITECTURE.md` was available** for inspection. The bundled document is a clearly marked proposal and must not be assumed to describe a pre-existing approved architecture.
- Several main documents were originally drafted in the conversation but **not present as files**; the versions here are freshly authored Markdown renderings aligned to those drafts, not byte-for-byte transcripts of the previous responses.
- The six AI files were already present as files and were copied unchanged. References in those documents to missing draft files describe the state when they were first authored.
- The original `PRD.md` and project-kit `feature.md` are copied without editing; the feature kit may include broader ideas that are out of P0 scope.
- No real NGO data, model-training results, model scores, production security audit or deployment evidence is claimed.
- Resolve decisions in `DECISIONS.md`, inspect actual Git repository and run tests before implementation/release.
- For Phase 16 External Government & Third-Party Integration documentation (`GOVERNMENT_API_DISCOVERY_REPORT.md`, `INTEGRATION_ARCHITECTURE.md`, `PHASE_16_COMPLETION_REPORT.md`, `PHASE_17_READINESS.md`, etc.), see the root documentation table in [`../README.md`](../README.md).
