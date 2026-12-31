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

`id UUID PK`, `organization_id UUID NN FK`, `name VARCHAR(255) NN` (nonblank), `sector VARCHAR(100) NN` (nonblank), `operational_area VARCHAR(255) NULL`, `objectives TEXT NULL`, `description TEXT NULL`, `start_date DATE NN`, `end_date DATE NULL`, `status VARCHAR(30) NN DEFAULT 'planned'` (`planned`, `active`, `completed`, `suspended`, `closed`), `created_by UUID NN FK→users`, `created_at/updated_at TIMESTAMPTZ NN`. UQ `(organization_id, id)`; check `end >= start`; RLS policy `projects_org_isolation`.

### 2.7 `grants`

`id UUID PK`, `organization_id UUID NN FK`, `grant_name VARCHAR(255) NN` (nonblank), `funding_source VARCHAR(255) NN` (nonblank), `sanction_reference VARCHAR(128) NULL` (partial UQ per org), `reporting_period VARCHAR(60) NULL`, `description TEXT NULL`, `award_amount NUMERIC(18,2) NN CHECK >=0`, `currency CHAR(3) NN DEFAULT 'INR' CHECK = 'INR'`, `start_date DATE NN`, `end_date DATE NULL CHECK end>=start`, `status VARCHAR(30) NN DEFAULT 'active'` (`draft`, `active`, `completed`, `closed`), `created_by UUID NN FK→users`, `created_at/updated_at TIMESTAMPTZ NN`. UQ `(organization_id, id)`; RLS policy `grants_org_isolation`.

### 2.8 `funding_receipts`

`id UUID PK`, `organization_id UUID NN FK`, `grant_id UUID NN scoped FK`, `amount NUMERIC(18,2) NN CHECK >0`, `received_date DATE NN`, `reference_number VARCHAR(120) NULL`, `funding_source_reference VARCHAR(120) NULL`, `idempotency_key VARCHAR(128) NULL` (partial UQ `(organization_id, grant_id, idempotency_key)`), `description TEXT NULL`, `created_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Grant award and received money are distinct. Do not globally unique-constraint receipt references without a confirmed business rule. RLS policy `funding_receipts_org_isolation`; DELETE revoked from `trustsetu_app`.

### 2.9 `budget_allocations`

`id UUID PK`, `organization_id UUID NN FK`, `grant_id UUID NN scoped FK`, `project_id UUID NN scoped FK`, `category VARCHAR(100) NN` (nonblank), `allocated_amount NUMERIC(18,2) NN CHECK >=0`, `effective_date DATE NN DEFAULT CURRENT_DATE`, `notes TEXT NULL`, `revision_number INTEGER NN CHECK >=1`, `supersedes_allocation_id UUID NULL scoped FK`, `is_current BOOLEAN NN DEFAULT true`, `created_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. UQ `(organization_id, id)`; unique current `(organization_id,grant_id,project_id,category)`; unique `(organization_id,grant_id,project_id,category,revision_number)`; prior revisions immutable and retained. Guard revision chain and identity consistency transactionally (`SELECT ... FOR UPDATE`). RLS policy `budget_allocations_org_isolation`; DELETE revoked from `trustsetu_app`.

### 2.10 `import_batches`

`id UUID PK`, `organization_id UUID NN FK`, `uploaded_by UUID NN FK→users`, `original_filename VARCHAR(255) NN`, `storage_key TEXT NN UQ` private, `file_sha256 CHAR(64) NN` (hex check), `idempotency_key VARCHAR(128) NN`, `status VARCHAR(20) NN` (`uploaded`,`validating`,`validated`,`committed`,`failed`), `total_rows INTEGER NULL`, `valid_rows INTEGER NULL`, `invalid_rows INTEGER NULL`, `validation_errors JSONB NULL` bounded, `created_at TIMESTAMPTZ NN`, `committed_at TIMESTAMPTZ NULL`. UQ `(organization_id,idempotency_key)` & `(organization_id,id)`; nonnegative counts and `total_rows = valid_rows + invalid_rows` check; `import_batch_committed_check`; committed rows created atomically; RLS policy `import_batches_org_isolation`; DELETE revoked from `trustsetu_app`.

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

`id UUID PK`, `organization_id UUID NN FK`, `document_id UUID NN scoped FK`, `version_number INTEGER NN CHECK >=1`, `original_filename VARCHAR(255) NN`, `mime_type VARCHAR(100) NN`, `size_bytes BIGINT NN CHECK >0`, `storage_key TEXT NN UQ` private, `sha256_checksum CHAR(64) NN`, `processing_status VARCHAR(30) NN` (`uploaded`,`scanning`,`ready`,`quarantined`,`failed`), `scan_status VARCHAR(30) NN` (`pending`,`clean`,`infected`,`scan_failed`,`not_scanned`), `scanned_at TIMESTAMPTZ NULL`, `uploaded_by UUID NN FK→users`, `uploaded_at TIMESTAMPTZ NN`. UQ `(document_id,version_number)` & `(organization_id,id)`; immutable; supported file types PDF/JPG/JPEG/PNG; RLS & no DELETE/UPDATE for `trustsetu_app`.

### 2.14 `evidence_links`

`id UUID PK`, `organization_id UUID NN FK`, `document_version_id UUID NN scoped FK`, nullable scoped FKs `grant_id`, `funding_receipt_id`, `project_id`, `expenditure_id`, `review_case_id`, `linked_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Exactly one target FK must be set; partial unique indexes prevent identical duplicate links; RLS & no DELETE/UPDATE for `trustsetu_app`.

### 2.15 `source_records`

`id UUID PK`, `organization_id UUID NN FK`, `source_type VARCHAR(60) NN`, `source_name VARCHAR(255) NN`, `source_url TEXT NULL`, `document_version_id UUID NULL scoped FK`, `source_status VARCHAR(40) NN` (`NGO_SUBMITTED`,`REVIEWED_FOR_CONSISTENCY`,`EXTERNAL_SOURCE_OBSERVED`,`NOT_ASSESSED`), `observed_at TIMESTAMPTZ NN`, `reporting_period_start/end TIMESTAMPTZ NULL`, `notes TEXT NULL`, `recorded_by UUID NN FK→users`, `created_at TIMESTAMPTZ NN`. Source provenance is historical; external observations do not imply official certification; RLS & no DELETE/UPDATE for `trustsetu_app`.

### 2.16 `rule_runs`

`id UUID PK`, `organization_id UUID NN FK`, `grant_id UUID NN scoped FK`, `ruleset_version VARCHAR(80) NN`, `input_fingerprint CHAR(64) NN`, `status VARCHAR(20) NN` (`running`,`completed`,`failed`), `initiated_by UUID NULL FK→users`, `started_at TIMESTAMPTZ NN`, `completed_at TIMESTAMPTZ NULL`. Avoid duplicate logical completed executions by `(organization_id,grant_id,ruleset_version,input_fingerprint)`, with retry behavior approved and correctly transactional.

### 2.17 `findings`

`id UUID PK`, `organization_id UUID NN FK`, `rule_run_id UUID NN scoped FK`, `finding_fingerprint CHAR(64) NN`, `rule_code VARCHAR(40) NN`, `rule_version VARCHAR(40) NN`, `summary TEXT NN`, `observed_amount NUMERIC(18,2) NULL`, `expected_amount NUMERIC(18,2) NULL`, `difference_amount NUMERIC(18,2) NULL`, `calculation_details JSONB NN`, `created_at TIMESTAMPTZ NN`. UQ `(rule_run_id,finding_fingerprint)`; inputs must be traceable; use neutral language, not accusations.

### 2.18 `finding_records`

`id UUID PK`, `organization_id UUID NN FK`, `finding_id UUID NN scoped FK`, `record_role VARCHAR(20) NN` (`subject`,`comparison`,`supporting`), one nullable scoped FK among `expenditure_id`, `funding_receipt_id`, `budget_allocation_id`, `document_version_id`. Exactly one record reference per row; `finding_records_unique_target_uq` functional unique index prevents duplicate same-target/same-role links (`0007`).

### 2.24 `reported_balances` (Phase 10 `RULE-05` minimal extension, `D-P10-01`)

`id UUID PK`, `organization_id UUID NN FK`, `grant_id UUID NN scoped FK` (`grants(organization_id, id)`), `balance_type VARCHAR(60) NN` (`remaining_award`, `remaining_received_funds`, `recognized_expenditure`, `funds_received`, `undisbursed_award`), `reported_amount NUMERIC(18,2) NN CHECK >=0`, `reporting_period_start/end DATE NULL`, `source_description TEXT NULL`, `created_by UUID NULL FK→users`, `created_at TIMESTAMPTZ NN`. RLS enabled (`reported_balances_org_isolation`) and `DELETE` revoked from `trustsetu_app`; `rule_runs`, `findings`, `finding_records` also enforce `*_org_isolation` RLS and `REVOKE DELETE` (`0007_phase10_granttrace.py`).

### 2.19 `review_cases`

`id UUID PK`, `organization_id UUID NN FK`, `finding_id UUID NN scoped FK UQ` (`review_cases_org_finding_fk`), `assigned_reviewer_user_id UUID NULL FK→users`, `status VARCHAR(40) NN` (`new`,`under_review`,`clarification_requested`,`response_received`,`resolved`,`unsubstantiated`,`escalated`), `version INTEGER NN CHECK >= 1` (`D-P11-03`), `created_at/updated_at TIMESTAMPTZ NN`, `closed_at TIMESTAMPTZ NULL` (`review_case_closed_at_consistency`). One case per finding (`UNIQUE(finding_id)`). Dual-mode RLS (`review_cases_org_isolation`) and `REVOKE DELETE FROM trustsetu_app` (`0008_phase11_review_cases.py`). Assigned reviewer requires active scope to act. Close events require rationale.

### 2.20 `review_events`

`id UUID PK`, `organization_id UUID NN FK`, `review_case_id UUID NN scoped FK` (`review_events_org_case_fk`), `actor_user_id UUID NN FK→users`, `event_type VARCHAR(40) NN` (`assigned`,`review_started`,`clarification_requested`,`ngo_response`,`resolved`,`unsubstantiated`,`escalated`,`note`), `previous_status VARCHAR(40) NULL`, `new_status VARCHAR(40) NULL`, `message TEXT NULL` (`review_event_message_required_check` enforces nonblank message for clarifications, responses, notes, and terminal decisions), `document_version_id UUID NULL scoped FK` (`review_events_org_doc_ver_fk`), `parent_event_id UUID NULL scoped FK→review_events` (`review_events_org_parent_fk`), `created_at TIMESTAMPTZ NN`. Dual-mode RLS (`review_events_org_isolation`) and `REVOKE UPDATE, DELETE FROM trustsetu_app` (`0008_phase11_review_cases.py`). Append-only events. State transition and event insert are one transaction.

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
| public_snapshots | unique `organization_id WHERE status='published'`; `(status,public_state,public_district,public_sector)`; partial `public_snapshots_pub_published_at_idx`, `public_snapshots_pub_geo_sector_idx`, GIN `pg_trgm` `public_snapshots_pub_name_trgm_idx` (`WHERE status='published'`, `0010`) | published search & facets |
| public_snapshot_items | `(snapshot_id,item_type)`; `(snapshot_id, created_at ASC, id ASC)` (`public_snapshot_items_snapshot_created_idx`, `0010`) | profile sections |
| audit_events | `(organization_id,created_at DESC)` | scoped audit |

Measured partial/trigram public search and item indexes in `0010_phase13_janvishwas_public_portal.py`, paired with `WITH (security_invoker = true)` allowlisted views `v_janvishwas_published_ngos` & `v_janvishwas_published_items` and least-privilege `janvishwas_public` read role (`SELECT` strictly on published snapshot tables and views). Avoid partitioning and speculative indexes.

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

- [x] All 27 domain tables (`23` core P0 + `reported_balances` per `D-P10-01` + `document_extractions` / `document_extraction_corrections` per Phase 15.2 + `finding_explanations` per Phase 15.3) and applicable keys/constraints/migrations exist (`0001`–`0012`).
- [x] Cross-organization writes/references are rejected at DB and API levels (`214/214` pytest + `trustsetu_app` RLS drill `rls_cross_tenant_rows=0`).
- [x] Reconciliation arithmetic and versioned corrections pass golden tests (`₹12,00,000` / `₹10,00,000` / `₹7,60,000`).
- [x] Import commit is atomic and idempotent (`test_phase9_csv_imports.py`, `test_phase14_release_verification.py`).
- [x] Private evidence versions and source provenance remain accessible to authorized users (`test_phase7_documents.py`, DR drill SHA-256 verification).
- [x] Reviewer events and audit events are append-only (`0008_phase11_review_cases.py`, `REVOKE UPDATE, DELETE`).
- [x] Published snapshots cannot be edited; drafts cannot be publicly queried (`0009_phase12_disclosures.py`: `trg_public_snapshots_immutability`, `trg_public_snapshot_items_immutability`, dual-mode `public_snapshots_isolation` RLS, `REVOKE DELETE`).
- [x] Public response cannot expose private invoices, full ledger, reviewer notes or object keys (`modules/disclosures/public_field_policy.py`, `publication_service.py`, `janvishwas/router.py`).
- [x] Real database RLS integration tests and restore drill pass (`214/214` pytest + `verify_clean_install.py` + `restore_platform.py` `RESTORE_DRILL_PASSED`).

**Unresolved:** Session persistence (if needed), onboarding, reviewer authority, approved disclosure item set, public-source provenance eligibility, exact file/retention/backups and original architecture status; see `DECISIONS.md`.

---

## Phase 15.4 Database Audit Note (2026-11-29)

- **Schema & Extension Verification:** Alembic stays cleanly at `0012 (head)` (`27` ORM tables, `2` public views). Verified PostgreSQL `trustsetu360-db-1` (`PostgreSQL 16.16` Alpine) includes `pg_trgm` (`0010`) and omits `pgvector`, so AskJANVISHWAS queries `public_snapshots WHERE status = 'published'` and `public_snapshot_items` under `set_public_rls(db)` paired with an in-memory exact float32 cosine vector index (`LocalCosineVectorIndex`). No unapproved database migration or `public_snapshots` relaxation was introduced.

---

## Phase 15.7 Database Extensions (`0013` & `0014`, 2026-12-02)

- **Migration `0013_model_registry.py`:** Adds `ml_model_versions` (unique `(model_id, version)`, `SELECT, INSERT, UPDATE` granted to `trustsetu_app`, `DELETE`/`TRUNCATE` revoked) and append-only `ml_model_events` (`sequence_number` identity/sequence, `SELECT, INSERT` to `trustsetu_app`, `UPDATE`/`DELETE`/`TRUNCATE` revoked and blocked via `ml_events_immutable` PostgreSQL trigger).
- **Migration `0014_phase15_7_project_milestones.py`:** Adds `project_milestones` (PRD `US-17` / `FR-05.6`), composite scoped FKs `project_milestones_org_project_fk` -> `projects(organization_id, id)` and `project_milestones_org_doc_ver_fk` -> `document_versions(organization_id, id)`, `progress_percent` check (`0..100`), explicit `progress_source_status` (`NGO_SUBMITTED` / `REVIEWED_FOR_CONSISTENCY` / `NOT_ASSESSED`), PostgreSQL RLS policy `project_milestones_org_isolation`, and `SELECT, INSERT, UPDATE` grants to `trustsetu_app` (`DELETE`/`TRUNCATE` revoked).
- **Verified Schema State:** `31` public tables (`30` ORM domain tables + `alembic_version`), `2` public views (`v_janvishwas_published_ngos`, `v_janvishwas_published_items`), verified at `0014 (head)` via `verify_clean_install.py` and isolated DR restore (`RESTORE_DRILL_PASSED`).

---

## Phase 16 External Integrations Schema (`0015`–`0017`, 2026-12-02)

- **Migration `0015_phase16_external_integrations.py`:**
  - Extends `source_records.source_record_status_check` to include `API_RETRIEVED` and `NOT_APPLICABLE`.
  - Adds 6 Phase 16 tables (`integration_providers`, `organization_external_references`, `integration_sync_runs`, `external_source_observations`, `integration_webhook_events`, `notification_outbox`).
  - Persists zero raw credentials (`secret_ref_name` `ENV:<VAR>` bindings only), composite scoped FKs to `source_records`, `grants`, and `document_versions`, `NUMERIC(18,2)` external/internal/variance comparison columns, strict `FORCE ROW LEVEL SECURITY` (`organization_external_references`, `external_source_observations` org-only; `integration_sync_runs`, `integration_webhook_events`, `notification_outbox` dual org / `app.integration_admin_mode`), and revokes `DELETE`/`TRUNCATE` for `trustsetu_app`.
- **Migration `0016_phase16_snapshot_source_status.py`:** Updates `public_snapshot_items.snapshot_item_source_status_check` to allow `API_RETRIEVED` provenance labels in moderator-approved public disclosures.
- **Migration `0017_phase16_org_fk_set_null.py`:** Sets `ON DELETE SET NULL` on nullable `organization_id` foreign keys for `integration_sync_runs`, `integration_webhook_events`, and `notification_outbox`.
- **Schema Totals:** `37` PostgreSQL public tables (`36` ORM domain tables + `alembic_version`), `2` public views (`v_janvishwas_published_ngos`, `v_janvishwas_published_items`), head at `0017`.

---

## Phase 17 Real-World Data & Universal Ingestion Schema (`0018`, 2026-12-04)

- **Migration `0018_phase17_real_data_ingestion.py`:**
  - Adds **9 new tables** (`funding_agencies`, `government_schemes`, `donors`, `organization_registrations`, `organization_addresses`, `grant_installments`, `data_sources`, `ingestion_batches`, `raw_ingestion_records`) -> **`45` ORM domain tables** (`46` PostgreSQL tables including `alembic_version`).
  - Expands `organizations` (`darpan_id`, `registration_number`, `registration_type`, `registration_date`, `fcra_status`, `fcra_registration_number`, `address_line`, `pincode`, `environment_scope`, `last_verified_at`), `grants` (multi-currency ISO check + `funding_category`, `financial_year`, `funding_agency_id`, `scheme_id`, `project_id`, `sanctioned_amount`, `released_amount`, `opening_balance`, `refunds_amount`, `other_inflows`, `other_outflows`, `inr_conversion_rate`, `grant_conditions`, `environment_scope`), `funding_receipts`, `expenditures` (`payment_method`, `budget_category`, `financial_year`, `data_origin`, `source_record_id`, `environment_scope`), `documents` (`14` `DOCUMENT_TYPES`, `is_synthetic_demo`, `environment_scope`), `source_records` (`dataset_identifier`, `external_record_id`, `publication_date`, `import_batch_id`, `file_checksum`, `transformation_history`, `license_info`, `data_origin`, `human_review_status`), `findings` (`RULE-01`–`RULE-10`, `severity`, `data_completeness`), `review_cases` (`review_deadline`, `reviewer_decision`), and `public_snapshots` (`environment_scope`, `financial_year`, `funding_category`).
  - Recreates `v_janvishwas_published_ngos` enforcing strict `environment_scope = 'real_world'` alongside existing `status = 'published'` isolation, plus RLS policies and `trustsetu_app` grants across all new tenant tables.

---

## Phase 17.1 & Step 03 Database Verification (`0019`, 2026-12-26)

- **Migration `0019_phase17_1_integrity_hardening.py`:** Adds `external_financial_adjustments` (`FORCE ROW LEVEL SECURITY`, versioned IATI signed adjustment provenance), FX provenance columns on `grants` (`inr_conversion_rate NUMERIC(18,6)` plus `fx_rate_source`, `fx_rate_effective_date`, `fx_conversion_direction`, `fx_rounding_policy`, `converted_inr_award_amount`), and batch/record lineage hardening.
- **Step 03 Schema & Integrity Audit (`PostgreSQL 16.16`):** Verified **`47` base tables** (`46` SQLAlchemy ORM domain tables via `import trustsetu.models` in `services/api/alembic/env.py` + `alembic_version`), **`PK=47`**, **`FK=145`**, **`UQ=41`**, **`CHECK=154`**, **`Indexes=173`**, **`23` `NUMERIC` columns** (`22` × `NUMERIC(18,2)` + `inr_conversion_rate NUMERIC(18,6)`), **`33` RLS policies** (`13` `FORCE ROW LEVEL SECURITY`), and restricted runtime role `trustsetu_app` (`NOSUPERUSER`, `NOBYPASSRLS`, `DELETE` revoked).
- **Verified Drills & Automation:** Clean `0001 -> 0019` migration + idempotent repeat `upgrade head`, `12/12` negative constraints rejected, concurrent funding receipt uniqueness + rollback atomicity, `pg_dump` (`trustsetu_pre_step03.dump`, `1,971,147` B) + synthetic `pg_restore` drill, `verify_database.bat dev` (`EXIT=0`), primary dev data `0` row differences (`19,161` rows preserved), and **`257/257` backend pytest** (`0` failed, `0` skipped) on isolated `trustsetu_full_pytest` protected by fail-closed `conftest.py` DB guard.

---

## Pilot Step 04 RLS Pool Safety, Role Boundaries & Isolated Seeding Verification (2026-12-27)

- **Runtime Role & Pooled RLS Verification:** Verified `trustsetu_app` (`rolsuper=False`, `rolbypassrls=False`, `row_security=on`) clears transaction-local `app.current_org_id` automatically on intentional SQL failure + `ROLLBACK` (`0` rows leaked to subsequent transaction on pooled connection), while `REVOKE UPDATE, DELETE` blocks mutations on `audit_events`, `review_events`, `expenditures`, `funding_receipts`, and `grants`.
- **Public Role Isolation:** Verified `janvishwas_public` permits `SELECT` on `v_janvishwas_published_ngos` (filtering `status='published'` and `environment_scope='real_world'`) and raises `ProgrammingError` on `expenditures`, `grants`, `funding_receipts`, `audit_events`, `review_events`, and `users`.
- **Isolated Synthetic Seeding:** Created `scripts/seed_step04_synthetic.py` and `verify_tenant_isolation.bat` verifying atomic failure rollback, idempotent `84 -> 0` re-seeding on `trustsetu_step04_20261227` (`14` test users, `2` independent `synthetic_demo` NGOs), zero mutation on primary `trustsetu` (`19,161` rows), and `279/279` backend pytest (`EXIT=0`).
