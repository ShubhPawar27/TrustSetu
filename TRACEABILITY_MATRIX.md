# TRACEABILITY_MATRIX.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Last updated:** 2026-11-24

Maps every P0 PRD functional requirement to its database tables, API endpoints, frontend screens, and test coverage. Used to verify completeness before each phase gate and before MVP release.

---

## P0 Functional Requirements Coverage

| FR ID | Requirement | DB Tables | API Endpoints | Frontend Screen | Test Coverage | Status |
|---|---|---|---|---|---|---|
| FR-01.1 | Users can sign in and sign out | `users` | `POST /auth/login`, `POST /auth/logout` | login page | test_auth_login_success, test_auth_session_lifecycle | VERIFIED (P1) |
| FR-01.2 | Protected workflows require auth | all | all protected routes | session guards | test_auth_session_lifecycle | VERIFIED (P1) |
| FR-01.3 | Backend enforces role/org permissions | `organization_memberships`, `platform_roles`, `reviewer_assignments` | all | n/a (backend) | test_auth_login_success | VERIFIED (P1) |
| FR-01.4 | NGO A cannot access NGO B private data | all org-scoped | all org routes | n/a | test_tenant_isolation_membership | VERIFIED (P1) |
| FR-01.5 | Reviewers access only assigned cases | `reviewer_assignments`, `review_cases` | `/review/cases` | reviewer queue | T-11.8 | TODO |
| FR-01.6 | Public users access JANVISHWAS without auth | `public_snapshots`, `public_snapshot_items` | `/public/ngos` | public portal | test_public_janvishwas_search | VERIFIED (P1) |
| FR-01.7 | Invalid/expired sessions rejected | `users` | all | login redirect | test_auth_login_invalid_password | VERIFIED (P1) |
| FR-01.8 | Critical changes audited | `audit_events` | all mutation routes | n/a | T-14.5 | TODO |
| FR-02.1 | Authorized users create NGO profile | `organizations`, `organization_memberships` | `POST /organizations` | NGO onboarding | T-5.6 | TODO |
| FR-02.2 | Authorized users update editable fields | `organizations` | `PATCH /organizations/{id}` | profile edit | T-5.6 | TODO |
| FR-02.3 | Profiles belong to canonical org record | `organizations` | `GET /organizations/{id}` | n/a | T-5.6 | TODO |
| FR-02.4 | Registration refs labelled self-declared | `organizations.registration_reference` | `GET /organizations/{id}` | profile | T-5.6 | TODO |
| FR-02.5 | Changes attributable to user/date | `organizations.updated_at`, `audit_events` | n/a | n/a | T-5.6 | TODO |
| FR-02.6 | Private fields not in JANVISHWAS | `public_snapshot_items` (no private FKs) | `/public/ngos` | public profile | test_public_janvishwas_detail_profile | VERIFIED (P1) |
| FR-03.1 | Upload supported files | `documents`, `document_versions` | `POST /documents` | document upload | T-7.7 | TODO |
| FR-03.2 | Supported formats: PDF, JPG, JPEG, PNG | `document_versions.mime_type` | upload validation | upload | T-7.7 | TODO |
| FR-03.3 | Files stored privately | `document_versions.storage_key` (private) | download (auth) | n/a | T-7.7 | TODO |
| FR-03.4 | Files have integrity hash + metadata | `document_versions.sha256_checksum` | upload response | version history | T-7.7 | TODO |
| FR-03.5 | Documents support version history | `document_versions` | `GET /documents/{id}/versions` | version list | T-7.7 | TODO |
| FR-03.6 | Documents linked to org/grant/expenditure | `evidence_links` | `POST /evidence-links` | evidence viewer | T-7.7 | TODO |
| FR-03.7 | Only authorized users open private docs | `document_versions.storage_key` | `GET /versions/{id}/download` | document viewer | T-7.7 | TODO |
| FR-03.8 | Upload ≠ authenticity verified | `source_records.source_status` | n/a | source badge | T-7.7 | TODO |
| FR-04.1 | NGO Finance creates grants | `grants` | `POST /organizations/{id}/grants` | grants page | T-6.8 | TODO |
| FR-04.2 | Grant records source/amount/period | `grants` | grant body | grant form | T-6.8 | TODO |
| FR-04.3 | Record funding receipts | `funding_receipts` | `POST /grants/{id}/receipts` | receipts | T-6.8 | TODO |
| FR-04.4 | Grants associated with projects | `budget_allocations` | allocation routes | allocation | T-6.8 | TODO |
| FR-04.5 | Distinguish awarded/received/utilized | calculated | grant summary | summary tile | T-6.8 | TODO |
| FR-04.6 | Source documents attached | `evidence_links` | evidence-links | evidence viewer | T-7.7 | TODO |
| FR-05.1 | NGOs create projects | `projects` | `POST /organizations/{id}/projects` | projects page | T-6.8 | TODO |
| FR-05.2 | Projects have name/sector/period | `projects` | project body | project form | T-6.8 | TODO |
| FR-05.3 | Funding linked to projects | `budget_allocations` | allocation routes | allocation | T-6.8 | TODO |
| FR-05.4 | Budget has expenditure categories | `budget_allocations.category` | allocation | category view | T-6.8 | TODO |
| FR-05.5 | Budget revisions with history | `budget_allocations.revision_number` | revisions endpoint | allocation history | T-6.8 | TODO |
| FR-06.1 | Finance users add expenditures manually | `expenditures` | `POST /expenditures` | expense form | T-8.6 | TODO |
| FR-06.2 | CSV import | `import_batches`, `expenditures` | import routes | import page | T-9.6 | TODO |
| FR-06.3 | Preview before commit | `import_batches.status=validated` | validate endpoint | step 3 of import | T-9.6 | TODO |
| FR-06.4 | Invalid rows show specific errors | `import_batches.validation_errors` | validate response | error table | T-9.6 | TODO |
| FR-06.5 | Expenditure retains source/period | `expenditures.import_batch_id`, `source_row_number` | n/a | ledger | T-8.6 | TODO |
| FR-06.6 | Expenditures link to evidence | `evidence_links` | evidence-links | evidence viewer | T-7.7 | TODO |
| FR-06.7 | Corrections without destroying history | `expenditures.supersedes_expenditure_id` | corrections endpoint | ledger | T-8.6 | TODO |
| FR-06.8 | Repeated imports no duplication | `import_batches.idempotency_key` | commit endpoint | import status | T-9.6 | TODO |
| FR-07.1 | Exact currency arithmetic | `NUMERIC(18,2)` | decimal strings | INR display | T-10.11 | TODO |
| FR-07.2 | Finding identifies triggering rule | `findings.rule_code` | finding response | finding card | T-10.11 | TODO |
| FR-07.3 | Finding references relevant records | `finding_records` | finding detail | finding records | T-10.11 | TODO |
| FR-07.4 | Rules have identifiable versions | `findings.rule_version` | reconciliation | findings list | T-10.11 | TODO |
| FR-07.5 | Findings are review candidates, not fraud | `findings.summary` (neutral language) | neutral text | UI language | T-10.11 | TODO |
| FR-07.6 | Calculations reproducible | `rule_runs.input_fingerprint` | reconciliation | n/a | T-10.11 | TODO |
| FR-08.1 | Findings in review queue | `review_cases` | `GET /review/cases` | reviewer queue | T-11.8 | TODO |
| FR-08.2 | Cases associated with correct org/scope | `review_cases.organization_id` | n/a | case header | T-11.8 | TODO |
| FR-08.3 | Reviewers inspect supporting records | `finding_records`, `evidence_links` | case detail | evidence panel | T-11.8 | TODO |
| FR-08.4 | Reviewers request clarification | `review_events` | actions endpoint | case actions | T-11.8 | TODO |
| FR-08.5 | NGO responds with explanation/evidence | `review_events` | responses endpoint | NGO clarifications | T-11.8 | TODO |
| FR-08.6 | Reviewers record decisions | `review_events.event_type` | actions endpoint | decision form | T-11.8 | TODO |
| FR-08.7 | Every transition creates audit event | `review_events`, `audit_events` | n/a | timeline | T-11.8 | TODO |
| FR-08.8 | NGO cannot modify reviewer decisions | `review_events` (append-only) | n/a | n/a | T-11.8 | TODO |
| FR-09.1 | Public users search published NGOs | `public_snapshots` | `GET /public/ngos` | search page | T-13.6 | TODO |
| FR-09.2 | Search by name/state/district/sector | `public_snapshots` indexed | query params | search filters | T-13.6 | TODO |
| FR-09.3 | Unpublished orgs not in public results | `public_snapshots WHERE status='published'` | n/a | n/a | T-13.6 | TODO |
| FR-09.4 | Results link to published profiles | `public_snapshots.id` | organization_id | search results | T-13.6 | TODO |
| FR-09.5 | Public profiles from approved disclosures | `public_snapshots`, `public_snapshot_items` | `/public/ngos/{id}` | public profile | T-13.6 | TODO |
| FR-09.6 | Public search no restricted info | `public_snapshot_items` (no private FKs) | n/a | n/a | T-13.6 | TODO |
| FR-10.1 | Funding/expenditure show reporting period | `public_snapshot_items.source_record_id` | public profile | finance section | T-13.6 | TODO |
| FR-10.2 | Charts use only approved public info | `public_snapshot_items` | n/a | chart data | T-13.6 | TODO |
| FR-10.3 | Reported vs independently checked | `source_records.source_status` | public source labels | source badge | T-13.6 | TODO |
| FR-10.4 | Missing data not shown as zero | null handling | null in response | "Not available" label | T-13.6 | TODO |
| FR-10.5 | FCRA info only when approved/sourced | `public_snapshot_items.item_type` | disclosure eligibility | FCRA section | T-12.7 | TODO |
| FR-10.6 | Public indicators describe availability/freshness | `public_snapshots.published_at` | transparency_indicators | indicators section | T-13.6 | TODO |
| FR-10.7 | No NGO trustworthiness/fraud score | n/a — explicitly excluded | n/a | n/a — UI prohibition | T-14.5 | TODO |
| FR-11.1 | NGO users prepare disclosure draft | `public_snapshots` (status=draft) | `POST /disclosures` | disclosure form | T-12.7 | TODO |
| FR-11.2 | Drafts show selected public fields | `public_snapshot_items` | draft detail | disclosure preview | T-12.7 | TODO |
| FR-11.3 | Publication requires approved action | `public_snapshots.approved_by` | moderator approve | moderation queue | T-12.7 | TODO |
| FR-11.4 | Publication produces versioned snapshot | `public_snapshots.version_number` | approve endpoint | n/a | T-12.7 | TODO |
| FR-11.5 | Private docs excluded from publication | no storage_key in `public_snapshot_items` | n/a | privacy preview | T-12.7 | TODO |
| FR-11.6 | Published data can be superseded/retracted | `public_snapshots.status` | retract endpoint | moderation | T-12.7 | TODO |
| FR-12.1 | Org creation audited | `audit_events` | n/a | n/a | T-14.5 | TODO |
| FR-12.2 | Grant/financial record changes audited | `audit_events` | n/a | n/a | T-14.5 | TODO |
| FR-12.3 | Document uploads audited | `audit_events` | n/a | n/a | T-14.5 | TODO |
| FR-12.4 | Import/correction audited | `audit_events` | n/a | n/a | T-14.5 | TODO |
| FR-12.5 | Review assignments/decisions audited | `audit_events`, `review_events` | n/a | timeline | T-11.8 | TODO |
| FR-12.6 | Publication audited | `audit_events` | n/a | n/a | T-12.7 | TODO |
| FR-12.7 | Permission changes audited | `audit_events` | n/a | n/a | T-14.5 | TODO |

---

## User Story Coverage

| US ID | Story | Phase | Tasks | Status |
|---|---|---|---|---|
| US-01 | NGO admin creates organization profile | 5 | T-5.1–T-5.6 | TODO |
| US-02 | Upload registration/supporting documents | 7 | T-7.1–T-7.7 | TODO |
| US-03 | Record grants and receipts | 6 | T-6.3–T-6.4 | TODO |
| US-04 | Import expenditure records | 9 | T-9.1–T-9.6 | TODO |
| US-05 | Link invoices to expenditure | 7, 8 | T-7.4, T-8.3 | TODO |
| US-06 | See reconciliation results | 10 | T-10.9–T-10.11 | TODO |
| US-07 | Reviewer sees assigned findings and sources | 11 | T-11.2–T-11.3 | TODO |
| US-08 | Reviewer requests clarification and records decisions | 11 | T-11.4–T-11.6 | TODO |
| US-09 | NGO approves disclosure | 12 | T-12.2–T-12.4 | TODO |
| US-10 | Citizen searches NGOs by location/sector | 13 | T-13.1–T-13.3 | TODO |
| US-11 | Citizen sees funding/expenditure charts | 13 | T-13.4 | TODO |
| US-12 | Citizen sees source labels and reporting dates | 13 | T-13.5 | TODO |
| US-13 | AI suggests invoice fields (P1) | 15 | T-15.1 | P1 |
| US-14 | AI explains findings (P1) | 15 | T-15.2 | P1 |
| US-15 | Citizen asks questions about published NGO info (P1) | 15 | T-15.3 | P1 |
| US-16 | Donor monitors grant utilization (P1) | 15 | T-15.4 | P1 |
| US-17 | NGO PM reports milestones (P1) | 15 | T-15.4 | P1 |
| US-18 | Anomaly prioritization for reviewer (P2) | 15 | T-15.5 | P2 |

---

## Golden Demo Financial Fixture Traceability

| Financial Concept | Formula | DB Source | Test Task |
|---|---|---|---|
| Grant award amount | `grants.award_amount` = ₹12,00,000 | `grants` | T-10.11 |
| Funds received | `SUM(funding_receipts.amount)` = ₹10,00,000 | `funding_receipts` | T-10.11 |
| Recognized expenditure | `SUM(expenditures.amount WHERE status='posted')` = ₹7,60,000 | `expenditures` | T-10.11 |
| Remaining award | `12,00,000 − 7,60,000` = ₹4,40,000 | calculated | T-10.11 |
| Remaining received funds | `10,00,000 − 7,60,000` = ₹2,40,000 | calculated | T-10.11 |
| Undisbursed award | `12,00,000 − 10,00,000` = ₹2,00,000 | calculated | T-10.11 |
