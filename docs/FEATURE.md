# `feature.md` — TrustSetu360 × JANVISHWAS

**Project:** TrustSetu360: Explainable AI-Assisted NGO Accountability, Funding Transparency, Evidence Review and JANVISHWAS Public Discovery  
**Scope rule:** NITI-SETU **Module 2 JANVISHWAS ONLY**. No separate legal-research module. JANVISHWAS is an integrated public/read-only transparency facet of the TrustSetu360 NGO system, not a second organization database.  
**Priorities:** `P0` must-have MVP, `P1` important next iteration, `P2` experimental/optional. These are planned features, not all implemented.

## A. Identity, access and governance

| ID | Priority | Feature | Acceptance test |
|---|---|---|---|
| AUTH-01 | P0 | Secure login/session/logout | Expired and invalid sessions are rejected |
| AUTH-02 | P0 | Tenant and organization scope | User from NGO A cannot access NGO B private resource |
| AUTH-03 | P0 | Reviewer assignment and permission scope | Reviewer reads only assigned cases/organizations |
| AUTH-04 | P0 | NGO member invitation and roles | Admin, finance, program roles have distinct rights |
| AUTH-05 | P0 | Public guest access to approved disclosures | Public endpoint never queries private ledger directly |
| AUTH-06 | P1 | Donor-to-grant access grants | Donor only sees shared grants/evidence |
| AUTH-07 | P1 | MFA, session/device management | Enrollment and revocation tested |
| AUTH-08 | P0 | Security audit log | All critical writes have actor, action, object and time |
| AUTH-09 | P1 | Consent/retention/privacy controls | Process and status recorded; no sensitive data in logs |

## B. NGO organization and documentation

| ID | Priority | Feature | Acceptance test |
|---|---|---|---|
| NGO-01 | P0 | Organization identity, sector, state/district | Validated profile linked to unique organization ID |
| NGO-02 | P0 | NGO-submitted DARPAN/registration references | Clearly self-declared until independently checked |
| NGO-03 | P0 | Evidence upload and document versioning | Private original, SHA-256 and version metadata stored |
| NGO-04 | P1 | Human source verification workflow | URL/source, observed date and reviewer decision stored |
| NGO-05 | P1 | Applicable FCRA evidence when relevant | Distinguishes not applicable, unassessed, submitted, checked |
| NGO-06 | P1 | Structured governance/filing evidence register | Missing field never automatically becomes non-compliance |
| NGO-07 | P0 | Organization source/provenance badges | Visible submitted vs checked vs approved states |
| NGO-08 | P1 | Profile correction/version history | Previous record can be inspected by authorized reviewer |

## C. JANVISHWAS — Module 2 from NITI-SETU (public transparency)

| ID | Priority | Feature | Acceptance test |
|---|---|---|---|
| JAN-01 | P0 | Public NGO search by name, geography, sector | Returns only published profiles |
| JAN-02 | P0 | Structured NGO transparency profile | Shows identity, sectors, public projects, relevant source metadata |
| JAN-03 | P0 | Reported funding overview | Funding type, period, source disclosure and amount labels |
| JAN-04 | P0 | Reported expenditure breakdown | Category-wise chart agrees with approved published aggregate |
| JAN-05 | P0 | Published project/sector details | Only authorized fields shown, with reported period |
| JAN-06 | P1 | FCRA status/context when applicable and sourced | Displays verification date and explicit uncertainty |
| JAN-07 | P0 | Transparency coverage indicators | Descriptive availability/completeness/freshness, NOT NGO trust score |
| JAN-08 | P0 | Source URL/record date/reporting period | Each material public fact has provenance or unsupported label |
| JAN-09 | P0 | Publish/retract versioned snapshot | Private data never appears without approval |
| JAN-10 | P1 | Compare FY disclosures | Side-by-side year values with missing-year handling |
| JAN-11 | P1 | NGO/project public discovery filters | Search state, district, sector, reporting period, disclosure availability |
| JAN-12 | P1 | Public correction request | Moderated; unverified accusations not publicly posted |
| JAN-13 | P2 | Multilingual display of reviewed summaries | Original records preserved, translations clearly labelled |
| JAN-14 | P1 | Source staleness notice | Displays last-checked date / potentially outdated state |

## D. Grant, finance and project operations

| ID | Priority | Feature | Acceptance test |
|---|---|---|---|
| FIN-01 | P0 | Grants and funding receipts | Award amount, currency, period, funding source recorded |
| FIN-02 | P0 | Project budget and allocations | Versioned budget totals reconcile to grants |
| FIN-03 | P0 | Transaction-level expense CRUD and CSV import | Import preview, row errors and transactional commit |
| FIN-04 | P0 | Invoice/transaction evidence links | Transaction opens authorized source document |
| FIN-05 | P0 | GrantTrace reconciliation | Reproducible arithmetic and adjustment treatment |
| FIN-06 | P0 | Duplicate reference / overspend / date checks | Seeded fixtures generate expected reason-coded findings |
| FIN-07 | P1 | Expenditure categorization and breakdowns | Period filtering and empty/missing values handled |
| FIN-08 | P1 | Grant utilization report | Controlled export matches input versions and rule results |
| FIN-09 | P1 | Donor/CSR project tracking | Authorized grant scopes only |
| FIN-10 | P1 | Project milestones and reported outputs | Planned, reported, reviewed and measured kept separate |
| FIN-11 | P1 | ProjectProof evidence attachment | Field evidence source and approval visible |
| FIN-12 | P2 | Budget forecast and scenario charts | Shown as scenarios, not predictions of wrongdoing |

## E. Reviewer case management

| ID | Priority | Feature | Acceptance test |
|---|---|---|---|
| REV-01 | P0 | Explainable findings | Rule ID/version, rows, formula, expected vs actual and evidence |
| REV-02 | P0 | Assigned case queue and severity labels | Severity based on review priority, never fraud conclusion |
| REV-03 | P0 | Clarification requests and NGO replies | Comments and file versions tracked |
| REV-04 | P0 | Case states and decisions | Valid transitions with rationale and actor |
| REV-05 | P0 | Immutable audit event history | No rewriting of earlier decision events through normal API |
| REV-06 | P1 | Batch review and filtering | Restricted to authorized assignments |
| REV-07 | P1 | Reviewer analytics and cycle-time dashboard | Does not disclose nonassigned cases |
| REV-08 | P1 | Document/transaction correction with replay | Recompute and preserve previous finding versions |
| REV-09 | P1 | ReviewBundle export | Input, source date, rule version and caveats reproducible |

## F. AI and automation

| ID | Priority | Feature | Acceptance test |
|---|---|---|---|
| AI-01 | P1 | ProofExtract OCR | OCR/field candidates show confidence and page source |
| AI-02 | P1 | Extraction correction | No automatic ledger overwrite; user approves field changes |
| AI-03 | P1 | ExplainMyAlert natural-language explanation | Exact calculation and evidence IDs cited |
| AI-04 | P1 | AskJANVISHWAS public Q&A | Uses only approved public snapshot, cite or abstain |
| AI-05 | P1 | Permission-scoped private assistant | Never retrieves other NGO or donor-private data |
| AI-06 | P1 | Draft narrative report | Approved numeric source links; human approval before release |
| AI-07 | P1 | Document duplicate/conflict candidates | Candidates require human validation; hash not authenticity proof |
| AI-08 | P2 | Robust statistical anomaly experiment | Compared with deterministic baseline and reviewed examples |
| AI-09 | P2 | Isolation Forest review-priority experiment | Measured false positives; not a fraud classifier |
| AI-10 | P2 | Privacy-safe translation summaries | Source language/translation caveat visible |
| AI-11 | P1 | Prompt-injection and citation validation | Malicious document instructions never gain tool or data access |

## G. Disclosure, notification and operations

| ID | Priority | Feature | Acceptance test |
|---|---|---|---|
| OPS-01 | P0 | Disclosure approval workflow | Only authorized publisher can publish public aggregate |
| OPS-02 | P0 | Public projection isolation | Public response excludes all private invoice/ledger columns |
| OPS-03 | P1 | Deadline, request and upload reminders | Trigger based on configured dates, auditable delivery status |
| OPS-04 | P1 | Source import and verification history | Timestamp, license/terms and checked status preserved |
| OPS-05 | P1 | Background job queue | Retry is idempotent; failure visible |
| OPS-06 | P0 | Data quality states | Missing is not zero; submitted is not verified |
| OPS-07 | P1 | Backups and restore drill | Sample restore run documented |
| OPS-08 | P0 | Automated security, unit and integration tests | Green tests on clean setup |
| OPS-09 | P1 | Accessible mobile-responsive UX | Keyboard and small-screen test passes |

## Best first-version build order
1. AUTH-01/02/03, NGO-01/03, sample fixtures and permissions tests.
2. FIN-01/02/03/04/05/06 with deterministic calculations.
3. REV-01/02/03/04/05 with evidence drill-down.
4. JAN-01/02/03/04/05/07/08/09 + OPS-01/02 public snapshot approval.
5. FIN-10/11 and donor sharing.
6. AI-01/03/04 only after source and permission correctness; then optional AI-08/09.

## Mandatory end-to-end scenarios
- **T01:** NGO A and NGO B created; member of A receives 403 on B's private ledger or invoice.
- **T02:** CSV has invalid amount/date; preview gives row reason, import does not partially corrupt records.
- **T03:** Duplicate invoice reference raises explicit rule finding; reviewer opens original row and document.
- **T04:** Assigned reviewer requests correction, NGO resubmits, reviewer resolves; old entries and reasons remain.
- **T05:** Public profile reads approved JANVISHWAS snapshot; no unpublished invoice, document path or private finding leaks.
- **T06:** FCRA not applicable/unknown is never labelled 'illegal' or 'fraud'.
- **T07:** Public AI question cites a published source or abstains; restricted query returns no protected data.
- **T08:** Donor with grant X access cannot access unrelated grant Y records.
- **T09:** Snapshot FY mismatch is labelled unavailable rather than zero or fabricated.
- **T10:** Synthetic anomaly fixture demonstrates both true flags and legitimate, reviewable false positives.


---

## Phase 15.7 Feature Status Matrix (2026-12-02)

- **P0 Core Platform:** Verified complete (`235/235` backend pytest, Golden `₹12L / ₹10L / ₹7.6L / ₹4.4L / ₹2.4L / ₹2.0L` arithmetic intact).
- **Approved P1 Features:** Project Milestones (`US-17`, migration `0014`) and CSV/JSON Reporting Exports (`REV-06`, formula-injection escaping) implemented and verified E2E.
- **Gated P1 AI Features:** ProofExtract (`US-13`, `bbox` UI, draft-only prefill), ExplainMyAlert (`US-14`, deterministic + clarification assist), and AskJANVISHWAS (`US-15`, published-only, EN/HI/MR UI fallback notice) governed by `modules/ai_governance/` (`NO-GO` for production `D-17`–`D-20`).
- **Deferred Features:** `US-16` Donor Portal (`PRD §25 D-05` Pending), `PUB-08`, and P2 `US-18` AnomalyLab production scoring (`D-21` offline-only).

---

## Phase 16 External Integration & Notification Extensions (2026-12-02)

- **NGO-04 / OPS-04 / JAN-08 Strengthened:** Added policy-gated `integrations` catalog (`0015`–`0017`), `API_RETRIEVED` vs `EXTERNAL_SOURCE_OBSERVED` vs `NGO_SUBMITTED` provenance, external ID format advisories, consent tracking, read-only GrantTrace financial comparison, HMAC-SHA256 webhook verification, and local dev `notification_outbox` (`local_capture` email / disabled SMS gate). Real government APIs remain fail-closed pending `D-16`.

---

## Phase 17 Real-World Data Integration & Functional Completion (2026-12-04)

- **Resolved Identity & Profile UX (`AUTH-03`, `NGO-01`, `NGO-02`):** Eliminated raw UUID placeholders in Reviewer & NGO shells (`organization_name`, `grant_name`, `project_name`), added Assigned Organization selector, live reviewer KPIs (`/review/workload`), and full DARPAN/FCRA/address/summary Organization Profile.
- **Universal Multi-Format Ingestion & Permitted Real-World Sources (`FIN-03`, `OPS-04`):** Built `modules/ingestion/` (`CSV`, `XLSX`, `JSON`, `IATI XML`, `PDF`, `manual` + preview/commit/rollback/error CSV) and ingested live World Bank India (`350` projects), UNICEF/IATI India XML (`500` activities, `4,979` transactions), and UN SDG India indicators strictly into `environment_scope = 'real_world'`.
- **Extended Reconciliation & Isolation (`REV-01`–`REV-06`, `JAN-01`–`JAN-09`, `OPS-01`):** Extended GrantTrace to `RULE-01`–`RULE-10` with `unspent_balance`/`disbursement_gap`/`evidence_coverage_pct`, added JANVISHWAS `/public/analytics` & `financial_year`/`funding_type` filters, and isolated `synthetic_demo` (`100` NGOs, `300` grants, `5,000` txns) completely from public production disclosures.
