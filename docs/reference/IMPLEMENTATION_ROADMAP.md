# Implementation Roadmap, Team Plan, Test Strategy and Demo Preparation

## 1. Product build strategy

Build a secure vertical slice covering **NGO onboarding → funding → expense import → deterministic findings → human reviewer decision → JANVISHWAS publication** before optional AI models. This gives meaningful user value and produces measurable research results.

## 2. Recommended first 10 weeks

| Week | Deliverable | Exit check | Suggested owner |
|---|---|---|---|
| 1 | Refined problem statement, roles, data dictionary, public/private policy, synthetic golden dataset | Team approves core flow and fixture cases | Product/research + all |
| 2 | Vite/React + FastAPI repo, PostgreSQL/MinIO Compose, CI, migration 001 | Fresh clone builds; test containers start | Backend + frontend |
| 3 | Login, organization/member/role scopes, review assignments | Multi-tenant negative tests pass | Backend/security |
| 4 | Grants, project budgets, funding receipts and expense entities | CRUD + Decimal calculations + tests | Backend + data |
| 5 | CSV import preview/commit, document upload/version checks | Seeded malformed rows rejected; private files only | Backend/data |
| 6 | Reconciliation and duplicate/period/missing-evidence rule engine | Golden deterministic tests pass | Data/AI |
| 7 | Reviewer case queue, evidence drilldown, clarification, decisions, audit | Complete case state machine works | Frontend + backend |
| 8 | JANVISHWAS searchable public profiles, charts and publication snapshot approvals | Public cannot access drafts or private rows | Frontend + backend |
| 9 | Donor scope, milestone snapshots, export, optionally OCR assist | Donor permission tests pass; report matches data | Team |
| 10 | Load/UX/privacy tests, fixture refinements, pitch, docs and demo recording | Reproducible clean setup and live six-minute demo | All |

## 3. 12-month expansion

| Phase | Work | Success evidence |
|---|---|---|
| M1–2 Discovery | User interviews, workflows, pilot consent, benchmark design | Explicit assumptions and consented data plan |
| M3–4 Foundation | Auth, tenant scopes, evidence storage, organization/project/grant schemas | Negative permission tests |
| M5–6 Review | Imports, deterministic checks, review case management | Source-linked findings and reproducible output |
| M7–8 JANVISHWAS | Approved public snapshots, provenance, financial charts, donor reports | No privacy leaks, comparable data definitions |
| M9–10 Intelligence | OCR, cited report drafting, anomaly baselines/optional Isolation Forest | Human comparison, false positive metrics |
| M11–12 Validation | Pilot data if available, task studies, performance/security tests and final report | Honest results and limitations |

## 4. Work division for four contributors

- **Member A — Product/research:** Stakeholder interviews, workflows, grant reporting terminology, source governance, public disclosure labels, acceptance tests, thesis and presentation.
- **Member B — Backend/security:** FastAPI auth, PostgreSQL, migrations, tenant and object-level access, private storage, audit, exports and deployment.
- **Member C — Frontend/product:** Accessible React workflows for NGO, JANVISHWAS public explorer, reviewer queue, donor charts and evidence drill-down.
- **Member D — Data/AI:** Import templates, pandas and Pydantic validation, deterministic rules, OCR and safe AI retrieval, optional anomaly experiments and repeatable metrics.

All members peer-review authorization, publication and explanation tests. Never make one developer the only person who understands privacy rules.

## 5. Evaluation plan

**Study questions:** Can reviewers identify a discrepancy faster? Can they reproduce arithmetic from the source records? Can citizens correctly distinguish an NGO disclosure from a checked external fact? Does the public summary avoid leaking sensitive details?

**Metrics:** seeded check precision/recall (clearly label synthetic), review time, calculation error rate, finding source-link coverage, false-positive volume, citation validity, missing-value interpretation, public/sensitive data leak tests, median/p95 backend response time under specified load, usability task completion and backup restore time.

**Baseline:** Manual spreadsheet/PDF search by the same participant group on randomized fixture cases. Compare assisted and unassisted tasks with careful order effects and clearly state sample size/uncertainty. Do not claim validated real-world fraud detection from synthetic results.

## 6. Golden demo dataset

Create one synthetic organization `Example Community Foundation`, two projects (`Clean Water`, `Community Education`), one grant (₹12 lakh award, ₹10 lakh receipts), 20+ ledger entries, 10 invoice PDFs (some generated and visibly marked DEMO), several planned/achieved milestones, two reporting years and one approved JANVISHWAS disclosure snapshot. Seed:
- a duplicate invoice reference,
- a date outside approved grant period,
- a category overspend,
- missing invoice attachment,
- a valid but unusually large one-off project purchase (should not be described as fraud),
- a prior version of a corrected ledger entry,
- a public-only disclosure period with unavailable values.

Document expected outputs and use them as unit/integration fixtures. Never place personal beneficiary information in the synthetic dataset.

## 7. MVP definition of done

1. `docker compose up --build` starts web, API, Postgres and private object storage with a documented seed script.
2. User can switch among demo NGO, assigned reviewer, donor and citizen roles with isolated data.
3. Source upload/import and reconciliation generates an understandable, non-defamatory finding.
4. Reviewer can request clarification, NGO can respond and reviewer can close with reason.
5. Public JANVISHWAS profile shows only approved fields, correct period, source/provenance and missing-value labels.
6. Reviewer report reproduces original source rows, rule versions and decisions.
7. Authorization, privacy, safety and core business-rule tests pass.
8. Optional AI and ML features do not block the core system if a provider is unavailable.
9. Readme, test instructions, API schemas and architecture decision records are current.

## 8. Pitch structure

1. **Problem:** Fragmented NGO records and inconsistent review/disclosure flow.
2. **Existing ecosystem:** Official registration/discovery and grant systems already exist; don't claim this is the first NGO portal.
3. **Solution:** JANVISHWAS makes approved disclosure easy to explore; TrustSetu360 connects each internal claim to grant/expense/evidence and reviewer history.
4. **Innovation:** ProofChain, GrantTrace, ExplainMyAlert and approved snapshot ledger.
5. **AI:** OCR and cited assistance reduce effort; optional anomalies triage only, with measured limitations.
6. **Demo:** show one real end-to-end synthetic case and visibility boundary.
7. **Evaluation:** source traceability, correct arithmetic, reviewer time, permissions and usability.
8. **Future:** consented NGO pilot and permitted integrations, not automatic full-government deployment.
