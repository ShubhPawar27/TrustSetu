# TrustSetu360 × JANVISHWAS — Real-World Data Integration & Functional Implementation Report

**Document Purpose:** Concise engineering completion record for Phase 17 real-world data integration, multi-format ingestion, schema/API expansion, UI wiring, and verified runtime status.  
**Scope:** TrustSetu360 core platform + **Module 2: JANVISHWAS** (`NYAYASETU` strictly excluded).

---

## 1. Key Deliverables Implemented

### 1.1 Elimination of UUID Placeholders & Role Navigation Resolution
- Replaced truncated UUID labels (`Org 11111111…`, project/grant IDs) across Reviewer and NGO navigation, case/source views, and dashboards with resolved organization, project, and grant names.
- Extended organization profile & public views with DARPAN, FCRA, registration metadata, funding category, and financial year attribution.

### 1.2 Database Schema & Financial Accounting Extensions (`0018`)
- Added `environment_scope` (`real_world` vs. `synthetic_demo`), `funding_category` (`indian_gov_grant`, `csr`, `domestic_philanthropy`, `international_development`, `other`), `financial_year`, `sanctioned_amount`, `released_amount`, `opening_balance`, `refunds_amount`, `other_inflows`, `other_outflows`, `inr_conversion_rate`, and `grant_conditions` on grants/snapshots.
- Added grant installment tracking (`GET/POST /api/v1/organizations/{org_id}/grants/{grant_id}/installments`), expanded expenditure filtering (`financial_year`, `payment_method`, `currency`, `data_origin`, `sort_by`), and authorized `CSV`/`JSON` expenditure export (`GET /api/v1/organizations/{org_id}/expenditures/export`).
- Allowed non-INR ISO 3-letter currency codes strictly when `funding_category == 'international_development'` paired with a validated positive `inr_conversion_rate`.
- Expanded `SourceRecord` provenance metadata (`dataset_identifier`, `external_record_id`, `publication_date`, `import_batch_id`, `file_checksum`, `license_info`, `data_origin`, `human_review_status`) and added `PATCH /api/v1/organizations/{org_id}/sources/{source_id}/review` for assigned `REVIEWER`s.
- Fixed duplicate code block and `mypy` strictness in `services/api/src/trustsetu/modules/accounting/calculations.py`.

### 1.3 Live Real-World Open-Data Ingestion (`environment_scope = 'real_world'`)
- Implemented allowlisted connector & bounded redirect handling in `services/api/src/trustsetu/modules/ingestion/connectors.py` (including IATI negative decommitment support via `allow_negative=True` recorded onto `grant.refunds_amount`).
- Implemented idempotent real-world ingestion script [`scripts/ingest_real_world_data.py`](file:///d:/Projects/TrustSetu360/scripts/ingest_real_world_data.py), cataloging `12` data sources and committing:
  - `world_bank_india`: `350` valid records (`0` duplicates).
  - `iati_public_xml`: `500` valid records (`0` duplicates).
  - `un_sdg_india`: `196` valid records (`4` duplicates skipped).
- Resulting live `real_world` totals in PostgreSQL `trustsetu`: **`243` organizations, `851` projects, `851` grants, `4,980` financial transactions (`1,898` receipts, `974` installments, `2,108` expenditures), `1` document, `0` fabricated findings**.

### 1.4 Isolated Deterministic Synthetic Benchmark (`environment_scope = 'synthetic_demo'`)
- Built idempotent UUIDv5/seeded generator [`scripts/seed_synthetic_demo_env.py`](file:///d:/Projects/TrustSetu360/scripts/seed_synthetic_demo_env.py) (seed `3602026`, hard-refuses `APP_ENV=production`).
- Generates exact reproducible scale: **`100` orgs, `250` projects, `300` grants, `5,000` transactions (`1,750` receipts, `1,750` installments, `1,500` expenditures), `500` documents (`is_synthetic_demo=true`), `150` GrantTrace findings (`RULE-01`–`RULE-10`), `100` review cases**.
- Added fail-closed guard in disclosure publication refusing `synthetic_demo` snapshot approvals when `APP_ENV == "production"`, plus `janvishwas/repository.py` analytics aggregation fixes (`funding_award`, `funding_receipt`, `expenditure_total`/`expenditure_category`).

### 1.5 Multi-Format Universal Ingestion Center & Frontend Updates
- Built [`apps/web/src/components/UniversalIngestionPanel.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/components/UniversalIngestionPanel.tsx) supporting `csv`, `xlsx`, `json`, `xml`, `pdf`, and `manual` intake with preview, commit, batch rollback, and error-row CSV download, integrated into [`apps/web/src/pages/ngo/ImportsPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/ImportsPage.tsx).
- Updated [`apps/web/src/lib/api.ts`](file:///d:/Projects/TrustSetu360/apps/web/src/lib/api.ts), [`apps/web/src/lib/permissions.ts`](file:///d:/Projects/TrustSetu360/apps/web/src/lib/permissions.ts) (`formatMoney`), [`AdminIntegrationsPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/admin/AdminIntegrationsPage.tsx), [`GrantsPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/GrantsPage.tsx), [`GrantDetailPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/GrantDetailPage.tsx), [`ExpendituresPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/ExpendituresPage.tsx), [`DocumentsPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/DocumentsPage.tsx), [`SourcesPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/SourcesPage.tsx), [`FindingDetailPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/FindingDetailPage.tsx), [`PublicSearchFilters.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/features/janvishwas/components/PublicSearchFilters.tsx), [`NgoDirectoryPage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/features/janvishwas/pages/NgoDirectoryPage.tsx), and [`JanvishwasHomePage.tsx`](file:///d:/Projects/TrustSetu360/apps/web/src/features/janvishwas/pages/JanvishwasHomePage.tsx).

---

## 2. Verification Summary

All automated backend, ML, frontend, security, and live API checks passed after final code edits (`125` OpenAPI paths, `250/250` backend tests, `121/121` ML tests, `64/64` frontend tests across `16` files, `0` mypy/TSC/ESLint warnings, `7/7` security checks over `769` files). Live Chrome DevTools E2E inspection remains gated until Chrome remote debugging is enabled on the workstation. See [`TEST_REPORT.md`](file:///d:/Projects/TrustSetu360/TEST_REPORT.md) for exact command results.

---

## 3. Documentation Deliverables (16 Files)

| # | Document | Focus |
|---|---|---|
| 1 | `REAL_DATA_AUDIT.md` | Baseline audit of placeholders vs. real tables |
| 2 | `REAL_DATA_SOURCES.md` | Evaluated India & international open/gov data sources |
| 3 | `DATA_SOURCE_REGISTRY.md` | Machine-usable registry & rate/licensing metadata |
| 4 | `DATA_INGESTION_ARCHITECTURE.md` | Multi-format adapters, preview/commit/rollback flow |
| 5 | `DATA_DICTIONARY.md` | Canonical fields, types, enums, and domain formulas |
| 6 | `docs/DATABASE.md` | PostgreSQL schema, `0018` migration, RLS & constraints |
| 7 | `docs/API.md` | OpenAPI contracts (`125` paths) & error semantics |
| 8 | `DATA_PROVENANCE.md` | Checksums, source records & human provenance review |
| 9 | `SYNTHETIC_DATA_POLICY.md` | `synthetic_demo` isolation & production fail-closed guard |
| 10 | `FINANCIAL_RECONCILIATION_RULES.md` | GrantTrace deterministic rules `RULE-01`–`RULE-10` |
| 11 | `GOVERNMENT_INTEGRATION_STATUS.md` | Live feeds vs. CAPTCHA/OAuth/MOU-blocked Indian portals |
| 12 | `SECURITY_AND_COMPLIANCE.md` | Authz, private object storage, SSRF allowlisting, audit |
| 13 | `DEPLOYMENT_GUIDE.md` | Docker Compose, migrations, ingestion, `.env` safety |
| 14 | `docs/FEATURE.md` | Implemented capabilities across NGO, Reviewer, Admin, Public |
| 15 | `TEST_REPORT.md` | Verified automated test & live API/security results |
| 16 | `REAL_DATA_IMPLEMENTATION_REPORT.md` | End-to-end engineering summary & remaining blockers |
