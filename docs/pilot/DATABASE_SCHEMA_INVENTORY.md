# Database Schema & Migration Inventory (`PostgreSQL 16.16` / `alembic 0019`)

**Database Audited:** `trustsetu` (read-only) & `trustsetu_step03_clean_20261226` (clean migration verification)  
**Verified Date:** 2026-12-26  
**ORM Domain Tables:** `46` | **Total Base Tables:** `47` (`+alembic_version`) | **Constraints:** `PK=47`, `FK=145`, `UQ=41`, `CHECK=154`, `Indexes=173`

---

## 1. Linear Alembic Migration Chain (`0001`–`0019`)

| File | Revision | Down Revision | Scope Summary |
|---|---|---|---|
| [0001_initial_schema.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0001_initial_schema.py) | `0001` | `None` | Initial 23 P0 database tables |
| [0002_phase2_identity_enhancements.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0002_phase2_identity_enhancements.py) | `0002` | `0001` | Identity, memberships & assignment constraints |
| [0003_phase6_finance_domain.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0003_phase6_finance_domain.py) | `0003` | `0002` | Projects, grants, receipts, allocations & composite scoped FKs + RLS |
| [0004_phase7_documents_sources.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0004_phase7_documents_sources.py) | `0004` | `0003` | Private documents, immutable versions, evidence links & sources |
| [0005_phase8_expenditures.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0005_phase8_expenditures.py) | `0005` | `0004` | Expenditure ledger, superseding corrections, RLS & immutability |
| [0006_phase9_csv_imports.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0006_phase9_csv_imports.py) | `0006` | `0005` | CSV expenditure imports hardening & RLS |
| [0007_phase10_granttrace.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0007_phase10_granttrace.py) | `0007` | `0006` | `reported_balances`, GrantTrace constraints, indexes & RLS |
| [0008_phase11_review_cases.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0008_phase11_review_cases.py) | `0008` | `0007` | Review cases, parent_event_id, optimistic locking & append-only events |
| [0009_phase12_disclosures.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0009_phase12_disclosures.py) | `0009` | `0008` | Controlled disclosure snapshots, immutability triggers & RLS |
| [0010_phase13_janvishwas_public_portal.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0010_phase13_janvishwas_public_portal.py) | `0010` | `0009` | `pg_trgm` GIN indexes, restricted public views & `janvishwas_public` role |
| [0011_phase15_2_proofextract.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0011_phase15_2_proofextract.py) | `0011` | `0010` | ProofExtract `document_extractions` & `document_extraction_corrections` |
| [0012_phase15_3_explainmyalert.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0012_phase15_3_explainmyalert.py) | `0012` | `0011` | ExplainMyAlert immutable `finding_explanations` |
| [0013_model_registry.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0013_model_registry.py) | `0013` | `0012` | `ml_model_versions` & immutable `ml_model_events` |
| [0014_phase15_7_project_milestones.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0014_phase15_7_project_milestones.py) | `0014` | `0013` | `project_milestones` (`US-17` / `FR-05.6`), composite FKs & RLS |
| [0015_phase16_external_integrations.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0015_phase16_external_integrations.py) | `0015` | `0014` | 6 Phase 16 external integration & webhook/outbox tables + `FORCE RLS` |
| [0016_phase16_snapshot_source_status.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0016_phase16_snapshot_source_status.py) | `0016` | `0015` | `API_RETRIEVED` provenance status in `public_snapshot_items` |
| [0017_phase16_org_fk_set_null.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0017_phase16_org_fk_set_null.py) | `0017` | `0016` | `ON DELETE SET NULL` on nullable integration org FKs |
| [0018_phase17_real_data_ingestion.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0018_phase17_real_data_ingestion.py) | `0018` | `0017` | 9 real-world/ingestion tables, multi-currency checks & `v_janvishwas_published_ngos` |
| [0019_phase17_1_integrity_hardening.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0019_phase17_1_integrity_hardening.py) | `0019` | `0018` | `external_financial_adjustments`, FX provenance columns & ingestion integrity |

---

## 2. Complete `public` Schema Table Inventory (`47` Tables)

| Table | Dev Rows | Cols | FKs | UQs | CHECKs | Indexes | RLS | FORCE RLS | Policies |
|---|---|---|---|---|---|---|---|---|---|
| `alembic_version` | 1 | 1 | 0 | 0 | 0 | 1 | False | False | 0 |
| `audit_events` | 652 | 9 | 2 | 0 | 0 | 5 | False | False | 0 |
| `budget_allocations` | 304 | 13 | 7 | 2 | 4 | 6 | True | False | 1 |
| `data_sources` | 12 | 15 | 0 | 1 | 3 | 2 | False | False | 0 |
| `document_extraction_corrections` | 0 | 10 | 3 | 0 | 2 | 2 | True | False | 1 |
| `document_extractions` | 0 | 29 | 6 | 1 | 3 | 3 | True | False | 1 |
| `document_versions` | 501 | 14 | 4 | 3 | 8 | 6 | True | False | 1 |
| `documents` | 501 | 8 | 2 | 1 | 3 | 3 | True | False | 1 |
| `donors` | 7 | 7 | 0 | 0 | 3 | 1 | False | False | 0 |
| `evidence_links` | 501 | 10 | 9 | 0 | 1 | 12 | True | False | 1 |
| `expenditures` | 3608 | 26 | 8 | 2 | 10 | 11 | True | False | 1 |
| `external_financial_adjustments` | 809 | 17 | 4 | 0 | 3 | 2 | True | True | 1 |
| `external_source_observations` | 0 | 28 | 8 | 0 | 5 | 2 | True | True | 1 |
| `finding_explanations` | 0 | 21 | 3 | 1 | 5 | 3 | True | True | 1 |
| `finding_records` | 155 | 8 | 2 | 0 | 2 | 4 | True | False | 1 |
| `findings` | 155 | 14 | 2 | 2 | 3 | 5 | True | False | 1 |
| `funding_agencies` | 50 | 10 | 0 | 0 | 3 | 1 | False | False | 0 |
| `funding_receipts` | 3648 | 16 | 4 | 1 | 1 | 4 | True | False | 1 |
| `government_schemes` | 12 | 11 | 1 | 0 | 2 | 1 | False | False | 0 |
| `grant_installments` | 2724 | 13 | 3 | 1 | 4 | 2 | True | True | 1 |
| `grants` | 1151 | 36 | 5 | 1 | 8 | 5 | True | False | 1 |
| `import_batches` | 0 | 14 | 2 | 3 | 8 | 7 | True | False | 1 |
| `ingestion_batches` | 5 | 24 | 2 | 1 | 4 | 2 | True | True | 1 |
| `integration_providers` | 10 | 30 | 2 | 1 | 6 | 2 | False | False | 0 |
| `integration_sync_runs` | 0 | 22 | 3 | 1 | 2 | 3 | True | True | 1 |
| `integration_webhook_events` | 0 | 13 | 1 | 1 | 2 | 2 | True | True | 1 |
| `ml_model_events` | 5 | 6 | 1 | 1 | 0 | 2 | False | False | 0 |
| `ml_model_versions` | 4 | 4 | 0 | 1 | 3 | 3 | False | False | 0 |
| `notification_outbox` | 25 | 14 | 2 | 1 | 2 | 3 | True | True | 1 |
| `organization_addresses` | 100 | 11 | 1 | 0 | 1 | 1 | True | True | 1 |
| `organization_external_references` | 0 | 19 | 6 | 2 | 4 | 4 | True | True | 1 |
| `organization_memberships` | 2 | 11 | 4 | 1 | 2 | 7 | False | False | 0 |
| `organization_registrations` | 100 | 11 | 2 | 1 | 1 | 2 | True | True | 1 |
| `organizations` | 343 | 23 | 1 | 0 | 4 | 1 | False | False | 0 |
| `platform_roles` | 2 | 6 | 2 | 0 | 1 | 2 | False | False | 0 |
| `project_milestones` | 0 | 16 | 6 | 0 | 4 | 2 | True | True | 1 |
| `projects` | 1102 | 13 | 2 | 1 | 4 | 4 | True | False | 1 |
| `public_snapshot_items` | 6 | 14 | 5 | 0 | 7 | 3 | True | False | 1 |
| `public_snapshots` | 1 | 26 | 4 | 2 | 8 | 10 | True | False | 1 |
| `raw_ingestion_records` | 1054 | 14 | 1 | 1 | 1 | 3 | True | True | 1 |
| `reported_balances` | 0 | 10 | 4 | 1 | 3 | 3 | True | False | 1 |
| `review_cases` | 100 | 11 | 4 | 2 | 3 | 5 | True | False | 1 |
| `review_events` | 0 | 11 | 7 | 1 | 2 | 5 | True | False | 1 |
| `reviewer_assignments` | 2 | 9 | 3 | 0 | 2 | 3 | False | False | 0 |
| `rule_runs` | 152 | 9 | 3 | 1 | 1 | 5 | True | False | 1 |
| `source_records` | 1352 | 23 | 4 | 1 | 4 | 4 | True | False | 1 |
| `users` | 5 | 12 | 0 | 1 | 2 | 4 | False | False | 0 |
| **Totals** | **19161** | — | **145** | **41** | **154** | **173** | **33** | **13** | **33** |
