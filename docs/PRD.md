# **Product Requirements Document (PRD)**

# **TrustSetu360 × JANVISHWAS**

**Product Name:** TrustSetu360\
**Full Title:** TrustSetu360 — An Explainable AI-Assisted NGO Accountability, Financial Transparency, Government Review and Public Information Platform\
**Integrated Module:** JANVISHWAS — Module 2 from NITI-SETU\
**Document Version:** 1.0\
**Date:** 23 November 2026\
**Status:** Draft — Pending Product Owner Approval\
**Product Type:** Multi-role Web Application with AI-Assisted Features\
**Primary Market:** India\
**Target Users:** NGOs, Government/Authorized Institutional Reviewers, Citizens, Donors/CSR Organizations and Platform Administrators\
**Project Stage:** Final-Year / Research Prototype with a Production-Ready Architectural Direction

# **1. Executive Summary**

## **1.1 Product Overview**

TrustSetu360 is a unified digital platform designed to improve NGO accountability, financial transparency, funding monitoring, project reporting and evidence-based review.

The platform brings together NGO registration information, organizational documents, funding allocations, expenditure records, invoices, project activities, reporting information and authorized review workflows.

JANVISHWAS, Module 2 of NITI-SETU, will be integrated as the public-facing NGO information and transparency module.

The combined platform will provide:

1. **NGO Management:** A secure workspace for organizations to manage profiles, projects, funding and supporting documents.
2. **Financial Accountability:** Structured grant, receipt, budget and expenditure tracking with explainable reconciliation.
3. **Government/Institutional Review:** Evidence-based review of assigned organizations, grants, transactions and reporting information.
4. **JANVISHWAS Transparency:** Public discovery of NGOs, their disclosed financial information, projects and available source-backed evidence.
5. **AI-Assisted Intelligence:** Document extraction, contextual information retrieval, anomaly investigation assistance and explanation of financial findings.
6. **Donor/CSR Oversight:** Permission-based access to funding utilization, project progress and reports.
7. **Auditability:** Traceable financial records, document versions, reviewer decisions and publication history.

The platform is intended to support informed decisions, not automatically determine whether an NGO is fraudulent, trustworthy or legally compliant.

## **1.2 Scope Boundary**

The project incorporates **only JANVISHWAS, Module 2 of NITI-SETU**.

The following NITI-SETU functionality is explicitly excluded:

- NYAYASETU, Module 1.
- Standalone legal document search.
- Bill and Act tracking.
- Legislative timeline monitoring.
- Legal interpretation chatbots.
- Legal provision comparison.

JANVISHWAS and TrustSetu360 must share a single organization identity and data model rather than functioning as two unrelated systems.

## **1.3 Product Vision**

Create a transparent, accessible and evidence-driven NGO information ecosystem where organizations can manage and explain their activities, authorized reviewers can investigate inconsistencies, and citizens can understand publicly disclosed information.

## **1.4 Product Mission**

Connect NGO identity, funding, expenditure, projects and supporting evidence through secure digital workflows, explainable validation and accessible public transparency.

# **2. Problem Statement**

## **2.1 Existing Problems**

NGO operations and accountability reviews may involve information distributed across different documents, spreadsheets, government portals and internal systems.

This creates several challenges.

| Stakeholder                    | Problem                                                                                                    |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------- |
| NGO                            | Managing organizational documents, grants, expenditures and reporting evidence across disconnected files   |
| Government/Authorized Reviewer | Difficulty connecting specific funding records with expenditure, supporting documents and project outcomes |
| Citizen                        | Difficulty finding understandable, current and source-backed information about NGOs                        |
| Donor/CSR Organization         | Limited visibility into permitted grant utilization records and reported project progress                  |
| NGO Finance Staff              | Time-consuming expenditure reconciliation and duplicate-record checking                                    |
| Institutional Auditor          | Difficulty tracing a particular finding to the original record and previous review decisions               |

Existing NGO discovery and grant-related systems provide useful functionality. TrustSetu360 does not assume these systems lack internal review capabilities.

The proposed opportunity is to create an integrated, demonstrable workflow that connects evidence, financial reconciliation, review and approved public disclosure.

## **2.2 Root Causes**

- Fragmented organizational and financial records.
- Inconsistent reporting formats.
- Manual comparison of funding and expenditure.
- Missing or poorly linked supporting documents.
- Unclear differences between self-reported and independently checked information.
- Limited traceability of corrections and review decisions.
- Difficulty turning internal records into safe public disclosures.

## **2.3 Proposed Solution**

TrustSetu360 will provide a common workflow:

**NGO onboarding → Evidence collection → Grant and expenditure recording → Financial validation → Explainable findings → Authorized review → Approved transparency publication.**

The platform will separate private operational information from public disclosures.

## **2.4 Value Proposition**

### **For NGOs**

Reduce repetitive record management and make financial and project information easier to organize, reconcile and present to authorized stakeholders.

### **For Government and Institutional Reviewers**

Provide traceable records, consistent validation checks and organized case-review workflows.

### **For Citizens**

Make published NGO information easier to discover, understand and evaluate using clear source labels and reporting periods.

### **For Donors**

Provide permission-based visibility into funded activities, reported expenditure and project updates.

### **For the Broader Ecosystem**

Encourage consistent evidence handling, transparent reporting and documented human decisions.

# **3. Product Goals and Non-Goals**

## **3.1 Primary Goals**

| ID   | Goal                             | Expected Outcome                                          |
| ---- | -------------------------------- | --------------------------------------------------------- |
| G-01 | Centralize NGO information       | One canonical organizational profile                      |
| G-02 | Improve financial traceability   | Connect grants, receipts, expenditures and evidence       |
| G-03 | Support financial reconciliation | Identify reproducible discrepancies                       |
| G-04 | Improve review workflows         | Give authorized reviewers evidence-linked cases           |
| G-05 | Provide public transparency      | Publish approved NGO information through JANVISHWAS       |
| G-06 | Improve data quality             | Identify malformed, missing or conflicting records        |
| G-07 | Support responsible AI           | Introduce useful AI assistance without unsupported claims |
| G-08 | Protect sensitive information    | Enforce role, organization and record-level permissions   |

## **3.2 Non-Goals**

The initial release will not:

- Replace government registration or grant-management systems.
- Issue legally binding compliance decisions.
- Certify an NGO as trustworthy or fraudulent.
- Automatically blacklist an NGO.
- Automatically approve or reject funding applications.
- Process donations or provide a payment gateway.
- Connect directly to bank accounts.
- Guarantee detection of financial misconduct.
- Provide an official government identity-verification service.
- Use unauthorized government APIs or restricted data scraping.
- Implement blockchain merely for document storage.
- Build separate native mobile applications.
- Build a standalone NYAYASETU legal intelligence platform.

# **4. Target Users and Stakeholders**

## **4.1 Primary User Groups**

### **User 1: NGO Administrator**

**Responsibilities:**

- Create and manage an NGO profile.
- Maintain organizational information.
- Manage authorized NGO team members.
- Upload supporting documents.
- View funding and project summaries.
- Respond to review requests.
- Submit selected information for public disclosure.

**Primary objective:** Maintain an organized, traceable record of the NGO's operations.

### **User 2: NGO Finance Manager**

**Responsibilities:**

- Record grant allocations and receipts.
- Maintain expenditure records.
- Upload invoices and financial evidence.
- Import transaction data.
- Review reconciliation results.
- Correct inaccurate entries.
- Respond to finance-related clarification requests.

**Primary objective:** Maintain accurate, evidence-linked financial records.

### **User 3: Government/Authorized Institutional Reviewer**

**Responsibilities:**

- Access specifically assigned NGOs, projects or grants.
- Inspect financial records and supporting documents.
- Review validation findings.
- Request clarification.
- Record investigation outcomes.
- Access relevant audit history.
- Generate authorized review reports.

**Primary objective:** Conduct consistent and documented reviews.

**Important:** A reviewer account represents an authorized pilot role. It does not imply statutory government powers or government endorsement.

### **User 4: Citizen/Public User**

**Responsibilities:**

- Search publicly listed NGOs.
- View published NGO profiles.
- Explore reported funding and expenditure.
- View published projects.
- Examine source information and reporting dates.
- Understand transparency indicators.

**Primary objective:** Access understandable, source-labelled NGO information.

### **User 5: Donor/CSR Representative**

**Responsibilities:**

- View grants shared with the donor.
- Monitor permitted project information.
- Review approved funding-utilization summaries.
- Inspect shared supporting evidence.
- Download authorized reports.

**Primary objective:** Understand how supported projects report the utilization of funding.

**Delivery priority:** Post-MVP unless specifically approved for the initial release.

## **4.2 Supporting Roles**

| Role                   | Responsibility                                                            |
| ---------------------- | ------------------------------------------------------------------------- |
| Publication Moderator  | Review and approve information before public disclosure                   |
| Platform Administrator | Manage accounts, permissions, system configuration and operational issues |
| Independent Auditor    | Review specifically assigned evidence packages                            |
| NGO Project Manager    | Maintain project progress and milestone information                       |

Independent auditor and dedicated project-manager workflows may be introduced after the core MVP.

# **5. Product Modules**

The system will contain six main product areas.

| Module                                    | Purpose                                                              | Priority |
| ----------------------------------------- | -------------------------------------------------------------------- | -------- |
| M1 — Identity and Organization Management | Users, NGO profiles, access and documentation                        | P0       |
| M2 — Grant and Financial Management       | Grants, receipts, budgets, expenditures and reconciliation           | P0       |
| M3 — Evidence and Review Management       | Documents, findings, reviewer cases and audit history                | P0       |
| M4 — JANVISHWAS                           | Public NGO discovery, transparency profiles and approved disclosures | P0       |
| M5 — AI Assistance                        | OCR, contextual assistance, explanations and anomaly experiments     | P1/P2    |
| M6 — Donor and Project Monitoring         | Restricted donor views, milestones and additional reporting          | P1       |

Priority definitions:

- **P0:** Mandatory for MVP.
- **P1:** First major enhancement after MVP.
- **P2:** Research or future functionality requiring additional validation.

# **6. Core User Journeys**

## **6.1 Journey J-01: NGO Onboarding**

**Actor:** NGO Administrator

**Preconditions:**

- User has a valid account.
- User is authorized to represent the NGO.

**Flow:**

1. User signs in.
2. User selects Create NGO Profile.
3. User enters NGO name, organization type, location, sectors and available registration identifiers.
4. User uploads relevant organization documents.
5. Platform validates required fields and supported file formats.
6. Platform stores the profile and document metadata.
7. Uploaded information receives an appropriate source status.
8. User reaches the NGO dashboard.
9. User can edit the profile or complete missing information.

**Success outcome:** An NGO workspace exists with an identifiable owner, documented sources and no unsupported verification claims.

**Exception flows:**

- Required field missing: display an inline validation message.
- Duplicate registration reference: warn and request review before creating another record.
- Invalid document: reject upload with a specific reason.
- Network failure: preserve unsaved form data where technically feasible.

## **6.2 Journey J-02: Funding and Expenditure Management**

**Actor:** NGO Finance Manager

**Flow:**

1. Finance manager opens the NGO dashboard.
2. Creates a project and records its approved budget.
3. Creates a funding grant with award amount, funding source, relevant period and conditions.
4. Records funds received.
5. Adds expenditure manually or imports a CSV file.
6. Reviews imported records and validation errors.
7. Links supporting invoices or vouchers.
8. Confirms valid entries.
9. System recalculates financial totals.
10. Defined validation rules identify discrepancies.
11. Finance manager reviews the results.

**Success outcome:** Funding and expenditure can be traced to a project, period and relevant evidence.

**Exception flows:**

- Invalid import rows: show row-level errors.
- Duplicate import: prevent accidental duplication.
- Missing evidence: mark as missing or requiring review where applicable.
- Inconsistent totals: generate a finding rather than silently changing the data.

## **6.3 Journey J-03: Financial Review**

**Actor:** Authorized Reviewer

**Flow:**

1. Reviewer signs in.
2. Opens the assigned review queue.
3. Selects a finding.
4. Views triggering rule, calculated difference and supporting records.
5. Opens authorized source documents.
6. Requests clarification where necessary.
7. NGO receives the request.
8. NGO provides an explanation or corrected evidence.
9. Reviewer inspects the response.
10. Reviewer records a decision and rationale.
11. Platform preserves the decision history.

**Success outcome:** The finding has a documented outcome supported by accessible evidence.

**Exception flows:**

- Reviewer lacks assignment: access denied.
- Evidence unavailable: display missing-evidence status.
- NGO response incomplete: reviewer can request further clarification.
- New correction changes the calculation: create an updated result without deleting the original history.

## **6.4 Journey J-04: JANVISHWAS Public Transparency**

**Actor:** Citizen

**Flow:**

1. Citizen opens JANVISHWAS.
2. Searches NGOs by name, state, district or sector.
3. Opens a published NGO profile.
4. Views available registration/profile information.
5. Views published funding and expenditure summaries.
6. Reviews available project information.
7. Examines transparency indicators.
8. Opens permitted source references.
9. Checks reporting period and publication date.

**Success outcome:** The citizen understands what information has been publicly disclosed and how it is supported.

**Exception flows:**

- No matching organizations: display a no-results message.
- Funding not disclosed: show Not Available, not zero.
- Source not checked: show the correct verification label.
- Reporting period unavailable: avoid unsupported year comparisons.

## **6.5 Journey J-05: Public Disclosure Approval**

**Actors:** NGO Administrator and Publication Moderator

**Flow:**

1. NGO administrator selects information for public disclosure.
2. System prepares a disclosure draft.
3. NGO administrator reviews the selected fields.
4. NGO submits the draft.
5. Publication moderator checks the content and privacy restrictions.
6. Moderator approves or returns the draft for correction.
7. Approved information is published as a versioned JANVISHWAS snapshot.
8. Citizen-facing pages display the approved version.

**Success outcome:** Only authorized and approved information becomes publicly visible.

**Exception flows:**

- Sensitive document included: block publication until corrected.
- Required source metadata missing: request correction.
- Approval rejected: return draft with a reason.
- Previously published information corrected: publish a new version and preserve the history.

## **6.6 Journey J-06: Donor Project Monitoring**

**Actor:** Donor/CSR Representative

**Priority:** P1

**Flow:**

1. Donor signs in.
2. Opens explicitly shared grants.
3. Selects a funded project.
4. Views permitted grant utilization and reported progress.
5. Opens available milestone evidence.
6. Downloads an authorized report.

**Success outcome:** Donor accesses only information relevant to the permitted funding relationship.

# **7. User Stories**

| ID    | Role                | User Story                                                                                                               | Priority |
| ----- | ------------------- | ------------------------------------------------------------------------------------------------------------------------ | -------- |
| US-01 | NGO Admin           | As an NGO administrator, I want to create an organization profile so I can maintain my NGO information in one workspace. | P0       |
| US-02 | NGO Admin           | I want to upload registration and supporting documents so their source and version can be tracked.                       | P0       |
| US-03 | NGO Finance         | I want to record grants and receipts so I can distinguish awarded funding from received funding.                         | P0       |
| US-04 | NGO Finance         | I want to import expenditure records so I can avoid repetitive manual entry.                                             | P0       |
| US-05 | NGO Finance         | I want to link invoices to expenditure so I can provide supporting evidence.                                             | P0       |
| US-06 | NGO Finance         | I want to see reconciliation results so I can identify inconsistent records.                                             | P0       |
| US-07 | Reviewer            | I want to see assigned findings and their sources so I can investigate efficiently.                                      | P0       |
| US-08 | Reviewer            | I want to request clarification and record decisions so reviews are traceable.                                           | P0       |
| US-09 | NGO Admin           | I want to approve what is submitted for publication so private data is not accidentally disclosed.                       | P0       |
| US-10 | Citizen             | I want to search NGOs by location and sector so I can discover relevant organizations.                                   | P0       |
| US-11 | Citizen             | I want to see funding and expenditure charts so I can understand reported financial activity.                            | P0       |
| US-12 | Citizen             | I want to see source labels and reporting dates so I know the limitations of published information.                      | P0       |
| US-13 | Finance User        | I want AI to suggest fields from an invoice so I can reduce manual entry.                                                | P1       |
| US-14 | Reviewer            | I want plain-language explanations of findings so I can understand why an item requires review.                          | P1       |
| US-15 | Citizen             | I want to ask questions about published NGO information and receive cited answers.                                       | P1       |
| US-16 | Donor               | I want to monitor approved grant utilization and project updates.                                                        | P1       |
| US-17 | NGO Project Manager | I want to report project milestones and upload evidence.                                                                 | P1       |
| US-18 | Reviewer            | I want unusual expenditure candidates to be prioritized without treating them as confirmed misconduct.                   | P2       |

# **8. Functional Requirements**

## **8.1 FR-01: Authentication and Access Control**

**Priority:** P0

### **Requirements**

- FR-01.1: Users must be able to sign in and sign out.
- FR-01.2: Protected workflows must require authentication.
- FR-01.3: The backend must enforce role and organization permissions.
- FR-01.4: NGO members must not access another NGO's private data.
- FR-01.5: Reviewers must only access assigned organizations, grants or cases.
- FR-01.6: Public users must access published JANVISHWAS data without signing in.
- FR-01.7: Invalid or expired sessions must be rejected.
- FR-01.8: Critical account and permission changes must be audited.

### **Acceptance Criteria**

- Authorized users can access their permitted dashboard.
- Unauthorized protected requests are rejected.
- A member of NGO A cannot access NGO B's private records.
- A reviewer without an assignment cannot access the corresponding case.
- Public NGO search works without authentication.

## **8.2 FR-02: NGO Profile Management**

**Priority:** P0

### **Required Fields**

- NGO name.
- Organization type.
- State.
- District.
- Primary sector.
- Contact information necessary for administration.
- Available registration reference.
- Profile submission status.

### **Requirements**

- FR-02.1: Authorized users can create an NGO profile.
- FR-02.2: Authorized users can update editable profile fields.
- FR-02.3: Profiles must belong to a canonical organization record.
- FR-02.4: Submitted registration references must be labelled as self-declared until checked.
- FR-02.5: Relevant changes must be attributable to a user and date.
- FR-02.6: Private profile fields must not automatically appear in JANVISHWAS.

### **Acceptance Criteria**

- Valid profiles can be saved and retrieved.
- Missing required fields produce validation errors.
- A saved profile has a unique identifier.
- The public profile displays only approved fields.

## **8.3 FR-03: Document and Evidence Management**

**Priority:** P0

### **Supported MVP Documents**

- NGO registration evidence.
- Financial invoices.
- Vouchers or receipts.
- Grant agreements.
- Project supporting documents.
- Submitted reports.

### **Requirements**

- FR-03.1: Authorized users can upload supported files.
- FR-03.2: Supported MVP formats are PDF, JPG, JPEG and PNG.
- FR-03.3: Original files must be stored privately.
- FR-03.4: Each file must have an integrity hash and metadata.
- FR-03.5: Documents must support version history.
- FR-03.6: Files must be linked to their organization and, where relevant, grant, expenditure or project.
- FR-03.7: Only authorized users can open private documents.
- FR-03.8: Uploading a document must not automatically imply its authenticity has been verified.

### **Acceptance Criteria**

- A valid document upload succeeds.
- Unsupported files are rejected.
- Document metadata is stored.
- Authorized users can reopen the original.
- Unauthorized users cannot access the file.
- A replacement preserves the previous version.

## **8.4 FR-04: Grants and Funding Management**

**Priority:** P0

### **Requirements**

- FR-04.1: Authorized NGO finance users can create grants.
- FR-04.2: Each grant must record its funding source, amount, currency, purpose and applicable period.
- FR-04.3: Users can record one or more funding receipts.
- FR-04.4: Grants can be associated with projects.
- FR-04.5: The platform must distinguish awarded, received and utilized amounts.
- FR-04.6: Relevant source documents may be attached.

### **Acceptance Criteria**

- Grants can be created and updated by authorized users.
- Funding receipts are recorded against the correct grant.
- Displayed totals agree with the underlying records.
- The system does not represent an undisbursed award as cash received.

## **8.5 FR-05: Project and Budget Management**

**Priority:** P0 for basic projects and budget records; P1 for detailed milestones.

### **Requirements**

- FR-05.1: NGOs can create projects.
- FR-05.2: Projects must have a name, sector, responsible organization and relevant period.
- FR-05.3: Funding allocations can be associated with projects.
- FR-05.4: Project budgets can contain expenditure categories.
- FR-05.5: Authorized users can revise budgets with version history.
- FR-05.6: Detailed milestone progress and outcome evidence will be supported in P1.

### **Acceptance Criteria**

- A project can be linked to funding.
- Budget allocations and expenditure summaries remain consistent.
- Revised budgets do not silently overwrite previous approved amounts.

## **8.6 FR-06: Expenditure Management**

**Priority:** P0

### **Requirements**

- FR-06.1: Authorized finance users can add expenditure records manually.
- FR-06.2: Users can import CSV expenditure files.
- FR-06.3: The system must preview imported records before committing them.
- FR-06.4: Invalid rows must display specific errors.
- FR-06.5: Each expenditure must retain source and reporting-period information.
- FR-06.6: Expenditures can link to evidence documents.
- FR-06.7: Users must be able to correct an entry without destroying relevant history.
- FR-06.8: Repeated imports must not accidentally duplicate committed transactions.

### **Minimum Expenditure Fields**

- Transaction identifier.
- Expense date.
- Description.
- Amount.
- Currency.
- Category.
- Project reference.
- Grant reference, if applicable.
- Invoice or voucher reference, when available.
- Record status.

### **Acceptance Criteria**

- Valid CSV rows can be imported.
- Invalid rows are identified before commit.
- Failed imports do not leave partially corrupted data.
- Duplicate import attempts are handled safely.
- Corrected records remain traceable.

## **8.7 FR-07: Financial Reconciliation — GrantTrace**

**Priority:** P0

### **Requirements**

The platform must calculate and display financial totals using deterministic rules.

Core financial concepts include:

- Grant award amount.
- Funding received.
- Recognized expenditure.
- Remaining award amount.
- Remaining received funds.
- Undisbursed award amount.

The system must not confuse these accounting concepts.

### **Minimum Validation Rules**

| Rule ID | Rule                        | Expected Behavior                                                    |
| ------- | --------------------------- | -------------------------------------------------------------------- |
| RULE-01 | Duplicate invoice reference | Identify potential duplicate references within the applicable scope  |
| RULE-02 | Budget overspend            | Flag expenditure exceeding a configured approved allocation          |
| RULE-03 | Out-of-period expense       | Identify expenses outside configured grant or project dates          |
| RULE-04 | Missing required evidence   | Identify an absent document where the configured requirement applies |
| RULE-05 | Balance mismatch            | Compare reported and calculated balances                             |
| RULE-06 | Invalid transaction values  | Reject invalid dates, amounts or currencies                          |

### **Requirements**

- FR-07.1: Calculations must use precise currency arithmetic.
- FR-07.2: Each finding must identify its triggering rule.
- FR-07.3: Each finding must reference relevant input records.
- FR-07.4: Rules must have identifiable versions.
- FR-07.5: Findings must be described as review candidates, not proof of fraud.
- FR-07.6: Financial calculations must be reproducible using the same inputs and rules.

### **Acceptance Criteria**

- Known test transactions produce the expected totals.
- Seeded duplicate and balance errors generate the correct findings.
- A reviewer can identify the rule, inputs and calculation behind a finding.
- Rerunning unchanged data and rules produces the same financial result.

## **8.8 FR-08: Review Case Management**

**Priority:** P0

### **Requirements**

- FR-08.1: Findings must be available in an authorized review queue.
- FR-08.2: Cases must be associated with the correct organization and scope.
- FR-08.3: Reviewers can inspect supporting records.
- FR-08.4: Reviewers can request clarification.
- FR-08.5: NGOs can respond with explanations and updated evidence.
- FR-08.6: Reviewers can record decisions with reasons.
- FR-08.7: Every important transition must create an audit event.
- FR-08.8: An NGO cannot modify the reviewer's historical decision.

### **Case Statuses**

| Status                  | Meaning                                                           |
| ----------------------- | ----------------------------------------------------------------- |
| New                     | Finding created and awaiting review                               |
| Under Review            | Assigned reviewer is examining the finding                        |
| Clarification Requested | Reviewer has requested additional information                     |
| Response Received       | NGO has supplied a response                                       |
| Resolved                | Reviewer completed the case with a documented resolution          |
| Unsubstantiated         | Reviewer did not find sufficient support for the original concern |
| Escalated               | Reviewer referred the case for further authorized review          |

### **Acceptance Criteria**

- Assigned reviewers can open and process cases.
- Unauthorized users cannot access them.
- All transitions record actor, timestamp and rationale.
- NGO replies and document versions remain associated with the case.
- Closed cases preserve their historical evidence.

## **8.9 FR-09: JANVISHWAS Public NGO Discovery**

**Priority:** P0

### **Requirements**

- FR-09.1: Public users can search published NGOs.
- FR-09.2: Search must support name, state, district and sector.
- FR-09.3: Unpublished organizations must not appear in public results.
- FR-09.4: Each result must link to a published NGO profile.
- FR-09.5: Public profiles must be derived from approved disclosure records.
- FR-09.6: Public search must not expose restricted organization information.

### **Acceptance Criteria**

- Searches return relevant published organizations.
- Search filters work together.
- No-result states are clearly shown.
- Public users cannot access private ledger or documents through search results.

## **8.10 FR-10: JANVISHWAS Transparency Profiles**

**Priority:** P0

### **Profile Sections**

1. Organization overview.
2. Sector and location.
3. Available registration information.
4. Reported funding summary.
5. Reported expenditure breakdown.
6. Published projects.
7. Transparency indicators.
8. Source references.
9. Reporting period and last published date.

### **Requirements**

- FR-10.1: Funding and expenditure values must show their reporting period.
- FR-10.2: Charts must use only approved public information.
- FR-10.3: Reported information must be distinguished from independently checked information.
- FR-10.4: Missing data must not be displayed as zero.
- FR-10.5: Applicable FCRA information may be displayed only when sufficiently sourced and approved.
- FR-10.6: Public indicators must describe disclosure availability and freshness.
- FR-10.7: The system must not generate a single NGO trustworthiness or fraud score.

### **Acceptance Criteria**

- Public charts agree with approved disclosure data.
- All material displayed values have appropriate source and period labels.
- Unavailable fields have neutral labels.
- Private transaction details do not appear on public profiles.

## **8.11 FR-11: Disclosure Approval**

**Priority:** P0

### **Requirements**

- FR-11.1: Authorized NGO users can prepare a disclosure draft.
- FR-11.2: Drafts must clearly show selected public fields.
- FR-11.3: Publication requires an authorized approval action.
- FR-11.4: Publication must produce a versioned public snapshot.
- FR-11.5: Private documents and restricted details must be excluded.
- FR-11.6: Published data can be superseded or retracted through an audited action.

### **Acceptance Criteria**

- Unapproved drafts never appear publicly.
- Publication without the necessary permission fails.
- Published records contain only approved fields.
- A corrected publication creates a new version.

## **8.12 FR-12: Audit Trail**

**Priority:** P0

### **Requirements**

The following actions must be auditable:

- Organization creation and important profile changes.
- Grant and financial record changes.
- Document uploads and version replacements.
- Expense imports and corrections.
- Review assignments and decisions.
- Public disclosure approvals and publication.
- Sensitive permission changes.

Each audit event must identify the action, actor, affected record and time.

### **Acceptance Criteria**

- Critical events are recorded.
- Normal application users cannot rewrite previous audit events.
- Authorized reviewers and administrators can inspect relevant history according to permissions.

# **9. AI and Intelligent Features**

AI functionality will be introduced only where it offers measurable value beyond deterministic processing.

The financial rules engine and core transparency platform must work without an AI service.

## **9.1 AI-01: ProofExtract — Document Extraction**

**Priority:** P1

**Purpose:** Reduce manual data entry from uploaded invoices and vouchers.

### **Requirements**

- Extract text from supported digital PDFs.
- Apply OCR to scanned documents when necessary.
- Suggest invoice number, date, amount and other supported fields.
- Retain source document and page references.
- Show uncertain extraction results.
- Require human confirmation before creating or modifying financial entries.

**Acceptance Criteria:**

- Extracted fields appear as editable suggestions.
- Original evidence remains accessible.
- No unconfirmed extracted value automatically changes the ledger.

## **9.2 AI-02: ExplainMyAlert**

**Priority:** P1

**Purpose:** Explain why a financial record has been flagged.

### **Requirements**

- Present the triggering rule.
- Display actual and expected values.
- Reference associated transaction and evidence IDs.
- Provide a readable explanation.
- Avoid unsupported claims about fraud or intent.

Deterministic explanation templates may be used before introducing a language model.

**Acceptance Criteria:**

- The explanation agrees with the stored calculation.
- Referenced records exist and are accessible to the user.
- Unsupported assertions are omitted.

## **9.3 AI-03: AskJANVISHWAS**

**Priority:** P1

**Purpose:** Allow users to ask natural-language questions about permitted NGO information.

### **Example Questions**

- What funding did this NGO report for the selected financial year?
- How much expenditure was disclosed for education projects?
- Which projects has this NGO publicly reported?
- What information is unavailable in this transparency profile?

### **Requirements**

- Public questions must use approved JANVISHWAS data only.
- Private questions must respect organization and reviewer permissions.
- Answers must reference the supporting records.
- The system must indicate missing or insufficient evidence.
- AI must not retrieve unauthorized documents.
- AI must not make unsupported reputational accusations.

**Acceptance Criteria:**

- Supported answers include valid source references.
- Unsupported questions receive an appropriate insufficient-evidence response.
- Cross-organization private retrieval is blocked.

## **9.4 AI-04: AnomalyLab**

**Priority:** P2 — Research Feature

**Purpose:** Investigate whether statistical or machine-learning methods improve the prioritization of unusual expenditures.

### **Candidate Methods**

- Robust statistical outlier analysis.
- Category-normalized transaction comparisons.
- Isolation Forest evaluation.

### **Requirements**

- Use appropriately authorized datasets.
- Compare models against deterministic baselines.
- Measure false positives.
- Preserve model and experiment versions.
- Treat outputs as review candidates.
- Never automatically determine fraud or funding eligibility.

**Acceptance Criteria:**

- Experiments are reproducible.
- Evaluation reports identify dataset limitations.
- Synthetic-data results are not presented as demonstrated real-world detection accuracy.

# **10. Roles and Permissions**

## **10.1 Role Matrix**

Legend:

- **Manage:** Create, update and perform permitted actions.
- **View:** Read-only within authorized scope.
- **Review:** Inspect evidence and record decisions.
- **Approve:** Authorize public publication.
- **—:** No access.

| Function                       | NGO Admin       | NGO Finance       | Reviewer      | Citizen                | Publication Moderator    | Platform Admin          |
| ------------------------------ | --------------- | ----------------- | ------------- | ---------------------- | ------------------------ | ----------------------- |
| Own NGO profile                | Manage          | View              | Assigned View | Published View         | Disclosure View          | Limited administration  |
| NGO financial records          | View            | Manage            | Assigned View | —                      | Approved aggregates only | —                       |
| Grants and receipts            | View            | Manage            | Assigned View | Published summary only | Approved aggregates only | —                       |
| Private documents              | Own NGO View    | Authorized Manage | Assigned View | —                      | Disclosure review only   | —                       |
| Financial findings             | Own NGO View    | Own NGO View      | Review        | —                      | —                        | —                       |
| Clarification responses        | Manage          | Manage            | Review        | —                      | —                        | —                       |
| Reviewer decisions             | View            | View              | Manage        | —                      | —                        | —                       |
| JANVISHWAS profiles            | View            | View              | View          | View                   | View                     | View                    |
| Disclosure submission          | Manage          | Draft support     | —             | —                      | Review                   | —                       |
| Disclosure approval            | —               | —                 | —             | —                      | Approve                  | —                       |
| User and permission management | Own NGO members | —                 | —             | —                      | —                        | Platform administration |
| Operational monitoring         | —               | —                 | —             | —                      | —                        | Manage                  |

All permissions must be checked by the backend.

## **10.2 Permission Rules**

1. A user may belong to more than one NGO but must have explicitly assigned permissions for each.
2. NGO membership never grants access to another NGO's private data.
3. A reviewer must have an explicit assignment.
4. Publication permission does not provide unrestricted access to internal financial data.
5. A platform administrator must not automatically receive access to every NGO's sensitive documents.
6. A donor may access only explicitly shared grant information.
7. Public API access must be restricted to published records.
8. AI features must inherit the requesting user's access scope.
9. Access revocation must prevent future retrieval of protected records.

# **11. Pages and Screens**

## **11.1 Public JANVISHWAS Screens**

| Screen ID | Screen                    | Main Content                                          | Priority |
| --------- | ------------------------- | ----------------------------------------------------- | -------- |
| PUB-01    | Public Home               | Platform purpose, NGO search, navigation              | P0       |
| PUB-02    | NGO Search Results        | NGO cards, state/district/sector filters              | P0       |
| PUB-03    | NGO Public Profile        | Organization information, sources and reporting dates | P0       |
| PUB-04    | Funding Transparency      | Published funding summaries                           | P0       |
| PUB-05    | Expenditure Transparency  | Approved category-wise expenditure charts             | P0       |
| PUB-06    | Published Projects        | Public project descriptions and reported information  | P0       |
| PUB-07    | Transparency Indicators   | Disclosure availability and source freshness          | P0       |
| PUB-08    | Public Correction Request | Submit factual correction requests                    | P1       |

The public NGO profile may display PUB-04 through PUB-07 as sections or tabs rather than separate pages.

## **11.2 NGO Screens**

| Screen ID | Screen              | Main Content                                          | Priority |
| --------- | ------------------- | ----------------------------------------------------- | -------- |
| NGO-01    | NGO Dashboard       | Organization overview, grants, pending findings       | P0       |
| NGO-02    | NGO Profile         | Organization information and registration references  | P0       |
| NGO-03    | Documents           | File uploads, metadata, version history               | P0       |
| NGO-04    | Grants              | Grant list and funding details                        | P0       |
| NGO-05    | Grant Detail        | Award, receipts, allocations and expenditure summary  | P0       |
| NGO-06    | Projects            | Basic projects and budgets                            | P0       |
| NGO-07    | Expenditure Ledger  | Transaction list, filters, editing and evidence links | P0       |
| NGO-08    | Expense Import      | CSV upload, preview, validation, commit results       | P0       |
| NGO-09    | Reconciliation      | Balances and rule-based findings                      | P0       |
| NGO-10    | Clarification Inbox | Reviewer questions and NGO replies                    | P0       |
| NGO-11    | Disclosure Manager  | Public-data draft, submission and status              | P0       |
| NGO-12    | Team Management     | Organization member access                            | P0       |
| NGO-13    | Milestone Tracker   | Project progress and evidence                         | P1       |

## **11.3 Reviewer Screens**

| Screen ID | Screen                     | Main Content                                | Priority |
| --------- | -------------------------- | ------------------------------------------- | -------- |
| REV-01    | Reviewer Dashboard         | Assigned cases and basic workload summary   | P0       |
| REV-02    | Case Queue                 | Findings, statuses and filters              | P0       |
| REV-03    | Case Detail                | Rule, calculations, supporting evidence     | P0       |
| REV-04    | Clarification and Decision | NGO replies, notes, review outcome          | P0       |
| REV-05    | Evidence History           | Document versions and relevant audit events | P0       |
| REV-06    | Reports                    | Scoped export and review summaries          | P1       |

## **11.4 Publication and Administration Screens**

| Screen ID | Screen              | Main Content                                         | Priority |
| --------- | ------------------- | ---------------------------------------------------- | -------- |
| ADM-01    | Publication Queue   | Pending public disclosure requests                   | P0       |
| ADM-02    | Disclosure Review   | Proposed fields, source metadata and approval action | P0       |
| ADM-03    | User Administration | User status and access assignments                   | P0       |
| ADM-04    | System Activity     | Operational and audit summaries                      | P1       |

## **11.5 Donor Screens**

**Priority:** P1

- Donor dashboard.
- Shared grants.
- Funded project detail.
- Project progress and approved evidence.
- Authorized reports.

# **12. Information Architecture**

## **12.1 Public Navigation**

- Home
- Explore NGOs
- NGO Profile
  - Overview
  - Funding
  - Expenditure
  - Projects
  - Transparency
  - Sources
- About Platform

## **12.2 NGO Navigation**

- Dashboard
- Organization Profile
- Documents
- Grants
- Projects
- Expenditures
- Reconciliation
- Clarification Requests
- Public Disclosures
- Team

## **12.3 Reviewer Navigation**

- Dashboard
- Assigned Cases
- Case Details
- Evidence
- Review History
- Reports (P1)

## **12.4 Administration Navigation**

- Users and Access
- Reviewer Assignments
- Publication Queue
- System Activity

Navigation must be role-specific. Users must not see inaccessible actions presented as available functionality.

# **13. Data Requirements**

## **13.1 Core Data Entities**

| Entity                    | Purpose                              | Key Data                                        |
| ------------------------- | ------------------------------------ | ----------------------------------------------- |
| User                      | Authentication and user identity     | ID, email, status                               |
| Organization              | Canonical NGO identity               | ID, name, type, location, sector                |
| Organization Membership   | NGO-specific permissions             | User, organization, role                        |
| Reviewer Assignment       | Authorized review scope              | Reviewer, organization, grant/project, validity |
| Document                  | Supporting evidence                  | Owner, category, status                         |
| Document Version          | Preserve uploaded originals          | Version, storage reference, checksum, timestamp |
| Project                   | NGO project information              | Organization, title, sector, dates              |
| Grant                     | Funding agreement                    | Organization, amount, currency, source, period  |
| Funding Receipt           | Received funds                       | Grant, amount, receipt date                     |
| Project Budget/Allocation | Funding distribution                 | Project, grant, category, amount, version       |
| Expenditure               | Financial transaction                | Amount, date, category, grant, project          |
| Import Batch              | Expense file import                  | File, status, row counts, imported by           |
| Rule Run                  | Validation execution                 | Rule version, inputs, execution date            |
| Finding                   | Identified discrepancy               | Rule, evidence references, observed values      |
| Review Case               | Human investigation                  | Finding, reviewer, status                       |
| Review Event              | Reviewer action history              | Actor, action, reason, timestamp                |
| Public Snapshot           | Approved JANVISHWAS publication      | Organization, version, publication date         |
| Public Disclosure Fact    | Public financial/profile information | Field, value, period, source status             |
| Source Record             | Source provenance                    | Origin, URL/reference, observed date            |
| Audit Event               | Sensitive action history             | Actor, action, object, timestamp                |

Detailed P1 entities may be added for milestone tracking, donor-sharing permissions and AI processing results.

## **13.2 Data Ownership**

- NGO operational records belong to the relevant organization workspace.
- Review findings belong to an explicitly scoped review workflow.
- Public data is a controlled publication derived from permitted records.
- Donor data access must be based on explicit sharing permissions.
- Original evidence and versions must remain traceable to their source.

## **13.3 Mandatory Data Validation**

The system must validate:

- Required fields.
- Date formats.
- Numeric amounts.
- Currency.
- Organization ownership.
- Referenced grant/project existence.
- Record-level access permissions.
- File type and size.
- Duplicate import attempts.
- Valid case status transitions.

## **13.4 Source and Verification States**

The platform must distinguish these concepts:

| Status                   | Meaning                                                      |
| ------------------------ | ------------------------------------------------------------ |
| NGO Submitted            | Supplied by the organization                                 |
| Reviewed for Consistency | Checked against available records for consistency            |
| External Source Observed | Observed from a specified external source on a recorded date |
| Published                | Approved for public visibility                               |
| Not Available            | Information is not present                                   |
| Not Assessed             | Information has not yet been evaluated                       |
| Not Applicable           | A requirement does not apply based on documented context     |

These labels must not be collapsed into a simple verified/unverified or pass/fail judgment.

## **13.5 Financial Data Requirements**

The platform must distinguish:

- Awarded amount.
- Received amount.
- Approved allocation.
- Recognized expenditure.
- Documented adjustments.
- Remaining awarded funds.
- Remaining received funds.

Financial values must retain their currency and reporting period.

For the initial MVP, single-currency INR grant records are assumed unless the Product Owner approves multi-currency requirements.

## **13.6 Public Data Protection**

JANVISHWAS must not directly publish:

- Private invoice files.
- Complete internal ledgers.
- Beneficiary personal information.
- Private donor details.
- Unpublished financial reports.
- Internal reviewer notes.
- Unresolved review findings.
- Restricted document storage paths.

Only approved, public-safe information may be exposed.

## **13.7 Data Retention**

Exact retention periods require approval based on the intended deployment and legal context.

Until approved:

- Use only synthetic or explicitly authorized pilot information.
- Collect the minimum necessary personal data.
- Retain critical review and publication histories according to a documented pilot policy.
- Define deletion, correction and export procedures before accepting real organizational data.

# **14. External Integrations**

## **14.1 Integration Principles**

No external government integration is required for the initial MVP.

The platform must function using authorized manual records, uploaded evidence and synthetic demonstration data.

Integration must not be presented as operational until access, terms and technical feasibility have been verified.

## **14.2 Candidate Sources**

| Integration/Source               | Intended Use                       | MVP Approach                            | Status              |
| -------------------------------- | ---------------------------------- | --------------------------------------- | ------------------- |
| NGO-DARPAN                       | NGO identity reference             | Manual identifier and source reference  | No live API assumed |
| FCRA Online Services             | Applicable FCRA information        | Manual timestamped source observation   | No live API assumed |
| e-Anudaan/Relevant Grant Portals | Grant context and approved records | User-provided authorized information    | No live API assumed |
| data.gov.in                      | Public contextual datasets         | Evaluate only if useful and permitted   | Optional            |
| NGO Annual Reports               | Reported funding and activities    | Authorized document uploads             | Supported           |
| CSV Files                        | Financial import                   | Direct upload                           | MVP                 |
| PDF/Image Documents              | Evidence management                | Private upload                          | MVP                 |
| Email Notifications              | Account and workflow alerts        | Configure later                         | P1                  |
| AI Model Provider                | Extraction or cited Q&A            | Provider selection after privacy review | P1                  |

## **14.3 Integration Failure Requirements**

If an external source is unavailable:

- Do not label cached information as live data.
- Display the last known observation date when relevant.
- Allow authorized manual entry with a clear source label.
- Do not silently change a previously reviewed status.
- Record processing errors where necessary.

# **15. Loading, Empty and Error States**

All main screens must provide meaningful feedback.

## **15.1 Loading States**

| Screen/Action          | Required Loading Behavior                                  |
| ---------------------- | ---------------------------------------------------------- |
| Login                  | Disable repeated submission; show progress                 |
| NGO Dashboard          | Loading skeleton or concise loading message                |
| NGO Search             | Display search loading indicator                           |
| Document Upload        | Show upload status                                         |
| CSV Import             | Show validation and import progress                        |
| Reconciliation         | Indicate calculation in progress                           |
| Case Detail            | Indicate case/evidence loading                             |
| Disclosure Publication | Show processing state and prevent duplicate actions        |
| AI Request (P1)        | Display processing state and cancellation/failure feedback |

## **15.2 Empty States**

| Condition              | Message/Behavior                                              |
| ---------------------- | ------------------------------------------------------------- |
| No NGOs found          | "No NGOs match your search." Offer filter reset               |
| No grants              | "No grants added yet." Show authorized creation action        |
| No expenditure         | "No expenditure records available for this period."           |
| No cases               | "No review cases match the selected filters."                 |
| No published funding   | "No public funding information is available for this period." |
| No published projects  | "No project information has been published."                  |
| No supporting evidence | "No supporting document is linked to this record."            |
| No assigned reviews    | "You have no assigned review cases."                          |
| Missing public source  | Show source unavailable/not assessed status                   |

Missing data must never be interpreted as an amount of zero unless an actual reported zero exists.

## **15.3 Error States**

| Error                          | Expected Response                                                     |
| ------------------------------ | --------------------------------------------------------------------- |
| Invalid login                  | Show a clear authentication error without revealing account existence |
| Session expired                | Request sign-in again                                                 |
| Permission denied              | Display an access-denied message                                      |
| Invalid file type              | State allowed formats                                                 |
| Oversized file                 | Explain configured upload limit                                       |
| Malformed CSV                  | Show row and validation problem                                       |
| Duplicate import               | Warn and prevent duplicate commit                                     |
| Network failure                | Provide a safe retry action                                           |
| Internal server error          | Show non-technical error and log diagnostic details privately         |
| Reconciliation failure         | Preserve existing records and show failure status                     |
| Document unavailable           | Display unavailable-evidence state                                    |
| AI answer unsupported          | Indicate insufficient source evidence                                 |
| Publication validation failure | Identify fields requiring correction                                  |

## **15.4 Form Behavior**

All forms should:

- Identify required fields.
- Preserve valid entered data after validation errors.
- Show errors near affected inputs.
- Prevent accidental duplicate submissions.
- Confirm important destructive or publication actions.
- Distinguish successful save from pending review or publication.

# **16. Non-Functional Requirements**

## **16.1 Security**

**Priority:** Mandatory

- Authentication for protected workflows.
- Backend-enforced authorization.
- Organization and record-level isolation.
- Secure password handling.
- Private document storage.
- Encryption in transit.
- Secure handling of secrets.
- File validation and safe document retrieval.
- Audit logging for critical actions.
- Appropriate API rate limiting.
- Prevention of unauthorized direct-object access.

**Acceptance:** Defined negative authorization tests must prevent cross-NGO, cross-reviewer and unauthorized public access.

## **16.2 Performance**

The following are provisional engineering targets, not demonstrated results.

| Area               | Proposed Target                                                      |
| ------------------ | -------------------------------------------------------------------- |
| Ordinary read APIs | p95 response time below 500 ms under a documented light-load test    |
| Public NGO search  | Responsive for the agreed demonstration dataset                      |
| CSV import         | Validated processing with visible progress and no partial corruption |
| Document upload    | Clear progress and final success/failure feedback                    |
| AI processing      | Asynchronous or visibly long-running when necessary                  |

OCR, AI inference and large exports are excluded from the ordinary read API target.

Actual targets must be revisited after infrastructure and dataset sizes are approved.

## **16.3 Reliability**

- Critical financial writes must be transactional.
- Repeated import requests must not duplicate data.
- Failed processing must have a recoverable state.
- Document upload failures must not create misleading evidence status.
- Rule execution must be reproducible.
- A database backup and restore procedure must be tested before real pilot deployment.

## **16.4 Usability**

- Responsive desktop and mobile-browser layouts.
- Consistent page navigation.
- Clear status labels.
- Readable charts with units and periods.
- Appropriate error feedback.
- Keyboard-accessible primary actions.
- No unnecessary repeated data entry.

## **16.5 Accessibility**

Target WCAG 2.2 AA for supported screens where practicable.

Requirements include:

- Semantic headings.
- Keyboard navigation.
- Visible focus states.
- Sufficient contrast.
- Form labels and error descriptions.
- Charts with readable labels and text alternatives.

## **16.6 Maintainability**

- Clear separation of UI, business rules, data access and AI functionality.
- Shared canonical data model.
- Versioned database changes.
- Documented API contracts.
- Automated tests for critical workflows.
- No duplicated NGO records across TrustSetu360 and JANVISHWAS.

## **16.7 Privacy**

- Minimize personal-data collection.
- Restrict access by role and purpose.
- Separate public and private data.
- Review third-party AI data-processing conditions before integrating providers.
- Provide appropriate data correction and deletion processes.
- Record relevant source and reporting dates.

Applicable Indian privacy obligations must be assessed before deploying with real personal data.

## **16.8 Observability**

The platform should record:

- Application errors.
- Failed import jobs.
- Failed document processing.
- Rule execution failures.
- Critical permission changes.
- Publication failures.

Sensitive document contents and authentication secrets must not be written to ordinary logs.

# **17. Core Business Rules**

## **BR-01: One Canonical NGO Identity**

An NGO must have one canonical organization record within the platform.

JANVISHWAS public profiles must reference this canonical record through an approved public snapshot.

## **BR-02: Financial Status Accuracy**

Awarded, received and utilized amounts must be separate.

The system must not present an award balance as a bank balance.

## **BR-03: Review Findings Are Not Fraud Determinations**

A validation finding means that a configured condition requires attention.

It must not automatically result in an allegation, sanction or public negative rating.

## **BR-04: Evidence Must Retain Provenance**

Every relevant document or imported record must retain sufficient information to identify its origin and version.

## **BR-05: Public Disclosure Requires Approval**

Private NGO records must not automatically become publicly visible.

## **BR-06: Missing Is Different from Zero**

Unknown, not available, not assessed and reported zero must remain different data states.

## **BR-07: FCRA Is Context-Specific**

FCRA information should be presented only where relevant, with accurate source and date labels.

The absence of FCRA registration must not automatically produce a general NGO non-compliance finding.

## **BR-08: Financial Corrections Must Be Traceable**

Corrections must preserve the original import or prior state where needed for auditability.

## **BR-09: Review Decisions Require Human Action**

An AI result or deterministic rule may initiate a review candidate but must not finalize a serious review decision.

## **BR-10: Public Figures Must Agree with Approved Snapshots**

Charts, summaries and downloadable public information must derive from the same approved publication data.

## **BR-11: Role-Based AI Access**

AI retrieval must follow the same access boundaries as ordinary application features.

## **BR-12: Source Status Must Not Be Inflated**

Uploaded evidence, a document hash or a portal observation must not be described as formal certification without the required authority.

# **18. MVP Scope**

## **18.1 MVP Objective**

Build one complete operational flow demonstrating that NGO financial records can be organized, checked, reviewed and selectively published.

The MVP should prove the product's core value before adding complex AI or integrations.

## **18.2 In Scope — P0**

| Area                | MVP Deliverable                                         |
| ------------------- | ------------------------------------------------------- |
| Authentication      | Secure sign-in, sign-out and access control             |
| NGO Profile         | Create, update and view organization information        |
| Documents           | Secure upload, access and version metadata              |
| Grants              | Award and receipt recording                             |
| Projects            | Basic project records and budget allocations            |
| Expenditure         | Manual entry and CSV import                             |
| Reconciliation      | Deterministic financial checks                          |
| Findings            | Explainable rule-based discrepancy records              |
| Reviewer Workflow   | Assigned queue, clarification and decisions             |
| Audit Trail         | Critical action history                                 |
| JANVISHWAS          | Public NGO search and transparency profiles             |
| Financial Charts    | Approved funding and expenditure summaries              |
| Disclosure Approval | Draft, review, approve and publish                      |
| Permissions         | Public/private data separation                          |
| Testing             | Core functional, data integrity and authorization tests |

## **18.3 Out of Scope for MVP — P1/P2**

- Full AI-based invoice extraction.
- Generative AI chatbot.
- Isolation Forest anomaly detection.
- Automated government portal integrations.
- Full donor management portal.
- Advanced project impact evaluation.
- Multilingual AI functionality.
- Large-scale cross-NGO comparisons.
- Native mobile applications.
- Direct payment or banking integrations.
- Automated statutory compliance conclusions.
- AI-generated organization trust scores.

These features may be introduced after the MVP and only when their dependencies are satisfied.

## **18.4 Recommended Implementation Phases**

### **Phase 1: Foundation**

- Project setup.
- Authentication.
- Organizations and roles.
- Database structure.
- Private document storage.
- Initial screens.

### **Phase 2: Financial Core**

- Projects and grants.
- Receipts and allocations.
- Expenditure entry.
- CSV import.
- Deterministic reconciliation.

### **Phase 3: Review Workflow**

- Findings and case queue.
- Evidence drill-down.
- Clarification workflow.
- Reviewer decisions.
- Audit trail.

### **Phase 4: JANVISHWAS**

- Published NGO search.
- NGO transparency profiles.
- Financial charts.
- Disclosure approval.
- Source metadata.

### **Phase 5: Stabilization**

- End-to-end tests.
- Permission tests.
- Data-quality tests.
- Accessibility checks.
- Demonstration dataset.
- Documentation.

### **Phase 6: Post-MVP AI and Expansion**

- OCR and human-reviewed extraction.
- Source-grounded AI assistance.
- Donor visibility.
- Advanced project evidence.
- Statistical anomaly experiments.

# **19. MVP Success Criteria**

The following are proposed acceptance targets, not achievements.

| ID    | Success Criterion                       | Measurement                                                     |
| ----- | --------------------------------------- | --------------------------------------------------------------- |
| SC-01 | NGO onboarding works end-to-end         | Complete a scripted profile creation test                       |
| SC-02 | Grant and expenditure recording works   | Create grant, receipts, expenses and linked evidence            |
| SC-03 | Import validation is reliable           | Invalid test rows receive specific errors                       |
| SC-04 | Reconciliation calculations are correct | All curated arithmetic test cases produce expected results      |
| SC-05 | Seeded validation findings are detected | All predefined deterministic rule fixtures pass                 |
| SC-06 | Findings are explainable                | Each finding identifies rule, inputs and relevant evidence      |
| SC-07 | Review workflow is complete             | Reviewer requests clarification, NGO responds, reviewer decides |
| SC-08 | Auditability is demonstrated            | All critical scripted state changes produce audit events        |
| SC-09 | JANVISHWAS public profile works         | Search and view an approved profile with source metadata        |
| SC-10 | Private data remains protected          | Defined cross-role and cross-organization access tests pass     |
| SC-11 | Publication approval works              | Unapproved information cannot appear in public responses        |
| SC-12 | Demo is reproducible                    | A clean environment can run the documented demonstration        |

## **19.1 Suggested Research Metrics**

For later evaluation, measure:

- Time required to locate relevant financial evidence.
- Time required to review a seeded discrepancy.
- Number of incorrect or incomplete imports identified.
- Percentage of findings with usable evidence references.
- Reviewer understanding of generated findings.
- False-positive burden from anomaly experiments.
- User task-completion rate.
- Correctness of public disclosure restrictions.

Any claim of improved productivity must be supported by an actual comparison study.

# **20. MVP Definition of Done**

The MVP is complete only when:

- All P0 workflows function end-to-end.
- The project starts from a documented clean setup.
- Authentication and required roles work.
- Organization-level permissions are enforced by the backend.
- A sample NGO can be created.
- A sample grant and project can be created.
- Receipts and expenditure can be entered.
- A CSV file can be previewed, validated and committed.
- Supporting documents can be uploaded and reopened by authorized users.
- Financial reconciliation produces correct values.
- Seeded discrepancies create findings.
- A reviewer can investigate and close a case.
- NGO clarification history is preserved.
- Critical changes appear in the audit trail.
- A publication moderator can approve a disclosure.
- Citizens can search and open the approved JANVISHWAS profile.
- Public pages do not expose private invoices or ledger rows.
- Loading, empty and error states are implemented.
- Core automated tests pass.
- A documented demonstration dataset is available.

# **21. Demonstration Scenario**

## **Scenario: Community Water Access Project**

**Dataset Type:** Synthetic demonstration data.

### **Step 1: NGO Registration**

Create a fictional NGO with organization identity, sector and reporting information.

### **Step 2: Grant Creation**

Create a water-access project and a funding grant.

Example figures:

- Grant award: ₹12,00,000.
- Funding received: ₹10,00,000.
- Recognized expenditure: ₹7,60,000.
- No adjustments.

Expected calculations:

- Remaining award amount: ₹4,40,000.
- Remaining received funds: ₹2,40,000.
- Undisbursed award amount: ₹2,00,000.

### **Step 3: Financial Import**

Import a sample expenditure CSV containing:

- Normal expenditure.
- Repeated invoice reference.
- Expense outside the project period.
- Missing supporting evidence.
- A legitimate high-value expense.

### **Step 4: Reconciliation**

Run the configured financial validation rules.

The platform identifies defined discrepancies while allowing legitimate unusual activity to remain explainable.

### **Step 5: Reviewer Investigation**

Reviewer opens a finding, examines the relevant records and requests clarification.

### **Step 6: NGO Clarification**

NGO uploads an explanation or corrected evidence.

### **Step 7: Reviewer Decision**

Reviewer records an outcome and rationale.

### **Step 8: Public Publication**

NGO submits selected funding and project information for JANVISHWAS publication.

Publication moderator approves the permitted aggregate data.

### **Step 9: Citizen View**

Citizen searches the fictional NGO and views:

- NGO profile.
- Sector and location.
- Published project information.
- Funding and expenditure summaries.
- Source labels.
- Reporting period.
- Transparency indicators.

### **Expected Demonstration Result**

The project demonstrates the complete relationship between organization information, funding, expenditure, evidence, review and public disclosure without claiming that synthetic results establish real-world fraud-detection performance.

# **22. Technical Direction**

This section defines implementation constraints rather than code-level design.

## **22.1 Recommended Architecture**

**Architecture:** Modular monolith with clearly separated domain modules.

**Recommended stack:**

| Layer                    | Technology                                               | Status   |
| ------------------------ | -------------------------------------------------------- | -------- |
| Frontend                 | React + TypeScript                                       | Proposed |
| UI                       | Tailwind CSS or equivalent accessible component approach | Proposed |
| Backend                  | Python + FastAPI                                         | Proposed |
| Database                 | PostgreSQL                                               | Proposed |
| Private Document Storage | Private object storage                                   | Proposed |
| Background Processing    | Python worker where needed                               | P1       |
| Financial Validation     | Deterministic, versioned Python rules                    | Required |
| AI/ML                    | Python-based document processing and optional ML tools   | P1/P2    |
| Deployment               | Docker Compose for local development                     | Proposed |

The stack follows the previously prepared project architecture and is suitable for a small development team.

## **22.2 Architectural Constraints**

- TrustSetu360 and JANVISHWAS must share organization identifiers.
- Public information must be served from an approved publication representation.
- Business rules must not depend on frontend calculations.
- Financial amounts must use precise arithmetic.
- Permissions must be enforced before accessing sensitive data.
- AI must not bypass application authorization.
- File storage must not expose private documents through predictable public links.
- Critical workflow changes must be auditable.
- Avoid microservices and Kubernetes in the initial implementation.

# **23. Risks and Mitigation**

| Risk                               | Impact | Mitigation                                              |
| ---------------------------------- | ------ | ------------------------------------------------------- |
| No real NGO dataset                | High   | Use labelled synthetic data, seek consented pilot later |
| Incorrect financial interpretation | High   | Versioned formulas and reviewed accounting assumptions  |
| Unauthorized data access           | High   | Role and record-level permissions, security tests       |
| Public disclosure leaks            | High   | Separate approved public snapshots                      |
| Misleading NGO conclusions         | High   | Neutral indicators and human-reviewed findings          |
| AI hallucination                   | High   | Source-grounded answers and abstention                  |
| Unreliable government integration  | Medium | Manual source references; integrations optional         |
| OCR extraction errors              | Medium | Human confirmation before accepting values              |
| Incomplete records                 | Medium | Explicit missing/unassessed statuses                    |
| Scope expansion                    | High   | Enforce P0/P1/P2 priorities                             |
| Small-team delivery constraints    | High   | Focus on one complete vertical workflow                 |
| Inadequate review dataset          | High   | Evaluate rules first, defer unsupported ML claims       |

# **24. Assumptions**

The following assumptions are not confirmed requirements. They must be reviewed by the Product Owner.

| ID   | Assumption                                                         | Impact                                                         |
| ---- | ------------------------------------------------------------------ | -------------------------------------------------------------- |
| A-01 | Initial deployment is a controlled academic/research pilot         | No production government authority is assumed                  |
| A-02 | Initial team consists of approximately four developers             | Requires a small, modular MVP                                  |
| A-03 | Development budget favors open-source technologies                 | Avoids expensive infrastructure dependencies                   |
| A-04 | Initial interface language is English                              | Hindi and Marathi can be P1/P2                                 |
| A-05 | Initial financial records use INR                                  | Multi-currency accounting can be deferred                      |
| A-06 | Synthetic data will be available for development and demonstration | Core testing does not depend on government access              |
| A-07 | Real NGO records require documented authorization                  | Privacy and access review precedes real-data use               |
| A-08 | Government users represent authorized pilot reviewers              | No implied statutory powers                                    |
| A-09 | Public disclosure requires a designated publication moderator      | Supports separation between private records and public data    |
| A-10 | Donor-specific features are post-MVP                               | Initial effort remains focused on NGO/reviewer/public workflow |
| A-11 | AI functionality is not necessary for basic financial correctness  | System can operate when AI services are unavailable            |
| A-12 | One unified web application is sufficient for MVP                  | No separate JANVISHWAS backend or mobile application           |

# **25. Decisions Requiring Product Owner Approval**

These decisions must be confirmed before implementation of the affected functionality.

| ID   | Decision                                        | Recommended Default                             | Approval Status   |
| ---- | ----------------------------------------------- | ----------------------------------------------- | ----------------- |
| D-01 | Final project name                              | TrustSetu360 with integrated JANVISHWAS         | Pending           |
| D-02 | Included NITI-SETU module                       | JANVISHWAS only                                 | Confirmed by User |
| D-03 | Initial deployment purpose                      | Academic/research prototype                     | Pending           |
| D-04 | Initial target users                            | NGO, authorized reviewer and citizen            | Pending           |
| D-05 (`PRD-D-05`) | Donor module release *(distinct from `DECISIONS.md D-05` Reviewer assignment authority)* | P1                                              | Pending           |
| D-06 | Public disclosure approval owner                | Designated publication moderator                | Pending           |
| D-07 | Real NGO dataset availability                   | Synthetic first; consented pilot later          | Pending           |
| D-08 | MVP financial currency                          | INR only                                        | Pending           |
| D-09 | MVP languages                                   | English                                         | Pending           |
| D-10 | AI rollout                                      | OCR and grounded assistance after financial MVP | Pending           |
| D-11 | Preferred technology stack                      | React, TypeScript, FastAPI, PostgreSQL          | Pending           |
| D-12 | Maximum document upload size                    | Set after infrastructure review                 | Pending           |
| D-13 | Record and audit retention period               | Define before real-data deployment              | Pending           |
| D-14 | Reviewer assignment authority                   | Explicitly authorized pilot administrator       | Pending           |
| D-15 | Eligible public financial fields                | Approved aggregated fields only                 | Pending           |
| D-16 (`PRD-D-16`) | Whether real external integrations are required *(distinct from `DECISIONS.md D-16` Localization)* | None for MVP                                    | Pending           |

## **Decision Policy**

Until a pending decision is approved:

1. The coding agent may implement internal components that do not depend on that decision.
2. The coding agent must use the documented recommended default for local synthetic demonstration work where safe.
3. The coding agent must not assume access to real NGO data, government systems or regulated workflows.
4. A decision with material privacy, legal, financial or publication impact must not be silently finalized.
5. Approved changes must update this PRD before dependent implementation proceeds.

# **26. Product Acceptance Tests**

The following scenarios are mandatory for the initial release.

| Test ID | Scenario                                     | Expected Result                             |
| ------- | -------------------------------------------- | ------------------------------------------- |
| AT-01   | NGO A attempts to access NGO B's ledger      | Access denied                               |
| AT-02   | Reviewer opens a case outside assigned scope | Access denied                               |
| AT-03   | User uploads unsupported file                | Upload rejected with reason                 |
| AT-04   | User imports CSV with invalid amount         | Row-specific validation error               |
| AT-05   | User repeats committed import                | No duplicated expenditure                   |
| AT-06   | Duplicate invoice reference exists           | Explainable finding generated               |
| AT-07   | Grant balance calculated                     | Matches expected accounting result          |
| AT-08   | Reviewer requests clarification              | NGO can see and respond                     |
| AT-09   | Reviewer records final decision              | Audit history preserved                     |
| AT-10   | NGO changes an earlier financial entry       | Relevant previous version remains traceable |
| AT-11   | Citizen searches published NGOs              | Only published results appear               |
| AT-12   | Citizen attempts private document access     | Access denied                               |
| AT-13   | Unapproved disclosure exists                 | Data does not appear publicly               |
| AT-14   | Moderator approves disclosure                | New public snapshot becomes available       |
| AT-15   | Public data field is unavailable             | Displayed as unavailable, not zero          |
| AT-16   | FCRA has not been assessed                   | No unsupported non-compliance claim         |
| AT-17   | AI asks for unauthorized records (P1)        | Retrieval denied or safely refused          |
| AT-18   | AI cannot support a response (P1)            | Indicates insufficient evidence             |

# **27. Release Strategy**

## **MVP Release**

**Purpose:** Demonstrate an end-to-end evidence-linked NGO accountability and transparency workflow.

**Mandatory functional areas:**

- Organization management.
- Grants and finance.
- Documents and evidence.
- Deterministic reconciliation.
- Reviewer cases.
- JANVISHWAS public profiles.
- Publication control.
- Basic security and auditability.

## **Release 1.1**

**Purpose:** Improve operational efficiency.

Candidate features:

- OCR-assisted document entry.
- Plain-language finding explanations.
- Donor grant visibility.
- Project milestones.
- Basic reporting exports.
- Selected notifications.

## **Release 1.2**

**Purpose:** Add safe contextual intelligence.

Candidate features:

- AskJANVISHWAS with source references.
- Permission-scoped private assistance.
- Better source metadata and publication comparisons.
- Tested multilingual summaries.

## **Research Release**

**Purpose:** Evaluate advanced anomaly-prioritization methods.

Candidate features:

- Robust statistical anomaly detection.
- Isolation Forest experiments.
- Model comparison reports.
- False-positive analysis.
- Reviewer workload evaluation.

Release sequencing can change after product validation, but P1/P2 functionality must not destabilize the completed MVP.

# **28. Dependencies and Constraints**

## **28.1 Essential Dependencies**

- Approved scope and role definitions.
- Agreed organization and financial data model.
- Synthetic demonstration dataset.
- Secure file storage.
- Reliable transaction validation.
- Defined reviewer assignment process.
- Defined public disclosure approval process.
- Automated security tests.

## **28.2 Optional Dependencies**

- Real NGO pilot data.
- Official source integrations.
- AI provider.
- OCR infrastructure.
- Donor participation.
- Multilingual review resources.

The MVP must not depend on optional integrations being available.

## **28.3 Team Constraints**

The project should be designed for a small development team.

Engineering decisions must favor:

- Limited initial scope.
- Reusable UI components.
- A shared backend.
- A shared database.
- Straightforward deployment.
- Simple, testable business rules.
- Minimal operational complexity.

# **29. Instructions for the Coding Agent**

This PRD is the authoritative product-level specification for TrustSetu360 × JANVISHWAS.

## **29.1 Required Behavior**

The coding agent must:

1. Read this PRD before creating or changing product functionality.
2. Implement P0 requirements before P1/P2 features.
3. Preserve the product's single canonical NGO model.
4. Integrate only JANVISHWAS from the original NITI-SETU project.
5. Keep public disclosures separate from private operational records.
6. Apply permissions on the backend.
7. Implement financial correctness through deterministic rules.
8. Preserve document and review provenance.
9. Add loading, empty, validation and error states.
10. Write relevant automated tests for each critical workflow.
11. Avoid unapproved external integrations.
12. Respect documented assumptions and unresolved approvals.
13. Avoid introducing unrelated features or architecture.
14. Keep documentation consistent with approved product decisions.

## **29.2 Prohibited Behavior**

The coding agent must not:

- Reintroduce NYAYASETU.
- Build a second NGO identity database for JANVISHWAS.
- Invent government API credentials or integration availability.
- Present synthetic data as genuine NGO financial records.
- Publish private transactions without approval.
- Convert anomaly scores into fraud allegations.
- Treat uploaded certificates as automatically authenticated.
- Allow AI to change financial records without an authorized human action.
- Implement complex distributed infrastructure without a documented requirement.
- Add features simply because they are technically possible.

## **29.3 Requirement Change Process**

Any material new feature must include:

- Problem being solved.
- Affected users.
- Functional requirements.
- Priority.
- Data implications.
- Permission implications.
- Acceptance criteria.
- Product Owner approval where necessary.

Material changes must update this PRD before implementation.

## **29.4 Supporting Documents**

The existing project design documents may be consulted for technical detail:

- `MASTER_PROJECT_BLUEPRINT.md`
- `feature.md`
- `ROLE_WORKFLOWS.md`
- `PROJECT_STRUCTURE.md`
- `DATA_MODEL_AND_APIS.md`
- `AI_ML_DESIGN.md`
- `SECURITY_AND_GOVERNANCE.md`
- `IMPLEMENTATION_ROADMAP.md`

If a supporting document conflicts with this PRD, this PRD takes precedence unless the Product Owner explicitly approves a revision.

# **30. Final Product Definition**

TrustSetu360 is an evidence-linked NGO accountability and transparency platform that combines private organizational workflows, financial reconciliation, authorized review and approved public disclosure.

**TrustSetu360 Core** manages NGO profiles, grants, budgets, expenditure, documents, discrepancies and reviewer workflows.

**JANVISHWAS** provides public NGO discovery, reported funding and expenditure information, project disclosures, source references and descriptive transparency indicators.

**AI Assistance** will progressively support document extraction, evidence-based explanations, contextual question answering and carefully evaluated anomaly prioritization.

The product will distinguish:

- Reported information from independently reviewed information.
- Missing data from reported zero.
- Financial discrepancies from confirmed misconduct.
- Internal records from approved public disclosures.
- Automated assistance from authorized human decisions.

## **Final MVP Success Statement**

The MVP is successful when an NGO can submit organizational and financial records, the platform can identify and explain defined discrepancies, an authorized reviewer can investigate and document an outcome, and approved public information can be safely published through JANVISHWAS.

This must be demonstrated through a functional application, reproducible test data, source-linked records, working access controls and documented acceptance tests.

# **31. Product Approval**

| Approval Area                     | Status                        |
| --------------------------------- | ----------------------------- |
| Product vision                    | Pending Approval              |
| TrustSetu360 as primary platform  | Established Project Direction |
| JANVISHWAS as integrated Module 2 | Confirmed                     |
| NYAYASETU exclusion               | Confirmed                     |
| Core MVP scope                    | Pending Approval              |
| Roles and permissions             | Pending Approval              |
| Public disclosure policy          | Pending Approval              |
| Technical stack                   | Pending Approval              |
| AI release priorities             | Pending Approval              |
| Real-data and integration policy  | Pending Approval              |

**Document Status:** Draft v1.0 — Ready for Product Owner Review.

**Implementation Gate:** Development may begin on the documented synthetic-data MVP foundation using the recommended defaults. Real-data onboarding, external integrations and public release remain subject to the relevant approvals.

**End of PRD.md**


---

## Phase 15.7 Implementation Reconciliation (2026-12-02)

- **Approved P1 Features Implemented:** `US-17` / `FR-05.6` / `NGO-13` Project Milestones (`0014_phase15_7_project_milestones.py`, CRUD endpoints, `ProjectDetailPage.tsx`), `REV-06` Authorized CSV/JSON Reporting Exports (`modules/reporting/router.py`), and gated P1 AI workflows (`US-13` ProofExtract, `US-14` ExplainMyAlert, `US-15` AskJANVISHWAS) behind centralized fail-closed governance (`modules/ai_governance/`).
- **Explicitly Deferred / Pending PO Approval:** `US-16` Donor/CSR Workspace (`§25 D-05` Pending, conflicting with `docs/DECISIONS.md` `D-05` Reviewer assignment authority), `PUB-08`, and live production AI (`D-17`–`D-22` Pending / `NO-GO`). See `../P1_IMPLEMENTATION_REPORT.md` and `../PHASE_15_7_COMPLETION_REPORT.md`.

---

## Phase 16 Integration Governance Reconciliation (2026-12-02)

- **PRD §14 Alignment & `D-16` Gate:** Official portal discovery confirms no self-service open public APIs for `ngo_darpan`, `fcra_online`, `pfms`, or `e_anudaan`. The modular integration subsystem (`modules/integrations/`, migrations `0015`–`0017`) implements fail-closed policy enforcement (`EXTERNAL_INTEGRATIONS_ENABLED=false`, `SYNTHETIC_BLOCKED_IN_PRODUCTION`), `API_RETRIEVED` vs `EXTERNAL_SOURCE_OBSERVED` provenance, read-only financial comparison, signed webhooks, and `local_capture` notification outbox while keeping `D-16` (`None for MVP / Onboarding Pending`) strictly **Pending**. See `../GOVERNMENT_API_DISCOVERY_REPORT.md` and `../GOVERNMENT_ONBOARDING_PACK.md`.
