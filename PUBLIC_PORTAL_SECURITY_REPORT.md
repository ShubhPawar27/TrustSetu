# PUBLIC PORTAL SECURITY REPORT — JANVISHWAS (Phase 13)

**Date:** 2026-11-27 · **Scope:** Public JANVISHWAS Portal (`GET /api/v1/public/ngos*`, PostgreSQL `0010` hardening, React `/` & `/ngos*`)

---

## 1. Threat Controls & Defense-in-Depth Layers

1. **Snapshot-Only Publication Boundary:**
   - `modules/janvishwas/repository.py` queries exclusively `PublicSnapshot` (`WHERE status = 'published'`) and ordered `PublicSnapshotItem` rows under `set_public_rls(db)` (`app.current_role_scope = 'public'`). Private operational tables (`expenditures`, `funding_receipts`, `documents`, `document_versions`, `review_cases`, `review_events`, `audit_events`, `users`) are never queried on public routes.
   - Draft, submitted, returned, superseded, and retracted snapshots are excluded from `GET /public/ngos`, omitted from `GET /public/ngos/facets`, and return `404 RESOURCE_NOT_FOUND` (with `Cache-Control: private, no-store, max-age=0`) on `GET /public/ngos/{organization_id}`.
2. **PostgreSQL Least-Privilege Public Views & Role (`0010_phase13_janvishwas_public_portal.py`):**
   - Views `v_janvishwas_published_ngos` and `v_janvishwas_published_items` run `WITH (security_invoker = true)` and expose only allowlisted public columns (`status = 'published'`).
   - Provisioned `janvishwas_public` (`NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS`) with all table/sequence/function privileges revoked first and `SELECT` granted exclusively on `public_snapshots`, `public_snapshot_items`, `v_janvishwas_published_ngos`, and `v_janvishwas_published_items`.
   - Verified in `test_phase13_sqli_rate_limit_and_janvishwas_public_db_role`: querying `expenditures`, `documents`, `document_versions`, `review_cases`, or `users` as `janvishwas_public` fails with `InsufficientPrivilege`, while reading `v_janvishwas_published_ngos` returns only published rows under RLS.
3. **Strict Outbound DTO Allowlist & Runtime Guard (`schemas.py`, `public_projection.py`):**
   - `PublicNgoSummary`, `PublicNgoDetail`, and nested schemas inherit strict `extra="forbid"` Pydantic validation.
   - `assert_no_private_fields()` recursively rejects banned keys (`storage_key`, `approved_by`, `submitted_by`, `retracted_by`, `moderation_reason`, `source_record_id`, `fraud_score`, `trust_score`, `compliance_score`, etc.) before response emission or cache storage. Tested in `test_assert_no_private_fields_catches_nested_leaks`.
4. **Immediate Browser & Cache Retraction Revalidation:**
   - Moderator publish/supersede/retract commits call `invalidate_public_profile_cache()` synchronously (`disclosures/cache_invalidation.py`).
   - During headless Chromium CDP E2E (`Workflow D`), we caught that `Cache-Control: public, max-age=30` allowed Chrome's local HTTP cache to serve a previously loaded profile within 30s after moderator retraction. Fixed `set_public_cache_headers()` to emit `Cache-Control: public, max-age=0, must-revalidate` with `ETag`, ensuring immediate `404` visibility in real browsers upon retraction while retaining fast server-side `PublicSnapshotCache` (`30s` TTL).
5. **Input Validation, SQL Injection Defense & Proxy-Safe Rate Limiting:**
   - `search.py` normalizes whitespace, rejects control/null bytes and length overflows (`search <= 120`, `state/district/sector <= 100`, `page <= 1000`), whitelists `sort` (`recent`, `name_asc`), and escapes PostgreSQL `ILIKE` wildcards (`%`, `_`, `\`) cleanly over SQLAlchemy parameterized queries.
   - `service.py` enforces provisional per-IP sliding-window limits (`60/min` search & facets, `120/min` detail) emitting `429 RATE_LIMITED` + `Retry-After` (`core/errors.py`), while `resolve_client_ip()` ignores `X-Forwarded-For` unless `TRUST_PROXY_HEADERS=True`.
6. **HTTP Hardening & Preview Indexing Controls (`main.py`, `index.html`):**
   - FastAPI middleware sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and (with `ENABLE_PUBLIC_INDEXING=False`) `X-Robots-Tag: noindex, nofollow`; `apps/web/index.html` includes `<meta name="robots" content="noindex, nofollow" />`.

---

## 2. Verification Evidence

- `python scripts/security_check.py`: **7/7 PASSED** (`266` repository files inspected, zero secrets detected, `trustsetu_app` role restricted).
- `test_janvishwas_portal_unit.py`: **11 unit tests PASSED** (escaping, bounds/sort rejection, `assert_no_private_fields`, missing vs zero vs neutral FCRA, spoofed `X-Forwarded-For`, `429` + `Retry-After`).
- `test_phase13_janvishwas.py`: `test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `test_phase13_sqli_rate_limit_and_janvishwas_public_db_role` **PASSED**.
- Real Chrome CDP E2E (`Workflow E`, `Workflow D`): confirmed `/ngos/{unpublished_org_id}` renders `404 Published NGO profile unavailable`, `fetch('/api/v1/organizations/{org1}/documents')` returns `401` anonymously, and retracted ORG2 disappears immediately on reload.
