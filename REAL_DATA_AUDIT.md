# REAL_DATA_AUDIT.md — TrustSetu360 × JANVISHWAS Repository, Database & UI Audit

**Date:** 2026-12-04 · **Scope:** End-to-End Real-World Data Readiness, Hardcoded Placeholder Removal & Functional Connection Audit

---

## 1. Executive Summary

An empirical audit of the TrustSetu360 × JANVISHWAS codebase (`apps/web/src`, `services/api/src`, `ml/src`, `docs/`, live PostgreSQL `0017`) confirmed that while core backend authentication, ledger calculations, ProofExtract/ExplainMyAlert/AskJANVISHWAS AI baselines, and Phase 16 integration guards exist, the platform currently operates with a **minimal 2-organization demonstration database** and contains **placeholder UUID displays, incomplete organization metadata, restricted single-currency/single-environment tables, missing multi-format ingestion pipelines, and static UI preview routes (`/demo/*`)**.

No references to `NYAYASETU` were found in active application source (`apps/web/src`, `services/api/src`, `ml/src`); JANVISHWAS-only public scope is intact.

---

## 2. Database State Audit (`trustsetu` @ Alembic `0017`)

| Table | Current Row Count | Observed Limitation | Priority |
|---|---|---|---|
| `users` | `5` | Demo login personas only | **P1** |
| `organizations` | `2` | Lacks structured `darpan_id`, `registration_number`, `registration_type`, `registration_date`, `fcra_status`, `address_line`, `pincode`, `environment_scope`, `organization_registrations`, `organization_addresses` | **P0** |
| `projects` | `1` | Minimal demo project (`ORG1`) | **P0** |
| `grants` | `1` | Hardcoded `CHECK (currency = 'INR')`; lacks `funding_category` (govt vs CSR vs international), `financial_year`, `funding_agency_id`, `scheme_id`, `sanctioned_amount`, `released_amount`, `grant_installments`, `environment_scope` | **P0** |
| `funding_receipts` | `2` | Minimal golden receipt entries; lacks `environment_scope` / currency clarity | **P0** |
| `budget_allocations` | `4` | Minimal golden budget rows | **P1** |
| `expenditures` | `7` | Lacks `payment_method`, `budget_category`, `financial_year`, `data_origin`, `source_record_id`, `environment_scope` | **P0** |
| `documents` | `1` | `DOCUMENT_TYPES` misses `utilization_certificate`, `audited_financials`, `progress_report`, `annual_report`, `bank_statement`, `sanction_letter`, `is_synthetic_demo` | **P0** |
| `source_records` | `1` | Lacks `dataset_identifier`, `external_record_id`, `publication_date`, `import_batch_id`, `file_checksum`, `transformation_history`, `license_info`, `data_origin`, `human_review_status` | **P0** |
| `findings` | `0` | Constraint limited to `RULE-01`–`RULE-06`; misses `RULE-07`–`RULE-10`, `severity`, `data_completeness`, `reviewer_decision` | **P0** |
| `review_cases` | `0` | Zero active cases in working DB; misses `review_deadline` & org-level completeness summary | **P0** |
| `public_snapshots` | `1` | Lacks `environment_scope`, `financial_year`, `funding_category` filters | **P0** |
| `integration_providers` | `10` | Lacks MCA CSR, Ministry of Tribal Affairs, UN SDG, and World Bank / IATI public XML connectors & ingestion staging tables | **P0** |

---

## 3. Code & Frontend Audit Findings (Exact Files & Lines)

### Critical / High Severity

1. **Truncated Organization/Grant/Project UUIDs Shown Instead of Real Names (`ReviewerShell.tsx` & `ReviewerDashboard.tsx` & `auth/router.py`):**
   - `services/api/src/trustsetu/modules/auth/router.py:157-173`: `_build_identity()` queries `ReviewerAssignment` without joining `Organization`, `Grant`, or `Project`, so `reviewer_assignments` returns raw UUIDs only.
   - `apps/web/src/app/shells/ReviewerShell.tsx:93`: Displays `Org Grants ({a.scope_type}: {a.organization_id.slice(0, 8)}…)` — literally showing `Org Grants (organization: 11111111…)`! No organization selector dropdown or dynamic breadcrumbs with organization name.
   - `apps/web/src/pages/reviewer/ReviewerDashboard.tsx:214,218,221`: Displays `Org {a.organization_id.slice(0, 8)}…`, `Grant: {a.grant_id.slice(0, 8)}…`, `Project: {a.project_id.slice(0, 8)}…` inside Authorized Review Scopes. Missing KPIs for Assigned Organizations, Total Grants Under Review, Open Financial Findings, Missing Evidence, Data Completeness %, and Review Deadlines.
2. **Incomplete Organization Profile Fields (`OrganizationProfile.tsx` & `NgoShell.tsx`):**
   - `apps/web/src/pages/ngo/OrganizationProfile.tsx`: Only exposes `name`, `organization_type`, `registration_reference`, `state`, `district`, `sector`, `description`, `contact_email`, `profile_status`. Does not display structured DARPAN ID, Registration Number/Type/Date, FCRA status, Address/Pincode, Funding Overview, Active/Completed Projects counts, Evidence Documents summary, or Last Verification Date.
   - `apps/web/src/app/shells/NgoShell.tsx`: Displays `activeMembership?.organization_name` cleanly when membership exists, but lacks breadcrumb/context bar across nested detail pages and graceful invalid-org fallback on `/dashboard/:invalidId/*`.
3. **Static In-Memory `/demo/*` Feature (`apps/web/src/features/demo/`):**
   - `apps/web/src/App.tsx:58,66` exposes `DemoWorkspace` backed by hardcoded arrays in `apps/web/src/features/demo/model.ts` (`ORG-001`, `VER-001`, `REQ-001`). Retained only as an explicitly labeled UI sandbox preview; primary workspaces use backend APIs exclusively.
4. **Placeholder UUID in `MembersPage.tsx` & Truncated Run IDs (`FindingDetailPage.tsx`, `ReconciliationPage.tsx`):**
   - `apps/web/src/pages/ngo/MembersPage.tsx:221` uses `placeholder="e.g. 10000000-0000-0000-0000-000000000002"`.
   - `apps/web/src/pages/ngo/FindingDetailPage.tsx:215` and `ReconciliationPage.tsx:219,677` display truncated `Run {id.slice(0, 8)}…` strings instead of formatted run timestamps/versions.
5. **Single-Format CSV Importer Without Staging Registry (`accounting/csv_import.py`):**
   - Only handles expenditure CSVs (`import_batches`). Missing unified multi-format ingestion (`REST API`, `CSV`, `Excel .xlsx`, `JSON`, `XML / IATI 2.03`, permitted `PDF`) with immutable `raw_ingestion_records`, schema normalization, cross-entity import (Organizations, Grants, Projects, Receipts, Expenditures), rollback, and failed-record export.
6. **Public JANVISHWAS Filtering & Environment Isolation (`janvishwas/repository.py`, `NgoDirectoryPage.tsx`):**
   - Lacks `financial_year` and `funding_type` filters, aggregate funding/sector/geographic visualizations derived exclusively from approved real-world snapshots, and explicit `environment_scope` isolation.

---

## 4. Live External Data Source Availability Audit (Verified 2026-12-04)

| Source | Official URL / Endpoint | Live Probe Outcome | Classification & Ingestion Strategy |
|---|---|---|---|
| **World Bank India Projects** | `https://search.worldbank.org/api/v2/projects?countrycode_exact=IN&format=json` | **HTTP 200 OK** (`882` real India projects, CC BY 4.0, no key) | `PUBLIC_DATA_AVAILABLE` — Direct REST JSON connector |
| **World Bank Indicators (India)** | `https://api.worldbank.org/v2/country/IND/indicator/...?format=json` | **HTTP 200 OK** (CC BY 4.0, no key) | `PUBLIC_DATA_AVAILABLE` — Direct REST JSON connector |
| **UN SDG India Data API** | `https://unstats.un.org/sdgs/UNSDGAPIV5/v1/sdg/Goal/Data?areaCode=356` | **HTTP 200 OK** (`428+` Goal 1 India rows, public JSON, no key) | `PUBLIC_DATA_AVAILABLE` — Direct REST JSON connector |
| **UNICEF India IATI XML** | `https://open.unicef.org/sites/transparency/files/countrydata/iatiActivity_India.xml` | **HTTP 200 OK** (`57.5 MB`, `1,066` activities, `80k+` txns) | `PUBLIC_DATA_AVAILABLE` — Streaming IATI 2.03 XML connector |
| **IATI Registry CKAN** | `https://iatiregistry.org/api/3/action/package_search` | **HTTP 200 OK** (`13,819` open packages; `api.iatistandard.org` needs subscription key) | `PUBLIC_DATA_AVAILABLE` (CKAN) / `API_KEY_REQUIRED` (Datastore v3) |
| **Open Govt Data India (`data.gov.in`)** | `https://data.gov.in/backend/dmspublic/v1/resources` / `api.data.gov.in` | Catalog JSON **200 OK**; CSV file download `403`, homepage `captcha: true` | `API_KEY_REQUIRED` + `MANUAL_IMPORT_AVAILABLE` (user CSV/JSON upload) |
| **NGO DARPAN** | `https://ngodarpan.gov.in/` | `200` web portal (`NPODARPAN`); no public REST API | `NO_PUBLIC_API` + `MANUAL_IMPORT_AVAILABLE` |
| **MCA CSR Data** | `https://mcacdm.nic.in/csr-data` | `200` portal with **`captcha: true`** | `NO_PUBLIC_API` + `MANUAL_IMPORT_AVAILABLE` |
| **e-Anudaan** | `https://eanudaan.dosje.gov.in/` | `200` authenticated portal (`e-Anudaan \| User`); no public API | `NO_PUBLIC_API` + `MANUAL_IMPORT_AVAILABLE` |
| **PFMS / FCRA Online / Tribal NGO** | `pfms.nic.in`, `fcraonline.nic.in`, `ngo.tribal.gov.in` | Connection timeout / restricted | `GOVERNMENT_APPROVAL_REQUIRED` / `NO_PUBLIC_API` + `MANUAL_IMPORT_AVAILABLE` |
| **API Setu** | `https://apisetu.gov.in/` | `200` partner portal; institutional onboarding required | `ACCESS_PENDING` |

---

## 5. Implementation Priority Plan

1. **Immediate (Phase 2 — UI & Scope Fixes):** Resolve all org/grant/project names in `/auth/me`, `ReviewerShell.tsx` (organization selector + breadcrumbs), `ReviewerDashboard.tsx`, `NgoShell.tsx`, `OrganizationProfile.tsx`, `MembersPage.tsx`, `FindingDetailPage.tsx`, and `ReconciliationPage.tsx`.
2. **Database Extensions (`0018`–`0019`):** Add schemes, funding agencies, installments, registrations, addresses, multi-currency metadata, expanded `RULE-01`–`RULE-10`, expanded `DOCUMENT_TYPES`, enhanced `source_records`, `ingestion_batches`/`raw_ingestion_records`, and `environment_scope` separation.
3. **Ingestion Engine & Real-World Import:** Build `modules/ingestion/` (REST, CSV, `.xlsx`, JSON, XML/IATI, PDF, manual) and import real India records from World Bank India, IATI UNICEF India XML, and UN SDG India cleanly into `real_world`.
4. **Reconciliation, Reviewer, JANVISHWAS & Isolated Demo Env:** Upgrade GrantTrace (`RULE-01`–`RULE-10`), Reviewer live queries, JANVISHWAS filters/visualizations, and run deterministic `synthetic_demo` generator (`100` NGOs, `300` grants, `250` projects, `5,000` transactions, `1,500` expenditures, `500` evidence docs, `150` findings, `100` cases).
5. **Verification & Documentation:** Full pytest, ML pytest, Vitest, mypy, ESLint, Vite build, Edge CDP browser verification, security check, and all 16 required Markdown docs.

---

## 6. Post-Implementation Database Audit (`trustsetu` @ Alembic `0018`, Verified 2026-12-04)

| Environment Scope | Organizations | Projects | Grants | Funding Receipts | Grant Installments | Expenditures | Total Transactions | Documents | Findings | Review Cases |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`real_world`** | `243` | `851` | `851` | `1,898` | `974` | `2,107` | **`4,979`** | `1` | `0` | `0` |
| **`synthetic_demo`** | `100` | `250` | `300` | `1,750` | `1,750` | `1,500` | **`5,000`** | `500` (`is_synthetic_demo=true`) | `150` | `100` |

All placeholder organization/grant UUIDs in UI navigation and reviewer assignment views have been replaced with live database-resolved names. Public JANVISHWAS endpoints strictly query `environment_scope = 'real_world'` only.
