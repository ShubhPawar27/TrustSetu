# TEST_PLAN.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Proposed test plan · **Date:** 23 November 2026

## 1. Objectives

Verify that every required P0 journey is functional, financially correct, evidence-traceable, secure under multi-organization access, safe for approved public publication and recoverable from common failures. Do not claim a test passed unless executed; retain results with environment and build version. Testing requirements come from `PRD.md` acceptance criteria and the `DATABASE.md`, `API.md`, `SECURITY.md` contracts.

## 2. Test environment and fixture rules

- Use an isolated PostgreSQL test DB with migrations applied from a clean state. Do not rely solely on SQLite or mocked RLS.
- Use a private test storage bucket and synthetic PDF/PNG/JPEG inputs.
- Seed two fictional organizations with NGO Admin/Finance, a scoped reviewer, unassigned reviewer, publication moderator, platform admin and anonymous citizen.
- Include grant/project dates, receipts, budget revisions, invoices, duplicate candidates, out-of-period expense, missing evidence and a legitimate unusual high-value record.
- Assign stable synthetic UUIDs and deterministic timestamps. Mark data as fictional.
- Fail test setup on missing secrets; do not access production DB or real NGO data.
- Test against the exact approved session/auth provider; apply CSRF tests if cookie sessions are used.

## 3. Testing pyramid

| Layer | Target | When |
|---|---|---|
| Unit | Financial formulas, validators, status state machine, source labels | Every relevant change |
| DB integration | PostgreSQL constraints, transactions, RLS, migration history | DB or domain changes |
| API contract | Auth, response schemas, status/error, pagination and idempotency | All route changes |
| Frontend component | Forms, tables, error/empty/loading states, keyboard | UI changes |
| E2E journeys | NGO→Finance→Review→Publication→Public | Each vertical slice and release |
| Security negative tests | Inaccessible IDs, privilege escalation, public data leaks | All protected resources |
| Performance/reliability | Query response, imports, storage failures, backups | MVP release |
| AI evaluation | Extracted field correctness, citation and abstention, offline anomaly benchmark | Only P1/P2 approved releases |

## 4. Financial golden tests

| Test ID | Fixture | Expected result |
|---|---|---|
| FIN-01 | Award ₹12,00,000, receipts ₹10,00,000, spend ₹7,60,000 | Remaining award ₹4,40,000 |
| FIN-02 | Same fixture | Remaining received funds ₹2,40,000 |
| FIN-03 | Same fixture | Undisbursed award ₹2,00,000 |
| FIN-04 | Posted and superseded expense entries | Count only eligible posted current entries |
| FIN-05 | Allocation revision | Use current revision only; preserve prior value |
| FIN-06 | Duplicate invoice number | Generate review candidate, do not erase row |
| FIN-07 | Expense outside grant/project period | Explainable out-of-period finding |
| FIN-08 | Missing evidence under configured applicable rule | Evidence-missing finding only when required |
| FIN-09 | Valid unusual high-value expense | Do not auto-label fraud or suppress valid entry |
| FIN-10 | Same ruleset + same input fingerprint | Repeatable outputs; no duplicate logical review case |
| FIN-11 | Invalid decimal/date/currency | Structured validation failure |
| FIN-12 | Missing reported value vs actual zero | Distinct API/UX representation |

Store expected values as decimal strings, not floats. Assert rule version, input links and source metadata where relevant.

## 5. P0 product acceptance suite

| ID | Scenario | Required outcome |
|---|---|---|
| AT-01 | NGO A requests NGO B ledger | Denied; no existence/data leak |
| AT-02 | Reviewer opens case outside assignment | Denied |
| AT-03 | Unsupported evidence file | Rejected with permitted formats |
| AT-04 | CSV invalid amount | Row-specific validation error |
| AT-05 | Repeated committed import | No duplicate expenditures |
| AT-06 | Duplicate invoice | Rule-driven explainable finding |
| AT-07 | Grant balance calculation | Matches exact golden values |
| AT-08 | Reviewer requests clarification | Correct NGO can view/reply |
| AT-09 | Reviewer records final decision | Event/audit history retained |
| AT-10 | Posted expense corrected | Original remains traceable |
| AT-11 | Citizen searches published NGOs | Only current published results |
| AT-12 | Citizen attempts private download | Access denied |
| AT-13 | Draft disclosure exists | Not publicly visible |
| AT-14 | Moderator approves disclosure | New current public snapshot |
| AT-15 | Public source amount missing | “Not available”, never fabricated zero |
| AT-16 | FCRA not assessed | No unsupported compliance finding |

The PRD includes AI-specific AT-17 and AT-18 for P1; run them only when those features are approved/implemented.

## 6. Database and migration tests

- Fresh schema creation; mandatory extensions; all 23 MVP tables and approved constraints.
- Unique email (case-insensitive), active role memberships, one current allocation and one published snapshot per NGO.
- Same-organization scoped FK for expense/grant/project/evidence/source/reviewer/publication relationships.
- Invalid currency, negative ordinary spend/receipt, inverted date ranges, invalid statuses, invalid source row references.
- Append-only audit/review events and immutable document/published snapshot versions.
- Atomic rollback on partial import, budget revision, expense correction, review transition and publication approval.
- Migration upgrade with representative fixtures; safe pre-migration backup; no destructive reset.
- RLS tests executed as **ordinary application DB role**, never as privileged schema owner.

## 7. Authentication and authorization tests

| Case | Expected |
|---|---|
| Anonymous calls private API | 401 or intentionally concealed 404 |
| Bad credential | Generic 401; no account existence hint |
| Expired or disabled account | 401/403; no protected data |
| NGO Admin attempts finance-only write | Rejected unless explicitly approved |
| NGO Finance attempts role assignment | Rejected |
| NGO A passes NGO B UUID to create/read | Denied at API and DB |
| Reviewer accesses grant outside scope | Denied |
| Reviewer attempts edit finance | Denied |
| Moderator attempts direct private ledger | Denied |
| Platform admin attempts private evidence without scope | Denied |
| Revoked membership or reviewer assignment | Access revoked on next request |
| CSRF invalid/missing for cookie-based write | Rejected |
| Authentication/rate abuse | 429 with safe response |

Check that pagination totals, search responses and timing do not inadvertently reveal private records. Test frontend hiding actions but never treat it as backend proof.

## 8. Evidence/upload tests

- Valid PDF/JPEG/PNG, MIME and signature mismatch, malformed file, excessive size, empty file, malicious filename.
- Checksum calculated and preserved; version 2 does not overwrite version 1.
- Correct org and reviewer can view authorized file; citizen and other NGO cannot.
- Storage temporarily unavailable does not report successful upload.
- Missing private object produces safe unavailable response without leaking storage key.
- Evidence link exactly one target; cross-NGO target rejected.
- Source record observation date, source status and reporting period retained.

## 9. API contract tests

- All P0 routes defined in `API.md`; correct method, authentication requirement and content type.
- JSON money as decimal strings, timestamps as ISO 8601, UUID validity, null semantics.
- Error envelope with stable `error.code`, safe `message`, `request_id`.
- Page 1 default size 20; page_size max 100; stable tie ordering; whitelisted filters/sorts only.
- Request retry behavior: import idempotency, reconciliation same fingerprint, correction concurrency and disclosure stale update (409/412).
- No password hash, API secret, private storage key, raw case note or internal-only field in public response.

## 10. Review workflow state tests

- One case per finding.
- Valid transitions: new→under_review→clarification_requested→response_received→reviewed outcome; additional transitions only if approved state machine.
- Missing clarification message or final rationale rejected.
- NGO response may only attach its authorized document version.
- Stale/duplicate decision returns conflict and does not append double final event.
- Review history retains actor, prior/new state, timestamp and source evidence.
- Case status/event and audit must commit atomically.

## 11. Publication and JANVISHWAS tests

- Draft/submitted/returned data is private; published only after authorized approval.
- Approved items carry source label, status, observation date and reporting period.
- Monetary public charts use same approved amounts as published snapshot records.
- No invoice, beneficiary information, private donor detail, reviewer note, source private key or full ledger in public payload.
- Replace current publication atomically; one published snapshot per NGO; earlier snapshot preserved.
- Retraction removes active visibility; cache expires/invalidates; history still authorized.
- Name/state/district/sector filters and pagination work on current published snapshot data only.
- Public profiles use neutral “Not available”/“Not assessed”, no trust/fraud scores.

## 12. Frontend/accessibility tests

- All P0 screens have loading, empty, error, validation and success states.
- Keyboard navigation, visible focus, label/error associations and dialog focus management.
- Mobile stacking, horizontal table overflow where necessary, usable navigation.
- Charts have labels, exact INR terminology, reporting date/source and equivalent text/table representation.
- Disabled/hidden actions align with backend role but never bypass authorization.
- Use `DESIGN.md` contrast and no color-only statuses.

## 13. Reliability, performance and recovery

- **Provisional PRD goal:** p95 ordinary read APIs below 500ms under documented light load; measure and report real results, do not claim a pass without measurement.
- Test CSV validation failure, DB unavailable, storage unavailable, interrupted upload, reconciliation failed status, publication transaction rollback, repeated actions and bounded retry.
- Verify backup restoration of PostgreSQL **and** private evidence objects; check FK links, financial totals, roles, cases and published snapshots after restore.
- Test log redaction, no secrets in error responses and correlation IDs for failures.

## 14. P1/P2 AI tests (deferred)

Use `MODEL.md`, `DATA_PIPELINE.md`, `AI_API.md` and `MLOPS.md`: OCR extraction with manual correction, exact template explanation, approved public Q&A citation correctness and abstention, cross-org retrieval rejection, prompt injection, provider timeout, model version integrity and offline anomaly false-positive burden. Never report invented accuracy scores or deploy without an approved dataset/validation gate.

## 15. Release gate and evidence format

For each executed suite capture: Git revision, environment, database migration revision, fixture version, command, date, pass/fail count, known failures, responsible reviewer. Record **not run** rather than pretending success.

**MVP release requires:** all AT-01–AT-16, financial golden tests, negative security and RLS tests, document privacy, import and publication rollback, accessible public journey, fresh startup, OpenAPI match and backup restore verification. No real pilot until privacy/retention/hosting approval.
