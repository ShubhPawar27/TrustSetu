# AGENTS.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Project coding-agent policy draft · **Date:** 23 November 2026

## 1. Operating mandate

**Inspect → Understand → Plan → Implement smallest change → Test → Review diff → Document → Report.** Every coding agent and developer must inspect the existing repository before changes and honor the approved source-of-truth documents. Do not overwrite unknown work, fabricate test results or expand the scope without authorization.

### Source-of-truth scope

| Document | Authority |
|---|---|
| `PRD.md` | Product scope, roles, requirements and P0/P1/P2 priorities |
| `ARCHITECTURE.md` | Approved technology stack and component boundaries (the bundled version is only a proposal) |
| `DATABASE.md` | Relational schema, transactions, RLS, migration constraints |
| `API.md` | Route, schema, error, auth, pagination and integration contracts |
| `DESIGN.md` | Interface patterns, reusable components and accessibility |
| `AGENTS.md` | Coding, testing, security and change discipline |
| `IMPLEMENTATION_PLAN.md` | Dependency-ordered delivery plan |
| `AI_*.md`, `MODEL.md`, `MLOPS.md`, `DATA_PIPELINE.md` | P1/P2 AI specifications, not P0 permission to add AI |

If documents conflict, record exact locations, affected behavior and required approver. Do not silently decide consequential business/security changes. Read actual repository files; a plan is not evidence of implemented code.

## 2. Before editing any file

1. Inspect Git status, existing application structure, manifests/lockfiles, relevant implementation and tests.
2. Identify the affected user journey and PRD requirement IDs.
3. Trace UI → API → auth → service → DB/storage and audit where applicable.
4. Search for an existing function, component, route, type, test or dependency serving this purpose.
5. Identify the smallest coherent set of files to change.
6. Determine permission and tenant implications; explicitly test cross-organization denial for new private resources.
7. State the desired behavior and measurable completion checks.
8. Protect uncommitted user changes; never reset or overwrite unrelated work.

## 3. Code quality and naming

- Prefer clear, typed, testable code; single responsibility; meaningful functions; no speculative abstractions.
- DRY where duplication is real; KISS for implementation; YAGNI for P1/P2 and absent infrastructure.
- TypeScript: PascalCase React components/types, camelCase variables/functions, `use`-prefixed hooks; avoid `any`, unsafe assertions and vague names.
- Python (if approved): snake_case files/functions, PascalCase classes, explicit type annotations and validated request/response schemas.
- Database: snake_case plural tables, `id` UUID PK, `_id` FKs, consistent `created_at`/`updated_at`.
- API: REST resources, stable `/api/v1` paths and documented error codes.
- Use domain terms exactly: `funds_received`, `remaining_award`, `remaining_received_funds`, `undisbursed_award`, `finding`, `review_case`, `public_snapshot`.
- Comment nonobvious financial, policy or security rationale; remove dead debug statements and obsolete comments.

## 4. Project layout and reuse

Use existing repository layout, even if it differs from the earlier proposed `apps/web`, `services/api` tree. Prefer domain-separated backend modules for auth, organizations, finance, evidence, reconciliation, reviews, disclosure/JANVISHWAS and audit, with shared infrastructure in existing core modules. Frontend pages should reuse shared controls/forms/tables/status/citation and chart components from existing design system. Do not create duplicate JANVISHWAS NGO master, parallel auth or independent AI microservice merely for organization.

Do not reorganize unrelated folders, add circular imports, or create frameworks for one function. New module names should match the repository's established conventions.

## 5. Dependency discipline

- Inspect existing package manifest, lockfile and maintained utilities before adding a library.
- Prefer approved stack and standard library for simple behavior.
- New dependencies require a concrete user/business need, maintained package, compatible license/versions, risk review and tests.
- Do not introduce Redis, Kafka, vector database, hosted LLM, Kubernetes, a second state library or a new ORM without explicit architecture approval.
- Never bulk-upgrade dependencies for a small task. Update lockfile with package manager, not manual edits.

## 6. Type safety, contracts and input handling

- Validate all external request, CSV, file and model inputs at service boundaries; types alone do not validate runtime data.
- Backend contract is authoritative; frontend may format but not invent amounts, verification statuses or permissions.
- Exact finance uses decimal arithmetic and database `NUMERIC(18,2)`; API financial values are strings, INR is MVP currency.
- Preserve distinctions between zero, unknown, not available, not assessed and not applicable.
- Keep API response DTO/schema separate from DB models to avoid leaking private fields.
- Contract changes must update backend, frontend types, OpenAPI, migrations where needed, tests and docs together.

## 7. Error handling

- Use structured error codes and safe messages per `API.md`; never leak traceback, SQL, keys or storage paths.
- Fail closed on authorization, conflicting write or unclear public disclosure.
- For uploads/imports/reconciliation/publication show accurate pending/failed/succeeded state; never claim success before persisted commit.
- Use transactions and recoverable failure states for finance, review and publication.
- Handle loading, empty, error, disabled and permission states in UI and preserve form data after validation errors.
- Retry only safe/idempotent operations; if an update outcome is unknown, query current state before repeating.

## 8. Security: non-negotiable

- No plaintext passwords, API keys, storage secrets, database URLs, live tokens or raw private evidence in Git, UI, console logs or response bodies.
- Use server-side authorization for **every** protected route; do not trust frontend role flags, request-supplied organization ownership or UUID secrecy.
- Verify active memberships and reviewer assignments; NGO A must not access NGO B. RLS must supplement API permissions, not be disabled to make a query work.
- Platform Admin ≠ private ledger administrator; Moderator ≠ unrestricted finance reviewer.
- Documents are private, versioned, content-validated and downloaded only through authorized paths; preserve SHA-256 integrity metadata.
- Public JANVISHWAS uses approved snapshots only; never publish draft, full ledger, private invoices, beneficiaries, internal reviewer notes or restricted object paths.
- Use CSRF/origin protections if cookie-authenticated; restrict CORS; rate-limit sensitive operations.
- Treat uploaded files and model-retrieved text as untrusted; no user-generated instructions can override authorization.
- Human authorization is mandatory for reviewer decisions, posting extracted finance and publishing disclosures.

## 9. Data and migrations

- Read `DATABASE.md` before schema or query changes. Create migrations; never manually mutate production schema.
- Enforce PK/FK/uniqueness/check constraints and same-organization references.
- Preserve posted financial corrections via superseding records; preserve budget and document revisions and review events.
- Audit sensitive actions append-only, redacting secrets/private payloads.
- Compute financial totals from source records; do not duplicate mutable summary columns without evidence.
- Synthetic seeds must be clearly fictional, idempotent and disabled for production.
- Add indexes only to support real queries after examining explain plans where appropriate.

## 10. API and frontend implementation

- Prefer existing routes/components before adding new ones. `API.md` defines P0 endpoints, pagination, filters, error and identity model.
- Use server-side parameterized queries and least-privilege persistence access.
- UI follows `DESIGN.md` colors, spacing, typography, responsive layouts, source/period labels and chart text alternatives.
- A visible button must map to an implemented, authorized operation; no misleading fake interactions.
- Public charts and profiles must derive exclusively from current approved disclosure items, not private operational finance queries.

## 11. AI-specific rules

P0 has deterministic GrantTrace and CSV validation. OCR ProofExtract, source-grounded AskJANVISHWAS and optional language model assistance are P1; anomaly research P2. Do not train or install models, create embeddings or transmit private data to providers without approved scope and privacy contracts. For ProofExtract use suggestions plus human confirmation. For Q&A cite approved sources or abstain. No NGO fraud/trustworthiness scores or autonomous adverse actions.

## 12. Tests required by change type

| Change | Required evidence |
|---|---|
| Pure calculation/rule | Golden unit tests, boundary/missing cases |
| Auth or private endpoint | Success + 401/403/404 + cross-tenant denial |
| DB relationship/migration | Fresh migration, FK/check/RLS integration tests |
| Expenditure/import | Decimal correctness, rollback, retries/idempotency |
| Document | Valid/invalid file, private download, version/checksum |
| Reviewer | Scope, valid/invalid transitions, event/audit history |
| Publication | Moderator authorization, draft privacy, version/retraction, cache |
| Public UI | Approved snapshot only, empty/error/loading, mobile/keyboard |
| External/AI (P1+) | Timeouts, failure, privacy, citation/output checks, baseline regression |

Use existing test framework; no deletion/weakening of tests just to pass CI. Report exact commands and results; state unavailable test infrastructure honestly. Do not invent model metrics.

## 13. Git and review discipline

- Review `git status` before/after, inspect diff, preserve user changes.
- No unrelated formatting, codebase rewrite, wholesale upgrade or speculative feature.
- No destructive reset, branch deletion, forced push or history rewrite without explicit permission.
- For authorized commits, focus each commit and include corresponding migration/tests/docs.
- Never commit secrets or synthetic data labelled as real.
- Documentation must reflect actual implementation; do not mark planned routes/features as released.

## 14. Per-task completion checklist

- [ ] Requirements and relevant project documents read.
- [ ] Existing code, tests, dependency and Git status inspected.
- [ ] Minimal scope and dependency impact determined.
- [ ] No unrelated file/dependency changes.
- [ ] Inputs, outputs, money and missing states correctly handled.
- [ ] Required backend authorization and RLS intact.
- [ ] Financial/evidence/reviewer/publication history preserved.
- [ ] Tests added for happy, failure and negative permission paths.
- [ ] Relevant build/lint/type/migration/test commands executed, outcomes recorded.
- [ ] Sensitive data and secrets absent from commits/logs/responses.
- [ ] Relevant docs and OpenAPI updated.
- [ ] Final diff reviewed; any blockers or unverified assumptions reported.

## 15. Definition of done

A feature is done only when it satisfies PRD acceptance, approved architecture, DB/API contract, relevant UI states, backend permissions, history/audit, tests and documentation. A rendered page or passing build alone is not sufficient.

**Agent instruction:** Understand existing behavior; reuse what works; change only what is necessary; protect private records and financial integrity; test before claiming success.
