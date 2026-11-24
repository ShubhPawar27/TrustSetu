# DATABASE.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Draft database contract · **Date:** 23 November 2026

**Source priority:** `PRD.md` for product scope; approved `ARCHITECTURE.md` for technology; this document for persistence. The bundled `ARCHITECTURE.md` is a proposal, not yet approved. **Database recommendation:** PostgreSQL 16+; private object storage for file binaries.

## 1. Design requirements

Use a single canonical NGO identity shared by TrustSetu360 and JANVISHWAS. All organization-owned operational rows carry `organization_id`, enforced by scoped foreign keys and RLS. Separate award, receipts, allocations and posted expenditures; do not store duplicate mutable totals. Use versioned evidence, deterministic rules, attributed reviewer decisions, and a separate approved public snapshot projection. No donor payment, legal, ML-vector, government API-sync or audit-scoring tables in P0.

**Type conventions:** `UUID` PK; `TIMESTAMPTZ` UTC; `DATE` for financial periods; `NUMERIC(18,2)` for INR; `VARCHAR(n)` for bounded strings; `TEXT` for variable text; `JSONB` only for bounded heterogeneous validation and calculation details; SHA-256 as lowercase 64-character hexadecimal (`CHAR(64)`). `CITEXT` for case-insensitive email when extension approved. Use DB `CHECK`, `UNIQUE`, `FK` and transactions; do not rely on UI validation.

**Notation:** PK = primary key; FK = foreign key; NN = not null; UQ = unique; scoped FK = reference with `(organization_id, id)` to prevent cross-NGO references. All tenant-owned parent tables must expose a unique `(organization_id, id)` key alongside UUID PK. Unless stated otherwise, business rows use `created_at TIMESTAMPTZ NN`; mutable rows additionally use `updated_at TIMESTAMPTZ NN`.

## 2. Schema inventory (23 P0 tables)

### 2.1 `users`

| Column | Type | Constraints/purpose |
|---|---|---|
| `id` | UUID | PK |
| `email` | CITEXT | NN, UQ, login |
| `display_name` | VARCHAR(150) | NN |
| `password_hash` | TEXT | NN, only if local-auth choice approved |
| `status` | VARCHAR(20) | NN, `active`/`disabled` |
| `created_at`, `updated_at` | TIMESTAMPTZ | NN |

If architecture selects managed authentication, replace local password design; do not create parallel password systems.

### 2.2 `platform_roles`

| Column | Type | Constraints/purpose |
|---|---|---|
| `id` | UUID | PK |
| `user_id` | UUID | NN FK→users |
| `role` | VARCHAR(40) | NN; `PLATFORM_ADMIN`, `PUBLICATION_MODERATOR` |
| `assigned_by` | UUID | Nullable FK→users |
| `assigned_at` | TIMESTAMPTZ | NN |
| `revoked_at` | TIMESTAMPTZ | Nullable |

UQ active `(user_id, role)` using partial uniqueness where `revoked_at IS NULL`; preserve revocation history.

### 2.3 `organizations`

| Column | Type | Constraints/purpose |
|---|---|---|
| `id` | UUID | PK, canonical NGO identity |
| `name` | VARCHAR(255) | NN, nonblank |
| `organization_type` | VARCHAR(100) | NN |
| `registration_reference` | VARCHAR(128) | Nullable, self-declared until checked |
| `state`, `district`, `sector` | VARCHAR(100) | NN |
| `description` | TEXT | Nullable |
| `contact_email` | CITEXT | Nullable, private |
| `profile_status` | VARCHAR(20) | NN; `draft`, `submitted` |
| `created_by` | UUID | NN FK→users |
| `created_at`, `updated_at` | TIMESTAMPTZ | NN |

Do not assume registration reference uniqueness across systems or claim verification on upload. No parallel JANVISHWAS organization table.

### 2.4 `organization_memberships`

`id UUID PK`, `organization_id UUID NN FK`, `user_id UUID NN FK→users`, `role VARCHAR(40) NN` (`NGO_ADMIN`/`NGO_FINANCE`), `assigned_by UUID FK→users`, `created_at TIMESTAMPTZ NN`, `revoked_at TIMESTAMPTZ NULL`. Unique active `(organization_id,user_id,role)`; membership alone is not all-action permission.

### 2.5 `reviewer_assignments`

`id UUID PK`, `reviewer_user_id UUID NN FK→users`, `organization_id UUID NN FK`, `scope_type VARCHAR(20) NN` (`organization`/`grant`/`project`), `grant_id UUID NULL scoped FK`, `project_id UUID NULL scoped FK`, `assigned_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`, `revoked_at TIMESTAMPTZ NULL`. Enforce exactly the fields appropriate to scope. Prevent duplicate active exact assignments. An assignment never grants cross-NGO access.

### 2.6 `projects`

`id UUID PK`, `organization_id UUID NN FK`, `name VARCHAR(255) NN`, `sector VARCHAR(100) NN`, `description TEXT NULL`, `start_date DATE NN`, `end_date DATE NULL`, `created_by UUID NN FK→users`, `created_at/updated_at TIMESTAMPTZ NN`. Check end ≥ start.

### 2.7 `grants`

`id UUID PK`, `organization_id UUID NN FK`, `grant_name VARCHAR(255) NN`, `funding_source VARCHAR(255) NN`, `description TEXT NULL`, `award_amount NUMERIC(18,2) NN CHECK >=0`, `currency CHAR(3) NN DEFAULT 'INR' CHECK = 'INR'`, `start_date DATE NN`, `end_date DATE NULL CHECK end>=start`, `created_by UUID NN FK→users`, `created_at/updated_at TIMESTAMPTZ NN`.

### 2.8 `funding_receipts`

`id UUID PK`, `organization_id UUID NN FK`, `grant_id UUID NN scoped FK`, `amount NUMERIC(18,2) NN CHECK >0`, `received_date DATE NN`, `reference_number VARCHAR(120) NULL`, `description TEXT NULL`, `created_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Grant award and received money are distinct. Do not globally unique-constraint receipt references without a confirmed business rule.

### 2.9 `budget_allocations`

`id UUID PK`, `organization_id UUID NN FK`, `grant_id UUID NN scoped FK`, `project_id UUID NN scoped FK`, `category VARCHAR(100) NN`, `allocated_amount NUMERIC(18,2) NN CHECK >=0`, `revision_number INTEGER NN CHECK >=1`, `supersedes_allocation_id UUID NULL scoped FK`, `is_current BOOLEAN NN DEFAULT true`, `created_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Unique current `(organization_id,grant_id,project_id,category)`; prior revisions immutable and retained. Guard revision chain and identity consistency transactionally.

### 2.10 `import_batches`

`id UUID PK`, `organization_id UUID NN FK`, `uploaded_by UUID NN FK→users`, `original_filename VARCHAR(255) NN`, `storage_key TEXT NN` private, `file_sha256 CHAR(64) NN`, `idempotency_key VARCHAR(128) NN`, `status VARCHAR(20) NN` (`uploaded`,`validating`,`validated`,`committed`,`failed`), `total_rows INTEGER NULL`, `valid_rows INTEGER NULL`, `invalid_rows INTEGER NULL`, `validation_errors JSONB NULL` bounded, `created_at TIMESTAMPTZ NN`, `committed_at TIMESTAMPTZ NULL`. UQ `(organization_id,idempotency_key)`; nonnegative counts and consistent totals; committed rows created atomically.

### 2.11 `expenditures`

| Column | Type | Constraints/purpose |
|---|---|---|
| `id` | UUID | PK |
| `organization_id` | UUID | NN FK |
| `grant_id`, `project_id` | UUID | NN scoped FKs |
| `transaction_reference` | VARCHAR(120) | NN |
| `invoice_reference` | VARCHAR(120) | Nullable; duplicates may be findings |
| `expense_date` | DATE | NN |
| `description` | TEXT | NN |
| `category` | VARCHAR(100) | NN |
| `amount` | NUMERIC(18,2) | NN CHECK >0 |
| `currency` | CHAR(3) | NN, `INR` |
| `status` | VARCHAR(20) | NN; `draft`,`posted`,`superseded`,`void` |
| `import_batch_id` | UUID | Nullable scoped FK |
| `source_row_number` | INTEGER | Nullable; positive and requires import batch |
| `supersedes_expenditure_id` | UUID | Nullable scoped FK |
| `created_by` | UUID | NN FK→users |
| `created_at`, `updated_at` | TIMESTAMPTZ | NN |

Unique imported `(organization_id,import_batch_id,source_row_number)` when imported. Preserve posted original via replacement and mark as superseded; compute recognized expenditure using current eligible `posted` records. Prevent duplicate replacement chains and invalid self-references.

### 2.12 `documents`

`id UUID PK`, `organization_id UUID NN FK`, `title VARCHAR(255) NN`, `document_type VARCHAR(60) NN` (`registration`,`invoice`,`voucher`,`grant_agreement`,`project_evidence`,`report`,`other`), `created_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Private logical document; does not imply verification.

### 2.13 `document_versions`

`id UUID PK`, `organization_id UUID NN FK`, `document_id UUID NN scoped FK`, `version_number INTEGER NN CHECK >=1`, `original_filename VARCHAR(255) NN`, `mime_type VARCHAR(100) NN`, `size_bytes BIGINT NN CHECK >0`, `storage_key TEXT NN` private, `sha256_checksum CHAR(64) NN`, `uploaded_by UUID NN FK→users`, `uploaded_at TIMESTAMPTZ NN`. UQ `(document_id,version_number)`; immutable; supported file types PDF/JPG/JPEG/PNG.

### 2.14 `evidence_links`

`id UUID PK`, `organization_id UUID NN FK`, `document_version_id UUID NN scoped FK`, nullable scoped FKs `grant_id`, `funding_receipt_id`, `project_id`, `expenditure_id`, `review_case_id`, `linked_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Exactly one target FK must be set; prevent identical duplicate links; do not silently delete evidence supporting completed reviews.

### 2.15 `source_records`

`id UUID PK`, `organization_id UUID NN FK`, `source_type VARCHAR(60) NN`, `source_name VARCHAR(255) NN`, `source_url TEXT NULL`, `document_version_id UUID NULL scoped FK`, `source_status VARCHAR(40) NN` (`NGO_SUBMITTED`,`REVIEWED_FOR_CONSISTENCY`,`EXTERNAL_SOURCE_OBSERVED`,`NOT_ASSESSED`), `observed_at TIMESTAMPTZ NN`, `reporting_period_start/end DATE NULL`, `recorded_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Source provenance is historical; external observations do not imply official certification.

### 2.16 `rule_runs`

`id UUID PK`, `organization_id UUID NN FK`, `grant_id UUID NN scoped FK`, `ruleset_version VARCHAR(80) NN`, `input_fingerprint CHAR(64) NN`, `status VARCHAR(20) NN` (`running`,`completed`,`failed`), `initiated_by UUID NULL FK→users`, `started_at TIMESTAMPTZ NN`, `completed_at TIMESTAMPTZ NULL`. Avoid duplicate logical completed executions by `(organization_id,grant_id,ruleset_version,input_fingerprint)`, with retry behavior approved and correctly transactional.

### 2.17 `findings`

`id UUID PK`, `organization_id UUID NN FK`, `rule_run_id UUID NN scoped FK`, `finding_fingerprint CHAR(64) NN`, `rule_code VARCHAR(40) NN`, `rule_version VARCHAR(40) NN`, `summary TEXT NN`, `observed_amount NUMERIC(18,2) NULL`, `expected_amount NUMERIC(18,2) NULL`, `difference_amount NUMERIC(18,2) NULL`, `calculation_details JSONB NN`, `created_at TIMESTAMPTZ NN`. UQ `(rule_run_id,finding_fingerprint)`; inputs must be traceable; use neutral language, not accusations.

### 2.18 `finding_records`

`id UUID PK`, `organization_id UUID NN FK`, `finding_id UUID NN scoped FK`, `record_role VARCHAR(20) NN` (`subject`,`comparison`,`supporting`), one nullable scoped FK among `expenditure_id`, `funding_receipt_id`, `budget_allocation_id`, `document_version_id`. Exactly one record reference per row; prevent duplicate same-target/same-role links.

### 2.19 `review_cases`

`id UUID PK`, `organization_id UUID NN FK`, `finding_id UUID NN scoped FK UQ`, `assigned_reviewer_user_id UUID NULL FK→users`, `status VARCHAR(40) NN` (`new`,`under_review`,`clarification_requested`,`response_received`,`resolved`,`unsubstantiated`,`escalated`), `created_at/updated_at TIMESTAMPTZ NN`, `closed_at TIMESTAMPTZ NULL`. One case per finding. Assigned reviewer requires active scope to act. Close events require rationale.

### 2.20 `review_events`

`id UUID PK`, `organization_id UUID NN FK`, `review_case_id UUID NN scoped FK`, `actor_user_id UUID NN FK→users`, `event_type VARCHAR(40) NN` (`assigned`,`review_started`,`clarification_requested`,`ngo_response`,`resolved`,`unsubstantiated`,`escalated`,`note`), `previous_status VARCHAR(40) NULL`, `new_status VARCHAR(40) NULL`, `message TEXT NULL`, `document_version_id UUID NULL scoped FK`, `created_at TIMESTAMPTZ NN`. Append-only events. State transition and event insert are one transaction.

### 2.21 `public_snapshots`

`id UUID PK`, `organization_id UUID NN FK`, `version_number INTEGER NN CHECK >=1`, `status VARCHAR(30) NN` (`draft`,`submitted`,`returned`,`published`,`superseded`,`retracted`), `public_name VARCHAR(255) NN`, `public_state/district/sector VARCHAR(100) NN`, `public_description TEXT NULL`, `reporting_period_start/end DATE NULL`, `submitted_by UUID NULL FK→users`, `submitted_at TIMESTAMPTZ NULL`, `approved_by UUID NULL FK→users`, `approved_at TIMESTAMPTZ NULL`, `published_at TIMESTAMPTZ NULL`, `retracted_at TIMESTAMPTZ NULL`, `created_at/updated_at TIMESTAMPTZ NN`. UQ `(organization_id,version_number)`; at most one `status='published'` per organization; published content immutable; approved publication requires moderator and timestamps.

### 2.22 `public_snapshot_items`

`id UUID PK`, `organization_id UUID NN FK`, `snapshot_id UUID NN scoped FK`, `item_type VARCHAR(50) NN` (funding award/receipt, expenditure total/category, project summary, registration/FCRA reference, disclosure availability), `label VARCHAR(255) NN`, `amount_value NUMERIC(18,2) NULL`, `text_value TEXT NULL`, `currency CHAR(3) NULL`, `source_record_id UUID NN scoped FK`, `public_source_name VARCHAR(255) NN`, `public_source_status VARCHAR(40) NN`, `public_source_date TIMESTAMPTZ NN`, `public_source_url TEXT NULL`, `created_at TIMESTAMPTZ NN`. Exactly one of amount/text must be set; currency required for monetary item. Freeze source display metadata when published; never copy storage keys. Prohibit editing published items.

### 2.23 `audit_events`

`id UUID PK`, `organization_id UUID NULL FK`, `actor_user_id UUID NULL FK→users`, `event_type VARCHAR(100) NN`, `entity_type VARCHAR(60) NN`, `entity_id UUID NN`, `change_summary JSONB NULL` sanitized, `request_id VARCHAR(128) NULL`, `created_at TIMESTAMPTZ NN`. Append-only under a restricted DB role. Preserve history for permissions, finance, document versions, cases and publication. Avoid raw sensitive before/after values. `entity_type/entity_id` are deliberately historical identifiers, not a generic polymorphic FK.

## 3. ER diagram

```mermaid
erDiagram
 USERS ||--o{ ORGANIZATION_MEMBERSHIPS : holds
 ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : contains
 USERS ||--o{ PLATFORM_ROLES : assigned
 USERS ||--o{ REVIEWER_ASSIGNMENTS : assigned
 ORGANIZATIONS ||--o{ REVIEWER_ASSIGNMENTS : scopes
 ORGANIZATIONS ||--o{ PROJECTS : owns
 ORGANIZATIONS ||--o{ GRANTS : receives
 GRANTS ||--o{ FUNDING_RECEIPTS : receives
 GRANTS ||--o{ BUDGET_ALLOCATIONS : funds
 PROJECTS ||--o{ BUDGET_ALLOCATIONS : allocated
 GRANTS ||--o{ EXPENDITURES : funds
 PROJECTS ||--o{ EXPENDITURES : incurs
 ORGANIZATIONS ||--o{ IMPORT_BATCHES : imports
 IMPORT_BATCHES o|--o{ EXPENDITURES : creates
 ORGANIZATIONS ||--o{ DOCUMENTS : owns
 DOCUMENTS ||--o{ DOCUMENT_VERSIONS : versions
 DOCUMENT_VERSIONS ||--o{ EVIDENCE_LINKS : supports
 ORGANIZATIONS ||--o{ SOURCE_RECORDS : observes
 GRANTS ||--o{ RULE_RUNS : evaluates
 RULE_RUNS ||--o{ FINDINGS : produces
 FINDINGS ||--o{ FINDING_RECORDS : references
 FINDINGS ||--o| REVIEW_CASES : reviewed_as
 REVIEW_CASES ||--o{ REVIEW_EVENTS : logs
 ORGANIZATIONS ||--o{ PUBLIC_SNAPSHOTS : publishes
 PUBLIC_SNAPSHOTS ||--o{ PUBLIC_SNAPSHOT_ITEMS : contains
 SOURCE_RECORDS ||--o{ PUBLIC_SNAPSHOT_ITEMS : cites
 ORGANIZATIONS o|--o{ AUDIT_EVENTS : tracks
```

Additional scoped target FKs exist in `evidence_links`, `finding_records`, reviewer assignments and review events; the diagram is intentionally simplified.

## 4. Financial calculation contract

- `funds_received = SUM(funding_receipts.amount)` for grant.
- `recognized_expenditure = SUM(expenditures.amount)` for eligible currently posted records only.
- `remaining_award = grants.award_amount − recognized_expenditure`.
- `remaining_received_funds = funds_received − recognized_expenditure`.
- `undisbursed_award = grants.award_amount − funds_received`.
- Current category budget uses only `is_current = TRUE` allocation revisions.

Do not persist independently mutable totals or confuse award balance with cash on hand. Missing data is not zero. Use exact arithmetic and provide period/source context. Violations that the PRD intends to review (duplicate-looking invoice, out-of-period expense) should be recorded as findings, not erased by overly strict DB checks.

## 5. Query-derived indexes

| Table | Key/index | Real query |
|---|---|---|
| users | unique case-insensitive `email` | login |
| organization_memberships | active `(user_id, organization_id)`; `(organization_id, user_id)` | permission and team list |
| reviewer_assignments | active `(reviewer_user_id,organization_id)` | scoped reviewer query |
| projects | `(organization_id,start_date DESC)` | project list |
| grants | `(organization_id,start_date DESC)` | grant list |
| funding_receipts | `(organization_id,grant_id,received_date)` | receipts and totals |
| budget_allocations | unique current `(organization_id,grant_id,project_id,category)` | current budget |
| expenditures | `(organization_id,grant_id,expense_date DESC)`; `(organization_id,project_id,expense_date DESC)` | grant/project ledger |
| expenditures | `(organization_id,invoice_reference)` where present | duplicate candidates |
| expenditures | unique imported `(organization_id,import_batch_id,source_row_number)` | CSV idempotency |
| import_batches | `(organization_id,created_at DESC)` | import history |
| documents | `(organization_id,document_type,created_at DESC)` | document filter |
| document_versions | unique `(document_id,version_number)` | versions |
| evidence_links | `(organization_id,document_version_id)` and populated target FKs | source-to-record lookup |
| source_records | `(organization_id,source_type,observed_at DESC)` | provenance history |
| rule_runs | `(organization_id,grant_id,started_at DESC)` | run history |
| findings | `(organization_id,rule_run_id)` | run findings |
| review_cases | `(assigned_reviewer_user_id,status,updated_at DESC)`; `(organization_id,status,updated_at DESC)` | queues |
| review_events | `(organization_id,review_case_id,created_at)` | case timeline |
| public_snapshots | unique `organization_id WHERE status='published'`; `(status,public_state,public_district,public_sector)` | published search |
| public_snapshot_items | `(snapshot_id,item_type)` | profile sections |
| audit_events | `(organization_id,created_at DESC)` | scoped audit |

Add fuzzy/trigram public name search only if approved search behavior and measured performance justify it. Avoid partitioning and speculative indexes.

## 6. Ownership and permissions

| Role | Private finance | Evidence | Cases | Publication | Identity/roles |
|---|---|---|---|---|---|
| NGO Admin | Own read | Own read | Own scoped read/respond | Draft/submit | Own NGO team |
| NGO Finance | Own manage | Own authorized manage | Own respond | Draft support | None |
| Assigned Reviewer | Assigned read | Assigned read | Assigned review/decide | Public only | None |
| Citizen | None | None | None | Current published read | None |
| Publication Moderator | Approved disclosure view only | No blanket access | None | Approve/return/retract | None |
| Platform Admin | No automatic private read | No automatic private read | Assignment admin only | Limited admin | Platform roles |

The application enforces operation-specific authorization; RLS provides defense in depth. Use trusted transaction-local session context with ordinary DB role lacking `BYPASSRLS`. Public data must be presented through restricted views or app read models filtering `status='published'`; never grant anonymous private ledger access.

## 7. Privacy, retention, migration and seeding

**Security:** Encrypt database/storage backups, TLS where appropriate, redact logs and audit details, keep object keys inaccessible, no national ID/beneficiary data unless separately approved, prevent destructive cascades on core finance/review evidence. Exact retention requires Product Owner/legal approval before real pilot data.

**Migrations:** Versioned Alembic (if Python stack approved), transactional when possible. Create identity first; finance and imports; evidence/source; rule runs/findings; review; snapshots; audit; indexes/RLS. Add cyclic FKs after both tables exist. Test fresh creation, upgrade and safe rollback strategy; no automatic production reset.

**Seeds:** Fictional two-NGO dataset with user roles, grants, receipts, projects, allocation, expense rows, original evidence, rule fixtures, case events and approved publication. PRD golden test: award ₹12,00,000, received ₹10,00,000, spent ₹7,60,000, remaining award ₹4,40,000, remaining receipts ₹2,40,000, undisbursed ₹2,00,000. Include duplicate-looking invoices, out-of-period and missing evidence, plus legitimate unusual cases. Never seed real credentials or auto-seed production.

**Recovery:** Back up PostgreSQL plus evidence objects. Suggested controlled-pilot daily encrypted backup and periodic restore; provisional RPO 24h/RTO 4h require approval and measurement. Verify restored source object links, organization permissions, financial totals, cases and public snapshots.

## 8. Implementation acceptance

- [ ] All 23 tables and applicable keys/constraints/migrations exist.
- [ ] Cross-organization writes/references are rejected at DB and API levels.
- [ ] Reconciliation arithmetic and versioned corrections pass golden tests.
- [ ] Import commit is atomic and idempotent.
- [ ] Private evidence versions and source provenance remain accessible to authorized users.
- [ ] Reviewer events and audit events are append-only.
- [ ] Published snapshots cannot be edited; drafts cannot be publicly queried.
- [ ] Public response cannot expose private invoices, full ledger, reviewer notes or object keys.
- [ ] Real database RLS integration tests and restore drill pass.

**Unresolved:** Session persistence (if needed), onboarding, reviewer authority, approved disclosure item set, public-source provenance eligibility, exact file/retention/backups and original architecture status; see `DECISIONS.md`.
