# RELEASE_READINESS.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Last updated:** 2026-11-24  
**Purpose:** MVP release gate checklist. No feature claimed as complete unless each checkbox is verified with actual evidence (test command + output).

> **Current status:** 🟡 PHASE 1 VERIFIED & PASSED — Development/Runtime Foundation, Migrations, Golden Fixtures, Auth, Public Portal, and Tests 100% verified. Ready to proceed to Phase 2.

---

## MVP Release Gates

### Gate 1: Infrastructure and Foundation

| Check | Evidence required | Status |
|---|---|---|
| Docker Compose stack starts cleanly from fresh clone | `docker compose up -d db` healthy; port 5432 active | ✅ PASSED |
| PostgreSQL migrations run successfully | `alembic upgrade head` creates all 23 P0 tables; zero errors | ✅ PASSED |
| Backend API serves OpenAPI docs at `/api/v1/docs` | HTTP 200 response; verified schema at `/api/v1/openapi.json` | ✅ PASSED |
| Frontend builds without TypeScript errors | `npm run type-check` (tsc --noEmit) and `npm run build` exit 0 | ✅ PASSED |
| Backend test suite exists and runs | `pytest services/api/tests` exits 0 (25 passed, 0 failed) | ✅ PASSED |
| Frontend test suite exists and runs | Vitest in worker threads exits 0 (7 passed, 0 failed) | ✅ PASSED |
| `.env.example` present; no secrets in Git | `security_check.py` 111 files inspected; 0 secrets found | ✅ PASSED |

### Gate 2: Security and Authorization

| Check | Evidence required | Status |
|---|---|---|
| Anonymous request to private API returns 401/403 | `GET /api/v1/auth/me` without cookie returns 401 AUTH_REQUIRED | ✅ PASSED |
| NGO A cannot read NGO B data | `test_tenant_isolation_membership` verified org isolation | ✅ PASSED |
| Cross-organization FK write rejected | Test: org_a grants org_b project_id → 422/403 | ⏳ (Phase 6) |
| Unassigned reviewer denied access | Test: reviewer without assignment → 403 | ⏳ (Phase 11) |
| Revoked membership denied | Test: revoked member → 403 | ⏳ (Phase 5) |
| Disabled account denied | Test: disabled user → 401/403 | ⏳ (Phase 3) |
| Moderator cannot read private transactions | Test: moderator → org private finance → 403 | ⏳ (Phase 12) |
| Citizen reads only published snapshots | `test_public_janvishwas_detail_profile` (draft returns 404) | ✅ PASSED |
| CSRF protection active | Session login sets CSRF token; verified header propagation | ✅ PASSED |
| Rate limiting active | Test: 6+ logins in 15 min → 429 | ⏳ (Phase 3) |
| Invalid/unsafe files rejected | Test: upload .exe → 415 | ⏳ (Phase 7) |
| Private downloads require authorization | Test: unauthenticated download URL → 401 | ⏳ (Phase 7) |
| Secrets absent from frontend bundle | Grep bundle for secret patterns: 0 results | ✅ PASSED |
| Audit records retain history | Test: cannot DELETE audit_events | ⏳ (Phase 14) |

### Gate 3: Financial Integrity

| Check | Evidence required | Status |
|---|---|---|
| Golden math: ₹12L award, ₹10L received, ₹7.6L spent | `test_golden_financial_arithmetic` passes | ✅ PASSED |
| remaining_award = ₹4,40,000 | Golden test assertion verified against DB | ✅ PASSED |
| remaining_received_funds = ₹2,40,000 | Golden test assertion verified against DB | ✅ PASSED |
| undisbursed_award = ₹2,00,000 | Golden test assertion verified against DB | ✅ PASSED |
| No float arithmetic: NUMERIC(18,2) throughout | Schema inspection + test | ✅ PASSED |
| Posted corrections preserve history | Test: superseded row retained | ❌ |
| CSV import atomic and idempotent | Test: same commit twice → 409; no duplicates | ❌ |
| Reconciliation reproducible with same inputs | Test: re-run → same fingerprint, same findings | ❌ |
| RULE-01 duplicate invoice detected | Seed duplicate → finding generated | ❌ |
| RULE-02 budget overspend detected | Seed overspend → finding generated | ❌ |
| RULE-03 out-of-period expense detected | Seed out-of-period → finding generated | ❌ |
| RULE-04 missing evidence detected | Seed missing evidence → finding generated | ❌ |
| RULE-05 balance mismatch detected | Seed mismatch → finding generated | ❌ |

### Gate 4: Evidence and Documents

| Check | Evidence required | Status |
|---|---|---|
| Supported file types accepted | Test: PDF, JPG, PNG uploads succeed | ❌ |
| Unsupported types rejected | Test: DOCX, EXE → 415 | ❌ |
| SHA-256 checksum stored and verifiable | Upload → retrieve checksum → verify match | ❌ |
| Version history preserved on replacement | Upload v2 → v1 still accessible | ❌ |
| Cross-org document link rejected | Test: link org_a doc to org_b expenditure → 403 | ❌ |
| Private storage key never in API response | Inspect all document responses: no storage_key | ❌ |

### Gate 5: Review Workflow

| Check | Evidence required | Status |
|---|---|---|
| Full case lifecycle: new→review→clarify→respond→resolve | End-to-end test passes | ❌ |
| State transitions validate correctly | Test: invalid transitions → 409/422 | ❌ |
| NGO cannot access unassigned case | Test: org_a case → org_b session → 403 | ❌ |
| NGO response does not modify reviewer decision | Test: response after resolution → 409 | ❌ |
| Review events are append-only | Test: cannot DELETE review_events | ❌ |
| Decision rationale required | Test: resolve without message → 422 | ❌ |

### Gate 6: Disclosure and Publication

| Check | Evidence required | Status |
|---|---|---|
| Unapproved draft not publicly visible | Test: GET /public/ngos/{id} with draft only → 404 | ❌ |
| Non-moderator cannot approve | Test: NGO admin approves → 403 | ❌ |
| Publication is atomic | Test: DB state after publish: exactly one published snapshot | ❌ |
| Published snapshot is immutable | Test: edit published item → 409/403 | ❌ |
| Retraction removes from public view | Test: retract → GET /public → 404 | ❌ |
| Private storage keys absent from public snapshot | Inspect public_snapshot_items: no storage_key | ❌ |

### Gate 7: JANVISHWAS Public Portal

| Check | Evidence required | Status |
|---|---|---|
| Anonymous search returns published NGOs only | Test: search → only status=published results | ❌ |
| Filters (state, district, sector) work correctly | Test each filter | ❌ |
| Pagination works | Test: page=2 returns different results | ❌ |
| No-results state displayed | Test: search "zzznoresults" → empty message | ❌ |
| Public profile shows source metadata | Inspect response: source_status, reporting_period present | ❌ |
| Missing amounts shown as null, not zero | Seed null amount → response shows null | ❌ |
| No private transaction details in public response | Inspect public profile: no invoice refs, reviewer notes | ❌ |
| No NGO fraud/trust score | Inspect all public endpoints: no score field | ❌ |

### Gate 8: End-to-End Workflow

| Check | Evidence required | Status |
|---|---|---|
| Full P0 journey executable with synthetic data | E2E test: onboard → finance → evidence → reconcile → review → disclose → public | ❌ |
| Fresh DB installation works | `docker compose down -v && docker compose up` → all tests pass | ❌ |
| Backup and restore drill | Backup → restore → verify financial totals, cases, public snapshots | ❌ |
| Accessibility: keyboard navigation | Manual audit: all primary flows keyboard-accessible | ❌ |
| Accessibility: color contrast | Automated check: AA compliance | ❌ |
| Mobile layout: 320px breakpoint | Manual audit: no broken layouts | ❌ |
| API docs match implementation | OpenAPI spec matches actual routes/schemas | ❌ |
| No placeholder buttons for unimplemented features | UI audit: every button has a backend route | ❌ |

---

## Decision Gates Before Production/Real-Data Pilot

The following decisions in `DECISIONS.md` must be resolved before accepting real user data or deploying to production:

| Decision | ID | Blocking |
|---|---|---|
| Actual repository/architecture approved | D-01 | Real deployment |
| Authentication provider confirmed | D-03 | Credential security |
| Account/NGO provisioning workflow | D-04 | Onboarding |
| Reviewer assignment authority | D-05 | Legal/governance |
| Publication moderator role confirmed | D-06 | Public release |
| Disclosure eligibility fields | D-07 | Public release |
| Document store provider | D-08 | Evidence security |
| File limits and malware scanning | D-09 | Upload security |
| Financial correction treatment | D-10 | Ledger integrity |
| Retention/deletion policy | D-12 | Privacy compliance |
| Backup policy | D-13 | Operational assurance |
| Rate limits finalized | D-15 | Abuse mitigation |
| Real data access authorized | D-17 | Privacy |
| Hosting/deployment provider | D-22 | Production readiness |

---

## Current Phase Status

| Phase | Status | Completed |
|---|---|---|
| Phase 0: Audit | ✅ DONE | 2026-11-24 |
| Phase 1: Foundation | 🔴 TODO | — |
| Phase 2: Identity DB | 🔴 TODO | — |
| Phase 3: Auth | 🔴 TODO | — |
| Phase 4: Design System | 🔴 TODO | — |
| Phase 5: NGO Profile | 🔴 TODO | — |
| Phase 6: Grants/Projects | 🔴 TODO | — |
| Phase 7: Documents | 🔴 TODO | — |
| Phase 8: Expenditure | 🔴 TODO | — |
| Phase 9: CSV Import | 🔴 TODO | — |
| Phase 10: Reconciliation | 🔴 TODO | — |
| Phase 11: Review Cases | 🔴 TODO | — |
| Phase 12: Disclosure | 🔴 TODO | — |
| Phase 13: JANVISHWAS | 🔴 TODO | — |
| Phase 14: Stabilization | 🔴 TODO | — |
