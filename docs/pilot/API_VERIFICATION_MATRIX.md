# TrustSetu360 × JANVISHWAS — Complete Backend API Verification Matrix (Step 05)

**Date:** 2026-12-28  
**OpenAPI Version:** `3.1.0` · **API Version:** `0.1.0`  
**OpenAPI Paths:** `125` · **OpenAPI Operations:** `154` (+ `GET /health` & `GET /ready` root probes = **`156` total routes**, `0` duplicate `operationId`s)  
**Runtime Status:** Verified on live Windows Uvicorn (`127.0.0.1:8000` with `selector_loop_factory`) and isolated live TCP E2E ports (`verify_backend.bat --isolated-e2e`).

> **Note on Restricted Capabilities:** Online AI production execution remains fail-closed (`503 GOVERNANCE_APPROVAL_REQUIRED` for ProofExtract / production AskJANVISHWAS while `D-17`–`D-22` are Pending). Live external government portals remain disabled by default (`EXTERNAL_INTEGRATIONS_ENABLED=False`, `D-16` Pending), with `synthetic_gov_sandbox` strictly blocked in `APP_ENV="production"`.

---

## 1. Root Operational Probes (Outside `/api/v1` OpenAPI Prefix)

| Method | Path | Module / Handler | Auth | Verification Status | Evidence |
|---|---|---|---|---|---|
| `GET` | `/health` | `main.py::health_check` | Anonymous | **VERIFIED WORKING (`200 OK`)** | `verify_backend.bat` (dev & isolated), `test_step05_backend_runtime.py`, `test_app.py` |
| `GET` | `/ready` | `main.py::readiness_check` | Anonymous | **VERIFIED WORKING (`200` / `503` fail-closed)** | `verify_backend.bat` (dev `200`, unreachable prod DB `503` w/o secret leak), `test_step05_backend_runtime.py` |

---

## 2. Summary by API Module / Router Tag (`154` OpenAPI Operations)

| Router Tag | Operations | Runtime Classification | Primary Test & Script Evidence |
|---|---|---|---|
| `AI Governance & MLOps` | `4` | **VERIFIED (PLATFORM_ADMIN Only / Prod NO-GO D-17..D-22)** | `test_phase15_7_full_integration.py, test_step05_backend_runtime.py, verify_backend.py` |
| `Authentication` | `6` | **VERIFIED (Live TCP + Pytest + Browser Login Page)** | `test_phase2_endpoints.py, test_step05_backend_runtime.py, verify_backend.py (--isolated-e2e)` |
| `CSV expenditure imports` | `8` | **VERIFIED (Pytest Integration + Unit)** | `test_phase9_csv_imports.py, test_csv_import.py` |
| `Data sources and multi-format ingestion` | `10` | **VERIFIED (Live TCP + Pytest across all 6 formats)** | `test_phase17_1_hardening.py, test_phase17_real_data_and_ingestion.py, test_step05_backend_runtime.py, verify_backend.py` |
| `Disclosure approval and publication` | `14` | **VERIFIED (Live TCP + Pytest)** | `test_phase12_disclosures.py, test_public_data_isolation.py, verify_backend.py (--isolated-e2e)` |
| `Documents and evidence` | `12` | **VERIFIED (Live TCP + MinIO + Pytest)** | `test_phase7_documents.py, test_storage_isolation.py, test_phase15_7_full_integration.py, verify_backend.py` |
| `Expenditures and financial corrections` | `6` | **VERIFIED (Live TCP + Pytest)** | `test_phase8_expenditures.py, test_financial_isolation.py, test_phase17_real_data_and_ingestion.py, verify_backend.py` |
| `ExplainMyAlert Grounded Explanations` | `4` | **VERIFIED DETERMINISTIC / LLM DISABLED (D-19)** | `test_phase15_3_explainmyalert.py, test_step05_backend_runtime.py, verify_backend.py` |
| `External Integrations & Governance` | `15` | **VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING** | `test_phase16_integrations_unit.py, test_phase16_integrations_e2e.py, test_step05_backend_runtime.py, verify_backend.py` |
| `GrantTrace deterministic reconciliation` | `8` | **VERIFIED (Live TCP + Pytest Rules 01-10)** | `test_phase10_reconciliation.py, test_phase17_real_data_and_ingestion.py, test_step05_backend_runtime.py, verify_backend.py` |
| `Grants, receipts and allocations` | `12` | **VERIFIED (Live TCP + Pytest)** | `test_phase6_finance.py, test_phase17_real_data_and_ingestion.py, test_financial_isolation.py, verify_backend.py` |
| `JANVISHWAS Public Assistant (AskJANVISHWAS)` | `3` | **VERIFIED NON-PROD / PROD GATED (D-19/D-20)** | `test_phase15_4_askjanvishwas.py, test_step05_backend_runtime.py, verify_backend.py, browser smoke (/ask)` |
| `Organizations and memberships` | `10` | **VERIFIED (Live TCP + Pytest)** | `test_tenant_isolation.py, test_role_permissions.py, verify_tenant_isolation.py, verify_backend.py` |
| `Platform administration` | `10` | **VERIFIED (Live TCP + Pytest)** | `test_phase2_endpoints.py, test_phase11_review_cases.py, test_role_permissions.py, verify_backend.py` |
| `Projects` | `8` | **VERIFIED (Live TCP + Pytest)** | `test_phase6_finance.py, test_phase15_7_full_integration.py, verify_backend.py (--isolated-e2e)` |
| `ProofExtract Document AI (Gated)` | `5` | **DISABLED BY CONFIG / PROD GATED (D-17/D-18)** | `test_phase15_2_proofextract.py, test_reviewer_scope.py, test_step05_backend_runtime.py (503 check), verify_backend.py` |
| `Public JANVISHWAS` | `4` | **VERIFIED (Live HTTP + Pytest + Browser E2E)** | `test_phase13_janvishwas.py, test_public_data_isolation.py, verify_backend.py, browser smoke (/, /ngos)` |
| `Reporting & Exports (P1)` | `3` | **VERIFIED (Pytest CSV Formula Escaping & JSON Exports)** | `test_phase15_7_full_integration.py, test_step05_backend_runtime.py` |
| `Reviewer cases and clarification` | `12` | **VERIFIED (Live TCP + Pytest)** | `test_phase11_review_cases.py, test_reviewer_scope.py, verify_backend.py (--isolated-e2e)` |

---

## 3. Complete Route Inventory (`154` OpenAPI Operations across `125` Paths)

| # | Method | Path | Router Tag | Operation ID | Step 05 Classification |
|---|---|---|---|---|---|
| 1 | `GET` | `/api/v1/admin/ai-ops/metrics` | AI Governance & MLOps | `export_ai_prometheus_metrics_api_v1_admin_ai_ops_metrics_get` | VERIFIED (PLATFORM_ADMIN Only / Prod NO-GO D-17..D-22) |
| 2 | `POST` | `/api/v1/admin/ai-ops/models/{model_id}/rollback` | AI Governance & MLOps | `rollback_registered_model_api_v1_admin_ai_ops_models__model_id__rollback_post` | VERIFIED (PLATFORM_ADMIN Only / Prod NO-GO D-17..D-22) |
| 3 | `POST` | `/api/v1/admin/ai-ops/models/{model_id}/verify` | AI Governance & MLOps | `verify_registered_model_api_v1_admin_ai_ops_models__model_id__verify_post` | VERIFIED (PLATFORM_ADMIN Only / Prod NO-GO D-17..D-22) |
| 4 | `GET` | `/api/v1/admin/ai-ops/overview` | AI Governance & MLOps | `get_ai_ops_overview_api_v1_admin_ai_ops_overview_get` | VERIFIED (PLATFORM_ADMIN Only / Prod NO-GO D-17..D-22) |
| 5 | `GET` | `/api/v1/admin/ingestion/batches` | Data sources and multi-format ingestion | `admin_list_ingestion_batches_api_v1_admin_ingestion_batches_get` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 6 | `POST` | `/api/v1/admin/ingestion/sync-public-source` | Data sources and multi-format ingestion | `admin_sync_public_source_api_v1_admin_ingestion_sync_public_source_post` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 7 | `GET` | `/api/v1/admin/integrations/metrics` | External Integrations & Governance | `get_integration_prometheus_metrics_api_v1_admin_integrations_metrics_get` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 8 | `POST` | `/api/v1/admin/integrations/notifications/dispatch` | External Integrations & Governance | `admin_dispatch_notification_api_v1_admin_integrations_notifications_dispatch_post` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 9 | `GET` | `/api/v1/admin/integrations/overview` | External Integrations & Governance | `get_admin_integrations_overview_api_v1_admin_integrations_overview_get` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 10 | `GET` | `/api/v1/admin/integrations/providers` | External Integrations & Governance | `list_integration_providers_api_v1_admin_integrations_providers_get` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 11 | `PATCH` | `/api/v1/admin/integrations/providers/{provider_key}` | External Integrations & Governance | `update_integration_provider_api_v1_admin_integrations_providers__provider_key__patch` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 12 | `POST` | `/api/v1/admin/integrations/providers/{provider_key}/health-check` | External Integrations & Governance | `check_integration_provider_health_api_v1_admin_integrations_providers__provider_key__health_check_post` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 13 | `POST` | `/api/v1/admin/integrations/providers/{provider_key}/webhooks/inbound` | External Integrations & Governance | `ingest_signed_webhook_api_v1_admin_integrations_providers__provider_key__webhooks_inbound_post` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 14 | `GET` | `/api/v1/admin/metrics` | Platform administration | `get_platform_metrics_api_v1_admin_metrics_get` | VERIFIED (Live TCP + Pytest) |
| 15 | `GET` | `/api/v1/admin/review-cases` | Reviewer cases and clarification | `list_admin_review_cases_api_v1_admin_review_cases_get` | VERIFIED (Live TCP + Pytest) |
| 16 | `GET` | `/api/v1/admin/reviewer-assignments` | Platform administration | `list_reviewer_assignments_api_v1_admin_reviewer_assignments_get` | VERIFIED (Live TCP + Pytest) |
| 17 | `POST` | `/api/v1/admin/reviewer-assignments` | Platform administration | `create_reviewer_assignment_api_v1_admin_reviewer_assignments_post` | VERIFIED (Live TCP + Pytest) |
| 18 | `DELETE` | `/api/v1/admin/reviewer-assignments/{assignment_id}` | Platform administration | `revoke_reviewer_assignment_api_v1_admin_reviewer_assignments__assignment_id__delete` | VERIFIED (Live TCP + Pytest) |
| 19 | `GET` | `/api/v1/admin/users` | Platform administration | `list_users_api_v1_admin_users_get` | VERIFIED (Live TCP + Pytest) |
| 20 | `POST` | `/api/v1/admin/users` | Platform administration | `provision_user_api_v1_admin_users_post` | VERIFIED (Live TCP + Pytest) |
| 21 | `GET` | `/api/v1/admin/users/{user_id}` | Platform administration | `get_user_api_v1_admin_users__user_id__get` | VERIFIED (Live TCP + Pytest) |
| 22 | `POST` | `/api/v1/admin/users/{user_id}/platform-roles` | Platform administration | `assign_platform_role_api_v1_admin_users__user_id__platform_roles_post` | VERIFIED (Live TCP + Pytest) |
| 23 | `DELETE` | `/api/v1/admin/users/{user_id}/platform-roles/{role_id}` | Platform administration | `revoke_platform_role_api_v1_admin_users__user_id__platform_roles__role_id__delete` | VERIFIED (Live TCP + Pytest) |
| 24 | `PATCH` | `/api/v1/admin/users/{user_id}/status` | Platform administration | `update_user_status_api_v1_admin_users__user_id__status_patch` | VERIFIED (Live TCP + Pytest) |
| 25 | `POST` | `/api/v1/auth/change-password` | Authentication | `change_password_api_v1_auth_change_password_post` | VERIFIED (Live TCP + Pytest + Browser Login Page) |
| 26 | `POST` | `/api/v1/auth/login` | Authentication | `login_api_v1_auth_login_post` | VERIFIED (Live TCP + Pytest + Browser Login Page) |
| 27 | `POST` | `/api/v1/auth/logout` | Authentication | `logout_api_v1_auth_logout_post` | VERIFIED (Live TCP + Pytest + Browser Login Page) |
| 28 | `GET` | `/api/v1/auth/me` | Authentication | `get_me_api_v1_auth_me_get` | VERIFIED (Live TCP + Pytest + Browser Login Page) |
| 29 | `POST` | `/api/v1/auth/request-password-reset` | Authentication | `request_password_reset_api_v1_auth_request_password_reset_post` | VERIFIED (Live TCP + Pytest + Browser Login Page) |
| 30 | `POST` | `/api/v1/auth/reset-password` | Authentication | `reset_password_api_v1_auth_reset_password_post` | VERIFIED (Live TCP + Pytest + Browser Login Page) |
| 31 | `GET` | `/api/v1/data-sources` | Data sources and multi-format ingestion | `list_data_sources_api_v1_data_sources_get` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 32 | `GET` | `/api/v1/data-sources/ogd-catalog` | Data sources and multi-format ingestion | `search_ogd_catalog_api_v1_data_sources_ogd_catalog_get` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 33 | `GET` | `/api/v1/moderation/disclosures` | Disclosure approval and publication | `list_moderation_disclosures_api_v1_moderation_disclosures_get` | VERIFIED (Live TCP + Pytest) |
| 34 | `GET` | `/api/v1/moderation/disclosures/{snapshot_id}` | Disclosure approval and publication | `get_moderation_disclosure_detail_api_v1_moderation_disclosures__snapshot_id__get` | VERIFIED (Live TCP + Pytest) |
| 35 | `POST` | `/api/v1/moderation/disclosures/{snapshot_id}/approve` | Disclosure approval and publication | `approve_moderation_disclosure_api_v1_moderation_disclosures__snapshot_id__approve_post` | VERIFIED (Live TCP + Pytest) |
| 36 | `POST` | `/api/v1/moderation/disclosures/{snapshot_id}/retract` | Disclosure approval and publication | `retract_moderation_disclosure_api_v1_moderation_disclosures__snapshot_id__retract_post` | VERIFIED (Live TCP + Pytest) |
| 37 | `POST` | `/api/v1/moderation/disclosures/{snapshot_id}/return` | Disclosure approval and publication | `return_moderation_disclosure_api_v1_moderation_disclosures__snapshot_id__return_post` | VERIFIED (Live TCP + Pytest) |
| 38 | `GET` | `/api/v1/organizations` | Organizations and memberships | `list_organizations_api_v1_organizations_get` | VERIFIED (Live TCP + Pytest) |
| 39 | `POST` | `/api/v1/organizations` | Organizations and memberships | `create_organization_api_v1_organizations_post` | VERIFIED (Live TCP + Pytest) |
| 40 | `GET` | `/api/v1/organizations/{org_id}` | Organizations and memberships | `get_organization_api_v1_organizations__org_id__get` | VERIFIED (Live TCP + Pytest) |
| 41 | `PATCH` | `/api/v1/organizations/{org_id}` | Organizations and memberships | `update_organization_api_v1_organizations__org_id__patch` | VERIFIED (Live TCP + Pytest) |
| 42 | `GET` | `/api/v1/organizations/{org_id}/allocations/{allocation_id}/history` | Grants, receipts and allocations | `get_allocation_history_api_v1_organizations__org_id__allocations__allocation_id__history_get` | VERIFIED (Live TCP + Pytest) |
| 43 | `POST` | `/api/v1/organizations/{org_id}/allocations/{allocation_id}/revisions` | Grants, receipts and allocations | `revise_budget_allocation_api_v1_organizations__org_id__allocations__allocation_id__revisions_post` | VERIFIED (Live TCP + Pytest) |
| 44 | `GET` | `/api/v1/organizations/{org_id}/audit-events` | Organizations and memberships | `list_org_audit_events_api_v1_organizations__org_id__audit_events_get` | VERIFIED (Live TCP + Pytest) |
| 45 | `GET` | `/api/v1/organizations/{org_id}/disclosures` | Disclosure approval and publication | `list_org_disclosures_api_v1_organizations__org_id__disclosures_get` | VERIFIED (Live TCP + Pytest) |
| 46 | `POST` | `/api/v1/organizations/{org_id}/disclosures` | Disclosure approval and publication | `create_org_disclosure_api_v1_organizations__org_id__disclosures_post` | VERIFIED (Live TCP + Pytest) |
| 47 | `GET` | `/api/v1/organizations/{org_id}/disclosures/eligible-facts` | Disclosure approval and publication | `get_disclosure_eligible_facts_api_v1_organizations__org_id__disclosures_eligible_facts_get` | VERIFIED (Live TCP + Pytest) |
| 48 | `GET` | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}` | Disclosure approval and publication | `get_org_disclosure_detail_api_v1_organizations__org_id__disclosures__snapshot_id__get` | VERIFIED (Live TCP + Pytest) |
| 49 | `PATCH` | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}` | Disclosure approval and publication | `patch_org_disclosure_api_v1_organizations__org_id__disclosures__snapshot_id__patch` | VERIFIED (Live TCP + Pytest) |
| 50 | `POST` | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/items` | Disclosure approval and publication | `add_org_disclosure_item_api_v1_organizations__org_id__disclosures__snapshot_id__items_post` | VERIFIED (Live TCP + Pytest) |
| 51 | `DELETE` | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}` | Disclosure approval and publication | `delete_org_disclosure_item_api_v1_organizations__org_id__disclosures__snapshot_id__items__item_id__delete` | VERIFIED (Live TCP + Pytest) |
| 52 | `PATCH` | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/items/{item_id}` | Disclosure approval and publication | `patch_org_disclosure_item_api_v1_organizations__org_id__disclosures__snapshot_id__items__item_id__patch` | VERIFIED (Live TCP + Pytest) |
| 53 | `POST` | `/api/v1/organizations/{org_id}/disclosures/{snapshot_id}/submit` | Disclosure approval and publication | `submit_org_disclosure_api_v1_organizations__org_id__disclosures__snapshot_id__submit_post` | VERIFIED (Live TCP + Pytest) |
| 54 | `GET` | `/api/v1/organizations/{org_id}/documents` | Documents and evidence | `list_documents_api_v1_organizations__org_id__documents_get` | VERIFIED (Live TCP + MinIO + Pytest) |
| 55 | `POST` | `/api/v1/organizations/{org_id}/documents` | Documents and evidence | `upload_document_api_v1_organizations__org_id__documents_post` | VERIFIED (Live TCP + MinIO + Pytest) |
| 56 | `GET` | `/api/v1/organizations/{org_id}/documents/{document_id}` | Documents and evidence | `get_document_detail_api_v1_organizations__org_id__documents__document_id__get` | VERIFIED (Live TCP + MinIO + Pytest) |
| 57 | `GET` | `/api/v1/organizations/{org_id}/documents/{document_id}/versions` | Documents and evidence | `list_document_versions_api_v1_organizations__org_id__documents__document_id__versions_get` | VERIFIED (Live TCP + MinIO + Pytest) |
| 58 | `POST` | `/api/v1/organizations/{org_id}/documents/{document_id}/versions` | Documents and evidence | `upload_replacement_version_api_v1_organizations__org_id__documents__document_id__versions_post` | VERIFIED (Live TCP + MinIO + Pytest) |
| 59 | `GET` | `/api/v1/organizations/{org_id}/documents/{document_id}/versions/{version_id}/download` | Documents and evidence | `download_document_version_api_v1_organizations__org_id__documents__document_id__versions__version_id__download_get` | VERIFIED (Live TCP + MinIO + Pytest) |
| 60 | `GET` | `/api/v1/organizations/{org_id}/evidence-links` | Documents and evidence | `list_evidence_links_api_v1_organizations__org_id__evidence_links_get` | VERIFIED (Live TCP + MinIO + Pytest) |
| 61 | `POST` | `/api/v1/organizations/{org_id}/evidence-links` | Documents and evidence | `create_evidence_link_api_v1_organizations__org_id__evidence_links_post` | VERIFIED (Live TCP + MinIO + Pytest) |
| 62 | `GET` | `/api/v1/organizations/{org_id}/expenditures` | Expenditures and financial corrections | `list_expenditures_api_v1_organizations__org_id__expenditures_get` | VERIFIED (Live TCP + Pytest) |
| 63 | `POST` | `/api/v1/organizations/{org_id}/expenditures` | Expenditures and financial corrections | `create_expenditure_api_v1_organizations__org_id__expenditures_post` | VERIFIED (Live TCP + Pytest) |
| 64 | `GET` | `/api/v1/organizations/{org_id}/expenditures/export` | Expenditures and financial corrections | `export_expenditures_api_v1_organizations__org_id__expenditures_export_get` | VERIFIED (Live TCP + Pytest) |
| 65 | `GET` | `/api/v1/organizations/{org_id}/expenditures/{expenditure_id}` | Expenditures and financial corrections | `get_expenditure_detail_api_v1_organizations__org_id__expenditures__expenditure_id__get` | VERIFIED (Live TCP + Pytest) |
| 66 | `PATCH` | `/api/v1/organizations/{org_id}/expenditures/{expenditure_id}` | Expenditures and financial corrections | `update_draft_expenditure_api_v1_organizations__org_id__expenditures__expenditure_id__patch` | VERIFIED (Live TCP + Pytest) |
| 67 | `POST` | `/api/v1/organizations/{org_id}/expenditures/{expenditure_id}/corrections` | Expenditures and financial corrections | `correct_posted_expenditure_api_v1_organizations__org_id__expenditures__expenditure_id__corrections_post` | VERIFIED (Live TCP + Pytest) |
| 68 | `GET` | `/api/v1/organizations/{org_id}/financial-summary` | Organizations and memberships | `get_org_financial_summary_api_v1_organizations__org_id__financial_summary_get` | VERIFIED (Live TCP + Pytest) |
| 69 | `GET` | `/api/v1/organizations/{org_id}/findings/{finding_id}` | GrantTrace deterministic reconciliation | `get_finding_api_v1_organizations__org_id__findings__finding_id__get` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 70 | `POST` | `/api/v1/organizations/{org_id}/findings/{finding_id}/review-case` | Reviewer cases and clarification | `create_review_case_for_finding_endpoint_api_v1_organizations__org_id__findings__finding_id__review_case_post` | VERIFIED (Live TCP + Pytest) |
| 71 | `GET` | `/api/v1/organizations/{org_id}/grants` | Grants, receipts and allocations | `list_grants_api_v1_organizations__org_id__grants_get` | VERIFIED (Live TCP + Pytest) |
| 72 | `POST` | `/api/v1/organizations/{org_id}/grants` | Grants, receipts and allocations | `create_grant_api_v1_organizations__org_id__grants_post` | VERIFIED (Live TCP + Pytest) |
| 73 | `GET` | `/api/v1/organizations/{org_id}/grants/{grant_id}` | Grants, receipts and allocations | `get_grant_api_v1_organizations__org_id__grants__grant_id__get` | VERIFIED (Live TCP + Pytest) |
| 74 | `PATCH` | `/api/v1/organizations/{org_id}/grants/{grant_id}` | Grants, receipts and allocations | `update_grant_api_v1_organizations__org_id__grants__grant_id__patch` | VERIFIED (Live TCP + Pytest) |
| 75 | `GET` | `/api/v1/organizations/{org_id}/grants/{grant_id}/allocations` | Grants, receipts and allocations | `list_grant_allocations_api_v1_organizations__org_id__grants__grant_id__allocations_get` | VERIFIED (Live TCP + Pytest) |
| 76 | `POST` | `/api/v1/organizations/{org_id}/grants/{grant_id}/allocations` | Grants, receipts and allocations | `create_budget_allocation_api_v1_organizations__org_id__grants__grant_id__allocations_post` | VERIFIED (Live TCP + Pytest) |
| 77 | `GET` | `/api/v1/organizations/{org_id}/grants/{grant_id}/export` | Reporting & Exports (P1) | `export_grant_summary_report_api_v1_organizations__org_id__grants__grant_id__export_get` | VERIFIED (Pytest CSV Formula Escaping & JSON Exports) |
| 78 | `GET` | `/api/v1/organizations/{org_id}/grants/{grant_id}/installments` | Grants, receipts and allocations | `list_grant_installments_api_v1_organizations__org_id__grants__grant_id__installments_get` | VERIFIED (Live TCP + Pytest) |
| 79 | `POST` | `/api/v1/organizations/{org_id}/grants/{grant_id}/installments` | Grants, receipts and allocations | `create_grant_installment_api_v1_organizations__org_id__grants__grant_id__installments_post` | VERIFIED (Live TCP + Pytest) |
| 80 | `GET` | `/api/v1/organizations/{org_id}/grants/{grant_id}/receipts` | Grants, receipts and allocations | `list_funding_receipts_api_v1_organizations__org_id__grants__grant_id__receipts_get` | VERIFIED (Live TCP + Pytest) |
| 81 | `POST` | `/api/v1/organizations/{org_id}/grants/{grant_id}/receipts` | Grants, receipts and allocations | `create_funding_receipt_api_v1_organizations__org_id__grants__grant_id__receipts_post` | VERIFIED (Live TCP + Pytest) |
| 82 | `GET` | `/api/v1/organizations/{org_id}/grants/{grant_id}/reconciliations` | GrantTrace deterministic reconciliation | `list_reconciliations_api_v1_organizations__org_id__grants__grant_id__reconciliations_get` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 83 | `POST` | `/api/v1/organizations/{org_id}/grants/{grant_id}/reconciliations` | GrantTrace deterministic reconciliation | `initiate_reconciliation_api_v1_organizations__org_id__grants__grant_id__reconciliations_post` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 84 | `GET` | `/api/v1/organizations/{org_id}/grants/{grant_id}/reported-balances` | GrantTrace deterministic reconciliation | `list_reported_balances_api_v1_organizations__org_id__grants__grant_id__reported_balances_get` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 85 | `POST` | `/api/v1/organizations/{org_id}/grants/{grant_id}/reported-balances` | GrantTrace deterministic reconciliation | `create_reported_balance_api_v1_organizations__org_id__grants__grant_id__reported_balances_post` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 86 | `GET` | `/api/v1/organizations/{org_id}/imports` | CSV expenditure imports | `list_csv_imports_api_v1_organizations__org_id__imports_get` | VERIFIED (Pytest Integration + Unit) |
| 87 | `POST` | `/api/v1/organizations/{org_id}/imports` | CSV expenditure imports | `upload_csv_import_api_v1_organizations__org_id__imports_post` | VERIFIED (Pytest Integration + Unit) |
| 88 | `GET` | `/api/v1/organizations/{org_id}/imports/contract` | CSV expenditure imports | `get_csv_import_contract_api_v1_organizations__org_id__imports_contract_get` | VERIFIED (Pytest Integration + Unit) |
| 89 | `GET` | `/api/v1/organizations/{org_id}/imports/template` | CSV expenditure imports | `download_csv_import_template_api_v1_organizations__org_id__imports_template_get` | VERIFIED (Pytest Integration + Unit) |
| 90 | `GET` | `/api/v1/organizations/{org_id}/imports/{import_id}` | CSV expenditure imports | `get_csv_import_detail_api_v1_organizations__org_id__imports__import_id__get` | VERIFIED (Pytest Integration + Unit) |
| 91 | `POST` | `/api/v1/organizations/{org_id}/imports/{import_id}/commit` | CSV expenditure imports | `commit_csv_import_api_v1_organizations__org_id__imports__import_id__commit_post` | VERIFIED (Pytest Integration + Unit) |
| 92 | `GET` | `/api/v1/organizations/{org_id}/imports/{import_id}/errors/export` | CSV expenditure imports | `export_import_validation_errors_api_v1_organizations__org_id__imports__import_id__errors_export_get` | VERIFIED (Pytest Integration + Unit) |
| 93 | `POST` | `/api/v1/organizations/{org_id}/imports/{import_id}/validate` | CSV expenditure imports | `validate_csv_import_api_v1_organizations__org_id__imports__import_id__validate_post` | VERIFIED (Pytest Integration + Unit) |
| 94 | `GET` | `/api/v1/organizations/{org_id}/ingestion/batches` | Data sources and multi-format ingestion | `list_org_ingestion_batches_api_v1_organizations__org_id__ingestion_batches_get` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 95 | `POST` | `/api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/commit` | Data sources and multi-format ingestion | `commit_org_ingestion_batch_api_v1_organizations__org_id__ingestion_batches__batch_id__commit_post` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 96 | `GET` | `/api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/errors` | Data sources and multi-format ingestion | `download_org_ingestion_errors_api_v1_organizations__org_id__ingestion_batches__batch_id__errors_get` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 97 | `POST` | `/api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/rollback` | Data sources and multi-format ingestion | `rollback_org_ingestion_batch_api_v1_organizations__org_id__ingestion_batches__batch_id__rollback_post` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 98 | `POST` | `/api/v1/organizations/{org_id}/ingestion/manual` | Data sources and multi-format ingestion | `manual_org_ingestion_api_v1_organizations__org_id__ingestion_manual_post` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 99 | `POST` | `/api/v1/organizations/{org_id}/ingestion/upload` | Data sources and multi-format ingestion | `upload_org_ingestion_api_v1_organizations__org_id__ingestion_upload_post` | VERIFIED (Live TCP + Pytest across all 6 formats) |
| 100 | `GET` | `/api/v1/organizations/{org_id}/integrations/observations` | External Integrations & Governance | `list_org_external_observations_api_v1_organizations__org_id__integrations_observations_get` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 101 | `POST` | `/api/v1/organizations/{org_id}/integrations/observations/{observation_id}/review` | External Integrations & Governance | `submit_observation_human_review_api_v1_organizations__org_id__integrations_observations__observation_id__review_post` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 102 | `GET` | `/api/v1/organizations/{org_id}/integrations/providers` | External Integrations & Governance | `list_org_available_providers_api_v1_organizations__org_id__integrations_providers_get` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 103 | `GET` | `/api/v1/organizations/{org_id}/integrations/references` | External Integrations & Governance | `list_org_external_references_api_v1_organizations__org_id__integrations_references_get` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 104 | `POST` | `/api/v1/organizations/{org_id}/integrations/references` | External Integrations & Governance | `create_org_external_reference_api_v1_organizations__org_id__integrations_references_post` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 105 | `PATCH` | `/api/v1/organizations/{org_id}/integrations/references/{ref_id}/consent` | External Integrations & Governance | `update_org_external_consent_api_v1_organizations__org_id__integrations_references__ref_id__consent_patch` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 106 | `POST` | `/api/v1/organizations/{org_id}/integrations/sync` | External Integrations & Governance | `trigger_org_integration_sync_api_v1_organizations__org_id__integrations_sync_post` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 107 | `GET` | `/api/v1/organizations/{org_id}/integrations/sync-runs` | External Integrations & Governance | `list_org_sync_runs_api_v1_organizations__org_id__integrations_sync_runs_get` | VERIFIED INFRA & POLICY / LIVE GOVT D-16 PENDING |
| 108 | `GET` | `/api/v1/organizations/{org_id}/members` | Organizations and memberships | `list_members_api_v1_organizations__org_id__members_get` | VERIFIED (Live TCP + Pytest) |
| 109 | `POST` | `/api/v1/organizations/{org_id}/members` | Organizations and memberships | `invite_member_api_v1_organizations__org_id__members_post` | VERIFIED (Live TCP + Pytest) |
| 110 | `DELETE` | `/api/v1/organizations/{org_id}/members/{membership_id}` | Organizations and memberships | `revoke_membership_api_v1_organizations__org_id__members__membership_id__delete` | VERIFIED (Live TCP + Pytest) |
| 111 | `GET` | `/api/v1/organizations/{org_id}/profile-summary` | Organizations and memberships | `get_organization_profile_summary_api_v1_organizations__org_id__profile_summary_get` | VERIFIED (Live TCP + Pytest) |
| 112 | `GET` | `/api/v1/organizations/{org_id}/projects` | Projects | `list_projects_api_v1_organizations__org_id__projects_get` | VERIFIED (Live TCP + Pytest) |
| 113 | `POST` | `/api/v1/organizations/{org_id}/projects` | Projects | `create_project_api_v1_organizations__org_id__projects_post` | VERIFIED (Live TCP + Pytest) |
| 114 | `GET` | `/api/v1/organizations/{org_id}/projects/{project_id}` | Projects | `get_project_api_v1_organizations__org_id__projects__project_id__get` | VERIFIED (Live TCP + Pytest) |
| 115 | `PATCH` | `/api/v1/organizations/{org_id}/projects/{project_id}` | Projects | `update_project_api_v1_organizations__org_id__projects__project_id__patch` | VERIFIED (Live TCP + Pytest) |
| 116 | `GET` | `/api/v1/organizations/{org_id}/projects/{project_id}/allocations` | Projects | `list_project_allocations_api_v1_organizations__org_id__projects__project_id__allocations_get` | VERIFIED (Live TCP + Pytest) |
| 117 | `GET` | `/api/v1/organizations/{org_id}/projects/{project_id}/export` | Reporting & Exports (P1) | `export_project_report_api_v1_organizations__org_id__projects__project_id__export_get` | VERIFIED (Pytest CSV Formula Escaping & JSON Exports) |
| 118 | `GET` | `/api/v1/organizations/{org_id}/projects/{project_id}/milestones` | Projects | `list_project_milestones_api_v1_organizations__org_id__projects__project_id__milestones_get` | VERIFIED (Live TCP + Pytest) |
| 119 | `POST` | `/api/v1/organizations/{org_id}/projects/{project_id}/milestones` | Projects | `create_project_milestone_api_v1_organizations__org_id__projects__project_id__milestones_post` | VERIFIED (Live TCP + Pytest) |
| 120 | `PATCH` | `/api/v1/organizations/{org_id}/projects/{project_id}/milestones/{milestone_id}` | Projects | `update_project_milestone_api_v1_organizations__org_id__projects__project_id__milestones__milestone_id__patch` | VERIFIED (Live TCP + Pytest) |
| 121 | `GET` | `/api/v1/organizations/{org_id}/reconciliations/summary` | GrantTrace deterministic reconciliation | `get_org_reconciliation_summary_api_v1_organizations__org_id__reconciliations_summary_get` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 122 | `GET` | `/api/v1/organizations/{org_id}/reconciliations/{run_id}` | GrantTrace deterministic reconciliation | `get_reconciliation_run_api_v1_organizations__org_id__reconciliations__run_id__get` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 123 | `GET` | `/api/v1/organizations/{org_id}/reconciliations/{run_id}/findings` | GrantTrace deterministic reconciliation | `list_findings_api_v1_organizations__org_id__reconciliations__run_id__findings_get` | VERIFIED (Live TCP + Pytest Rules 01-10) |
| 124 | `GET` | `/api/v1/organizations/{org_id}/review-cases` | Reviewer cases and clarification | `list_ngo_review_cases_api_v1_organizations__org_id__review_cases_get` | VERIFIED (Live TCP + Pytest) |
| 125 | `GET` | `/api/v1/organizations/{org_id}/review-cases/{case_id}` | Reviewer cases and clarification | `get_ngo_review_case_detail_api_v1_organizations__org_id__review_cases__case_id__get` | VERIFIED (Live TCP + Pytest) |
| 126 | `POST` | `/api/v1/organizations/{org_id}/review-cases/{case_id}/responses` | Reviewer cases and clarification | `submit_ngo_clarification_response_api_v1_organizations__org_id__review_cases__case_id__responses_post` | VERIFIED (Live TCP + Pytest) |
| 127 | `GET` | `/api/v1/organizations/{org_id}/sources` | Documents and evidence | `list_sources_api_v1_organizations__org_id__sources_get` | VERIFIED (Live TCP + MinIO + Pytest) |
| 128 | `POST` | `/api/v1/organizations/{org_id}/sources` | Documents and evidence | `create_source_record_api_v1_organizations__org_id__sources_post` | VERIFIED (Live TCP + MinIO + Pytest) |
| 129 | `GET` | `/api/v1/organizations/{org_id}/sources/{source_id}` | Documents and evidence | `get_source_detail_api_v1_organizations__org_id__sources__source_id__get` | VERIFIED (Live TCP + MinIO + Pytest) |
| 130 | `PATCH` | `/api/v1/organizations/{org_id}/sources/{source_id}/review` | Documents and evidence | `review_source_record_api_v1_organizations__org_id__sources__source_id__review_patch` | VERIFIED (Live TCP + MinIO + Pytest) |
| 131 | `GET` | `/api/v1/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions` | ProofExtract Document AI (Gated) | `list_document_version_extractions_api_v1_organizations__organization_id__documents__document_id__versions__version_id__extractions_get` | DISABLED BY CONFIG / PROD GATED (D-17/D-18) |
| 132 | `POST` | `/api/v1/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions` | ProofExtract Document AI (Gated) | `start_document_extraction_api_v1_organizations__organization_id__documents__document_id__versions__version_id__extractions_post` | DISABLED BY CONFIG / PROD GATED (D-17/D-18) |
| 133 | `GET` | `/api/v1/organizations/{organization_id}/extractions/{extraction_id}` | ProofExtract Document AI (Gated) | `get_document_extraction_api_v1_organizations__organization_id__extractions__extraction_id__get` | DISABLED BY CONFIG / PROD GATED (D-17/D-18) |
| 134 | `POST` | `/api/v1/organizations/{organization_id}/extractions/{extraction_id}/create-expenditure-draft` | ProofExtract Document AI (Gated) | `create_draft_expenditure_from_extraction_api_v1_organizations__organization_id__extractions__extraction_id__create_expenditure_draft_post` | DISABLED BY CONFIG / PROD GATED (D-17/D-18) |
| 135 | `POST` | `/api/v1/organizations/{organization_id}/extractions/{extraction_id}/review` | ProofExtract Document AI (Gated) | `submit_extraction_review_api_v1_organizations__organization_id__extractions__extraction_id__review_post` | DISABLED BY CONFIG / PROD GATED (D-17/D-18) |
| 136 | `GET` | `/api/v1/organizations/{organization_id}/findings/{finding_id}/explanation` | ExplainMyAlert Grounded Explanations | `get_finding_explanation_api_v1_organizations__organization_id__findings__finding_id__explanation_get` | VERIFIED DETERMINISTIC / LLM DISABLED (D-19) |
| 137 | `POST` | `/api/v1/organizations/{organization_id}/findings/{finding_id}/explanation` | ExplainMyAlert Grounded Explanations | `generate_finding_explanation_api_v1_organizations__organization_id__findings__finding_id__explanation_post` | VERIFIED DETERMINISTIC / LLM DISABLED (D-19) |
| 138 | `GET` | `/api/v1/organizations/{organization_id}/findings/{finding_id}/explanation/versions` | ExplainMyAlert Grounded Explanations | `list_finding_explanations_history_api_v1_organizations__organization_id__findings__finding_id__explanation_versions_get` | VERIFIED DETERMINISTIC / LLM DISABLED (D-19) |
| 139 | `POST` | `/api/v1/organizations/{organization_id}/inputs/explain-validation` | ExplainMyAlert Grounded Explanations | `explain_input_validation_error_api_v1_organizations__organization_id__inputs_explain_validation_post` | VERIFIED DETERMINISTIC / LLM DISABLED (D-19) |
| 140 | `GET` | `/api/v1/public/analytics` | Public JANVISHWAS | `get_public_portal_analytics_api_v1_public_analytics_get` | VERIFIED (Live HTTP + Pytest + Browser E2E) |
| 141 | `DELETE` | `/api/v1/public/conversations/{conversation_id}` | JANVISHWAS Public Assistant (AskJANVISHWAS) | `clear_public_conversation_endpoint_api_v1_public_conversations__conversation_id__delete` | VERIFIED NON-PROD / PROD GATED (D-19/D-20) |
| 142 | `GET` | `/api/v1/public/ngos` | Public JANVISHWAS | `search_public_ngos_api_v1_public_ngos_get` | VERIFIED (Live HTTP + Pytest + Browser E2E) |
| 143 | `GET` | `/api/v1/public/ngos/facets` | Public JANVISHWAS | `get_public_ngo_facets_api_v1_public_ngos_facets_get` | VERIFIED (Live HTTP + Pytest + Browser E2E) |
| 144 | `GET` | `/api/v1/public/ngos/{organization_id}` | Public JANVISHWAS | `get_public_ngo_profile_api_v1_public_ngos__organization_id__get` | VERIFIED (Live HTTP + Pytest + Browser E2E) |
| 145 | `POST` | `/api/v1/public/ngos/{organization_id}/questions` | JANVISHWAS Public Assistant (AskJANVISHWAS) | `ask_ngo_question_endpoint_api_v1_public_ngos__organization_id__questions_post` | VERIFIED NON-PROD / PROD GATED (D-19/D-20) |
| 146 | `POST` | `/api/v1/public/questions` | JANVISHWAS Public Assistant (AskJANVISHWAS) | `ask_public_assistant_endpoint_api_v1_public_questions_post` | VERIFIED NON-PROD / PROD GATED (D-19/D-20) |
| 147 | `GET` | `/api/v1/review/cases` | Reviewer cases and clarification | `list_reviewer_cases_api_v1_review_cases_get` | VERIFIED (Live TCP + Pytest) |
| 148 | `POST` | `/api/v1/review/cases` | Reviewer cases and clarification | `create_review_case_endpoint_api_v1_review_cases_post` | VERIFIED (Live TCP + Pytest) |
| 149 | `GET` | `/api/v1/review/cases/{case_id}` | Reviewer cases and clarification | `get_reviewer_case_detail_api_v1_review_cases__case_id__get` | VERIFIED (Live TCP + Pytest) |
| 150 | `POST` | `/api/v1/review/cases/{case_id}/actions` | Reviewer cases and clarification | `perform_reviewer_case_action_api_v1_review_cases__case_id__actions_post` | VERIFIED (Live TCP + Pytest) |
| 151 | `POST` | `/api/v1/review/cases/{case_id}/assign` | Reviewer cases and clarification | `assign_reviewer_endpoint_api_v1_review_cases__case_id__assign_post` | VERIFIED (Live TCP + Pytest) |
| 152 | `GET` | `/api/v1/review/cases/{case_id}/events` | Reviewer cases and clarification | `get_reviewer_case_events_api_v1_review_cases__case_id__events_get` | VERIFIED (Live TCP + Pytest) |
| 153 | `GET` | `/api/v1/review/cases/{case_id}/export` | Reporting & Exports (P1) | `export_reviewer_case_report_api_v1_review_cases__case_id__export_get` | VERIFIED (Pytest CSV Formula Escaping & JSON Exports) |
| 154 | `GET` | `/api/v1/review/workload` | Reviewer cases and clarification | `get_reviewer_workload_endpoint_api_v1_review_workload_get` | VERIFIED (Live TCP + Pytest) |
