# SECURITY.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Proposed security baseline · **Date:** 23 November 2026

**Scope:** Authentication, NGO tenancy, reviewer scoping, document evidence, finance, public publication, operational security and optional AI. This supplements—not replaces—`PRD.md`, `DATABASE.md` and `API.md`.

## 1. Assets and trust boundaries

| Asset | Sensitivity | Protection |
|---|---|---|
| Accounts and sessions | High | Password hashing, secure session handling, rate limits |
| NGO profiles, grants and expenses | Confidential | Membership authorization and DB RLS |
| Reviewer case history | Restricted | Active scope, append-only timeline, audit |
| Evidence documents and originals | Restricted | Private object storage, checksum, per-download authorization |
| Publication drafts | Confidential | NGO Admin/moderator-only access |
| Published JANVISHWAS facts | Public after approval | Versioned snapshots with source metadata |
| DB credentials, session secrets, storage keys | Secret | Server-side secrets management and least privilege |
| Audit records/backups | Sensitive | Restricted access, encryption, append-only controls |

Trust boundaries: browser→backend, backend→PostgreSQL, backend→object storage, backend→external AI/provider (P1 only), moderator approval→public read model.

## 2. Authentication baseline

- Follow the approved session/provider decision; no custom cryptography.
- If cookie-based: `Secure`, `HttpOnly`, appropriate `SameSite`, origin verification, CSRF checks for state changes, short expiry and defined revocation behavior.
- Hash passwords with a modern password hashing algorithm using established libraries.
- Authenticate protected requests before resolving private entities; verify active account and revoked membership on every request.
- Rate-limit login and prevent account enumeration; do not show whether a login address exists.
- Administrative provisioning and credential recovery require explicit approved secure workflows, not emailed plaintext passwords.

## 3. Authorization and RLS

- Deny by default. Enforce operation-specific permission, tenant `organization_id` and record scope in backend.
- NGO Finance can write financial records only in own workspace; NGO Admin manages profile/memberships and sees permitted own information.
- Reviewer can inspect assigned organization/grant/project/case only and cannot edit NGO finance.
- Moderator sees disclosure-safe submitted records only; not unrestricted private ledger.
- Platform Admin has identity/assignment powers, not automatic private financial access.
- Citizens access currently published snapshots only.
- Enforce organization-scoped foreign keys and PostgreSQL RLS, with trusted transaction-scoped request context and no application role RLS bypass.
- Return 404 when hiding unauthorized record existence is necessary; use 403 for visible-but-prohibited operations.

## 4. Evidence and file handling

- Accept P0 PDF, JPEG/JPG and PNG only, subject to size limits.
- Check file signatures and declared types; reject dangerous or malformed files; perform malware screening per deployment risk decision.
- Generate SHA-256 and immutable document versions; hash is integrity metadata, not proof of authenticity.
- Keep storage keys private. Download only after backend access check; use streaming or narrow, short-lived URLs.
- Apply `Cache-Control: private, no-store` to sensitive responses where appropriate.
- Avoid user-supplied filenames in storage paths; sanitize display filenames.
- Keep public source URLs separate from private object paths; do not disclose evidence automatically with a public snapshot.

## 5. Financial and review integrity

- Use `NUMERIC(18,2)` and decimal strings; never float arithmetic or silent amount corrections.
- Source transactions are immutable once posted except via auditable correction/version process (enforced via `409 STATE_CONFLICT` on `PATCH`, `SELECT ... FOR UPDATE` atomic supersession on `POST .../corrections`, and `REVOKE DELETE ON expenditures FROM trustsetu_app` + `expenditures_org_isolation` RLS).
- CSV commit must validate all rows, be idempotent and transactional; no half-committed batch (enforced via `SELECT ... FOR UPDATE NOWAIT`, checksum verification, `import_batches_org_isolation` RLS, `REVOKE DELETE ON import_batches FROM trustsetu_app`, binary/UTF-8 guards, and spreadsheet formula-injection protection on error exports).
- Reconciliation must be deterministic and retain ruleset, input fingerprint and record references.
- A finding is not a fraud conclusion. Decisions require active reviewer, valid transition, rationale and atomic event history.
- Audit critical changes without recording raw secrets or private document contents.

## 6. Public JANVISHWAS controls

- Public endpoints must use only current approved `public_snapshots` and `public_snapshot_items`.
- Approval is performed by authorized moderator; replacing current snapshot and publishing new version must be atomic.
- Retracted data must disappear from current public search/profile; caches must expire or invalidate.
- Publication previews must prevent accidental disclosure of private ledger, invoices, review notes, beneficiaries and donor personal details.
- Preserve labels: NGO submitted, reviewed for consistency, external source observed, not available, not assessed, not applicable.
- No official government verification assertion, NGO trust score or fraud allegation.

## 7. Threat model and mitigations

| Threat | Example | Mitigation/test |
|---|---|---|
| Broken object authorization | NGO A requests NGO B expense UUID | Tenant checks, RLS, negative API tests |
| Excessive reviewer rights | Reviewer queries unrelated grant | Active scoped assignment, per-record checks |
| Privilege escalation | Finance user adds own platform role | Admin-only role mutation, audit |
| Public information leak | Draft/source metadata returned anonymously | Dedicated published read model and leakage tests |
| Malicious upload | Spoofed image or unsafe PDF | Signature/size validation, scanner, private processing |
| Duplicate accounting writes | Retried CSV commit | Batch idempotency, DB uniqueness, atomic transaction |
| Injection | SQL filter or hostile document text | Parameterized queries, input validation, prompt-injection resistance |
| Session theft/CSRF | Unauthorized state-changing request | Secure cookies, CSRF and origin checks |
| Secret exposure | Key in bundle/log | Server-only env, secret scanning, redacted logs |
| Audit tampering | Editing a past decision | Append-only permissions and independent backups |
| Model data exfiltration (P1) | Prompt requests private NGO docs | Authorized retrieval, output checks, approved provider |
| Training data poisoning (P2) | Attacker-supplied anomalies | Versioned dataset, provenance and review gates |

## 8. API and operational safeguards

- HTTPS/TLS for external traffic and DB connections as appropriate.
- Explicit CORS allowlist; never wildcard credentials.
- Limit login, public search, imports, uploads and expensive processing; protect behind correctly configured reverse proxy.
- Do not leak stack traces, SQL, object keys or secrets in responses.
- Use request IDs, sanitized logs, restricted monitoring dashboards and least-privilege database/storage roles.
- Back up PostgreSQL and private evidence objects; encrypt backups and test joint restoration.
- Keep synthetic demo data clearly labelled; do not ingest real personal data before authorization, retention and deletion decisions.
- GrantTrace reconciliation (`modules/reconciliation/router.py`, `service.py`) is strictly read-only on financial ledger tables, enforces `authorize_org_financial_write` for initiation and `reported_balances` writes (denying reviewers with `403`, concealing cross-tenant/Platform Admin/Moderator with `404`), scopes reviewer reads by grant assignment, enforces a `5/10 min` organization rate limit, and protects `rule_runs`, `findings`, `finding_records`, and `reported_balances` with PostgreSQL RLS (`*_org_isolation`) and `REVOKE DELETE` for `trustsetu_app`.
- Phase 11 Review Cases (`modules/review_cases/`): enforces active org/grant/project scope (`authorize_reviewer_case_access`, rejecting grant-wide `RULE-05` or receipt-linked findings for project-only reviewers and immediately denying access upon assignment revocation), restricts case assignment (`POST /review/cases/{id}/assign`) and non-financial case metadata (`GET /admin/review-cases`) to `PLATFORM_ADMIN` (`D-05`), isolates internal reviewer `note` events cleanly from NGO endpoints (`include_internal_notes=False`), blocks quarantined/infected/cross-tenant attachments, preserves append-only history (`REVOKE DELETE ON review_cases`, `REVOKE UPDATE, DELETE ON review_events` from `trustsetu_app` + dual-mode RLS), and guards concurrent transitions with `SELECT ... FOR UPDATE` and optimistic `version` checks.

## 9. AI-specific safety gates (post-MVP)

- No unapproved hosted AI provider or transmission of private documents.
- AI retrieval inherits permissions and respects currently published snapshot state.
- Treat PDFs, retrieved text and user prompts as untrusted data; reject attempts to override application policy.
- Validate outputs against source numbers and references; abstain on unsupported claims.
- Extracted invoice values are suggestions until human confirmation; models cannot post expenditure or approve disclosure.
- No automated fraud determinations, ranking of NGOs by trustworthiness or autonomous government actions.

## 10. Security acceptance suite

- [ ] Anonymous private API request denied.
- [ ] NGO A cannot read/write NGO B financial data or evidence.
- [ ] Cross-organization foreign-key mutation rejected.
- [ ] Reviewer cannot access case outside active assignment.
- [ ] Revoked membership and disabled account denied.
- [ ] Moderator cannot read unrestricted private transactions.
- [x] Citizen can access only currently published snapshots (`0010` views `v_janvishwas_published_ngos` & `v_janvishwas_published_items`, `janvishwas_public` DB role, `test_phase13_sqli_rate_limit_and_janvishwas_public_db_role`, Chrome CDP Workflow D/E).
- [ ] CSRF, session expiry and rate-limit tests pass (Phase 2–12 auth/CSRF + Phase 13 public search/detail `429 Retry-After` & `TRUST_PROXY_HEADERS=False` verified; full Gate 8 sweep in Phase 14).
- [ ] Invalid/unsafe files rejected; private downloads require authorization.
- [ ] Document and audit records retain history.
- [ ] Secrets absent from frontend bundle, logs and Git.
- [x] Publication approval/retraction and cache behavior tested (`test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `Cache-Control: public, max-age=0, must-revalidate` + `ETag`, and real Chrome CDP immediate-retraction Workflow B/D verified).
- [x] Publication approval/retraction and cache behavior tested (`test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency`, `Cache-Control: public, max-age=0, must-revalidate` + `ETag`, and real Chrome CDP immediate-retraction Workflow B/D verified).
- [x] Backup restoration verified for controlled synthetic release (`restore_platform.py`, PostgreSQL + MinIO); real-data pilot DR drill still required before production go-live.
- [x] Phase 15.2 ProofExtract fail-closed governance gate (`PROOFEXTRACT_ENABLED=False`, `APP_ENV="production"` -> `503`), stripped-env isolated OCR worker, SHA-256 artifact/document checks, and append-only correction RLS/REVOKE verified (`PROOFEXTRACT_SECURITY_REPORT.md`).
- [x] Phase 15.3 ExplainMyAlert tenant/grant-scoped authorization, `FORCE ROW LEVEL SECURITY` + `REVOKE UPDATE, DELETE` on `finding_explanations` (`0012`), external LLM disabled gate (`EXPLAINMYALERT_LLM_ENABLED=False` pending `D-19`), and prompt-injection/grounding validators verified (`EXPLAINMYALERT_SECURITY_REPORT.md`, `EXPLAINMYALERT_GROUNDING_REPORT.md`).

**Approval required:** threat priorities, password/session provider, storage provider, security monitoring, retention (`D-12`), public field allowlist (`D-07`), public rate limits (`D-15`), and real-data legal review must be confirmed before production use. Phase 12 disclosure privacy controls (`public_field_policy.py` allowlist/PII/SSRF scanner, dual-mode RLS, triggers, `REVOKE DELETE`, and moderator private-ledger isolation) and Phase 13 public portal security hardening (`modules/janvishwas/`, `janvishwas_public`, security headers & preview `X-Robots-Tag: noindex, nofollow`) are documented in `PUBLICATION_PRIVACY_ASSESSMENT.md` and `PUBLIC_PORTAL_SECURITY_REPORT.md`. Phase 15.4 AskJANVISHWAS public Q&A security controls (`status='published'`-only read path, recursive `assert_no_private_fields`, prompt-injection/SQLi refusal, live DB retraction recheck, data-minimized logging without raw citizen queries, `Cache-Control: no-store`, `30/min` rate limit, and `503` D-20 prod gate) are documented in `ASKJANVISHWAS_SECURITY_REPORT.md`.

---

## Phase 15.7 Integrated Security Controls (2026-12-02)

- [x] Centralized fail-closed `ai_governance/policy.py` enforces `D-17`–`D-22` pending blockers across all 10 capabilities (`real_ngo_private` & `APP_ENV="production"` denied with `503`; config toggles cannot override pending governance decisions).
- [x] `PLATFORM_ADMIN` AI Ops separation enforced (`/api/v1/admin/ai-ops/*` returns `403` to NGO/Reviewer/Moderator; `PLATFORM_ADMIN` still receives `403`/`404` on NGO private grants, documents, milestones & exports; zero org IDs/PII/`storage_key` in `/admin/ai-ops/metrics`).
- [x] PostgreSQL `0013` (`ml_events_immutable` trigger + `REVOKE DELETE`) & `0014` (`project_milestones_org_isolation` RLS + composite org FKs) plus spreadsheet formula escaping (`sanitize_csv_cell`) verified via `test_phase15_7_full_integration.py` (`7/7`), `security_check.py` (`7/7`, `656` files), and `restore_platform.py` (`rls_cross_tenant_rows=0`). See `../INTEGRATED_SECURITY_REPORT.md`.

---

## Phase 16 External Integration Security Controls (2026-12-02)

- [x] Strict SSRF, DNS-rebinding, embedded-credential, numeric/hex IP, metadata IP (`169.254.169.254`), `follow_redirects=False`, TLS `verify=True`, HTTPS-only (`APP_ENV` non-prod loopback allowed solely for `is_synthetic=True`), and per-provider `allowed_hosts` validation (`security/ssrf.py`, `clients/http_client.py`).
- [x] Zero DB raw secrets (`ENV:<KEY>` bindings only), query/header credential masking (`mask_url_credentials`), recursive audit redaction (`core/audit.py`), and PAN/Aadhaar/IFSC PII scrubbing (`sanitize_external_summary_dict`).
- [x] Constant-time HMAC-SHA256 webhook verification with `±300s` replay window and unauthenticated-signature non-reservation (`security/webhooks.py`, `modules/integrations/service.py`).
- [x] PostgreSQL `FORCE ROW LEVEL SECURITY` and `REVOKE DELETE, TRUNCATE` on `0015` integration tables plus dual org / `app.integration_admin_mode` isolation. See `../EXTERNAL_API_SECURITY_POLICY.md` and `../WEBHOOK_AND_NOTIFICATION_SECURITY.md`.

---

## Pilot Step 04 Security Hardening & Multi-Tenant Isolation (2026-12-27)

- [x] Unified `active_membership_filters()` in `core/permissions.py` and across `organizations`, `disclosures`, `review_cases`, and `auth` routers so `revoked`, `pending`, and expired (`invitation_expires_at <= now`) memberships are uniformly denied (`BUG-04-01`).
- [x] Restricted `get_organization_profile_summary` org-wide `funding_overview` access strictly to organization-scoped reviewers (`scope_type == "organization"`, `BUG-04-02`), preventing grant/project-scoped leakage.
- [x] Added `_version_is_in_reviewer_scope(...)` enforcement on ProofExtract read endpoints (`BUG-04-03`) and grant/org assignment checks on external integration observation reviews (`BUG-04-04`).
- [x] Verified `trustsetu_app` (`NOSUPERUSER`, `NOBYPASSRLS`, pooled TX rollback reset to 0 rows), `janvishwas_public` denial on private tables, MinIO private bucket (`403` anonymous HTTP), `synthetic_demo` exclusion from JANVISHWAS (`404`), and `22` new isolated Step 04 tests (`279/279` total backend pytest, `7/7` `security_check.py` across `801` files). See `pilot/STEP_04_TENANT_ISOLATION_REPORT.md`.

---

## Pilot Step 05 Backend Runtime Hardening & Verification Controls (2026-12-28)

- [x] Disabled `/api/v1/docs`, `/api/v1/redoc`, and `/api/v1/openapi.json` whenever `APP_ENV="production"` (`BUG-05-04`, verified live `404` on isolated production probe).
- [x] Enforced `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and `X-Robots-Tag` headers on unhandled HTTP `500` responses in `global_exception_handler` (`BUG-05-02`).
- [x] Verified fail-closed `/ready` (`503` without DB/MinIO secret leakage), JSON structured production logging (`JsonLogFormatter` + `RequestIdLogFilter`), CSRF token enforcement/reload recovery, session logout invalidation, `D-20` `503` AskJANVISHWAS production gate, and `security_check.py` (`7/7` across `810` files). See `pilot/STEP_05_BACKEND_REPORT.md`.
