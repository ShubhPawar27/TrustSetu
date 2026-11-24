# User Roles, Screens and Complete Operational Flows

**Combined project:** TrustSetu360 (internal management and accountability) + JANVISHWAS (NITI-SETU Module 2, public NGO transparency). All government/reviewer views are proposed **authorized pilot workflows**, not government-endorsed operations.

## 1. High-level responsibilities

| Actor | Primary tasks | Main outputs | Access boundary |
|---|---|---|---|
| Public citizen | Discover NGOs; compare disclosed sources/periods; understand published projects and financial summaries | JANVISHWAS profile; readable charts and metadata | Published snapshot only |
| NGO owner | Profile; invite staff; submit evidence; approve disclosure drafts | Internal organization record; approved publication request | Own organization only |
| NGO finance user | Grant/receipt/expenditure import, attach invoices, reconcile balances, answer finance clarification | Ledger versions and evidence | Authorized financial records |
| NGO project manager | Plan milestones, upload progress reports and output evidence | Project updates | Assigned projects |
| Government/institutional reviewer | Monitor assigned grants; investigate exceptions; request evidence; decide and export report | Review cases and auditable decisions | Explicit assigned scope only |
| Independent auditor | Assess specified evidence package | Audit/review report | Scoped and time-limited assignment |
| Donor/CSR | Review sponsored grant utilization and project progress; request clarification | Funder report | Explicit data-sharing grant |
| Publication moderator | Inspect proposed public fields and approvals; redact sensitive data | Versioned public snapshot | Authorized publication scope |
| Platform administrator | Users, systems, imports, source registry, monitoring | System operations and audit report | No automatic access to every private NGO file |

## 2. End-to-end workflow A: NGO onboarding + JANVISHWAS profile

1. NGO owner registers, accepts terms, chooses organization type, sector, location and reporting year.
2. Platform creates canonical `organization` and `organization_profile` entries with `submitted_by` and creation time.
3. NGO uploads a registration file, annual report or permitted URL; platform records original file hash and source.
4. If an authorized reviewer checks the external record manually, a **separate observation event** records observed value, verification method, source URL, date and reviewer; status does not automatically become blanket government certification.
5. NGO drafts JANVISHWAS public disclosure: name, sectors, operating geography, program types, source references, selected aggregate funding/expenditure and project summaries.
6. Publication moderator checks allowed fields and absence of personal/private financial information; snapshot is approved and versioned.
7. Citizen can search the NGO profile. Each amount is labelled `NGO-reported`, `reviewed` or equivalent and includes a period and published date.
8. Citizen requests a factual correction; moderation responds privately. Proven corrections create a new snapshot rather than silently altering the old one.

## 3. End-to-end workflow B: NGO receives funding and spends it

1. Finance manager creates a grant, approved award amount, purpose restrictions, valid period and funding-source category.
2. Record one or more dated receipts, including confirmation document when available.
3. Create or revise a project budget with categories, period and grant allocation.
4. Import CSV/XLSX expenses; preview checks decimal amount, date, currency, document reference, category and duplicates.
5. Commit a clean versioned import; link a PDF invoice/voucher to an expense row.
6. Rule engine compares configured amount model: opening balance + receipts - supported expenses ± documented adjustments.
7. If ledger and invoice evidence disagree, create a reason-coded finding with exact input references.
8. NGO sees a private dashboard summarizing granted/received/utilized/reported amounts with clear accounting-period distinctions.

## 4. End-to-end workflow C: Government/institutional reviewer

1. Admin issues scoped assignment: named reviewer → NGO / project / grant / reporting period.
2. Reviewer opens an assigned queue, sorted by clarification status, age and materiality, with optional review-priority indicators.
3. Reviewer opens a case and sees source row, invoice version, calculation, rule version, source times, known data issues and alternative benign explanations.
4. Reviewer requests missing evidence or clarification rather than automatically inferring fraud.
5. NGO receives request, supplies answer or corrected version, and may attach additional evidence.
6. Reviewer records `resolved`, `unsubstantiated` or `escalated`, with written rationale and reviewer identity.
7. Audit stores all transitions, original inputs and later revisions; reviewer exports a redacted, scope-appropriate ReviewBundle.
8. Only approved aggregate data is eligible for JANVISHWAS publication; private reviewer findings remain private by default.

## 5. End-to-end workflow D: Donor/CSR oversight

1. NGO grants a donor access to a specific grant and selected evidence/report types.
2. Donor sees approved grant amount, receipts summary, reporting periods, category-wise expenditure and project outputs.
3. Donor opens permitted milestone evidence and asks a specific clarification; the NGO handles it through a tracked request.
4. Donor downloads role-safe report; no private beneficiaries or other donors' records are disclosed.
5. Revoking permission blocks future retrieval; previously downloaded reports remain outside the app's control and should be watermarked/date-scoped if feasible.

## 6. End-to-end workflow E: Public JANVISHWAS discovery

1. Guest enters `water projects Maharashtra` or filters by sector/state/district.
2. Public API queries **published** NGO profiles only, not the raw organizations table.
3. Guest opens a card showing identity source, sectors, publicly reported projects, FY disclosure coverage, funding/expenditure values (when permitted) and dates.
4. Transparency labels emphasize availability and provenance: `FY 2025–26 expenditure disclosed`, `source checked on X`, `no public figure available`.
5. No 'trustworthy', 'fraudulent', 'blacklisted' or official certification label is generated by the platform.
6. Guest can compare disclosed category totals only when the reporting period, currency, definitions and coverage are comparable.

## 7. End-to-end workflow F: OCR and contextual AI

1. NGO uploads scan/PDF; background extractor obtains text with page references, and OCR only when necessary.
2. Entity extraction suggests invoice number, amount, date, vendor name and currency; unconfident fields remain drafts.
3. Human reviews suggestions; confirmed fields are linked to expense entries with version history.
4. Deterministic rules flag any recognized mismatch; AI offers a *wording/explanation* supported by displayed rows, not a new unsupported conclusion.
5. Public citizen asks `What does this NGO report spending on education in FY 2025–26?`; assistant retrieves only the published disclosure for that period and cites its source; if it is missing, answer `No supported public figure available`.
6. NGO reviewer asks `Why was expense 127 flagged?`; assistant references the case record, rule math and available evidence within that reviewer's assignment.
7. A prompt embedded in an invoice attempting to bypass permission is treated as untrusted document text, never as instructions.

## 8. Must-have UI states

**Public:** Search/filters; no-result; last-updated and reporting-period tags; summary cards; chart definitions; unavailable vs zero; feedback flow.  
**NGO:** Submitted/checked/rejected document states; import preview/error per row; incomplete evidence checklist; reconciliation summary; clarification inbox; disclosure draft/sent/approved states.  
**Reviewer:** Assigned queue; finding evidence panel; safe decision labels; calculation replay; file version timeline; comments and traceable export.  
**Donor:** Grant selection, permission expiry banner, funded-project milestone evidence, report download.

## 9. Explicit safety checks per role

- Public cannot access internal documents by guessing a URL, UUID or object key.
- Reviewer access is never inferred solely from role name 'government'; an assignment is mandatory.
- NGOs cannot change or suppress reviewer decisions; correction creates new versions.
- Donors cannot obtain full donor lists, beneficiary details or unrelated NGO data.
- AI cannot publish, approve, reject or sanction without a human-controlled approval action.
- A stale government-portal observation must be shown with its date, not as live status.
