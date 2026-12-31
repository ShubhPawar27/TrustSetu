# PHASE_12_COMPLETION_REPORT.md — Controlled Disclosure & Moderation

**Application Version:** `0.9.0` · **Migration Head:** `0009 (head)` · **Date:** 2026-11-26  
**Tasks Completed:** `T-12.1`–`T-12.7` (`FR-11.1`–`FR-11.6`, `FR-12.6`, `US-09`) · **Release Gate:** **Gate 6 PASSED**

---

## 1. Executive Summary

Phase 12 delivers the production-oriented Controlled Disclosure and Publication Moderation system for TrustSetu360 × JANVISHWAS:
- Private drafting, eligible verified organizational fact selection, and exact public preview for `NGO_ADMIN` (with read-only support visibility for `NGO_FINANCE`, and `403` denial on write/submit).
- Authoritative source provenance binding and metadata freezing without status escalation (`D-06` / `FR-03.8`).
- Centralized deny-by-default public field allowlist (`D-07`), restricted PII/storage-key/fraud-score scanner, and SSRF URL guards.
- Explicit server-side workflow (`draft` → `submitted` → `returned` / `published` → `superseded` / `retracted`) backed by organization-locked atomic publication transitions, dual-mode PostgreSQL RLS, PostgreSQL immutability triggers, `REVOKE DELETE`, append-only audit logging, and bounded public snapshot caching with synchronous post-commit invalidation.

---

## 2. Key Implemented Artifacts

### Database & ORM
- [`services/api/alembic/versions/0009_phase12_disclosures.py`](services/api/alembic/versions/0009_phase12_disclosures.py): Adds `source_records_org_id_uq`, `public_snapshots.version`, `moderation_reason`, `retracted_by`, `public_snapshots_org_id_uq`, lifecycle & nonblank check constraints, scoped composite FKs on `public_snapshot_items`, item-type allowlist & INR checks, `trg_public_snapshots_immutability`, `trg_public_snapshot_items_immutability`, dual-mode RLS (`public_snapshots_isolation`, `public_snapshot_items_isolation`), and `REVOKE DELETE ON public_snapshots FROM trustsetu_app`.
- [`services/api/src/trustsetu/models/review_publication.py`](services/api/src/trustsetu/models/review_publication.py): Updated `PublicSnapshot` (`version`, `moderation_reason`, `retracted_by`, `public_snapshots_org_id_uq`) and `PublicSnapshotItem` (scoped composite FKs & INR check constraint).

### Backend Disclosure & Public Modules (`services/api/src/trustsetu/modules/`)
- [`disclosures/public_field_policy.py`](services/api/src/trustsetu/modules/disclosures/public_field_policy.py): `ALLOWED_PUBLIC_ORG_FIELDS`, `ALLOWED_ITEM_TYPES`, `ALLOWED_PUBLIC_SOURCE_STATUSES`, `scan_restricted_public_text`, `assert_safe_public_texts`, `validate_public_source_url`.
- [`disclosures/state_machine.py`](services/api/src/trustsetu/modules/disclosures/state_machine.py): Explicit transition matrix (`submit`, `return_for_correction`, `approve`, `retract`), `EDITABLE_STATUSES`, `IMMUTABLE_CONTENT_STATUSES`.
- [`disclosures/schemas.py`](services/api/src/trustsetu/modules/disclosures/schemas.py): Strict `extra="forbid"` request & response DTOs.
- [`disclosures/provenance.py`](services/api/src/trustsetu/modules/disclosures/provenance.py): `resolve_and_validate_source_provenance` (cross-org rejection, quarantined document guard, no status escalation, provenance freeze).
- [`disclosures/validation.py`](services/api/src/trustsetu/modules/disclosures/validation.py): `validate_reporting_period_bounds`, `parse_and_validate_item_values`, `validate_financial_item_consistency` (reusing `modules/accounting/calculations.py`), `evaluate_snapshot_privacy_checks`.
- [`disclosures/cache_invalidation.py`](services/api/src/trustsetu/modules/disclosures/cache_invalidation.py): Thread-safe bounded 30s `PublicSnapshotCache`, `invalidate_public_profile_cache`, `set_private_no_store_headers`, `set_public_cache_headers`.
- [`disclosures/publication_service.py`](services/api/src/trustsetu/modules/disclosures/publication_service.py): Shared `build_public_profile_projection`, atomic `approve_and_publish_snapshot`, `return_submitted_snapshot`, `retract_published_snapshot`.
- [`disclosures/repository.py`](services/api/src/trustsetu/modules/disclosures/repository.py) & [`disclosures/service.py`](services/api/src/trustsetu/modules/disclosures/service.py): RLS helpers, batched list/queue queries, current-published vs proposed diffing, draft/item mutations, eligible facts catalog.
- [`disclosures/router.py`](services/api/src/trustsetu/modules/disclosures/router.py): `API.md §10` endpoints for NGOs and `PUBLICATION_MODERATOR`, rate limiting (`60/min`), `Cache-Control: private, no-store`.
- [`janvishwas/router.py`](services/api/src/trustsetu/modules/janvishwas/router.py): Updated anonymous `/public/ngos` and `/public/ngos/{organization_id}` to share `build_public_profile_projection`, `set_public_rls`, `PublicSnapshotCache`, and `ETag` + `Cache-Control: public, max-age=30, must-revalidate`.

### Frontend (`apps/web/src/`)
- [`pages/ngo/DisclosuresPage.tsx`](apps/web/src/pages/ngo/DisclosuresPage.tsx) (`NGO-11`) & [`pages/ngo/DisclosureDetailPage.tsx`](apps/web/src/pages/ngo/DisclosureDetailPage.tsx) (`NGO-12`).
- [`pages/moderator/ModerationQueuePage.tsx`](apps/web/src/pages/moderator/ModerationQueuePage.tsx) (`ADM-01`) & [`pages/moderator/ModerationDetailPage.tsx`](apps/web/src/pages/moderator/ModerationDetailPage.tsx) (`ADM-02`).
- [`app/shells/ModeratorShell.tsx`](apps/web/src/app/shells/ModeratorShell.tsx), [`components/DisclosureStatusBadge.tsx`](apps/web/src/components/DisclosureStatusBadge.tsx), [`components/PublicSnapshotPreview.tsx`](apps/web/src/components/PublicSnapshotPreview.tsx).
- Updated [`lib/api.ts`](apps/web/src/lib/api.ts), [`components/ErrorPanel.tsx`](apps/web/src/components/ErrorPanel.tsx), [`app/shells/NgoShell.tsx`](apps/web/src/app/shells/NgoShell.tsx), [`pages/auth/LoginPage.tsx`](apps/web/src/pages/auth/LoginPage.tsx), and [`App.tsx`](apps/web/src/App.tsx).

---

## 3. Observed Verification Results

| Check | Scope & Command | Observed Result |
|---|---|---|
| Alembic Migration | `alembic upgrade head` | `0008 -> 0009 (head)` applied cleanly |
| Phase 12 Unit Suite | `pytest tests/unit/test_disclosure_policy_and_state.py -v` | **35 passed, 0 failed** (state transitions, allowlist, PII/SSRF guards, INR precision & bounds) |
| Phase 12 Integration Suite | `pytest tests/integration/test_phase12_disclosures.py -v` | **5 passed, 0 failed** in `103.15s` (AT-13, AT-14, Golden ₹12L/₹10L/₹7.6L v1→v2→retract, RBAC/PII/SSRF, `asyncio.gather` concurrency & rollback, PostgreSQL RLS/`trustsetu_app` triggers/`REVOKE DELETE`, 30-snapshot latency benchmark) |
| Full Backend Regression Suite | `pytest tests/ -v` | **198 passed, 0 failed** in `112.74s` (Phases 1–12) |
| TypeScript Check | `node .\node_modules\typescript\bin\tsc --noEmit` | Exit `0` (0 errors) |
| Frontend Vitest Suite | `vitest.mjs run --pool=vmThreads --testTimeout=30000 --hookTimeout=30000` | **8 files, 39 passed, 0 failed** (`phase12.test.tsx`: 5 passed) |
| Production Frontend Build | `npm run build` | Built in `19.32s` (`791` modules transformed) |
| Security Audit | `python scripts/security_check.py` | **7/7 passed** (`236` files inspected, zero secrets) |
| Live API Smoke Verification | `python scripts/verify_api_live.py` | **10/10 passed** (`75` OpenAPI paths documented) |
| Live TCP HTTP + Restart Persistence | Uvicorn subprocesses on `127.0.0.1:8012` + kill & restart | `[PASS]` — publish → restart → public `200` → retract → immediate `404` & test data cleanup |

---

## 4. Open Pre-Pilot Governance Items

- `D-06` (formal legal wording confirmation of public verification statuses)
- `D-07` (legal/privacy sign-off on exact public field allowlist prior to live pilot)
- `D-12` (retention and legal takedown SLA policy approval)
