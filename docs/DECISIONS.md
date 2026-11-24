# DECISIONS.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Decision register, not approval · **Date:** 23 November 2026

This is the single working register for unresolved decisions identified in `PRD.md`, earlier database/API/AI proposals and project planning. A proposed default is not equivalent to a Product Owner approval. When an item is approved, update the relevant source-of-truth document and record the approver/date here.

## 1. Approved scope boundaries

| ID | Decision | Status | Authority |
|---|---|---|---|
| S-01 | TrustSetu360 is core product; integrate JANVISHWAS (NITI-SETU Module 2) only | Confirmed by user | PRD |
| S-02 | No NYAYASETU or statutory legal feature | Confirmed by user | PRD |
| S-03 | P0 financial calculations/rules are deterministic, not ML | Required by PRD | PRD |
| S-04 | No NGO fraud/trustworthiness score | Required by PRD | PRD |
| S-05 | JANVISHWAS publishes approved, source-backed snapshots only | Required by PRD | PRD |
| S-06 | No government API is required for MVP | Required by PRD | PRD |
| S-07 | AI features belong to P1/P2, never block P0 | Required by PRD | PRD |

## 2. Decisions requiring approval

| ID | Topic | Proposed default | Implication | Status |
|---|---|---|---|---|
| D-01 | Actual repository/architecture | Inspect repository; approve modular monolith | Code layout, hosting, stack | Pending |
| D-02 | React/FastAPI/PostgreSQL | Use PRD-recommended stack if repository permits | Dependencies and migrations | Pending |
| D-03 | Authentication provider | Cookie session or approved managed identity | DB fields, session revocation, CSRF | Pending |
| D-04 | Account/NGO provisioning | Platform admin provisions first NGO admin | Onboarding API/ownership | Pending |
| D-05 | Reviewer assignment authority | Explicit authorized admin; scopes org/grant/project | Data access/legal authority | Pending |
| D-06 | Publication moderator | Dedicated platform role | Public release governance | Pending |
| D-07 | Disclosure eligibility | Aggregate funding/projects only, per-field source labels | Private/public separation | Pending |
| D-08 | Document store/provider | Private object storage | Cost, upload/download security | Pending |
| D-09 | File limits/malware scanning | Select after infrastructure review | Upload contract and operations | Pending |
| D-10 | Financial treatment of posted corrections | Immutable originals, superseding entries | Ledger integrity and reconciliation | Pending |
| D-11 | Amount/currency | INR, NUMERIC(18,2), decimal JSON string | Single-currency MVP | Pending |
| D-12 | Retention/deletion policy | No real personal data before policy approved | Privacy/compliance | Pending |
| D-13 | Backup policy | Daily pilot backup, restore exercise | Operational assurance | Pending |
| D-14 | RPO/RTO | Provisional 24h / 4h for controlled pilot | Hosting requirements | Pending |
| D-15 | Rate limits | API.md provisional settings | Abuse mitigation | Pending |
| D-16 | Localization | English MVP | Content/typography | Pending |
| D-17 | Real data access | Synthetic first; consented lawful pilot later | Dataset/privacy gates | Pending |
| D-18 | P1 OCR/provider | Native PDF parser; optional pretrained OCR | Compute/privacy/inference | Pending |
| D-19 | P1 LLM provider | No hosted provider until security/cost review | External processing | Pending |
| D-20 | Public Q&A | Structured published-snapshot retrieval before LLM | Truthfulness/security | Pending |
| D-21 | P2 anomaly experiments | Robust-statistical baseline before Isolation Forest | Evaluation validity | Pending |
| D-22 | Hosting/deployment | Docker Compose local; selected approved pilot host | TLS, networking, backup | Pending |

## 3. Recorded document gaps

- The original `ARCHITECTURE.md` was not available in the uploaded project context. The file packaged here is an **explicitly proposed draft**.
- `DESIGN.md`, `DATABASE.md`, `API.md`, `AGENTS.md` and `IMPLEMENTATION_PLAN.md` were previously drafted conversationally and materialized into new Markdown files for this package; verify these against the repository before implementation.
- The source `FEATURE.md` is copied from the available prior project-kit `feature.md`, a supporting project document, not an override of `PRD.md`.
- The six AI files are pre-existing planning drafts and do not represent trained, tested or deployed models.

## 4. Decision record template

For each final decision, record: **ID, choice, rationale, alternatives considered, impact, approver, approval date, affected documents, migration/backward-compatibility notes**.

A decision that affects privacy, legal authority, public disclosure, financial semantics, external processing or security cannot be silently finalized by a coding agent.

## 5. Implementation gate

Before production or real-data pilot: resolve D-01 to D-15, D-17 and D-22, document actual tests and run a restore exercise. Defer D-18 to D-21 until the P1/P2 release gates.
