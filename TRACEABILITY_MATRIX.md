# TRACEABILITY_MATRIX.md — TrustSetu360 × JANVISHWAS

**Version:** 1.1 · **Last updated:** 2026-11-27

Maps every P0 PRD functional requirement to its database tables, API endpoints, frontend screens, and test coverage using explicit verification statuses (`VERIFIED`, `PARTIAL`, `NOT_RUN`, `NOT_APPLICABLE`). Used to verify completeness before each phase gate and controlled release.

---

## P0 Functional Requirements Coverage

| FR ID | Requirement | DB Tables | API Endpoints | Frontend Screen | Test Coverage | Status |
|---|---|---|---|---|---|---|
| FR-01.1 | Users can sign in and sign out | `users` | `POST /auth/login`, `POST /auth/logout` | login page | test_auth_login_success, test_auth_session_lifecycle | VERIFIED (P1) |
| FR-01.2 | Protected workflows require auth | all | all protected routes | session guards | test_auth_session_lifecycle | VERIFIED (P1) |
| FR-01.3 | Backend enforces role/org permissions | `organization_memberships`, `platform_roles`, `reviewer_assignments` | all | n/a (backend) | test_auth_login_success | VERIFIED (P1) |
| FR-01.4 | NGO A cannot access NGO B private data | all org-scoped | all org routes | n/a | test_tenant_isolation_membership | VERIFIED (P1) |
| FR-01.5 | Reviewers access only assigned cases | `reviewer_assignments`, `review_cases` | `/review/cases` | `CaseQueue`, `CaseDetailPage` | `test_security_revocation_rls_and_db_role_immutability` | VERIFIED (P11) |
| FR-01.6 | Public users access JANVISHWAS without auth | `public_snapshots`, `public_snapshot_items` | `/public/ngos` | public portal | test_public_janvishwas_search | VERIFIED (P1) |
| FR-01.7 | Invalid/expired sessions rejected | `users` | all | login redirect | test_auth_login_invalid_password | VERIFIED (P1) |
| FR-01.8 | Critical changes audited | `audit_events` | all mutation routes + `GET /organizations/{id}/audit-events` | dashboard activity | test_audit_events_recorded, test_full_phase6_e2e_workflow_and_audit_trail | VERIFIED (P2/P6) |
| FR-02.1 | Authorized users create NGO profile | `organizations`, `organization_memberships` | `POST /organizations` | NGO onboarding | test_organization_lifecycle_and_permissions | VERIFIED (P2) |
| FR-02.2 | Authorized users update editable fields | `organizations` | `PATCH /organizations/{id}` | profile edit | test_organization_lifecycle_and_permissions | VERIFIED (P2) |
| FR-02.3 | Profiles belong to canonical org record | `organizations` | `GET /organizations/{id}` | profile | test_organization_lifecycle_and_permissions | VERIFIED (P2) |
| FR-02.4 | Registration refs labelled self-declared | `organizations.registration_reference` | `GET /organizations/{id}` | profile | test_organization_lifecycle_and_permissions | VERIFIED (P2) |
| FR-02.5 | Changes attributable to user/date | `organizations.updated_at`, `audit_events` | `GET /organizations/{id}/audit-events` | dashboard activity | test_audit_events_recorded | VERIFIED (P2) |
| FR-02.6 | Private fields not in JANVISHWAS | `public_snapshot_items` (no private FKs) | `/public/ngos` | public profile | test_public_janvishwas_detail_profile | VERIFIED (P1) |
| FR-03.1 | Upload supported files | `documents`, `document_versions` | `POST /documents` | `DocumentsPage`, `FileUpload` | `test_upload_pdf_jpg_png_persists_in_minio_and_hides_storage_key` | VERIFIED (P7) |
| FR-03.2 | Supported formats: PDF, JPG, JPEG, PNG | `document_versions.mime_type` | upload validation | `FileUpload` | `test_file_validation.py`, `test_rejects_invalid_spoofed_oversized_empty_and_js_pdf_uploads` | VERIFIED (P7) |
| FR-03.3 | Files stored privately | `document_versions.storage_key` (private) | download (auth) | n/a | `test_upload_pdf_jpg_png_persists_in_minio_and_hides_storage_key` | VERIFIED (P7) |
| FR-03.4 | Files have integrity hash + metadata | `document_versions.sha256_checksum` | upload response | `DocumentDetailPage`, `DocumentViewerModal` | `test_read_and_validate_upload`, `test_upload_pdf_jpg_png_persists_in_minio_and_hides_storage_key` | VERIFIED (P7) |
| FR-03.5 | Documents support version history | `document_versions` | `GET/POST /documents/{id}/versions` | `DocumentDetailPage` | `test_replacement_version_preserves_history_and_concurrent_uploads` | VERIFIED (P7) |
| FR-03.6 | Documents linked to org/grant/expenditure | `evidence_links` | `GET/POST /evidence-links` | `EntityEvidenceSection`, `DocumentDetailPage` | `test_evidence_links_validation_duplicate_and_cross_org_denial` | VERIFIED (P7) |
| FR-03.7 | Only authorized users open private docs | `document_versions.storage_key` | `GET /versions/{id}/download` | `DocumentViewerModal` | `test_reviewer_grant_scoping_enforced_on_documents_and_downloads`, `test_unauth_cross_tenant_platform_admin_moderator_and_rate_limit` | VERIFIED (P7) |
| FR-03.8 | Upload ≠ authenticity verified | `source_records.source_status` | `POST /sources` | `SourcesPage`, `SourceBadge` | `test_sources_role_guard_and_ssrf_validation`, `phase7.test.tsx` | VERIFIED (P7) |
| FR-04.1 | NGO Finance creates grants | `grants` | `POST /organizations/{id}/grants` | GrantsPage | test_grants_monetary_precision_and_duplicate_sanction_ref | VERIFIED (P6) |
| FR-04.2 | Grant records source/amount/period | `grants` | `GET/PATCH /organizations/{id}/grants` | GrantDetailPage | test_grants_monetary_precision_and_duplicate_sanction_ref | VERIFIED (P6) |
| FR-04.3 | Record funding receipts | `funding_receipts` | `POST /grants/{id}/receipts` | GrantDetailPage (Receipts tab) | test_funding_receipts_and_idempotent_duplicate_prevention | VERIFIED (P6) |
| FR-04.4 | Grants associated with projects | `budget_allocations` | `POST /grants/{id}/allocations` | GrantDetailPage (Allocations tab) | test_budget_allocation_revisions_history_and_concurrency | VERIFIED (P6) |
| FR-04.5 | Distinguish awarded/received/utilized | calculated (`calculations.py`) | `GET /grants/{id}`, `GET /financial-summary` | FinancialMetricTile, NgoDashboard | test_golden_community_water_fixture_with_expenditures | VERIFIED (P6) |
| FR-04.6 | Source documents attached | `evidence_links` | `GET/POST /evidence-links` | `GrantDetailPage` (Evidence tab & Receipt modal) | `test_evidence_links_validation_duplicate_and_cross_org_denial` | VERIFIED (P7) |
| FR-05.1 | NGOs create projects | `projects` | `POST /organizations/{id}/projects` | ProjectsPage | test_projects_crud_date_validation_and_lifecycle | VERIFIED (P6) |
| FR-05.2 | Projects have name/sector/period | `projects` | `GET/PATCH /organizations/{id}/projects` | ProjectDetailPage | test_projects_crud_date_validation_and_lifecycle | VERIFIED (P6) |
| FR-05.3 | Funding linked to projects | `budget_allocations` | `GET /projects/{id}/allocations` | ProjectDetailPage | test_budget_allocation_revisions_history_and_concurrency | VERIFIED (P6) |
| FR-05.4 | Budget has expenditure categories | `budget_allocations.category` | `GET /grants/{id}/allocations` | GrantDetailPage | test_budget_allocation_revisions_history_and_concurrency | VERIFIED (P6) |
| FR-05.5 | Budget revisions with history | `budget_allocations.revision_number` | `POST /allocations/{id}/revisions`, `/history` | GrantDetailPage (History modal) | test_budget_allocation_revisions_history_and_concurrency | VERIFIED (P6) |
| FR-06.1 | Finance users add expenditures manually | `expenditures` | `POST /organizations/{id}/expenditures` | `ExpendituresPage` | `test_golden_seeded_fixture_and_correction_scenario` | VERIFIED (P8) |
| FR-06.2 | CSV import | `import_batches`, `expenditures` | `POST /organizations/{id}/imports`, `GET .../imports` | `ImportsPage` | `test_golden_50k_import_calculations_provenance_correction_and_idempotency` | VERIFIED (P9) |
| FR-06.3 | Preview before commit | `import_batches.status=validated` | `GET /imports/{id}` & `POST .../validate` | `ImportsPage` (Steps 2–3) | `test_golden_50k_import_calculations_provenance_correction_and_idempotency` | VERIFIED (P9) |
| FR-06.4 | Invalid rows show specific errors | `import_batches.validation_errors` | `POST .../validate` & `GET .../errors/export` | `ImportsPage` (Step 3 error table) | `test_at04_invalid_rows_multi_error_formula_export_and_zero_commit` | VERIFIED (P9) |
| FR-06.5 | Expenditure retains source/period | `expenditures.import_batch_id`, `source_row_number`, `expense_date` | `GET /organizations/{id}/expenditures[/{eid}]` | `ExpendituresPage` / `ExpenditureDetailPage` | `test_golden_50k_import_calculations_provenance_correction_and_idempotency` | VERIFIED (P9) |
| FR-06.6 | Expenditures link to evidence | `evidence_links` | `POST /evidence-links` & `carry_forward_evidence` | `ExpenditureDetailPage` (`EntityEvidenceSection`) | `test_evidence_preserved_on_original_and_carried_to_replacement_with_reviewer_scope` | VERIFIED (P8) |
| FR-06.7 | Corrections without destroying history | `expenditures.supersedes_expenditure_id`, `correction_reason` | `POST /expenditures/{id}/corrections` | `ExpenditureDetailPage` (Correction Chain) | `test_concurrent_corrections_duplicate_prevention_and_rollback` | VERIFIED (P8) |
| FR-06.8 | Repeated imports no duplication | `import_batches.idempotency_key`, `file_sha256` | `POST /imports`, `POST .../commit` | `ImportsPage` (Steps 1, 4, 5) | `test_storage_failure_orphan_cleanup_concurrent_commit_and_db_rollback` | VERIFIED (P9) |
| FR-07.1 | Exact currency arithmetic | `NUMERIC(18,2)` | decimal strings (`calculations.py`) | INR display (`formatINR`) | test_parse_api_money_exact_and_rejections | VERIFIED (P6) |
| FR-07.2 | Finding identifies triggering rule | `findings.rule_code` | `GET .../findings` | `ReconciliationPage`, `FindingDetailPage` | `test_all_rules_at06_rule01_to_rule05_end_to_end` | VERIFIED (P10) |
| FR-07.3 | Finding references relevant records | `finding_records` | `GET .../findings/{fid}` | `FindingDetailPage` (Supporting Records) | `test_all_rules_at06_rule01_to_rule05_end_to_end` | VERIFIED (P10) |
| FR-07.4 | Rules have identifiable versions | `findings.rule_version`, `rule_runs.ruleset_version` | `GET .../reconciliations`, `.../findings` | `ReconciliationPage`, `FindingDetailPage` | `test_at07_golden_financials_draft_exclusion_reproducibility_and_stale` | VERIFIED (P10) |
| FR-07.5 | Findings are review candidates, not fraud | `findings.summary` (neutral language) | neutral text | `ReconciliationPage`, `FindingDetailPage` disclaimer | `phase10.test.tsx` + `GRANTTRACE_RULE_CATALOG.md` | VERIFIED (P10) |
| FR-07.6 | Calculations reproducible | `rule_runs.input_fingerprint`, `finding_fingerprint` | `POST .../reconciliations` (`reused=true`) | `ReconciliationPage` (`STALE` indicator) | `test_at07_golden_financials_draft_exclusion_reproducibility_and_stale` | VERIFIED (P10) |
| FR-08.1 | Findings in review queue | `review_cases` | `GET /review/cases`, `/review/workload` | `ReviewerDashboard`, `CaseQueue` | `test_case_creation_idempotency_and_scoped_assignment`, `phase11.test.tsx` | VERIFIED (P11) |
| FR-08.2 | Cases associated with correct org/scope | `review_cases.organization_id`, `reviewer_assignments` | `POST /review/cases/{id}/assign` | `AdminDashboard`, `CaseDetailPage` | `test_case_creation_idempotency_and_scoped_assignment` | VERIFIED (P11) |
| FR-08.3 | Reviewers inspect supporting records | `finding_records`, `evidence_links` | `GET /review/cases/{id}`, `GET .../download` | `CaseDetailPage`, `DocumentViewerModal` | `test_at08_clarification_workflow_evidence_and_internal_note_isolation` | VERIFIED (P11) |
| FR-08.4 | Reviewers request clarification | `review_events` | `POST /review/cases/{id}/actions` | `CaseDetailPage` | `test_at08_clarification_workflow_evidence_and_internal_note_isolation` | VERIFIED (P11) |
| FR-08.5 | NGO responds with explanation/evidence | `review_events`, `evidence_links` | `POST /organizations/{id}/review-cases/{id}/responses` | `ClarificationsPage`, `ClarificationDetailPage` | `test_at08_clarification_workflow_evidence_and_internal_note_isolation`, `phase11.test.tsx` | VERIFIED (P11) |
| FR-08.6 | Reviewers record decisions | `review_events.event_type` | `POST /review/cases/{id}/actions` | `CaseDetailPage` (Decision Modals) | `test_at09_terminal_decisions_concurrency_rollback_and_historical_preservation` | VERIFIED (P11) |
| FR-08.7 | Every transition creates audit event | `review_events`, `audit_events` | `GET /review/cases/{id}/events`, `.../audit-events` | `CaseDetailPage` Timeline | `test_at09_terminal_decisions_concurrency_rollback_and_historical_preservation` | VERIFIED (P11) |
| FR-08.8 | NGO cannot modify reviewer decisions | `review_events` (append-only) | server guards + `REVOKE UPDATE, DELETE` | `ClarificationDetailPage` | `test_review_state_machine.py`, `test_security_revocation_rls_and_db_role_immutability` | VERIFIED (P11) |
| FR-09.1 | Public users search published NGOs | `public_snapshots`, `v_janvishwas_published_ngos` | `GET /public/ngos`, `GET /public/ngos/facets` | `JanvishwasHomePage`, `NgoDirectoryPage` | `test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `phase13.test.tsx` | VERIFIED (P13) |
| FR-09.2 | Search by name/state/district/sector | `public_snapshots` partial + trigram indexes (`0010`) | query params + `sort` (`recent`, `name_asc`) | `PublicSearchFilters` | `test_search_param_normalization_and_ilike_escaping`, `test_at11_to_at16_...` | VERIFIED (P13) |
| FR-09.3 | Unpublished orgs not in public results | `public_snapshots WHERE status='published'` + `janvishwas_public` | `404 RESOURCE_NOT_FOUND` on detail / omitted in search | `PublicErrorState`, `NgoDirectoryPage` | `test_at11_to_at16_...`, `test_phase13_sqli_rate_limit_and_janvishwas_public_db_role`, Chrome CDP Workflow D/E | VERIFIED (P13) |
| FR-09.4 | Results link to published profiles | `public_snapshots.id`, `organization_id` | `/public/ngos` -> `organization_id` | `PublicNgoCard` | `phase13.test.tsx`, Chrome CDP Workflow A/B | VERIFIED (P13) |
| FR-09.5 | Public profiles from approved disclosures | `public_snapshots`, `public_snapshot_items`, `v_janvishwas_published_items` | `GET /public/ngos/{id}` (`PublicSnapshotCache`, `max-age=0, must-revalidate`) | `NgoTransparencyProfilePage` | `test_at11_to_at16_...`, Chrome CDP Workflow A/B/D | VERIFIED (P13) |
| FR-09.6 | Public search no restricted info | `public_snapshot_items` (no private FKs) | `extra="forbid"` + `assert_no_private_fields` | allowlisted public cards/sections | `test_assert_no_private_fields_catches_nested_leaks`, `test_phase13_sqli_rate_limit_and_janvishwas_public_db_role` | VERIFIED (P13) |
| FR-10.1 | Funding/expenditure show reporting period | `public_snapshots.reporting_period_*`, `public_snapshot_items` | `reporting_period`, `publication` | `ReportingPeriodLabel`, `PublicFinancialSummary` | `test_build_enhanced_public_profile_distinguishes_zero_missing_and_unassessed_fcra`, `phase13.test.tsx` | VERIFIED (P13) |
| FR-10.2 | Charts use only approved public info | `public_snapshot_items` (`WHERE status='published'`) | `/public/ngos/{id}` (`funding`, `expenditure`) | `PublicFundingChart`, `PublicExpenditureChart`, `AccessibleChartTable` | `test_at11_to_at16_...`, `phase13.test.tsx`, Chrome CDP Workflow A | VERIFIED (P13) |
| FR-10.3 | Reported vs independently checked | `public_snapshot_items.public_source_status` | `source_status`, `source_name`, `source_date` | `SourceStatusLabel`, `SourceReferencePanel` | `test_at11_to_at16_...`, `phase13.test.tsx`, Chrome CDP Workflow A | VERIFIED (P13) |
| FR-10.4 | Missing data not shown as zero | `amount_value` null vs `"0.00"` | `"0.00"` vs absent / availability `NOT_AVAILABLE` | `"Not available"` vs `₹0.00` (`PublicFinancialSummary`) | `test_build_enhanced_public_profile_...`, `test_at11_to_at16_...`, `phase13.test.tsx` | VERIFIED (P13) |
| FR-10.5 | FCRA info only when approved/sourced | `public_snapshot_items.item_type` | `registrations`, `transparency_indicators` | Registrations & FCRA section (`NgoTransparencyProfilePage`) | `test_build_enhanced_public_profile_...`, `test_at11_to_at16_...`, `phase13.test.tsx` | VERIFIED (P13) |
| FR-10.6 | Public indicators describe availability/freshness | `public_snapshots.published_at`, `reporting_period` | `transparency_indicators` | `DisclosureAvailabilityIndicator`, `PublicationTimestamp` | `test_build_enhanced_public_profile_...`, `phase13.test.tsx` | VERIFIED (P13) |
| FR-10.7 | No NGO trustworthiness/fraud score | n/a — explicitly excluded | rejected by `assert_no_private_fields` & `extra="forbid"` | n/a — neutral disclaimers (`NgoTransparencyProfilePage`) | `test_assert_no_private_fields_catches_nested_leaks` (P13), `test_phase14_release_verification.py`, Chrome CDP Workflow C | VERIFIED (P14) |
| FR-11.1 | NGO users prepare disclosure draft | `public_snapshots` (status=draft) | `POST /organizations/{id}/disclosures` | `DisclosuresPage`, `DisclosureDetailPage` | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`, `phase12.test.tsx` | VERIFIED (P12) |
| FR-11.2 | Drafts show selected public fields | `public_snapshot_items` | `GET /organizations/{id}/disclosures/{sid}` (`public_preview`) | `DisclosureDetailPage`, `PublicSnapshotPreview` | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`, `test_disclosure_policy_and_state.py` | VERIFIED (P12) |
| FR-11.3 | Publication requires approved action | `public_snapshots.approved_by` | `POST /moderation/disclosures/{id}/approve` | `ModerationQueuePage`, `ModerationDetailPage` | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`, `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` | VERIFIED (P12) |
| FR-11.4 | Publication produces versioned snapshot | `public_snapshots.version_number` | `POST /moderation/disclosures/{id}/approve` | `ModerationDetailPage`, `PublicSnapshotPreview` | `test_concurrent_approvals_race_and_rollback_preserve_single_published` | VERIFIED (P12) |
| FR-11.5 | Private docs excluded from publication | no `storage_key` in `public_snapshot_items` | privacy scanner + allowlist | `PublicSnapshotPreview` | `test_disclosure_policy_and_state.py`, `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` | VERIFIED (P12) |
| FR-11.6 | Published data can be superseded/retracted | `public_snapshots.status` | `approve` (supersede) & `POST .../retract` | `ModerationDetailPage` | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract` | VERIFIED (P12) |
| FR-12.1 | Org creation audited | `audit_events` | `POST /organizations` | AdminDashboard | test_audit_events_recorded | VERIFIED (P2) |
| FR-12.2 | Grant/financial record changes audited | `audit_events` | `GET /organizations/{id}/audit-events` | NgoDashboard | test_full_phase6_e2e_workflow_and_audit_trail | VERIFIED (P6) |
| FR-12.3 | Document uploads audited | `audit_events` | `POST /documents`, `/versions`, `/download`, `/evidence-links`, `/sources` | `NgoDashboard` | `test_audit_events_recorded_without_leaking_storage_key` | VERIFIED (P7) |
| FR-12.4 | Import/correction audited | `audit_events` | `POST /expenditures`, `PATCH`, `POST .../corrections`, `POST /imports/*` | `NgoDashboard`, `ImportsPage` | `test_auth_cross_tenant_reviewer_rls_rate_limit_and_audit` | VERIFIED (P8/P9) |
| FR-12.5 | Review assignments/decisions audited | `audit_events`, `review_events` | `POST /review/cases/*/assign`, `/actions`, `/responses` | `CaseDetailPage` Timeline | `test_at08_clarification_workflow_evidence_and_internal_note_isolation` | VERIFIED (P11) |
| FR-12.6 | Publication audited | `audit_events` | `POST .../disclosures*`, `/moderation/disclosures*` | `DisclosuresPage`, `ModerationDetailPage` | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`, `test_concurrent_approvals_race_and_rollback_preserve_single_published` | VERIFIED (P12) |
| FR-12.7 | Permission changes audited | `audit_events` | `/members`, `/platform-roles`, `/reviewer-assignments` | MembersPage, AdminDashboard | test_audit_events_recorded | VERIFIED (P2) |

---

## User Story Coverage

| US ID | Story | Phase | Tasks | Status |
|---|---|---|---|---|
| US-01 | NGO admin creates organization profile | 5 | T-5.1–T-5.6 | DONE |
| US-02 | Upload registration/supporting documents | 7 | T-7.1–T-7.7 | DONE |
| US-03 | Record grants and receipts | 6 | T-6.3–T-6.4 | DONE |
| US-04 | Import expenditure records | 9 | T-9.1–T-9.6 | DONE |
| US-05 | Link invoices to expenditure | 7, 8 | T-7.4, T-8.3 | DONE |
| US-06 | See reconciliation results | 10 | T-10.9–T-10.11 | DONE |
| US-07 | Reviewer sees assigned findings and sources | 11 | T-11.1–T-11.3, T-11.7 | DONE |
| US-08 | Reviewer requests clarification and records decisions | 11 | T-11.4–T-11.8 | DONE |
| US-09 | NGO approves disclosure | 12 | T-12.1–T-12.7 | DONE |
| US-10 | Citizen searches NGOs by location/sector | 13 | T-13.1–T-13.3 | DONE |
| US-11 | Citizen sees funding/expenditure charts | 13 | T-13.4 | DONE |
| US-12 | Citizen sees source labels and reporting dates | 13 | T-13.5 | DONE |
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
| Undisbursed award | `12,00,000 − 10,00,000` = ₹2,00,000 | calculated | T-10.11 / T-14.4 |

---

## Phase 14 Cross-Cutting Verification & Release Readiness Coverage

| Scope ID | Requirement / Gate | Primary Implementation | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **T-14.1** | Append-only audit & secret redaction | `audit_events` (`REVOKE DELETE`), `core/audit.py` | `test_phase14_release_verification.py`, `security_check.py` (7/7, `280` files) | **VERIFIED** |
| **T-14.2** | Admin governance & operational metrics | `modules/admin/router.py`, `core/observability.py` | `GET /ready`, `GET /api/v1/admin/metrics` (`PLATFORM_ADMIN`-only), `test_phase14_observability_ready_metrics_prod_logging_and_failure_isolation` | **VERIFIED** |
| **T-14.3** | Clean install & deterministic Golden/extended seeds | `seed_demo.py`, `seed_golden_extended.py`, `csv_import_sample.csv` | `verify_clean_install.py` (`24` domain tables, `2` views, `0010`, idempotent seed) | **VERIFIED** |
| **T-14.4** | Full 42-step P0 workflow & coordinated backup/restore | `test_phase14_release_verification.py`, `backup_platform.py`, `restore_platform.py` | `214/214` pytest, Chrome CDP Workflow C, `RESTORE_DRILL_PASSED` (`23.168s`, `rls_cross_tenant_rows=0`) | **VERIFIED** |
| **T-14.5** | Security isolation, privilege, & dependency audit | `security_check.py`, `npm audit`, PostgreSQL RLS | `trustsetu_app` & `janvishwas_public` verified; `npm audit` `9` advisories (`3` prod); `semgrep`/`gitleaks`/`pip-audit`/`trivy` `NOT_RUN` locally | **PARTIAL** |
| **T-14.6** | All-6-workspace responsive (`320–1440px`) & accessibility | `apps/web/src/`, `AccessibleChartTable.tsx` | Chrome CDP 6-workspace sweep (`0` overflow, `0` console errors, `0` unlabeled controls); manual screen-reader/Axe scoring pending | **PARTIAL** |
| **T-14.7 / 14.8** | Docs, OpenAPI (`77` `/api/v1` routes), & release gates | `docs/API.md`, `ROLE_PERMISSION_MATRIX.md`, `RELEASE_READINESS.md`, 15 Phase 14 reports | Independent audit `c9a82a09` + reconciled registers (`v0.11.0`) | **VERIFIED** |

---

## Phase 15.1 — AI/ML Data Engineering & Evaluation Foundation Coverage

| Task ID | Scope / PRD Story | Primary Implementation (`ml/`) | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **T-15.1.1** | Isolated ML env & Phase 14 audit | `ml/requirements.txt`, `ml/requirements.lock`, `.github/workflows/security_scan.yml` | CPU Python 3.13 venv built; `services/api` untouched (`AI_PROVIDER=disabled`) | **VERIFIED** |
| **T-15.1.2** | Canonical data contracts | `ml/src/ml/contracts/schemas.py` (`13` Pydantic v2 models) | `tests/test_contracts.py` (`11/11` passed) | **VERIFIED** |
| **T-15.1.3** | Synthetic financial & golden generators | `ngo_generator.py`, `financial_generator.py`, `correction_generator.py`, `golden_fixture.py` | `small` (`3,934` exp) & `large` (`1,000` orgs, `108,064` exp), `test_generators.py` (`16/16`) | **VERIFIED** |
| **T-15.1.4** | ProofExtract synthetic docs & preprocessing | `document_generator.py`, `annotation_generator.py`, `document_ai/preprocessor.py` | `100` watermarked PDFs + `100` annotations + `100/100` PNG renders; `test_documents_and_validation.py` | **VERIFIED** |
| **T-15.1.5** | Preprocessing & 12-feature engineering | `financial_preprocessor.py`, `financial_features.py` | `108,064/108,064` valid; `test_preprocessing.py` (`8/8`), `test_features_and_splitting.py` (`5/5`) | **VERIFIED** |
| **T-15.1.6** | Leakage-free splits, validation & manifests | `splitter.py`, `validator.py`, `registry/manifest_registry.py` | `0` org overlap (`small` & `large`); SHA-256 manifests (`27` small / `25` large files) | **VERIFIED** |
| **T-15.1.7** | Eval datasets & metric suites (`US-13`–`15`, `18`) | `public_corpus.py`, `evaluation_dataset.py`, `research_dataset.py`, `ml/evaluation/*` | `25` corpus + `200` Q&A + `27` alert + `3,646` anomaly rows; `test_evaluation_metrics.py` (`29/29`) | **VERIFIED** |
| **T-15.1.8** | End-to-end CLI & governance docs | `ml/src/ml/scripts/pipeline.py` (`11` commands), 14 reports | `79/79` ML tests passing; real-data processing remains **BLOCKED** (`D-17`–`D-21`) | **VERIFIED** |

---

## Phase 15.2 — ProofExtract Document Intelligence Coverage (Synthetic / Production-Gated)

| Task ID | Scope / PRD Story | Primary Implementation | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **T-15.2.1** | CPU OCR runtime & SHA-256 manifest | `ml/.venv` (`rapidocr-onnxruntime==1.2.3`, `onnxruntime==1.32.0`, `pdfplumber`, `pypdfium2`), `model_manifest.json` | 3 ONNX SHA-256 checksums verified (`test_timeout_artifact_verification_and_ground_truth_isolation`) | **VERIFIED** |
| **T-15.2.2** | Modular ProofExtract pipeline (`ml/document_ai/`) | `file_guard`, `classifier`, `native_pdf`, `cv_preprocessing`, `ocr_engine`, `layout_analyzer`, `field_extractor`, `normalization`, `validator`, `confidence`, `worker` | `test_proofextract_pipeline.py` (9 tests incl. real RapidOCR, fail-closed timeout & math mismatch) | **VERIFIED** |
| **T-15.2.3** | Multi-format V2 dataset & Golden Invoice | `dataset_expander.py` (`500` docs: `350` dev / `150` unseen test), Golden `SYN-INV-2026-001` | `expand-dataset` (77.64s) & `verify-golden` | **VERIFIED** |
| **T-15.2.4** | Controlled benchmarks (`Experiments A–E`) | `benchmark.py`, `proofextract_cli.py`, `ml/reports/proofextract/benchmark_results.json` | Native F1 `0.9870`, `binarize_clean` RapidOCR F1 `0.9459` / Doc EM `0.9000` (`--max-per-slice 10`) | **VERIFIED (Synthetic)** |
| **T-15.2.5** | Schema, isolated backend & draft-only UI (`US-13`) | `0011_phase15_2_proofextract.py`, `modules/proofextract/`, `ProofExtractPanel.tsx` | `test_phase15_2_proofextract.py` (`3/3`), `phase15_2.test.tsx` (`2/2`), `mypy` (`0`/`82`), `503` in prod (`D-17`/`D-18` Pending) | **VERIFIED (Gated)** |

---

## Phase 15.3 — ExplainMyAlert Grounded Explanations Coverage (`US-14` / Deterministic Baseline; Live LLM `D-19` Gated)

| Task ID | Scope / PRD Story | Primary Implementation | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **T-15.3.1** | `ml.explanation` core, templates (`RULE-01`–`06`, `en`/`hi`/`mr`) & grounding | `ml/src/ml/explanation/*` | `test_explainmyalert.py` (`10/10`), `98/98` ML pytest | **VERIFIED** |
| **T-15.3.2** | Expanded synthetic evaluation & adversarial fallback | `eval_v2.py` (`140` cases), `explainmyalert_cli.py` | Exp A `1.0000` numerical/citation match; Exp B `BLOCKED/NOT_RUN`; Exp C `5/5` probes | **VERIFIED (Det/Fallback)** |
| **T-15.3.3** | Immutable `finding_explanations` (`0012`), API routes & Reviewer assist (`US-14`) | `0012_phase15_3_explainmyalert.py`, `modules/explainmyalert/`, `ExplainMyAlertPanel.tsx` | `test_phase15_3_explainmyalert.py`, `218/218` backend pytest, `47/47` Vitest, `88/88` `mypy` (`chrome_devtools` MCP `NOT_RUN`) | **VERIFIED (Deterministic)** |

---

## Phase 15.4 — AskJANVISHWAS Public Transparency Assistant (`US-15` / Production Gated on D-19 & D-20)

| Task ID | Scope / PRD Story | Primary Implementation | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **T-15.4.1** | `ml.retrieval` corpus, ONNX embeddings, BM25/RRF & validators | `ml/src/ml/retrieval/*`, `ml/artifacts/askjanvishwas/model_manifest.json` | `askjanvishwas_v2.json` (`360` cases: `1.0` status/intent acc, MRR `0.9763`), `105/105` ML pytest | **VERIFIED (Synthetic)** |
| **T-15.4.2** | Public Q&A APIs, live DB recheck & pub/retract invalidation | `modules/askjanvishwas/`, `publication_service.py`, `core/config.py` | `test_phase15_4_askjanvishwas.py` passed (`87` OpenAPI paths), `mypy` clean (`6` files), `7/7` security (`528` files) | **VERIFIED (D-20 Gated)** |
| **T-15.4.3** | Citizen `/ask` page & profile `Ask about this NGO` UI (`US-15`) | `AskJanvishwasPage.tsx`, `AskAssistantPanel.tsx`, `NgoTransparencyProfilePage.tsx` | `50/50` Vitest (`813` Vite modules, `0` ESLint/TSC errors); verified live in Phase 15.7 Edge CDP | **VERIFIED** |
| **T-15.4.4** | AnomalyLab research & scoring (`US-18`) | Implemented offline in `ml/src/ml/anomaly/` (Phase 15.5); blocked `503` in online API (`anomalylab_offline`) | `test_anomalylab_phase15_5.py`, `test_ai_governance.py` | **VERIFIED (Offline Only)** |

---

## Phase 15.7 — Full-Stack AI Governance, P1 Milestones/Exports & System Verification

| Task ID | Scope / PRD Story | Primary Implementation | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **T-15.7.1** | Centralized capability policy & `0013` PG registry | `modules/ai_governance/*`, `0013_model_registry.py`, `mlops/io_utils.py`, `AiOperationsPage.tsx` | `test_ai_governance.py` (`7/7`), `test_mlops_phase15_7_concurrency.py` (`2/2`), Edge CDP `J5` (`NO-GO` `D-17`–`D-22`) | **VERIFIED (Prod NO-GO)** |
| **T-15.7.2** | P1 Project Milestones (`US-17` / `FR-05.6`) & Reporting Exports (`REV-06`) | `0014_phase15_7_project_milestones.py`, `modules/projects/router.py`, `modules/reporting/router.py`, `ProjectDetailPage.tsx`, `GrantDetailPage.tsx`, `CaseDetailPage.tsx` | `test_phase15_7_p1_milestones_and_csv_json_exports`, `235/235` backend pytest, `53/53` Vitest (`814` modules), `121/121` ML pytest, `verify_clean_install` (`31` tables/`0014`), DR drill (`36.958s`) | **VERIFIED** |
| **T-15.7.3** | Deferred scope: Donor Portal (`US-16`) & `PUB-08` | Explicitly omitted (`PRD §25 D-05` Pending vs `DECISIONS.md` `D-05`) | Documented in `P1_IMPLEMENTATION_REPORT.md` & `PRODUCTION_AI_BLOCKERS.md` | **DEFERRED (Pending PO)** |

---

## Phase 16 — External Government API Integrations, Provenance & Governance

| Task ID | Scope / PRD Story | Primary Implementation | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **T-16.1** | Official `.gov.in` / `.nic.in` discovery & classification (`D-16`) | `DEFAULT_PROVIDER_CATALOG` (`modules/integrations/providers/registry.py`), `GOVERNMENT_API_DISCOVERY_REPORT.md`, `API_DISCOVERY_CLASSIFICATION.md` | Live web research grounded across Darpan, FCRA, PFMS, e-Anudaan, API Setu, EntityLocker, OGD, MCA21, GSTN; fail-closed in prod | **VERIFIED** |
| **T-16.2** | Schema `0015`–`0017`, `API_RETRIEVED` provenance & audit redaction | `0015_phase16_external_integrations.py`, `0016_phase16_snapshot_source_status.py`, `0017_phase16_org_fk_set_null.py`, `core/audit.py`, `public_field_policy.py` | `verify_clean_install.py` (`37` tables, `2` views, `0017` head), DR drill `RESTORE_DRILL_PASSED` (`60` MinIO objects, `rls_cross_tenant_rows=0`) | **VERIFIED** |
| **T-16.3** | SSRF protection, policy engine, circuit breakers, HMAC webhooks & outbox | `modules/integrations/{security,policies,clients,monitoring,webhooks,notifications,matching,validation,provenance,router.py}` | `test_phase16_integrations_unit.py` (`7/7`), `test_phase16_integrations_e2e.py` (`2/2`), `mypy` (`0`/`133`), `bench_phase16.py` (`100` reqs, `0` errors) | **VERIFIED (Synthetic)** |
| **T-16.4** | Admin `/admin/integrations`, NGO `ExternalIntegrationPanel` & public provenance UI | `AdminIntegrationsPage.tsx`, `ExternalIntegrationPanel.tsx`, `SourceBadge.tsx`, `SourceStatusLabel.tsx`, `Phase16Integrations.test.tsx` | `56/56` Vitest (`14` files), `0` TSC/ESLint errors, Vite `816` modules, headless Edge CDP `3/3` journeys (`0` HTTP 500s / console errors) | **VERIFIED** |

---

## Step 03 — Database Migration, Schema Parity & RLS Verification (`0019`, 2026-12-26)

| Task ID | Scope / PRD Story | Primary Implementation | Verification Evidence | Strict Status |
|---|---|---|---|---|
| **STEP-03** | Alembic `0001`–`0019` chain, ORM/PG parity (`46` tables), Decimal financial math, negative constraints, `trustsetu_app` RLS, backup/restore & backend test suite | `services/api/alembic/env.py`, `tests/conftest.py`, `test_phase17_1_hardening.py`, `scripts/verify_database.py`, `verify_database.bat` | `verify_database.bat dev` (`EXIT=0`), `257/257` backend pytest (`0` failed), `mypy` (`0/144`), clean `0001->0019`, `12/12` negative constraints, DR restore `EXIT=0`, `0` dev DB mutations | **VERIFIED (Step 03 PASS)** |
| **STEP-04** | Multi-tenant org isolation, RBAC & expiry enforcement, scoped reviewer & AI/MinIO/JANVISHWAS boundaries, isolated synthetic seeding, PostgreSQL pool RLS reset & audit integrity | `core/permissions.py`, `organizations/disclosures/review_cases/auth/proofextract/integrations` routers, `scripts/seed_step04_synthetic.py`, `scripts/verify_tenant_isolation.py`, `verify_tenant_isolation.bat`, `8` Step 04 integration suites | `22/22` Step 04 suites, **`279/279` backend pytest**, **`121/121` ML pytest**, `mypy` (`0/144`), `security_check.py 7/7` (`801` files), `verify_tenant_isolation.bat 8/8`, `0` dev DB mutations (`19,161` rows) | **VERIFIED (Step 04 PASS)** |
| **STEP-05** | Backend runtime recovery, Windows subprocess/handle file-lock cleanup (`BUG-05-01`..`05`), ordered DB/tenant/backend verification, real-world & AI/ML verification, full regression & OpenAPI/endpoint matrix (`154` ops) | `trustsetu/main.py`, `reconciliation/rules/base.py`, `start_backend.bat`, `run_project.bat`, `scripts/verify_backend.py`, `tests/unit/test_step05_windows_cleanup.py`, `docs/pilot/STEP_05_BACKEND_REPORT.md` | `verify_infra.bat` (`0`), `verify_database.bat dev/test` (`0`), `verify_tenant_isolation.bat` (`8/8`), `verify_backend.bat` (`8/8`, `125` paths / `154` ops), `--isolated-e2e` (`21/21`), backend **`285/285`**, ML **`121/121`**, Vitest **`68/68`**, `vite build` (`830` modules), `mypy` (`0/144`), `security_check.py 7/7` (`810` files), `backup_20261228T050340Z` verified, `0` dev DB mutations (`19,161` rows) | **VERIFIED (Step 05 PASS)** |
