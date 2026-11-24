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
- Source transactions are immutable once posted except via auditable correction/version process.
- CSV commit must validate all rows, be idempotent and transactional; no half-committed batch.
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
- [ ] Citizen can access only currently published snapshots.
- [ ] CSRF, session expiry and rate-limit tests pass.
- [ ] Invalid/unsafe files rejected; private downloads require authorization.
- [ ] Document and audit records retain history.
- [ ] Secrets absent from frontend bundle, logs and Git.
- [ ] Publication approval/retraction and cache behavior tested.
- [ ] Backup restoration verified before real-data pilot.

**Approval required:** threat priorities, password/session provider, storage provider, security monitoring, retention and real-data legal review must be confirmed before production use.
