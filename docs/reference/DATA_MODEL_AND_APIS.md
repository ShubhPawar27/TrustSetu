# Data Model, Permissions, Rules and API Contracts

## 1. Canonical entity relationships

```mermaid
 erDiagram
   USERS ||--o{ ORGANIZATION_MEMBERSHIPS : belongs_to
   ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : assigns
   ORGANIZATIONS ||--o{ PROJECTS : operates
   ORGANIZATIONS ||--o{ GRANTS : receives
   GRANTS ||--o{ FUNDING_RECEIPTS : records
   GRANTS ||--o{ PROJECT_ALLOCATIONS : allocates
   PROJECTS ||--o{ PROJECT_ALLOCATIONS : funded_by
   PROJECTS ||--o{ EXPENSE_ENTRIES : reports
   EXPENSE_ENTRIES ||--o{ EVIDENCE_LINKS : supported_by
   DOCUMENT_VERSIONS ||--o{ EVIDENCE_LINKS : referenced_in
   ORGANIZATIONS ||--o{ DOCUMENT_VERSIONS : owns
   EXPENSE_ENTRIES ||--o{ FINDINGS : triggers
   FINDINGS ||--o{ REVIEW_CASES : reviewed_as
   REVIEW_CASES ||--o{ REVIEW_EVENTS : records
   ORGANIZATIONS ||--o{ PUBLIC_PROFILE_SNAPSHOTS : publishes
   PUBLIC_PROFILE_SNAPSHOTS ||--o{ PUBLIC_DISCLOSURE_FACTS : contains
   SOURCE_RECORDS ||--o{ PUBLIC_DISCLOSURE_FACTS : supports
```

**Database rule:** `JANVISHWAS` is **not** a parallel NGO table or separate identity service; public profiles reference `organization_id` through a versioned, sanitized publication projection.

## 2. Domain table dictionary (key columns)

| Table | Primary/foreign keys | Important fields and constraints |
|---|---|---|
| `users` | `id` | email (unique), password_hash, status, timestamps |
| `organizations` | `id` | legal_name, type, geography, sector, created_by, status |
| `organization_memberships` | `id`, organization_id, user_id | role, enabled, scope; unique membership per relevant assignment |
| `reviewer_scopes` | `id`, reviewer_id, organization_id, project_id? | validity, authority label, permitted actions |
| `source_records` | `id` | source_name, source_url, access_terms, content_hash?, origin, observed_at |
| `source_observations` | `id`, source_id, organization_id | observed_value, checked_by, status, checked_at, method |
| `grants` | `id`, organization_id | funder_id, award_amount decimal, currency, purpose, period, agreement_document_id |
| `funding_receipts` | `id`, grant_id | receipt_date, amount decimal, currency, evidence_id, status |
| `projects` | `id`, organization_id | title, sector, region, planned_start/end, reported_status |
| `project_allocations` | `id`, grant_id, project_id | amount decimal, budget_version, financial_period |
| `budget_versions` | `id`, grant_id | version_no, approved_by, approved_at, effective_period |
| `expense_import_batches` | `id`, organization_id | filename, checksum, batch_status, imported_by, row counts |
| `expense_entries` | `id`, organization_id, project_id, grant_id? | expense_date, source_row, invoice_reference, amount decimal, currency, category, batch_id |
| `document_versions` | `id`, document_id, organization_id | storage_key private, mime, sha256, version, uploaded_by, created_at |
| `evidence_links` | `id`, expense_id?, milestone_id?, document_version_id | link_type, note, source_page? |
| `rule_definitions` | `id`, version | rule_code, parameters_json, enabled, effective_period |
| `rule_runs` | `id`, rule_version, organization_id | input_set_hash, started_at, completed_at, output_hash |
| `findings` | `id`, rule_run_id, organization_id | reason_code, observed/expected, severity_label, input_refs, status |
| `review_cases` | `id`, finding_id, organization_id | assigned_reviewer_id, case_status, opened_at, closed_at |
| `review_events` | `id`, case_id | event_type, actor_id, reason, evidence_refs, created_at; append only |
| `public_profile_snapshots` | `id`, organization_id | version, published_at, approved_by, reporting_period, publication_status |
| `public_disclosure_facts` | `id`, snapshot_id, source_id | metric, amount?, unit, currency?, period, verification_label, disclosure_status |
| `transparency_indicators` | `id`, snapshot_id | indicator_name, numerator, denominator, coverage_status, observed_at |
| `audit_events` | `id` | actor_id, organization_id, object_type/id, action, before/after hashes, created_at |

## 3. Example financial reconciliation

**Fixture:** A grant award is ₹12,00,000; receipts so far are ₹10,00,000; properly supported recognized expenses are ₹7,60,000; no adjustments.  
**Award balance** (authorized ceiling not yet utilized) = ₹12,00,000 − ₹7,60,000 = ₹4,40,000.  
**Cash balance** (received funds not yet spent) = ₹10,00,000 − ₹7,60,000 = ₹2,40,000.  
**Undisbursed award** = ₹12,00,000 − ₹10,00,000 = ₹2,00,000.  
Keep these concepts separate; otherwise a platform can falsely present remaining awarded grant as cash on hand.

**Finding examples:**

| Rule | Deterministic trigger | What reviewer sees |
|---|---|---|
| `DUP_REF_V1` | Same normalized invoice reference in same eligible scope when not explicitly allowed | Both rows and source invoice references |
| `BUDGET_OVER_V1` | Expense aggregate exceeds approved category allocation with documented tolerance | Allocation, expense subtotal, delta, budget version |
| `OUT_OF_PERIOD_V1` | Expense date outside permitted grant/project period | Date and configured period source |
| `UNMATCHED_EVIDENCE_V1` | Transaction lacks required evidence under a configured funder condition | Required evidence rule, missing fields, possible exceptions |
| `BALANCE_V1` | Submitted reported balance differs from calculated value | Full Decimal formula, recorded adjustments and values |

## 4. Public transparency provenance states

- `submitted_by_NGO`: original claim/data supplied by NGO.
- `reviewed_for_consistency`: an authorized reviewer checked internal consistency.
- `observed_from_external_source`: observed from named authorized source on specified date.
- `published_by_NGO`: approved for public disclosure but does not guarantee verification.
- `not_available`: source value not present.
- `not_assessed`: value not yet checked.
- `not_applicable`: a requirement genuinely does not apply based on documented review.

Never turn `not_available` or `not_assessed` into `false`, zero, a negative compliance judgment or a fraud indicator.

## 5. API structure and sample responses

### Public JANVISHWAS

`GET /api/v1/public/ngos?state=Maharashtra&sector=education&page=1`  
`GET /api/v1/public/ngos/{slug}`  
`GET /api/v1/public/ngos/{slug}/funding?financial_year=2025-26`  
`GET /api/v1/public/ngos/{slug}/expenditure?financial_year=2025-26`  
`GET /api/v1/public/ngos/{slug}/projects`  
`POST /api/v1/public/feedback` (rate-limited, moderated)

A public profile response example:

```json
{
  "organization_id": "demo-org-001",
  "public_name": "Example Community Foundation",
  "sector_tags": ["education", "water"],
  "reporting_period": "FY2025-26",
  "published_at": "2026-10-01T10:00:00Z",
  "data_status": "NGO-reported; published with approval",
  "transparency_indicators": [{"name": "funding_disclosure_coverage", "status": "available"}],
  "funding_total": {"currency": "INR", "value": "1000000.00", "source_record_id": "src-001"},
  "limitations": ["Example only; not government certification"]
}
```

This is **synthetic demonstration data**. A real API should not expose `organization_id`/`source_record_id` when those identifiers permit access to protected records; use public-safe references.

### Authenticated service API

`POST /api/v1/organizations`  
`POST /api/v1/grants`  
`POST /api/v1/grants/{grant_id}/receipts`  
`POST /api/v1/imports/expenses`  
`POST /api/v1/imports/{batch_id}/commit`  
`POST /api/v1/documents`  
`GET /api/v1/grants/{grant_id}/reconciliation`  
`GET /api/v1/review/cases?status=new`  
`POST /api/v1/review/cases/{case_id}/clarifications`  
`POST /api/v1/review/cases/{case_id}/decisions`  
`POST /api/v1/disclosures/{draft_id}/submit`  
`POST /api/v1/disclosures/{draft_id}/approve`  
`POST /api/v1/disclosures/{draft_id}/publish`  
`POST /api/v1/ai/ask`

### Safe AI response contract

```json
{
  "answer": "The published report shows INR 350000 for educational activities in FY2025-26.",
  "source_ids": ["public-snapshot-v2:education_expense"],
  "reporting_period": "FY2025-26",
  "source_status": "NGO-reported public disclosure",
  "uncertainties": ["This is not independently audited in the demo"],
  "abstained": false
}
```

### Security requirements on every API
- Authentication/authorization, object-level tenant policy and grant scope; NEVER use only UI checks.
- Return appropriate `401`, `403`, `404` without leaking existence of protected IDs.
- Cursor/limit pagination and record count protection for public endpoints.
- Idempotency keys for expense imports and case decisions when replays are possible.
- Strict file upload validation and presigned short-lived authorization for private access.
- Clear state transition validation and repeat-safe background jobs.
- Role-safe exports, controlled data deletion and purpose-bound access logs.
