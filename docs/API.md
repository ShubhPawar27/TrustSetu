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
| 429 | `RATE_LIMIT_EXCEEDED` | Rate limiter |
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
| GET/POST | `/organizations/{organization_id}/projects` | List/create projects |
| GET/PATCH | `/organizations/{organization_id}/projects/{project_id}` | Read/edit project |
| GET/POST | `/organizations/{organization_id}/grants` | List/create grants |
| GET/PATCH | `/organizations/{organization_id}/grants/{grant_id}` | Read/edit grant and financial summary |
| GET/POST | `/organizations/{organization_id}/grants/{grant_id}/receipts` | List/add funding received |
| GET/POST | `/organizations/{organization_id}/grants/{grant_id}/allocations` | List current/create allocations |
| GET | `/organizations/{organization_id}/allocations/{allocation_id}/history` | Version chain |
| POST | `/organizations/{organization_id}/allocations/{allocation_id}/revisions` | Versioned new allocation |

**Write permissions:** NGO Finance. **Read:** own NGO authorized roles or explicitly assigned reviewer scope. Admin role can view without necessarily writing finance.

**Project fields:** name, sector, optional description, start_date, optional end_date; end≥start.

**Grant fields:** grant_name, funding_source, optional description, `award_amount` decimal string, `currency='INR'`, start_date, optional end_date. Award≥0.

**Receipt fields:** amount decimal string >0, received_date, optional reference_number/description. Receipt belongs to given grant/org; do not treat grant award as money received.

**Allocation fields:** project_id, category, allocated_amount decimal string ≥0. The revisions action creates a new row, supersedes current revision and records audit in one transaction; no silent overwrite.

**Grant detail calculated outputs:** award_amount, funds_received, recognized_expenditure, remaining_award, remaining_received_funds, undisbursed_award, currency, period. All decimal strings; null where unknown rather than fabricated zero.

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
| POST | `/organizations/{organization_id}/imports` | Private multipart CSV upload; return batch ID |
| GET | `/organizations/{organization_id}/imports` | Import list |
| GET | `/organizations/{organization_id}/imports/{import_id}` | Status, counts and row errors |
| POST | `/organizations/{organization_id}/imports/{import_id}/validate` | Validate source rows |
| POST | `/organizations/{organization_id}/imports/{import_id}/commit` | Commit validated rows once |

**Upload:** CSV file + idempotency key. Persist private source object, checksum, filename, uploaded_by and batch status. Supported statuses: `uploaded`,`validating`,`validated`,`committed`,`failed`.

**Validation:** required columns, dates, decimal >0, INR, scoped grant/project references, row identifiers and duplicates. Return row-specific errors; invalid batch cannot commit. Commit requires validated status; create all expense rows, mark batch committed and audit within one transaction; retries return existing completed outcome or 409 for conflicting intent. Source row and batch links are retained. If validation is async, respond 202 and use batch GET to poll; do not add a job service unnecessarily.

## 7. Documents, evidence and provenance

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/organizations/{organization_id}/documents` | List/upload private documents |
| GET | `/organizations/{organization_id}/documents/{document_id}` | Metadata |
| GET/POST | `/organizations/{organization_id}/documents/{document_id}/versions` | History / upload replacement |
| GET | `/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/download` | Authorized file retrieval |
| POST | `/organizations/{organization_id}/evidence-links` | Link version to exactly one record |
| GET/POST | `/organizations/{organization_id}/sources` | List/create source observation |
| GET | `/organizations/{organization_id}/sources/{source_id}` | Source detail |

**Upload:** PDF/JPG/JPEG/PNG multipart; title, document_type, file. Validate size, signature and content safety. Respond document/version IDs, size, MIME, checksum and upload time; do not return private `storage_key`.

**Download:** authorize organization and record scope before streaming or providing short-lived narrowly scoped URL; never reveal permanent object paths or credentials. Version replacement preserves originals. Evidence link request accepts document_version_id and exactly one of grant_id, funding_receipt_id, project_id, expenditure_id, review_case_id; all same org. Sources include source_type, source_name, URL or document reference, observed_at, reporting period, source_status; a portal observation is not official certification.

## 8. Deterministic reconciliation and findings

| Method | Path | Purpose |
|---|---|---|
| POST | `/organizations/{organization_id}/grants/{grant_id}/reconciliations` | Evaluate scoped grant |
| GET | `/organizations/{organization_id}/grants/{grant_id}/reconciliations` | Run history |
| GET | `/organizations/{organization_id}/reconciliations/{run_id}` | Run status, totals, ruleset/input fingerprint |
| GET | `/organizations/{organization_id}/reconciliations/{run_id}/findings` | Findings for run |
| GET | `/organizations/{organization_id}/findings/{finding_id}` | Rule, values, calculations, supporting record refs |

Run contains grant, ruleset version, deterministic input fingerprint, status, timestamps and findings count. Support 202 when processing and 200 for completed equivalent run. Rule codes RULE-01 duplicate invoice, RULE-02 budget overspend, RULE-03 out-of-period, RULE-04 missing required evidence, RULE-05 balance mismatch, RULE-06 invalid values (may be caught at input). Do not generate fraud/compliance conclusions. Failure leaves finance intact and status failed; no completed partial output.

## 9. Review and clarification

| Method | Path | Purpose |
|---|---|---|
| GET | `/review/cases` | Assigned queue, filters |
| GET | `/review/cases/{case_id}` | Authorized finding/evidence/detail |
| POST | `/review/cases/{case_id}/actions` | start_review/request_clarification/resolve/mark_unsubstantiated/escalate |
| GET | `/review/cases/{case_id}/events` | Case timeline |
| GET | `/organizations/{organization_id}/review-cases` | NGO-visible cases |
| GET | `/organizations/{organization_id}/review-cases/{case_id}` | Own case detail |
| POST | `/organizations/{organization_id}/review-cases/{case_id}/responses` | NGO clarification with optional document_version_id |

Reviewer action accepts `action`, `message` where required, optional evidence ID. Require active reviewer scope and valid state transition; rationale mandatory for decisions. Case state update, event history and audit must be atomic. NGO response is permitted only for its own clarification-requested case. Historical reviewer decisions remain immutable.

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
| GET | `/public/ngos` | Anonymous search/filter current published NGO profiles |
| GET | `/public/ngos/{organization_id}` | Full current approved profile with funding, spending, project and source sections |

`GET /public/ngos` query: search, state, district, sector, page, page_size. Results include canonical organization ID, approved name, location, sector, short description and publication timestamp. Detail includes `organization`, `publication`, `reporting_period`, `funding`, `expenditure`, `projects`, `transparency_indicators`, `sources`, from current published snapshot only. No draft, private ledger, reviewer case, private contact or object-storage key. Material public values have source/status/period; missing is not zero. Charts use same approved facts as the API.

## 12. Platform administration and audit

| Method | Path | Permission |
|---|---|---|
| GET/POST | `/admin/users` | Platform Admin; list/provision controlled accounts |
| GET | `/admin/users/{user_id}` | Platform Admin; safe user profile |
| PATCH | `/admin/users/{user_id}/status` | Platform Admin; active/disabled |
| POST | `/admin/users/{user_id}/platform-roles` | Platform Admin; assign |
| DELETE | `/admin/users/{user_id}/platform-roles/{assignment_id}` | Platform Admin; revoke |
| GET/POST | `/admin/reviewer-assignments` | Platform Admin; list/assign scoped reviewers |
| DELETE | `/admin/reviewer-assignments/{assignment_id}` | Platform Admin; revoke |
| GET | `/organizations/{organization_id}/audit-events` | Explicitly authorized scoped auditor |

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

**Decision note:** Session design, administrator bootstrap, provider choices, rate limits and external integration contracts remain proposed until approved.
