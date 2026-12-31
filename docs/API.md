# API.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Draft P0 API contract · **Date:** 23 November 2026

**Scope:** One versioned REST API for protected NGO/reviewer/moderator workflows, plus approved anonymous JANVISHWAS reads. This document is a reconstructed Markdown contract from previous planning discussions, subject to approved `ARCHITECTURE.md` and actual repository verification.

## 1. Baseline conventions

- **Base prefix:** `/api/v1`. Public API routes use `/api/v1/public/` and require no login, but only read approved public snapshots.
- **Transport:** HTTPS in deployed environments. JSON for ordinary requests/responses; `multipart/form-data` for file uploads; original CSV and evidence binaries are private.
- **Identifiers:** UUID string. An identifier never grants access by itself.
- **Dates:** `YYYY-MM-DD` for financial dates; ISO 8601 timezone-aware timestamps for events, UTC stored.
- **Money:** Serialized as decimal strings, e.g. `"760000.00"`; INR only for MVP; never client-side float math.
- **Success:** `data` resource or array; optional `meta` (pagination/operation); `request_id`. HTTP 204 has no body.
- **Errors:** `error.code`, `error.message`, optional `error.details`, `request_id`; never raw SQL, stack traces, secrets or storage keys.
- **Versioning:** `/api/v1`, additive compatibility preferred; changing semantics/required fields requires coordinated versioning.
- **Authorization:** Check authenticated principal, active status, current membership/reviewer scope, target org and action; supplement with PostgreSQL RLS.
- **Caching:** `private/no-store` for sensitive finance/evidence; public snapshots can use bounded caching with invalidation on publication/retraction.
- **Idempotency:** Required on import commit and equivalent reconciliation; preserve history for revisions/corrections/decisions/publication.

### 1.1 Error codes

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `BAD_REQUEST` | Malformed request |
| 401 | `AUTH_REQUIRED` / `INVALID_CREDENTIALS` / `SESSION_EXPIRED` | Authentication failed |
| 403 | `ACCESS_DENIED` | Authenticated but action forbidden |
| 404 | `RESOURCE_NOT_FOUND` | Missing or existence concealed |
| 409 | `STATE_CONFLICT` / `DUPLICATE_RESOURCE` / `IMPORT_ALREADY_COMMITTED` | Conflicting state/duplicate intent |
| 412 | `VERSION_CONFLICT` | Stale conditional update |
| 413 | `FILE_TOO_LARGE` | Upload limit |
| 415 | `INVALID_FILE_TYPE` | Unsupported content type |
| 422 | `VALIDATION_ERROR` | Field/business input invalid |
| 429 | `RATE_LIMITED` / `RATE_LIMIT_EXCEEDED` | Rate limiter (`RATE_LIMITED` in auth/docs/imports/review/disclosures/janvishwas; `RATE_LIMIT_EXCEEDED` in reconciliation) |
| 500 | `INTERNAL_ERROR` | Unknown server failure |
| 503 | `DEPENDENCY_UNAVAILABLE` | DB/private storage unavailable |

CSV validation errors include `row_number`, `field`, `code`, `message`; form errors use `field`, `code`, `message`.

### 1.2 Pagination

`page` defaults 1 (integer ≥1), `page_size` defaults 20 (1–100). `meta` includes `page`, `page_size`, `total`, `total_pages`, counting only authorized rows. Filter/sort fields must be whitelisted. Stable secondary ordering by UUID. Public search filters: `search`, `state`, `district`, `sector`; private expenditure: `grant_id`, `project_id`, dates, `category`, `status`; reviewer: `status`, organization, `rule_code`; document: type/upload date.

## 2. Identity and access

**Authentication proposal:** Backend-managed short-lived `HttpOnly`, `Secure`, appropriate `SameSite` cookie and CSRF/origin protection. This remains pending architecture approval. If managed IdP chosen, revise these contracts before implementation; do not implement parallel auth.

| Method | Path | Purpose | Permission |
|---|---|---|---|
| POST | `/auth/login` | Verify email/password and start session | Anonymous |
| POST | `/auth/logout` | Clear current browser session | Authenticated |
| GET | `/auth/me` | Current identity, roles, active NGO memberships, reviewer assignments | Authenticated |
| POST | `/auth/change-password` | Change own password while authenticated (`401` on wrong current password) | Authenticated |
| POST | `/auth/request-password-reset` | Record password reset token for valid active account (no email delivery in P0; generic non-enumerating response) | Anonymous |
| POST | `/auth/reset-password` | Complete password reset using issued token | Anonymous |

`POST /auth/login` requires `email`, `password`; returns sanitized identity, role summaries and cookie (not secret body token). Generic invalid-credentials response prevents enumeration. Rate limit and log safely. `GET /auth/me` never returns password hash. Recheck permissions after revocation. Controlled admin provisioning, not unapproved open registration.

### 2.1 Role matrix

| Operation | NGO Admin | NGO Finance | Assigned Reviewer | Moderator | Platform Admin | Citizen |
|---|---|---|---|---|---|---|
| Own profile edit/team | Yes | View | Scoped view | Disclosure fields | Limited identity admin | Published only |
| Own financial write | No (view) | Yes | Read scoped | No | No default | No |
| Private evidence | Own view | Authorized write | Scoped view | Only approved metadata | No default | No |
| Case decision | View/respond | Respond | Assigned review | No | Assign scope only | No |
| Disclosure | Draft/submit | Draft support | Public view | Approve/return/retract | Limited admin | Published view |
| User/platform role | Own team only | No | No | No | Yes | No |

Every endpoint below is authorized server-side. Use 404 for inaccessible private IDs if existence must not be revealed; otherwise explicit 403.

## 3. Organizations and memberships

| Method | Path | Purpose/role |
|---|---|---|
| POST | `/organizations` | Create canonical NGO; approved onboarding administrator |
| GET | `/organizations` | List organizations accessible to current user |
| GET | `/organizations/{organization_id}` | Authorized private NGO profile |
| PATCH | `/organizations/{organization_id}` | NGO Admin editable profile |
| GET | `/organizations/{organization_id}/members` | NGO Admin team list |
| POST | `/organizations/{organization_id}/members` | NGO Admin assign membership |
| DELETE | `/organizations/{organization_id}/members/{membership_id}` | NGO Admin revoke membership (soft revoke) |

Create fields: `name`, `organization_type`, `state`, `district`, `sector`, optional `registration_reference`, `description`, `contact_email`. Return new UUID, status and timestamps. Provision first NGO Admin membership in same transaction as new org; initial entitlement/authority must be approved. Membership POST accepts `user_id`, `role` (`NGO_ADMIN`,`NGO_FINANCE`), preserves assignment history, audits changes and avoids leaving organization without authorized admin.

## 4. Projects, grants, receipts, allocations

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/organizations/{organization_id}/projects` | List/create projects (search, status/sector filters, pagination) |
| GET/PATCH | `/organizations/{organization_id}/projects/{project_id}` | Read/edit project & lifecycle transitions |
| GET | `/organizations/{organization_id}/projects/{project_id}/allocations` | List budget allocations linked to project |
| GET/POST | `/organizations/{organization_id}/grants` | List/create grants (search, status/period filters, pagination) |
| GET/PATCH | `/organizations/{organization_id}/grants/{grant_id}` | Read/edit grant and calculated financial summary |
| GET/POST | `/organizations/{organization_id}/grants/{grant_id}/receipts` | List/add funding received (idempotent via `Idempotency-Key` / `idempotency_key`) |
| GET/POST | `/organizations/{organization_id}/grants/{grant_id}/allocations` | List current/create allocations |
| GET | `/organizations/{organization_id}/allocations/{allocation_id}/history` | Immutable version chain |
| POST | `/organizations/{organization_id}/allocations/{allocation_id}/revisions` | Concurrency-safe versioned new allocation |
| GET | `/organizations/{organization_id}/financial-summary` | Organization financial dashboard summary (awarded, received, allocated, undisbursed, category breakdown) |

**Write permissions:** NGO Admin and NGO Finance for Phase 6 projects/grants/receipts/allocations (consistent with `ROLE_PERMISSION_MATRIX.md`). **Read:** own NGO authorized roles or explicitly assigned reviewer scope. Platform Admin and Publication Moderator have no access (concealed with 404).

**Project fields:** name, sector, optional operational_area, objectives, description, start_date, optional end_date, status (`planned`/`active`/`completed`/`suspended`/`closed`); end≥start.

**Grant fields:** grant_name, funding_source, optional sanction_reference (unique per org), reporting_period, description, `award_amount` decimal string, `currency='INR'`, start_date, optional end_date, status (`draft`/`active`/`completed`/`closed`). Award≥0.

**Receipt fields:** amount decimal string >0, received_date, optional reference_number, funding_source_reference, description, idempotency_key. Receipt belongs to given grant/org; do not treat grant award as money received.

**Allocation fields:** project_id (same org), category, allocated_amount decimal string ≥0, effective_date, optional notes. The revisions action creates a new row with `SELECT ... FOR UPDATE` row locking, supersedes current revision and records audit in one transaction; no silent overwrite.

**Grant detail calculated outputs:** award_amount, funds_received, total_allocated, unallocated_award, recognized_expenditure, remaining_award, remaining_received_funds, undisbursed_award, currency, period, expenditure_status. All decimal strings; null where expenditure records do not exist rather than fabricated zero.

## 5. Expenditures

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/organizations/{organization_id}/expenditures` | Ledger/search or create |
| GET/PATCH | `/organizations/{organization_id}/expenditures/{expenditure_id}` | Read or edit draft |
| POST | `/organizations/{organization_id}/expenditures/{expenditure_id}/corrections` | Create historical replacement |

**Create:** `grant_id`, `project_id`, `transaction_reference`, optional `invoice_reference`, `expense_date`, `description`, `category`, `amount` decimal >0, `currency='INR'`, `status` (`draft` or `posted`). No user-supplied `organization_id` override; derive from URL after permission check. Postings cannot be edited in place. Corrections preserve prior entry, link replacement and mark prior as superseded transactionally. Duplicate-looking invoice numbers remain review candidates instead of hard rejection. Return 201 on creation.

## 6. CSV expenditure imports

| Method | Path | Purpose |
|---|---|---|
| GET | `/organizations/{organization_id}/imports/contract` | Documented CSV format, aliases, limits & org grant/project refs |
| GET | `/organizations/{organization_id}/imports/template` | Downloadable UTF-8 CSV header template |
| POST | `/organizations/{organization_id}/imports` | Private multipart CSV upload; return batch ID |
| GET | `/organizations/{organization_id}/imports` | Import list |
| GET | `/organizations/{organization_id}/imports/{import_id}` | Status, counts, bounded row errors & paginated preview |
| GET | `/organizations/{organization_id}/imports/{import_id}/errors/export` | Formula-injection-protected CSV error report |
| POST | `/organizations/{organization_id}/imports/{import_id}/validate` | Validate source rows |
| POST | `/organizations/{organization_id}/imports/{import_id}/commit` | Commit validated rows once (`status='posted'` per `D-P9-01`) |

**Upload:** CSV file + idempotency key. Persist private source object, checksum, filename, uploaded_by and batch status. Supported statuses: `uploaded`,`validating`,`validated`,`committed`,`failed`.

**Validation:** required columns (`grant_id`, `project_id`, `transaction_reference`, `expense_date`, `description`, `category`, `amount`, `currency`; optional `invoice_reference`), ISO dates, decimal >0 (`NUMERIC(18,2)`), INR, scoped grant/project references, row identifiers and duplicates. Return row-specific errors; invalid batch cannot commit. Commit requires validated status and explicit confirmation (`confirm=true`); acquires `SELECT ... FOR UPDATE NOWAIT`, revalidates live references & checksum, creates all `posted` expense rows, marks batch committed and audits within one transaction; commit retries return existing committed outcome (`idempotent_replay=true`) and conflicting upload idempotency or previously committed identical SHA-256 uploads return `409 DUPLICATE_RESOURCE`. Source row and batch links are retained.

## 7. Documents, evidence and provenance

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/organizations/{organization_id}/documents` | List/upload private documents |
| GET | `/organizations/{organization_id}/documents/{document_id}` | Metadata |
| GET/POST | `/organizations/{organization_id}/documents/{document_id}/versions` | History / upload replacement |
| GET | `/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/download` | Authorized file retrieval (`disposition=attachment\|inline`) |
| GET/POST | `/organizations/{organization_id}/evidence-links` | List/link version to exactly one record |
| GET/POST | `/organizations/{organization_id}/sources` | List/create source observation |
| GET | `/organizations/{organization_id}/sources/{source_id}` | Source detail |

**Upload:** PDF/JPG/JPEG/PNG multipart; title, document_type, file. Validate size, signature and content safety. Respond document/version IDs, size, MIME, checksum and upload time; do not return private `storage_key`.

**Download:** authorize organization and record scope before streaming or providing short-lived narrowly scoped URL; never reveal permanent object paths or credentials. Version replacement preserves originals. Evidence link request accepts document_version_id and exactly one of grant_id, funding_receipt_id, project_id, expenditure_id, review_case_id; all same org. Sources include source_type, source_name, URL or document reference, observed_at, reporting period, source_status; a portal observation is not official certification.

## 8. Deterministic reconciliation and findings

| Method | Path | Purpose |
|---|---|---|
| POST | `/organizations/{organization_id}/grants/{grant_id}/reconciliations` | Evaluate scoped grant (`201` new / `200` reused equivalent run) |
| GET | `/organizations/{organization_id}/grants/{grant_id}/reconciliations` | Paginated run history + `is_stale` & `current_input_fingerprint` |
| GET | `/organizations/{organization_id}/reconciliations/summary` | Latest reconciliation summary per grant for dashboard (`is_stale`, counts) |
| GET | `/organizations/{organization_id}/reconciliations/{run_id}` | Run status, totals, ruleset/input fingerprint, live `financial_summary` |
| GET | `/organizations/{organization_id}/reconciliations/{run_id}/findings` | Paginated findings for run (`rule_code` filter) |
| GET | `/organizations/{organization_id}/findings/{finding_id}` | Rule, values, calculations, enriched `finding_records` |
| GET/POST | `/organizations/{organization_id}/grants/{grant_id}/reported-balances` | List or submit NGO-reported balances (`RULE-05`, `D-P10-01`) |

Run contains grant, `ruleset_version` (`1.0.0`), deterministic SHA-256 `input_fingerprint`, status (`running`/`completed`/`failed`), timestamps, `is_stale`, `reused`, and findings count. Equivalent completed evaluations return `200` with `reused=true`; concurrent active runs return `409 STATE_CONFLICT`; rate-limited (`5 reconciliations / 10 min` per organization, `429`). Rule codes `RULE-01` duplicate invoice, `RULE-02` budget overspend, `RULE-03` out-of-period, `RULE-04` missing required evidence (when configured), `RULE-05` balance mismatch (when `reported_balances` exist), `RULE-06` invalid values (enforced at ingestion, `D-P10-02`). Do not generate fraud/compliance conclusions. Failure leaves finance intact and marks run `failed` with zero partial findings.

## 9. Review and clarification

| Method | Path | Purpose |
|---|---|---|
| GET | `/review/workload` | Assigned reviewer workload counts & recent events (`D-P11-01`) |
| GET | `/review/cases` | Assigned queue, status/org/grant/rule filters |
| POST | `/review/cases` | Idempotent finding-to-case creation (`D-P11-01`) |
| POST | `/organizations/{organization_id}/findings/{finding_id}/review-case` | Open/retrieve case directly from GrantTrace finding (`D-P11-01`) |
| POST | `/review/cases/{case_id}/assign` | Platform Admin scoped reviewer assignment (`D-05`, `D-P11-01`) |
| GET | `/admin/review-cases` | Platform Admin non-financial case metadata (`D-P11-01`) |
| GET | `/review/cases/{case_id}` | Authorized finding/evidence/detail |
| POST | `/review/cases/{case_id}/actions` | start_review/request_clarification/resolve/mark_unsubstantiated/escalate/add_note |
| GET | `/review/cases/{case_id}/events` | Case timeline |
| GET | `/organizations/{organization_id}/review-cases` | NGO-visible cases (internal `note` events excluded) |
| GET | `/organizations/{organization_id}/review-cases/{case_id}` | Own case detail (internal `note` events excluded) |
| POST | `/organizations/{organization_id}/review-cases/{case_id}/responses` | NGO clarification with optional document_version_id |

Reviewer action accepts `action`, `message` where required, optional `document_version_id`, and optional `expected_version`. Require active reviewer scope covering the finding's org/grant/projects and valid state transition (`REVIEW_STATE_TRANSITION_MATRIX.md`); rationale mandatory for decisions and clarifications. Case state update, event history, optional `EvidenceLink`, and audit must be atomic (`SELECT ... FOR UPDATE`). NGO response is permitted only for its own `clarification_requested` case, links optional evidence via `review_case_id`, and anchors `parent_event_id`. Historical reviewer decisions remain immutable (`409 STATE_CONFLICT`). Also enriched `FindingDto`/`FindingDetailDto` with `review_case_id` and `review_case_status`.

## 10. Disclosure publication and moderation

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/organizations/{organization_id}/disclosures` | List/create draft |
| GET/PATCH | `/organizations/{organization_id}/disclosures/{snapshot_id}` | Read/edit eligible draft |
| POST | `/organizations/{organization_id}/disclosures/{snapshot_id}/items` | Add public proposed fact |
| PATCH/DELETE | `/organizations/{organization_id}/disclosures/{snapshot_id}/items/{item_id}` | Edit/remove draft item |
| POST | `/organizations/{organization_id}/disclosures/{snapshot_id}/submit` | Submit for moderation |
| GET | `/moderation/disclosures` | Submitted queue |
| GET | `/moderation/disclosures/{snapshot_id}` | Public-safe review preview |
| POST | `/moderation/disclosures/{snapshot_id}/approve` | Publish with audited moderator approval |
| POST | `/moderation/disclosures/{snapshot_id}/return` | Return with reason |
| POST | `/moderation/disclosures/{snapshot_id}/retract` | Retract with reason |

**Draft fields:** public_name, public_state, public_district, public_sector, optional public_description, applicable reporting period. **Items:** allowed item_type, label, amount_value or text_value, currency if financial, source_record_id, approved source label/status/date and safe public URL. No private object keys. Only NGO Admin submits; only Publication Moderator approves/retracts. Snapshot statuses draft/submitted/returned/published/superseded/retracted. Approval atomically supersedes current snapshot and publishes new immutable one; conflict returns 409 or 412; retraction removes current public visibility.

## 11. Public JANVISHWAS

| Method | Path | Purpose |
|---|---|---|
| GET | `/public/ngos` | Anonymous search/filter current published NGO profiles (`search`, `state`, `district`, `sector`, `sort` = `recent`\|`name_asc`, `page` `1..1000`, `page_size` `1..100`) |
| GET | `/public/ngos/facets` | Live published count and sorted states/sectors/districts (`status='published'` only) |
| GET | `/public/ngos/{organization_id}` | Full current approved profile with funding, expenditure, projects, registrations/FCRA, transparency indicators, and source sections |

`GET /public/ngos` query: `search`, `state`, `district`, `sector`, `sort`, `page`, `page_size` (implemented in `modules/janvishwas/`). Results include canonical organization ID, approved name, location, sector, short description, reporting period dates, and publication timestamp. Detail includes `organization`, `publication`, `reporting_period`, `funding`, `expenditure`, `projects`, `registrations`, `transparency_indicators`, `sources` from current published snapshot only, returning `ETag` + `Cache-Control: public, max-age=0, must-revalidate` for immediate browser retraction revalidation (`404` + `no-store` for unpublished/retracted). No draft, private ledger, reviewer case, private contact, or object-storage key (`extra="forbid"` + `assert_no_private_fields()`). Material public values have source/status/period; missing is `"Not available"`, never zero. Charts use same approved facts and offer accessible equivalent data tables.

## 12. Platform administration and audit

| Method | Path | Permission |
|---|---|---|
| GET/POST | `/admin/users` | Platform Admin; list/provision controlled accounts |
| GET | `/admin/users/{user_id}` | Platform Admin; safe user profile |
| PATCH | `/admin/users/{user_id}/status` | Platform Admin; active/disabled |
| POST | `/admin/users/{user_id}/platform-roles` | Platform Admin; assign |
| DELETE | `/admin/users/{user_id}/platform-roles/{role_id}` | Platform Admin; revoke |
| GET/POST | `/admin/reviewer-assignments` | Platform Admin; list/assign scoped reviewers |
| DELETE | `/admin/reviewer-assignments/{assignment_id}` | Platform Admin; revoke |
| GET | `/admin/metrics` | Platform Admin; sanitized in-process operational counters (`uptime_seconds`, totals, `avg_request_latency_ms`, `failures`) |
| GET | `/organizations/{organization_id}/audit-events` | Explicitly authorized scoped auditor |

Root-level operational probes (no `/api/v1` prefix): `GET /health` (`{"status": "ok", "service": "trustsetu-api"}`) and `GET /ready` (probes PostgreSQL `SELECT 1` and private object storage `health_check()`, returning `200 ready` or `503 not_ready` without secrets/paths; 77 `/api/v1/*` OpenAPI routes in schema).

No public user enumeration; no general client-side audit write route. Account provisioning must avoid plaintext password distribution. Reviewer assignments validate org/grant/project relationship. Revocations are historical and immediate for new access checks.

## 13. Rate limits and abuse prevention

**Provisional for light pilot only:** login 5 attempts/15 minutes per risk key; public search 60/min client; public detail 120/min; authenticated reads 120/min user; writes 30/min; uploads 10/10 min; CSV validate 10/10 min org; reconciliation 5/10 min org. Revisit after deployment/load tests. Use 429 and `Retry-After` when known. Do not trust unvalidated `X-Forwarded-For`. Enforce concurrent processing bounds as well as request rates.

## 14. Integrations and webhooks

MVP requires PostgreSQL and private object storage. Public NGO-DARPAN, FCRA, e-Anudaan and related portals are **manual authorized source observations**, not presumed live APIs. No inbound/outbound webhooks are required. Future webhook integration needs cryptographic signature/authentication, timestamp checking, replay/idempotency protection, bounded retries, privacy review and defined event schema. P1 OCR/LLM endpoints are documented separately in `AI_API.md` and must not be silently added to P0.

## 15. Environment variables

Required according to the final approved stack: `APP_ENV`, `APP_BASE_URL`, `API_BASE_URL`, `DATABASE_URL`, `CORS_ALLOWED_ORIGINS`, `STORAGE_PROVIDER`, `STORAGE_BUCKET`, `MAX_UPLOAD_SIZE_BYTES`, `LOG_LEVEL`. For proposed local-cookie model: `SESSION_SIGNING_KEY`, `SESSION_COOKIE_NAME`, `SESSION_TTL_SECONDS`, and `CSRF_SIGNING_KEY` if signed-token design used. Provider-dependent: `STORAGE_ENDPOINT`, `STORAGE_REGION`, `STORAGE_ACCESS_KEY_ID`, `STORAGE_SECRET_ACCESS_KEY`. Post-MVP optional: `AI_PROVIDER_API_KEY`, `AI_MODEL_NAME`, mail provider variables. Never store these secrets in frontend builds, Git or logs.

## 16. Failure behavior and testing

- DB unavailable: safe 503, no write success claim.
- Storage unavailable: fail upload safely, preserve prior metadata, allow safe retry.
- Import fail: no partial finance commit; row errors and batch status retained.
- Reconciliation fail: retain prior financial records and rule-run failure status.
- Publication fail: rollback, previous snapshot remains current.
- Session failure: 401/403 as appropriate, no client trust.
- External source fail: keep last observation and timestamp; no false live verification.
- Critical mutation retry: inspect existing operation state before repeating; never blindly duplicate finance or decisions.

**Required tests:** OpenAPI schema/response contracts; exact amount strings; NGO A→B denial; unauthorized evidence; unassigned reviewer; invalid case transition; duplicate import; reconciliation reproducibility; moderator-only publication; anonymous no-draft access; safe error messages; CSRF/session/rate limiting and dependencies failing.

**Decision note:** Session design, administrator bootstrap, provider choices, rate limits (`PUBLIC_SEARCH_RATE_LIMIT_PER_MIN=60`, `PUBLIC_DETAIL_RATE_LIMIT_PER_MIN=120`, `TRUST_PROXY_HEADERS=False`) and external integration contracts remain provisional until approved (`D-06`, `D-07`, `D-12`, `D-15`). Phase 12 Controlled Disclosure endpoints (`/organizations/{org_id}/disclosures*` and `/moderation/disclosures*`) and Phase 13 JANVISHWAS Public Portal routes (`/public/ngos`, `/public/ngos/facets`, `/public/ngos/{organization_id}`) are implemented in `modules/disclosures/router.py` and `modules/janvishwas/router.py`.

---

## 17. Phase 15.7 Approved P1 & AI Governance Endpoints (`96` OpenAPI paths, 2026-12-02)

- **P1 Project Milestones (`modules/projects/router.py`):** `GET/POST /api/v1/organizations/{org_id}/projects/{project_id}/milestones`, `PATCH /api/v1/organizations/{org_id}/projects/{project_id}/milestones/{milestone_id}` (`NGO_ADMIN`/`NGO_FINANCE` write; scoped `REVIEWER` read-only).
- **P1 Authorized Reporting Exports (`modules/reporting/router.py`):** `GET /api/v1/organizations/{org_id}/grants/{grant_id}/export?format=csv|json`, `GET /api/v1/organizations/{org_id}/projects/{project_id}/export?format=csv|json`, `GET /api/v1/review/cases/{case_id}/export?format=csv|json` (exact `Decimal` strings, `sanitize_csv_cell` formula escaping, non-certification disclaimer).
- **Restricted `PLATFORM_ADMIN` AI Operations (`modules/ai_governance/router.py`):** `GET /api/v1/admin/ai-ops/overview`, `POST /api/v1/admin/ai-ops/models/{model_id}/verify`, `POST /api/v1/admin/ai-ops/models/{model_id}/rollback`, `GET /api/v1/admin/ai-ops/metrics` (`401`/`403` to all non-`PLATFORM_ADMIN` roles; zero private NGO ledger access).
- **Windows Dev Loop:** Running `python -m trustsetu.main` inside `services/api` explicitly uses `SelectorEventLoop` on Windows so `psycopg` async DB calls never hit `ProactorEventLoop` errors (`verify_api_live.py` `10/10` passed, `96` OpenAPI paths).

---

## 18. Phase 16 External Integrations, Webhooks & Notification Outbox (`modules/integrations/router.py`, 2026-12-02)

- **Platform Admin Integration Ops (`PLATFORM_ADMIN` Only; Zero Private Ledger Access):**
  - `GET /api/v1/admin/integrations/overview`, `GET /api/v1/admin/integrations/providers`, `PATCH /api/v1/admin/integrations/providers/{provider_key}` (fails closed on unapproved government providers while `D-16` Pending and blocks `synthetic_gov_sandbox` in `APP_ENV="production"`), `POST /api/v1/admin/integrations/providers/{provider_key}/health-check`, `POST /api/v1/admin/integrations/notifications/dispatch`, `GET /api/v1/admin/integrations/metrics` (bounded Prometheus metrics).
- **Signed Webhook Receiver:**
  - `POST /api/v1/admin/integrations/providers/{provider_key}/webhooks/inbound`: Validates `X-TrustSetu-Signature` (`v1=<hmac-sha256>`), `X-TrustSetu-Timestamp` (`±300s`), and unique `X-TrustSetu-Delivery-Id` replay guard without pre-reserving invalid/unauthenticated signatures.
- **Tenant-Scoped NGO & Scoped Reviewer Endpoints (`/api/v1/organizations/{org_id}/integrations/*`):**
  - `GET /providers`, `GET/POST /references`, `PATCH /references/{ref_id}/consent`, `POST /sync` (idempotent via `idempotency_key`), `GET /sync-runs`, `GET /observations` (grant-scoped filtered for Reviewers; read-only `observed_amount_inr` / `internal_amount_inr` / `variance_amount_inr` strings), `POST /observations/{observation_id}/review` (`acknowledged`, `disputed`, `reconciled`). See `../INTEGRATION_CONTRACTS.md`.

---

## 19. Phase 17 Real-World Data, Universal Ingestion & Extended Ledger Routes (2026-12-04)

- **Identity & Reviewer Scope Resolution (`modules/auth/router.py`, `modules/organizations/router.py`, `modules/review_cases/router.py`):**
  - `GET /api/v1/auth/me` resolves `organization_name`, `grant_name`, `project_name` directly on `reviewer_assignments`.
  - `GET /api/v1/organizations` & `GET /api/v1/organizations/{org_id}` authorize assigned `REVIEWER` read access cleanly; `GET /api/v1/organizations/{org_id}/profile-summary` returns funding, project, and evidence counts; `GET /api/v1/review/workload` returns live organization-scoped KPIs.
- **Data Sources & Universal Multi-Format Ingestion (`modules/ingestion/router.py`):**
  - `GET /api/v1/data-sources` & `GET /api/v1/data-sources/ogd-catalog`
  - `POST /api/v1/admin/ingestion/sync-public-source`, `GET /api/v1/admin/ingestion/batches`
  - `GET /api/v1/organizations/{org_id}/ingestion/batches`, `POST /upload` (`csv`, `xlsx`, `json`, `xml`, `pdf`), `POST /manual`, `POST /batches/{batch_id}/commit`, `POST /batches/{batch_id}/rollback`, `GET /batches/{batch_id}/errors`
- **Grants, Installments, Expenditures & Provenance Extensions:**
  - `GET/POST /api/v1/organizations/{org_id}/grants/{grant_id}/installments` + ISO multi-currency support (`international_development` with explicit `inr_conversion_rate`) and financial metrics (`sanctioned_amount`, `released_amount`, `disbursement_gap`, `budget_variance`, `unspent_balance`, `evidence_coverage_pct`).
  - `GET /api/v1/organizations/{org_id}/expenditures` extended filters (`financial_year`, `payment_method`, `currency`, `data_origin`, `sort_by`) & `GET /api/v1/organizations/{org_id}/expenditures/export?format=csv|json`.
  - `PATCH /api/v1/organizations/{org_id}/sources/{source_id}/review` (authorized reviewer disposition).
- **JANVISHWAS Public Portal (`modules/janvishwas/router.py`):**
  - `GET /api/v1/public/ngos` & `/facets` extended with `financial_year` & `funding_type`, strictly isolated to `environment_scope = 'real_world'`.
  - `GET /api/v1/public/analytics` returns aggregate state, sector, and currency-separated totals exclusively from currently published real-world disclosures.

### Public-source synchronization and ingestion previews

Admin public-source sync stages source observations for review. The operational commit service rejects real-world public-source batches with HTTP 409 and code `SOURCE_REVIEW_REQUIRED`. Earlier committed records require lineage review and an audited correction. Preview and batch responses expose normalized sample rows in `preview_rows`.

---

## 20. Pilot Step 05 Runtime Hardening & Verified OpenAPI Surface (`125` Paths / `154` Operations, 2026-12-28)

- **Windows ASGI Event Loop:** Startup scripts (`start_backend.bat`, `run_project.bat`, and `scripts/verify_backend.py`) launch Uvicorn with `--loop trustsetu.main:selector_loop_factory` so async `psycopg` connections never fail under Python 3.13 `ProactorEventLoop` (`BUG-05-01`).
- **Production Schema Concealment:** When `APP_ENV="production"`, `/api/v1/docs`, `/api/v1/redoc`, and `/api/v1/openapi.json` are disabled (`None` -> `404`), while remaining active (`200`) in `development` and `testing` (`BUG-05-04`).
- **500 Error Headers:** `global_exception_handler` attaches `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and `X-Robots-Tag` headers on unhandled internal exceptions (`BUG-05-02`).
- **Complete Route Inventory:** All `125` OpenAPI paths (`154` unique operations across `19` module tags) plus root probes `GET /health` and `GET /ready` (`156` total routes) are cataloged and verified in [API_VERIFICATION_MATRIX.md](file:///d:/Projects/TrustSetu360/docs/pilot/API_VERIFICATION_MATRIX.md) via `verify_backend.bat` (`8/8`) and `verify_backend.bat --isolated-e2e` (`21/21`).
