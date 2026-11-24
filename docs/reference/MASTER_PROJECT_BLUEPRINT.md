# TRUSTSETU360 × JANVISHWAS
## Complete Master Project Blueprint — Product, Architecture, AI, Features, Security and Research

**Final project title:** **TrustSetu360: An Explainable AI-Assisted NGO Accountability, Financial Transparency, Government Review and Public Information Platform**  
**Project type:** Indian final-year / research and hackathon-ready multi-role web application  
**Team assumption:** Four students; open-source-first budget; expandable 12-month roadmap  
**Status:** Recommended design / implementation specification, not an implemented government service

> **NON-NEGOTIABLE MERGER RULE:** Import **only NITI-SETU Module 2 — JANVISHWAS**. The excluded Module 1 must not appear in system features, routes, roles, schema, UI or prompts. JANVISHWAS supplies NGO discovery, structured profiles, publicly available NGO funding/expenditure/project/compliance information, source provenance and transparency indicators. The **TrustSetu360** core supplies private NGO workspaces, grant and project operations, financial reconciliation, evidence handling, explainable review cases and authorized reviewer workflows. Do not build duplicate NGO directories, duplicate users, or duplicate organization tables.

> **Authority boundary:** No government partnership, live regulatory integration, official certificate verification, donation processing, legal determination, real-time bank access, guaranteed fraud detection or certified NGO rating is assumed. Every assertion is described according to its evidence and date. Government-like reviewer accounts are **authorized pilot roles**, not statutory government powers.

---

## 1. Executive summary

TrustSetu360 × JANVISHWAS is a unified evidence-linked platform that helps NGOs organize registration/compliance information, grants, budgets, income, expenditures, invoices, project activities and progress reports; enables authorized institutional or government reviewers to check those records through auditable workflows; and makes **approved, source-labelled NGO transparency information** comprehensible to citizens and donors. The product includes explainable validation rules, optional anomaly-prioritization experiments and grounded AI document/search support.

**Core idea:** **Evidence in → validated records → funding-to-spending reconciliation → explainable review case → reviewed outcome → selectively published transparency profile.**

**Research hypothesis:** An integrated, evidence-linked workflow may improve traceability, consistency and review effort compared with disconnected spreadsheets, PDFs and manual follow-up. The hypothesis must be measured, not assumed.

**Most defensible differentiator:** JANVISHWAS makes *what an NGO has disclosed* discoverable; TrustSetu360 makes *how a selected disclosure is supported and reviewed* traceable. The application shows the relationship among profile claim, source, reporting period, grant, transaction, document, project outcome and human decision.

### 1.1 Source-derived scope vs newly proposed features

| Area | Taken from attached project documents | Newly recommended engineering extension |
|---|---|---|
| JANVISHWAS | NGO search, profiles, sectors, reported funding/expenditure, projects, applicable FCRA information, compliance-information availability, source/status/date, transparency indicators | Publication approvals, public snapshot versions, data correction channel, disclosure comparison by reporting period |
| TrustSetu360 | NGO organization workspace, evidence, grants/projects, transaction reconciliation, rule checks, anomaly experiment, review cases, auditors, donors, permissions, audit trail | Explicit public/private fact boundary, unified evidence graph, data quality meter, reconciliation replay, grant-specific public transparency card |
| AI | OCR, data extraction, explainability, anomaly evaluation, citations to evidence | Source-restricted 'Ask JANVISHWAS', controlled report draft, multilingual UI/explanation with review, ambiguity detection, document conflict helper |

### 1.2 Core success demonstration

1. NGO signs in, creates organization and one project with an authorized funding award.
2. NGO imports approved CSV expenses and uploads invoice PDFs as private evidence.
3. Backend validates file schema, identifies an exact duplicate invoice reference and calculates an allocation-to-expense variance using versioned rules.
4. A reviewer opens the case, sees specific numbers, imported rows, document provenance and calculation; asks for clarification.
5. NGO submits correction plus a revised document. Reviewer closes with a reason; all versions and decisions remain auditable.
6. Authorized organization staff approve selected **aggregate, non-sensitive fields** for public release.
7. Citizen searches JANVISHWAS, sees NGO profile, funding/expenditure trend, projects, source date and disclosure limitations—not private ledger or unresolved accusations.
8. Donor views only funded projects and records specifically shared with that donor.
9. AI assistant answers a question about the reviewed project or public snapshot with citations to permitted stored records, or abstains if source material is insufficient.

---

## 2. Problem statement and product principles

**Problem:** NGO identity, relevant compliance evidence, project budgets, grant allocations, expense records, invoices and outcomes may be distributed across formats and organizational boundaries. Public visibility often concerns aggregate disclosures, while funders and authorized reviewers need detailed source-linked evidence. A single platform should bring these activities together without conflating self-submitted information with independently verified facts.

**Product principles:**
- **One organizational record**, with internal restricted workspace and derived/public-approved view.
- **Evidence before AI:** exact source, record ID, time and data quality visible before optional model output.
- **Roles are permissions, not labels:** organization and project grants enforced in backend queries.
- **No NGO guilt scores:** use disclosure coverage indicators and review status; anomalies mean 'check this item', not fraud.
- **Human decision control:** all adverse conclusions, disclosures and compliance attestations require authorized human action.
- **Source freshness:** record captured-on, verified-on, reporting period and source access conditions.
- **Accessible India-first UX:** responsive, lightweight interface; English first, Hindi and Marathi after terminology testing.
- **Build real vertical slices:** one working flow is more valuable than many unfinished dashboards.

### Out of scope for MVP
Unrestricted scraping of government portals; unauthorized DARPAN/FCRA APIs; direct bank or payment integration; statutory approvals; automated donation disbursement; public allegation feeds; blanket NGO trust/fraud ratings; personal data about beneficiaries; blockchain; microservices or nationwide AI forecasting; generic legal research or legislative monitoring.

---

## 3. Product modules and responsibilities

### M1 — Shared platform foundation [P0]
Registration/login, MFA option, role assignments, organization onboarding, tenant isolation, identity checks, organization/project membership, terms/consent, notification preferences, privacy controls, language setting, role navigation, audit and operations monitoring. Public browsing is available without login for approved disclosures.

### M2 — NGO workspace [TrustSetu360; P0]
NGO profile, DARPAN ID field (self-entered until checked), legal name, registration type, geographic area, sectors, office/contact info, organization reporting periods, documents, governance-related disclosures, projects, grant recipients, staff permissions, filing evidence and review requests. A document uploaded by an NGO is tagged `submitted`, **not** `government_verified`.

### M3 — Grants, finance and budgets [TrustSetu360; P0]
Grant/funder registry, funding source category, signed award amount, receipt date, financial period, restricted-purpose budget, project allocations, revised budget approvals, transaction-level expense imports, invoice links, categories, reversals/refunds, currency, reporting snapshots, allocation/balance reconciliations and exceptions. Support Indian domestic and foreign sources as distinct fields; only show FCRA requirements/records when actually applicable and supported.

### M4 — JANVISHWAS public transparency [NITI-SETU Module 2; P0]
Search NGOs by name, state, district, sector and public identifiers; structured NGO overview; disclosure summary; published reported funding by financial year and type, published expenditure by category, reported projects/sectors and geographic coverage; available compliance/FCRA references where relevant; transparency indicators for coverage and freshness; data provenance, reporting period, checked date and verification labels. Any hidden or unavailable value reads 'not disclosed / not assessed / not currently available'—never zero unless documented as zero.

### M5 — Evidence and document intelligence [P0 core; AI P1]
Secure private upload, malware screening policy, MIME/magic-byte enforcement, content limits, checksum SHA-256, object-store key, source URL/manual snapshot metadata, evidence category, file version, OCR and extraction job, low-confidence field review, duplicate-byte detection, same-reference candidates and authorized preview. Private files never become publicly available solely because they were uploaded.

### M6 — Financial checks and Explainable Review [P0]
Golden rules: duplicate exact invoice ID within scoped entity/period, same expense ID, amount mismatch, invalid balance, out-of-project expense date, missing evidence against a configured grant threshold, overspend, unexplained FX or currency conversion, unsupported negative amount and invalid ledger linkage. For each exception store rule ID/version, input row IDs, formula, observed/expected values, threshold, reason, creation time, related evidence and case status. Never infer wrongdoing from anomalies.

### M7 — Government/institutional review workspace [P0]
Authorized reviewer inbox, organization and project assignment, review package, documentary checklist, grant utilization overview, case triage, requests for information, NGO responses, decision reason, escalation to human supervisor, report export, audit replay and dashboards within assigned jurisdiction. A normal registered 'government' username must not automatically provide cross-organization data access.

### M8 — Donor and CSR oversight [P1]
Donor-to-grant permissions; authorized project budgets, milestone updates, activity reports and reporting schedules; requests for clarification; consented download of grant utilization evidence; aggregate outcome charts; source-linked export. Avoid claims of bank-level real-time traceability without such integration.

### M9 — Project outcomes and field evidence [P1]
Project goal, approved budget, target geography, planned outputs, reporting cycles, milestone proof, measured outputs, verification method, data-collection date, attachments and reviewer notes. Separate 'NGO-reported output', 'reviewed proof' and 'independently validated outcome'. Do not equate invoices or photos with social impact.

### M10 — AI assistance and document processing [P1]
**ProofExtract**: OCR + field extraction with human correction. **ReconcileAssist**: explains deterministic arithmetic. **AskJANVISHWAS**: queries only public-approved disclosures for guests and permission-scoped project records for authenticated roles. **NarrativeDraft**: generates a draft from known reporting-period metrics, with linked sources and human approval before publishing. **IssueExplain**: clear reason for each review flag. **DisclosureGap**: reports missing data coverage without implying dishonesty. Optional **AnomalyLab** isolation-forest and robust statistics only after baseline data tests.

### M11 — Disclosure and publication workflow [P0]
NGO selects data for public release; authorized publisher approves; sensitive fields redacted; versioned `public_snapshot` generated; independent claims show reviewer/verification status; public website reads **only** publication tables or read-safe projections. Citizens can submit a correction request with supporting URL and moderation. Updates never silently erase historical snapshots.

### M12 — Ops, notifications and exports [P1]
Submission requests, configurable filing reminders, project milestone due dates, discrepancy status, report-ready alerts, admin configuration, export jobs, CSV/PDF, system job monitoring and rollback/retry guidance. Reminders are based on locally configured requirements and reviewed evidence, not automatic interpretations of statutory obligations.

---

## 4. Stakeholder roles, permissions, major navigation

| User | Allowed jobs | Cannot do |
|---|---|---|
| Public citizen (guest) | Public NGO search, source-labelled profile, approved funding and project reports, feedback | View individual private invoices, full ledgers, private reviewer cases |
| NGO owner/admin | Manage own organization, invite staff, approve release, submit records, respond to cases | Edit reviewer judgments; read other NGO records |
| NGO finance manager | Enter grants/budgets/imports, attach invoices, request correction | Publish disclosures without approval; change review decisions |
| NGO program manager | Project milestone updates, attach proof, read assigned budget summary | Browse unrelated donor evidence |
| Donor/CSR officer | View permission-granted funded projects and donor reports | Cross-organization private data by default |
| Assigned government/institutional reviewer | Read assigned scopes, investigate findings, request clarification, approve/reject evidence | Unassigned NGO documents; issue statutory sanctions through this app |
| Independent auditor | Review specified case package and export assigned evidence | Unlimited cross-tenant access |
| Platform admin | Configure sources, users, logs, jobs and technical operations | Automatically bypass private document permissions or alter financial decisions |
| Publication moderator | Approve public snapshots and factual correction handling within scope | Modify canonical private transaction entries |
| Data/source steward | Check JANVISHWAS source metadata, archive and provenance | Certify an NGO based on a portal screenshot alone |

**Recommended UI navigation:** `Public: Explore NGOs / Transparency / Projects / About Data / Feedback`; `NGO: Overview / Profile / Grants / Transactions / Evidence / Projects / My Reviews / Disclosures`; `Reviewer: Queue / Assignments / Cases / Evidence / Reports`; `Donor: Funded Projects / Disclosures / Milestones / Exports`; `Admin: Organizations / Roles / Sources / Rules / Imports / Audit / Jobs`.

---

## 5. Cross-module innovations — highest differentiation

1. **ProofChain (P0):** Grant → project allocation → ledger transaction → invoice/version → review flag → reviewer resolution → published aggregate (where approved). Every link is permission aware, replayable and supported by IDs, dates and versions.
2. **JANVISHWAS Disclosure Ledger (P0/P1):** Versioned public transparency snapshot, exactly stating the source, reporting period, publication approver, status and freshness. Public values are derived from approved source records—not copied from draft ledger rows.
3. **GrantTrace (P0):** Budget/receipt/expenditure balance reconciliation. Handle grant amendments, period scope, refunds and foreign currency carefully.
4. **ExplainMyAlert (P0):** Every finding describes formula, triggering rows, threshold, missing evidence, unknowns and next reviewer step. Use rules for definite arithmetic errors, models only for unusual patterns.
5. **DocumentProof (P1):** OCR field proposal + reviewer validation + conflict detection among invoices/imports/organization records. Hash detects duplicate bytes, not forged legal authenticity.
6. **ProjectProof (P1):** Evidence linked to project milestones and output metrics with distinct submitted/reviewed/verified statuses. Prevent inflated outcomes being treated as proven.
7. **DisclosureGap (P0/P1):** Transparency *coverage* index consisting of document availability, data completeness, source freshness and project disclosure. No overall trust score; missing values are not accusations.
8. **AskJANVISHWAS (P1):** Public and restricted AI Q&A with citations to the permitted data only, strict project/tenant boundaries, prompt-injection resistance and abstention.
9. **ReviewBundle (P1):** Portable period-scoped report: identifiers, input hashes, relevant rows, calculations, rule versions, reviewer decisions, caveats and redacted evidence pointers.
10. **SchemeChecklist (P2):** Grant-condition checklist configured and reviewed by the relevant funder/institution; no general legal-advice engine. Connect each requirement to a named grant clause and evidence item.
11. **SourceFreshness Monitor (P1):** Show when a public source was checked, whether a newer manual/approved snapshot exists, and what differs.
12. **CitizenCorrection (P1):** Private moderated request to correct a public fact; no public unverified accusations.

### Explicitly rejected gimmicks
Do not add blockchain, facial recognition of beneficiaries, automated donor blacklists, unsupported 'government verified' badges, live donation/UPI flows, or a predictive 'fraud probability' just for presentation value. Any of these needs a separate validated business, ethics and data basis.

---

## 6. System architecture

**Deployment strategy:** modular monolith with background workers. Independent packages inside one backend and one deployable API simplify permissions and testing for a four-person team.

```mermaid
flowchart TD
    A[React + TypeScript Web UI] --> B[FastAPI / Auth / Permission Guard]
    B --> C[NGO and Finance Domain]
    B --> D[Review and Evidence Domain]
    B --> E[JANVISHWAS Public Read Model]
    B --> F[Scoped AI Assistant]
    C --> G[(PostgreSQL)]
    D --> G
    E --> H[(Approved Public Snapshots)]
    F --> I[Permission-filtered Retrieval]
    I --> G
    B --> J[Background Job Queue]
    J --> K[Import / OCR / Checks / Reports]
    K --> G
    D --> L[Private S3-Compatible Object Store]
    K --> L
```

**Trust boundary:** frontend never talks to database/object store directly. Public search queries approved immutable publication records, not raw transaction tables. Scoped RAG retrieval filters by tenant, grant, document-publication status and user permission *before* any content is passed to an AI model.

**Core software:** React/TypeScript, Vite, Tailwind CSS, React Query, React Router, TanStack Table, Recharts; Python FastAPI, SQLAlchemy 2, Alembic, Pydantic, PostgreSQL, Redis + RQ/Celery (after needed), MinIO/S3; PyMuPDF/pdfplumber, optional Tesseract; pandas, NumPy, scikit-learn; pytest, Playwright, Ruff, mypy, Docker Compose, CI. Add pgvector only if access-controlled semantic retrieval justifies it. Use explicit interfaces so models/providers can be swapped.

### Layer separation
- **API layer**: validates payloads, checks sessions and permissions, responds with structured errors.
- **Domain layer**: organizations, grants, finance, projects, JANVISHWAS publication, review state machine.
- **Service layer**: OCR, rules, reconciliation, anomaly experiments, assistant retrieval, reporting and notifications.
- **Persistence layer**: ORM/repositories, tenant boundaries, object metadata, immutable snapshots and audit events.
- **Background workers**: imports/exports and expensive processing; idempotency and retry protection.

---

## 7. Data design — essential model

**Identity and access:** `users`, `organizations`, `organization_memberships`, `role_assignments`, `project_assignments`, `reviewer_scopes`, `sessions`, `access_grants`.

**JANVISHWAS:** `organization_profiles` (one per organization with current + history), `public_profile_snapshots`, `public_disclosure_facts`, `source_records`, `source_observations`, `reporting_periods`, `transparency_indicators`, `publication_approvals`, `public_feedback_cases`.

**TrustSetu finance:** `donors`, `grants`, `grant_agreements`, `funding_receipts`, `budget_versions`, `budget_lines`, `project_allocations`, `expense_import_batches`, `expense_entries`, `transaction_adjustments`, `invoice_refs`, `reconciliations`.

**Project and evidence:** `projects`, `project_milestones`, `outcome_metrics`, `outcome_observations`, `documents`, `document_versions`, `evidence_links`, `field_extractions`, `document_review_events`.

**Review, AI and ops:** `rule_definitions`, `rule_runs`, `findings`, `review_cases`, `review_comments`, `clarification_requests`, `review_decisions`, `audit_events`, `ai_jobs`, `ai_output_references`, `ml_experiments`, `notifications`, `export_jobs`.

### Important schema constraints
- All private tenant-owned tables contain `organization_id` and enforce scope checks in service/repository code, optionally Postgres RLS after review.
- Store currency as ISO code; amount as `NUMERIC(18,2)` or suitably precise Decimal, **never float**.
- Separate `reported_at`, `period_start/end`, `observed_at`, `reviewed_at` and `published_at`.
- For uploads record hash, media type, byte size, source owner, access policy, version and storage key.
- Version grant budgets and findings; never overwrite reviewer decisions or hide past financial corrections.
- Public projection contains preapproved, sanitized aggregate fields only; no private document path or unresolved finding payload.
- External sources can be `official_portal`, `NGO_submitted`, `donor_submitted`, `reviewer_checked`, `imported_record`, `synthetic_demo`; status labels do not automatically imply authenticity.

### Suggested review case states
`new → assigned → investigating → clarification_requested → response_received → resolved / unsubstantiated / escalated`.
Each transition validates role, current state, reason, actor and timestamp. Closing does not delete the finding or evidence. An appeal or later correction creates a new event/version.

### Suggested data disclosure states
`draft → proposed → privacy_review → approved → published → superseded / withdrawn`. Publication requires an authorized publisher and approved disclosure purpose. Old versions remain reviewable by privileged operators according to retention policy.

---

## 8. API contract (starter surface)

**Authentication:** `POST /api/v1/auth/login`, `GET /api/v1/me`, `POST /api/v1/auth/logout`.  
**Organizations:** `GET/POST /api/v1/organizations`, `GET/PATCH /api/v1/organizations/{id}`, `POST /api/v1/organizations/{id}/members`.  
**Grants:** `GET/POST /api/v1/grants`, `GET /api/v1/grants/{id}`, `POST /api/v1/grants/{id}/receipts`, `GET /api/v1/grants/{id}/reconciliation`.  
**Projects:** `GET/POST /api/v1/projects`, `POST /api/v1/projects/{id}/milestones`, `POST /api/v1/projects/{id}/metrics`.  
**Imports:** `POST /api/v1/imports/expenses`, `GET /api/v1/imports/{id}`, `POST /api/v1/imports/{id}/commit`.  
**Evidence:** `POST /api/v1/documents`, `GET /api/v1/documents/{id}`, `POST /api/v1/documents/{id}/extract`, `POST /api/v1/evidence-links`.  
**Review:** `GET /api/v1/review/cases`, `GET /api/v1/review/cases/{id}`, `POST /api/v1/review/cases/{id}/assign`, `POST /api/v1/review/cases/{id}/clarifications`, `POST /api/v1/review/cases/{id}/decisions`.  
**Public JANVISHWAS:** `GET /api/v1/public/ngos`, `GET /api/v1/public/ngos/{slug}`, `GET /api/v1/public/ngos/{slug}/funding`, `GET /api/v1/public/ngos/{slug}/expenditure`, `GET /api/v1/public/ngos/{slug}/projects`, `GET /api/v1/public/ngos/{slug}/sources`.  
**Publishing:** `POST /api/v1/disclosures/drafts`, `POST /api/v1/disclosures/{id}/submit`, `POST /api/v1/disclosures/{id}/approve`, `POST /api/v1/disclosures/{id}/publish`.  
**AI:** `POST /api/v1/ai/ask`, `GET /api/v1/ai/jobs/{id}`; assistant answers return citation IDs and permission-safe references.

**Cross-cutting standards:** pagination, filtering, ISO dates/timezones, structured error codes, OpenAPI schemas, permission checks, rate limits, idempotency for imports and publication actions, immutable audit events for important writes.

---

## 9. AI/ML design and evidence safeguards

### A. Data and OCR
Uploaded PDF/image → file screening → text extraction → OCR only for scans → field candidate extraction → confidence/validation → NGO correction or reviewer confirmation → normalized field table with page reference and image coordinates if available. Extracted values never silently replace ledger values.

### B. Rules first
Use deterministic rules for known numerical and structural errors: `expected_balance = opening_balance + receipts - recognized_expenditures +/- documented_adjustments`; report unsupported entries separately. A mismatch is reproducible and needs explanation of accounting period and currency basis.

### C. Optional anomaly research
Start with robust median/MAD and peer-normalized amount analyses; compare Isolation Forest only with enough representative, lawful data. Partition by time/project and avoid synthetic data leakage. Outputs are `review_priority_candidates`, not legal risk predictions. Evaluate false-positive count, top-k precision on a suitable reviewed benchmark, workload, reproducibility and feature explanations.

### D. Permission-scoped AI Q&A
Question → user/tenant permission and subject resolver → retrieval from approved public facts or permission-scoped records → build limited source context → generate response with explicit relevant record references and observation dates → citation and numeric-validation checks → no-source abstention. Answers cannot import non-permitted files into provider prompts. No speculative NGO allegations or third-party personal data.

### E. Indicators, not a trust score
Each public transparency metric has explicit numerator/denominator, year, source and confidence state. Recommended indicators: identity field coverage; reporting period availability; funding/expenditure publication coverage; project disclosure completeness; source freshness; availability of applicable compliance evidence. Do not combine them into '82% trustworthy' or use absence of FCRA as a universal negative signal.

---

## 10. Essential functional requirements / acceptance criteria

1. `FR-AUTH`: All protected endpoints reject unauthenticated and unauthorized users; cross-tenant read fails.
2. `FR-PROFILE`: Organization can attach profile assertions with submission/verification metadata.
3. `FR-IMPORT`: Import preview flags malformed rows with row-specific messages; commit is transactional and idempotent.
4. `FR-RECON`: Given a golden ledger, calculations match expected Decimal outputs, with versioned rules.
5. `FR-EVIDENCE`: Every document reference resolves to a permission-checked, versioned original or explicit missing source.
6. `FR-REVIEW`: Review cases record actor, reason, evidence links and immutable state-change history.
7. `FR-JANVISHWAS`: Public NGO search reads only approved published snapshots, including source date and reporting period.
8. `FR-SAFETY`: Unverified or missing compliance data uses neutral labels and never outputs an accusation or certified trust rating.
9. `FR-DONOR`: Funders can access only grants/organizations shared through explicit grants.
10. `FR-AI`: AI responses cite accessible evidence and abstain when the permitted source set cannot support the answer.
11. `FR-PRIVACY`: Public exports, logs and documents exclude private beneficiary identifiers and restricted invoices.
12. `FR-OPS`: Failed processing jobs show recoverable status; backups and restoration can be demonstrated.

---

## 11. Non-functional targets (proposed, not measured)

- **Security**: negative tenant-access tests pass; file access is private and expires; no secrets in git.
- **Performance**: define baseline ordinary read p95 target near 500ms under specified test load, excluding OCR, AI and report exports; benchmark before claiming.
- **Integrity**: all seeded reconciliation test cases have expected outcomes; findings link to source rows; critical actions create audit events.
- **Explainability**: reviewer understands the rule formula, inputs and case reasons in a short task test.
- **Usability**: accessible labels, keyboard navigation, clear missing/unknown/verified statuses, responsive low-data UI.
- **Reliability**: safe retries, DB transactions, unique constraints, backup/restore tested, job failure visibility.
- **Privacy and consent**: lawful purpose, defined retention, minimum personal data, delete/export process and DPA/provider review when needed.
- **Responsible AI**: cite-or-abstain tests, prompt-injection tests, number-checking, safe labeling and human decision gates.

---

## 12. Datasets, integrations and feasibility

**First demonstration:** clearly labeled synthetic organizations, grants, spending, invoices, milestones and published snapshots; include routine expenses, legitimate one-offs, duplicates, missing documents and mismatched totals.

**Later evaluation:** request written permission for de-identified grant/expense datasets from at least one NGO or institutional partner; scope, retention, sharing rights and publication permission must be documented.

**Possible external contextual sources:** NGO-DARPAN, FCRA Online Services, e-Anudaan, data.gov.in, approved annual reports and submitted documentation. These are **candidate references**, not assumed live API integrations. For MVP, capture human-entered identifiers and timestamped manually verified source URLs or authorized files; respect access controls, CAPTCHAs, usage terms and data licensing.

**Useful links for manual source verification:** https://ngodarpan.gov.in/ ; https://fcraonline.nic.in/ ; https://grants-msje.gov.in/ (verify current relevant grant workflow) ; https://data.gov.in/ . The official source and domain should be checked again during implementation; these are pointers, not asserted integrations.

**Special care:** The existence of a DARPAN registration ID is not government endorsement. FCRA status is relevant only where a foreign-contribution requirement applies; labels like `not_applicable`, `not_checked`, `record_not_available`, `NGO_submitted` and `independently_checked` must remain distinct.

---

## 13. Development roadmap, team allocation and review gates

**Prototype sprint (6–10 weeks, adjust to team capacity):**
- Week 1: agree role permissions, user stories, source status glossary and golden demo dataset.
- Weeks 2–3: repository, Docker Compose, auth, organization/project/grant CRUD, migrations.
- Weeks 4–5: private evidence upload, CSV import, deterministic reconciliation, seeded discrepancy tests.
- Weeks 6–7: review case state machine, NGO clarification, JANVISHWAS published public profiles/charts.
- Weeks 8–10: scoped report/export, optional OCR/AI demo with citations, authorization tests, usability, pitch.

**Extended 12-month research roadmap:**
1. Months 1–2 — stakeholder interviews, validation of needs, sources/data dictionary, synthetic golden cases.
2. Months 3–4 — architecture, authentication, NGO and grant/project modules, secure evidence storage.
3. Months 5–6 — imports, deterministic financial rules, review cases and full case lifecycle.
4. Months 7–8 — JANVISHWAS publication, funder views, source provenance, project outcomes, reports.
5. Months 9–10 — OCR study, AI assistant, robust statistical baseline and optional Isolation Forest comparison.
6. Months 11–12 — consented pilot where possible, performance/privacy tests, usability experiments, paper and demo.

**Suggested four-person split:** (1) product, research, governance and demo owner; (2) FastAPI/database/security; (3) React/public/NGO/reviewer interfaces; (4) imports, financial rules, analytics/AI, evaluation. Cross-review access-control tests together.

**Research evaluation:** time-to-review, arithmetic accuracy, source traceability, false positive burden, task completion, permission-boundary tests, publication correctness, AI factuality and cost. For synthetic seeded data, report seeded finding detection, never 'real-world fraud detection accuracy'.

---

## 14. Acceptance demo script (6 minutes)

- **0:00–0:40** Citizen opens JANVISHWAS NGO explorer, sees clear source labels and available transparency snapshots.
- **0:40–1:20** NGO uploads a private invoice and expense CSV; show document version, extracted fields and validation preview.
- **1:20–2:10** GrantTrace shows precise funding vs spending and three seeded discrepancies.
- **2:10–3:00** Authorized reviewer follows ProofChain into source rows and invoice and requests clarification.
- **3:00–3:45** NGO corrects entry, reviewer resolves with reason; audit and previous version remain.
- **3:45–4:30** NGO publishes only approved period summary; public view changes but remains private-data safe.
- **4:30–5:15** Donor sees assigned grant update; unauthorized user is denied a private document.
- **5:15–6:00** AskJANVISHWAS explains a public source-backed figure; AI abstains on inaccessible or unsupported queries.

**End deliverable:** actual running demo + fixture data + passing checks + versioned documentation, not screenshots alone.

---

## 15. Prioritized go/no-go decisions

| Decision | Choose | Do not choose initially | Reason |
|---|---|---|---|
| Main application | One TrustSetu360 app | Two parallel NGO platforms | Avoid duplication and access drift |
| Imported NITI-SETU feature set | Module 2 JANVISHWAS | Module 1 legal intelligence | User-selected scope |
| Backend | FastAPI modular monolith | Microservices/Kubernetes | Four-person team capacity |
| Financial flags | Versioned deterministic rules | Autonomous 'fraud model' | Reproducibility and safety |
| AI | OCR and cited, scoped explanations | Unchecked universal chatbot | Source correctness and data privacy |
| Public data | Approved snapshots | Direct private-table queries | Privacy and source discipline |
| Official integration | Manual checks and permitted files | Unapproved APIs or scraping | Legal/technical feasibility |
| Marketing claim | Explainable accountability review | Certified NGO trust or statutory authority | Avoid misleading users |

**Final recommendation:** Make **TrustSetu360 the internal operational and review engine**, **JANVISHWAS the public-facing NGO disclosure/intelligence module**, and **ProofChain + GrantTrace + ExplainMyAlert** the central demonstration. Add AI only where it demonstrably improves document entry, evidence retrieval or explanation and can be audited.
