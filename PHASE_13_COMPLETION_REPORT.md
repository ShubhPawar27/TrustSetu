# PHASE 13 COMPLETION REPORT — JANVISHWAS Public Portal

**Application Version:** `0.10.0` (Phase 13 Complete)  
**Date:** 2026-11-27  
**Migration Head:** `0010` (`0010_phase13_janvishwas_public_portal.py`)  
**Requirements Covered:** `FR-09.1`–`FR-09.6`, `FR-10.1`–`FR-10.7`, `US-10`–`US-12`, `AT-11`–`AT-16`, `PUB-01`–`PUB-07`, `T-13.1`–`T-13.6`  
**Phase 13 Engineering Gate Status:** **PASS**  
**Live Citizen Launch Authorization:** **NO-GO** (pending `D-06`, `D-07`, `D-12`, `D-15` governance approvals in `docs/DECISIONS.md`)

---

## 1. Executive Summary

Phase 13 delivers the complete public citizen discovery portal for **JANVISHWAS** (Module 2 of TrustSetu360 × JANVISHWAS) over PostgreSQL, FastAPI, and React + TypeScript:

1. **PostgreSQL Public Portal Hardening (`0010_phase13_janvishwas_public_portal.py`):**
   - Enabled `pg_trgm` extension and created 4 partial/composite read indexes strictly scoped to `WHERE status = 'published'` (`public_snapshots_pub_published_at_idx`, `public_snapshots_pub_geo_sector_idx`, GIN trigram `public_snapshots_pub_name_trgm_idx`, and `public_snapshot_items_snapshot_created_idx`).
   - Created allowlisted `WITH (security_invoker = true)` views `v_janvishwas_published_ngos` and `v_janvishwas_published_items`, and provisioned least-privilege `janvishwas_public` DB role restricted solely to `SELECT` on published views/snapshot tables.
2. **Backend `janvishwas` Public API Module (`services/api/src/trustsetu/modules/janvishwas/`):**
   - Modularized into `schemas.py` (`extra="forbid"` public DTOs), `public_projection.py` (`assert_no_private_fields`, `build_enhanced_public_profile`), `search.py` (`escape_ilike_term`, length/null-byte bounds, whitelisted sort/pagination), `repository.py` (`set_public_rls`, published-only queries, live facet aggregation), `service.py` (IP resolution respecting `TRUST_PROXY_HEADERS=False`, sliding-window rate limits, bounded `PublicSnapshotCache`, `ETag` + `Cache-Control: public, max-age=0, must-revalidate` for immediate retraction consistency in real browsers), and `router.py` (`GET /public/ngos`, `GET /public/ngos/facets`, `GET /public/ngos/{organization_id}`).
   - Added security headers in `main.py` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `X-Robots-Tag: noindex, nofollow` when `ENABLE_PUBLIC_INDEXING=False`) plus HTTP response headers support on `AppError` (`core/errors.py`) for `429 Retry-After`.
3. **Frontend JANVISHWAS Portal (`apps/web/src/features/janvishwas/` & `PublicShell.tsx`):**
   - Implemented `JanvishwasHomePage.tsx` (`/`), `NgoDirectoryPage.tsx` (`/ngos`), and `NgoTransparencyProfilePage.tsx` (`/ngos/:organizationId`) with 14 modular accessible components (`PublicNgoCard`, `PublicSearchFilters`, `PublicFinancialSummary`, `PublicFundingChart`, `PublicExpenditureChart`, `AccessibleChartTable`, `PublishedProjectCard`, `DisclosureAvailabilityIndicator`, `SourceReferencePanel`, `SourceStatusLabel`, `ReportingPeriodLabel`, `PublicationTimestamp`, `PublicEmptyState`, `PublicErrorState`).
   - Preserved explicit distinction between `₹0.00` disclosed values vs. missing `"Not available"`, neutral FCRA wording (`"Absence of FCRA data does not imply non-compliance"`), accessible data-table toggles on both charts, semantic landmarks, and skip-to-content navigation (`#main-content`).

---

## 2. Verification Summary

| Suite / Check | Scope & Command | Outcome |
|---|---|---|
| Alembic Migration | `alembic upgrade head` -> `0010 (head)` | **PASS** |
| Backend Full Pytest | `pytest tests/ -v` (Phase 1–13 unit + integration + PG RLS + Phase 13 bench) | **212 passed, 0 failed** (`156.03s`) |
| Phase 13 Integration Benchmark | `pytest tests/integration/test_phase13_janvishwas.py -k "...performance..." -s` | **p50 17.3ms / p95 23.7–26.5ms** (<500ms budget) |
| Frontend Typecheck & Build | `npx tsc --noEmit` + `npm run build` | **0 errors, 808 modules built (`12.33s`)** |
| Frontend Vitest Suite | `node .\node_modules\vitest\vitest.mjs run --pool=vmThreads` | **9 files, 43 passed, 0 failed (`33.45s`)** |
| Repository Security Check | `python scripts/security_check.py` (266 files scanned) | **7/7 PASSED** |
| Live API Smoke Suite | `python scripts/verify_api_live.py` (76 OpenAPI paths) | **10/10 PASSED** |
| Real Headless Chromium CDP E2E | `node phase13_cdp_e2e.mjs` (Workflows A, B, D, E, F across 320–1440px, Tab/skip-link, publish/retract parity) | **PASS** (`0` console/page/5xx errors) |

---

## 3. Separate Decision Gates

### Engineering Gate: **PASS**
All `T-13.1`–`T-13.6` tasks, `AT-11`–`AT-16` acceptance criteria, security boundary assertions, responsive layout checks (`320px`–`1440px`), accessible chart data tables, and moderator-to-public immediate publish/retract parity passed post-fix verification.

### Live Citizen Launch Authorization: **NO-GO**
Live real-NGO production launch remains blocked until project governance resolves:
- `D-06` (final legal/governance sign-off on public badge wording and Publication Moderator accountability)
- `D-07` (approved production public allowlist and exclusion list)
- `D-12` (retention, archival, and retraction takedown SLA)
- `D-15` (production gateway rate limits under expected public load)
- Plus Phase 14 MVP stabilization checks (`backup/restore drill`, `fresh compose install`).
