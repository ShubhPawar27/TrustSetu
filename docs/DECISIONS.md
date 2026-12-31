# DECISIONS.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Decision register, not approval · **Date:** 23 November 2026

This is the single working register for unresolved decisions identified in `PRD.md`, earlier database/API/AI proposals and project planning. A proposed default is not equivalent to a Product Owner approval. When an item is approved, update the relevant source-of-truth document and record the approver/date here.

## 1. Approved scope boundaries

| ID | Decision | Status | Authority |
|---|---|---|---|
| S-01 | TrustSetu360 is core product; integrate JANVISHWAS (NITI-SETU Module 2) only | Confirmed by user | PRD |
| S-02 | No NYAYASETU or statutory legal feature | Confirmed by user | PRD |
| S-03 | P0 financial calculations/rules are deterministic, not ML | Required by PRD | PRD |
| S-04 | No NGO fraud/trustworthiness score | Required by PRD | PRD |
| S-05 | JANVISHWAS publishes approved, source-backed snapshots only | Required by PRD | PRD |
| S-06 | No government API is required for MVP | Required by PRD | PRD |
| S-07 | AI features belong to P1/P2, never block P0 | Required by PRD | PRD |

## 2. Decisions requiring approval

| ID | Topic | Proposed default | Implication | Status |
|---|---|---|---|---|
| D-01 | Actual repository/architecture | Inspect repository; approve modular monolith | Code layout, hosting, stack | Pending |
| D-02 | React/FastAPI/PostgreSQL | Use PRD-recommended stack if repository permits | Dependencies and migrations | Pending |
| D-03 | Authentication provider | Cookie session or approved managed identity | DB fields, session revocation, CSRF | Pending |
| D-04 | Account/NGO provisioning | Platform admin provisions first NGO admin | Onboarding API/ownership | Pending |
| D-05 | Reviewer assignment authority *(legacy `PRD §25 D-05` Donor module release tracked as `PRD-D-05` below)* | Explicit authorized admin; scopes org/grant/project | Data access/legal authority | Pending |
| D-06 | Publication moderator | Dedicated platform role | Public release governance | Pending |
| D-07 | Disclosure eligibility | Aggregate funding/projects only, per-field source labels | Private/public separation | Pending |
| D-08 | Document store/provider | Private object storage | Cost, upload/download security | Pending |
| D-09 | File limits/malware scanning | Select after infrastructure review | Upload contract and operations | Pending |
| D-10 | Financial treatment of posted corrections | Immutable originals, superseding entries | Ledger integrity and reconciliation | Pending |
| D-11 | Amount/currency | INR, NUMERIC(18,2), decimal JSON string | Single-currency MVP | Pending |
| D-12 | Retention/deletion policy | No real personal data before policy approved | Privacy/compliance | Pending |
| D-13 | Backup policy | Daily pilot backup, restore exercise | Operational assurance | Pending |
| D-14 | RPO/RTO | Provisional 24h / 4h for controlled pilot | Hosting requirements | Pending |
| D-15 | Rate limits | API.md provisional settings | Abuse mitigation | Pending |
| D-16 | Localization *(legacy `PRD §25 D-16` External integrations tracked as `PRD-D-16` below)* | English MVP | Content/typography | Pending |
| PRD-D-05 | Donor/CSR module release (`US-16`, alias of legacy `PRD §25 D-05`) | Deferred until owner approval | Separate from `D-05` Reviewer authority | Pending |
| PRD-D-16 | External government/API integrations (alias of legacy `PRD §25 D-16`) | Open public feeds + manual CSV/XLSX; no live gov API in MVP | Separate from `D-16` Localization | Pending |
| D-17 | Real data access | Synthetic first; consented lawful pilot later | Dataset/privacy gates | Pending |
| D-18 | P1 OCR/provider | Native PDF parser; optional pretrained OCR | Compute/privacy/inference | Pending |
| D-19 | P1 LLM provider | No hosted provider until security/cost review | External processing | Pending |
| D-20 | Public Q&A | Structured published-snapshot retrieval before LLM | Truthfulness/security | Pending |
| D-21 | P2 anomaly experiments | Robust-statistical baseline before Isolation Forest; Phase 15.5 synthetic benchmark `exp_15_5_001` verified offline (`ml/`); real-data & production remain blocked | Evaluation validity | Pending |
| D-22 | Hosting/deployment | Docker Compose local; selected approved pilot host | TLS, networking, backup | Pending |

## 2A. Phase 6 Financial Domain Decisions & Pending Policies

| ID | Topic | Choice / Current Behavior | Rationale & Affected Documents | Status |
|---|---|---|---|---|
| D-P6-01 | Funding receipt duplicate protection | Optional per-grant `idempotency_key` unique index (`funding_receipts_org_grant_idem_uq`) rather than globally unique `reference_number` | Honors `DATABASE.md` §2.8; prevents double-submission retries while permitting legitimate multi-tranche bank references unless business policy mandates ref uniqueness. | Recorded (2026-11-25) |
| D-P6-02 | Budget allocation vs. award ceiling cap | Enforce `allocated_amount >= 0` per line item and surface `unallocated_award` (`award_amount - total_allocated`) in summary, without hard-blocking allocations above `award_amount` | Honors prompt rule not to invent unapproved budget restriction policies; supports multi-year or supplemental amendments while maintaining transparent totals. | Pending PO policy confirmation |
| D-P6-03 | Phase 6 write authority (`NGO_ADMIN` vs `NGO_FINANCE`) | Both `NGO_ADMIN` and `NGO_FINANCE` can create/edit Phase 6 projects, grants, receipts, and allocations; `REVIEWER`, `PLATFORM_ADMIN`, and `PUBLICATION_MODERATOR` cannot mutate private finances. | Reconciles `ROLE_PERMISSION_MATRIX.md` (`NGO_ADMIN` manages projects/grants) and E2E admin workflow with strict isolation from `PLATFORM_ADMIN` and `REVIEWER`. Phase 8 expenditure posting remains scoped per `ROLE_PERMISSION_MATRIX.md`. | Recorded (2026-11-25) |

## 2B. Phase 7 Document Storage & Screening Implementation Decisions

| ID | Topic | Choice / Current Behavior | Rationale & Affected Documents | Status |
|---|---|---|---|---|
| D-08 (Dev Default) | Private object storage adapter | S3-compatible `PrivateObjectStorage` (`core/object_storage.py`) using `cgr.dev/chainguard/minio:latest` locally (`http://localhost:9000`, private bucket `private-evidence`) and AWS S3 with `ServerSideEncryption='AES256'` when `STORAGE_PROVIDER=s3`; server-streamed authorized retrieval (`disposition=attachment\|inline`) without exposing `storage_key`. | Satisfies `SECURITY.md` §4 & `API.md` §7; avoids upstream `minio/minio` Docker Hub deprecation while keeping S3 compatibility. Managed production bucket/KMS details remain subject to PO/Ops sign-off. | Recorded (2026-11-25) |
| D-09 (Dev Default) | File limits and malware scan policy | `MAX_UPLOAD_SIZE_BYTES=10485760` (10 MB), P0 formats PDF/JPG/JPEG/PNG verified by magic bytes + `pypdf` (rejects `/JavaScript`/`/JS`/`/Launch`/`/RichMedia`) + `Pillow`. `MALWARE_SCAN_POLICY=disabled` in local dev marks versions `scan_status='not_scanned'` (explicitly badged in UI); `clamav_required` executes ClamAV `INSTREAM` TCP scan and fails closed (`503`/`403`) on unavailability or infection. | Prevents deceptive "clean" claims when ClamAV is absent locally while supporting fail-closed enforcement in staging/production. | Recorded (2026-11-25) |

## 3. Recorded document gaps

- The original `ARCHITECTURE.md` was not available in the uploaded project context. The file packaged here is an **explicitly proposed draft**.
- `DESIGN.md`, `DATABASE.md`, `API.md`, `AGENTS.md` and `IMPLEMENTATION_PLAN.md` were previously drafted conversationally and materialized into new Markdown files for this package; verify these against the repository before implementation.
- The source `FEATURE.md` is copied from the available prior project-kit `feature.md`, a supporting project document, not an override of `PRD.md`.
- The six AI files are pre-existing planning drafts and do not represent trained, tested or deployed models.

## 4. Decision record template

For each final decision, record: **ID, choice, rationale, alternatives considered, impact, approver, approval date, affected documents, migration/backward-compatibility notes**.

A decision that affects privacy, legal authority, public disclosure, financial semantics, external processing or security cannot be silently finalized by a coding agent.

### Recorded Phase 8 Decision

- **ID:** `D-P8-01`
- **Choice:** Allow discarding unposted `draft` expenditures via `PATCH /api/v1/organizations/{org_id}/expenditures/{expenditure_id}` with `{"status": "void"}` (while retaining the `void` row in PostgreSQL for auditability and disallowing physical `DELETE`), enforce `409 STATE_CONFLICT` on any `PATCH` against `posted`, `superseded`, or `void` records, and route all post-posting adjustments exclusively through `POST /expenditures/{expenditure_id}/corrections` with mandatory `correction_reason` and optional `carry_forward_evidence`.
- **Rationale:** Prevents accidental draft junk from polluting recognized expenditure totals while keeping all posted financial history and physical rows non-destructible (`REVOKE DELETE ON expenditures FROM trustsetu_app`).
- **Alternatives considered:** Hard-deleting drafts (violates append-only/audit expectations and `REVOKE DELETE`) or allowing direct `PATCH` on posted expenditures (violates `SECURITY.md` §5 and `PRD.md` historical correction requirements).
- **Impact:** Enforced in `services/api/src/trustsetu/modules/accounting/router.py`, `services/api/alembic/versions/0005_phase8_expenditures.py`, and `apps/web/src/pages/ngo/ExpenditureDetailPage.tsx`.
- **Approver & Date:** Phase 8 engineering implementation record (2026-11-25); subject to Product Owner sign-off alongside D-10/D-11 before production pilot.

### Recorded Phase 9 Decisions

- **ID:** `D-P9-01`
- **Choice:** Committed CSV expenditure import batches (`POST /api/v1/organizations/{org_id}/imports/{import_id}/commit`) insert all validated rows with `status = 'posted'` (subject to immutable post-commit adjustments exclusively via `POST /expenditures/{id}/corrections` per `D-P8-01`).
- **Rationale:** Aligns directly with the Phase 9 Golden verification scenario (`₹7,60,000` + `₹50,000` CSV batch = `₹8,10,000` recognized spend upon commit) and ensures users explicitly review and confirm in Step 4 before posting.
- **Alternatives considered:** Inserting imported rows as `draft` (would require users to manually click Post row-by-row for up to 2,000 imported transactions).
- **Impact:** Implemented in `services/api/src/trustsetu/modules/accounting/imports_router.py` and surfaced explicitly in `apps/web/src/pages/ngo/ImportsPage.tsx`.
- **Approver & Date:** Phase 9 engineering implementation record (2026-11-25); subject to Product Owner sign-off before production pilot.

- **ID:** `D-P9-02`
- **Choice:** Set default CSV import bounds to `MAX_CSV_IMPORT_SIZE_BYTES = 5,242,880` (5 MB), `MAX_CSV_IMPORT_ROWS = 2,000`, `MAX_CSV_FIELD_LENGTH = 2,000`, and `MAX_CSV_VALIDATION_ERRORS_STORED = 500`, enforce `10 uploads / 10 min` and `10 validations / 10 min` per organization, and reject new uploads/commits whose SHA-256 checksum matches an already-`committed` batch in the same organization (`409 DUPLICATE_RESOURCE`) while permitting idempotent retry of the same `idempotency_key` (`200`).
- **Rationale:** Prevents accidental duplicate bulk postings across separate upload sessions while allowing safe network retry and keeping malformed error JSONB payloads bounded.
- **Alternatives considered:** Allowing identical SHA-256 files under different idempotency keys (risks accidental double-import of the same spreadsheet).
- **Impact:** Implemented in `core/config.py`, `core/file_validation.py`, and `modules/accounting/imports_router.py`.
- **Approver & Date:** Phase 9 engineering implementation record (2026-11-25); subject to Product Owner / Ops sign-off alongside `D-09` & `D-15`.

### Recorded Phase 10 Decisions

- **ID:** `D-P10-01`
- **Choice:** Add minimal `reported_balances` table (`0007_phase10_granttrace.py`, `models/finance.py`) and scoped `GET/POST /organizations/{org_id}/grants/{grant_id}/reported-balances` endpoints to store NGO-submitted period balances (`remaining_award`, `remaining_received_funds`, `recognized_expenditure`, `funds_received`, `undisbursed_award`) for `RULE-05` exact Decimal comparison, skipping `RULE-05` cleanly when no `reported_balances` rows exist.
- **Rationale:** Satisfies `PRD.md` `RULE-05` without fabricating external reported values or conflating `remaining_received_funds` with external bank cash balances.
- **Alternatives considered:** Inferring reported balances from `public_snapshot_items` (conflates approved public snapshots with operational reconciliation checks).
- **Impact:** Implemented in `0007_phase10_granttrace.py`, `models/finance.py`, `modules/reconciliation/rules/rule05_balance_mismatch.py`, and `modules/reconciliation/router.py`.
- **Approver & Date:** Phase 10 engineering implementation record (2026-11-25); subject to Product Owner sign-off before production pilot.

- **ID:** `D-P10-02`
- **Choice:** Enforce `RULE-06` (Invalid Transaction Values) deterministically at ingestion time via Phase 8/9 API and CSV validators (`modules/accounting/router.py`, `csv_import.py`), while keeping `Rule06InvalidTransactions` registered in `RuleRegistry` returning zero findings during reconciliation.
- **Rationale:** Prevents invalid amounts (`<= 0.00`), non-INR currencies, invalid ISO dates, or cross-org references from ever entering `posted` status while maintaining complete `RULE-01`–`RULE-06` ruleset traceability.
- **Alternatives considered:** Allowing invalid rows into `posted` status and flagging later (violates `PRD.md` & `DATABASE.md` ledger integrity invariants).
- **Impact:** Implemented in `modules/reconciliation/rules/rule06_invalid_transactions.py` and `registry.py`.
- **Approver & Date:** Phase 10 engineering implementation record (2026-11-25).

- **ID:** `D-P10-03`
- **Choice:** Pin `RULESET_VERSION = "1.0.0"` in `modules/reconciliation/registry.py`, include rule configuration (`evidence_required_above_amount`, `required_evidence_categories`, evaluation period) inside canonical SHA-256 `input_fingerprint`, and evaluate `RULE-04` (Missing Required Evidence) only when explicit evidence requirements are configured (distinguishing `absent`, `quarantined`, `present`, and `storage_unavailable`).
- **Rationale:** Guarantees deterministic reproducibility (`HTTP 200` reuse of equivalent completed runs), detects stale runs whenever inputs or config change, and honors `PRD.md` & `TEST_PLAN.md` (`FIN-08`) not to invent unapproved universal evidence rules.
- **Alternatives considered:** Hardcoding an unapproved universal evidence requirement across all expenditures.
- **Impact:** Implemented in `modules/reconciliation/fingerprints.py`, `input_snapshot.py`, `rules/rule04_missing_evidence.py`, and `service.py`.
- **Approver & Date:** Phase 10 engineering implementation record (2026-11-25).

### Recorded Phase 11 Decisions

- **ID:** `D-P11-01`
- **Choice:** Expose explicit idempotent finding-to-case creation (`POST /api/v1/organizations/{org_id}/findings/{finding_id}/review-case` and `POST /api/v1/review/cases`), Platform Admin non-financial case governance endpoints (`GET /api/v1/admin/review-cases`, `POST /api/v1/review/cases/{case_id}/assign` per `D-05`), and reviewer workload summary (`GET /api/v1/review/workload`) alongside all `API.md §9` endpoints.
- **Rationale:** Decouples reconciliation execution (which remains strictly deterministic and side-effect free on case tables) from explicit case creation/assignment while honoring `AGENTS.md` separation of Platform Admins from private ledger values, evidence files, and internal notes.
- **Alternatives considered:** Auto-creating cases inside `RuleRun` commits (would mix deterministic rule execution with reviewer assignment workflow).
- **Impact:** Implemented in `modules/review_cases/assignment_service.py`, `repository.py`, `router.py`, and `apps/web/src/pages/admin/AdminDashboard.tsx`.
- **Approver & Date:** Phase 11 engineering implementation record (2026-11-26).

- **ID:** `D-P11-02`
- **Choice:** Implement dual-mode PostgreSQL RLS on `review_cases` and `review_events` (`0008_phase11_review_cases.py`): when `app.current_org_id` is set, enforce tenant isolation; when `app.current_org_id` is cleared (`''`) via `clear_org_rls_context`, permit reviewer-owned reads limited strictly to `assigned_reviewer_user_id = current_user_id`. Simultaneously exclude internal `note` events (`event_type = 'note'`) from all NGO endpoints (`include_internal_notes=False`).
- **Rationale:** Supports multi-organization reviewer queues (`GET /review/cases`, `/review/workload`) under `trustsetu_app` RLS without bypassing row isolation or exposing internal reviewer working notes to NGOs.
- **Alternatives considered:** Removing RLS from `review_cases` or issuing multi-connection fan-outs per org.
- **Impact:** Implemented in `0008_phase11_review_cases.py`, `modules/review_cases/repository.py`, and `router.py`.
- **Approver & Date:** Phase 11 engineering implementation record (2026-11-26).

- **ID:** `D-P11-03`
- **Choice:** Add `review_cases.version` (`Integer >= 1`) and `review_events.parent_event_id` (`UUID`, nullable scoped FK to `review_events`) to support optimistic concurrency verification (`expected_version`) combined with `SELECT ... FOR UPDATE`, multi-round clarification threading, and terminal immutability (`closed_at` consistency check + `409 STATE_CONFLICT`).
- **Rationale:** Prevents conflicting concurrent reviewer/NGO mutations (`asyncio.gather` / double-submit races) and enables clean multi-round clarification traceability.
- **Alternatives considered:** Pessimistic locking alone without client-side `expected_version` detection.
- **Impact:** Implemented in `0008_phase11_review_cases.py`, `models/review_publication.py`, `modules/review_cases/service.py`, and Phase 11 frontend pages.
- **Approver & Date:** Phase 11 engineering implementation record (2026-11-26).

### D-P12-01 — Shared Public Projection & Bounded Cache with Post-Commit Invalidation
- **Decision:** Unify NGO Preview, Moderator Preview, and `/api/v1/public/ngos/{id}` behind `build_public_profile_projection` (`modules/disclosures/publication_service.py`), backed by a bounded 30-second in-memory `PublicSnapshotCache` (`cache_invalidation.py`) invalidated synchronously after `approve` or `retract` commits.
- **Rationale:** Guarantees citizens see the exact allowlisted profile reviewed by NGOs and moderators while preventing stale public visibility after retraction or supersession (`AT-14`).
- **Open governance note:** `D-06` (public badge wording), `D-07` (final legal/privacy allowlist sign-off), and `D-12` (retention/takedown SLA) remain required approvals before real-data pilot launch.

### D-P12-02 — Organization-Level Lock & Flush Ordering on Atomic Publication
- **Decision:** Lock both the target `PublicSnapshot` and parent `Organization` row (`SELECT ... FOR UPDATE`), transition any active `published` snapshot to `superseded` (`flush()`), then transition the approved snapshot to `published` before commit.
- **Rationale:** Serializes concurrent approvals per NGO and preserves partial unique index `public_snapshots_one_published_uq` cleanly without window-period double publication or orphaned absence.

### D-P12-03 — Provenance Freeze & Strict Non-Escalation on Snapshot Items
- **Decision:** Freeze `public_source_name`, `public_source_status`, `public_source_date`, and SSRF-validated `public_source_url` onto `public_snapshot_items` from same-org `SourceRecord` at disclosure time, rejecting any attempt to escalate status beyond `SourceRecord.source_status` or reference quarantined evidence.
- **Rationale:** Ensures subsequent edits or additions to internal `SourceRecord` records never silently rewrite historical public disclosures.

### Recorded Phase 13 Decisions

- **ID:** `D-P13-01`
- **Choice:** Isolate the anonymous citizen JANVISHWAS API inside `services/api/src/trustsetu/modules/janvishwas/` (`schemas.py`, `public_projection.py`, `search.py`, `repository.py`, `service.py`, `router.py`), backed by PostgreSQL `0010` partial/trigram published-only indexes, `WITH (security_invoker = true)` views (`v_janvishwas_published_ngos`, `v_janvishwas_published_items`), and least-privilege `janvishwas_public` role.
- **Rationale:** Keeps citizen search/detail strictly decoupled from private tenant finance/document/review schemas while eliminating PostgreSQL full-table scans across drafts and historical snapshots without introducing Elasticsearch or Redis.
- **Approver & Date:** Phase 13 engineering implementation record (2026-11-27).

- **ID:** `D-P13-02`
- **Choice:** Emit `ETag` alongside `Cache-Control: public, max-age=0, must-revalidate` on `200 OK` public JANVISHWAS responses while keeping fast `PublicSnapshotCache` (`30s` TTL) synchronous invalidation server-side, and emit `ENABLE_PUBLIC_INDEXING=False` / `X-Robots-Tag: noindex, nofollow` + `<meta name="robots" content="noindex, nofollow" />` in pre-launch builds.
- **Rationale:** Prevents browser HTTP caches from continuing to display a retracted disclosure for up to 30 seconds after moderator retraction (verified in headless Chromium CDP Workflow D) and prevents premature search-engine indexing before live launch authorization (`D-06`, `D-07`, `D-12`).
- **Approver & Date:** Phase 13 engineering implementation record (2026-11-27); pre-launch indexing remains disabled until pilot launch approval.

- **ID:** `D-P13-03`
- **Choice:** Enforce provisional in-process sliding-window public rate limits (`PUBLIC_SEARCH_RATE_LIMIT_PER_MIN=60`, `PUBLIC_DETAIL_RATE_LIMIT_PER_MIN=120`) with `Retry-After` on `429 RATE_LIMITED`, ignore `X-Forwarded-For` unless `TRUST_PROXY_HEADERS=True`, and neutralize missing financial/FCRA fields as `"Not available"` / `"Absence of FCRA data does not imply non-compliance"` in `public_projection.py`.
- **Rationale:** Satisfies `API.md §13`, `PRD.md` `FR-10.4`–`FR-10.7`, and `AT-15`–`AT-16` while preserving provisional configurability until `D-15` is formally signed off for production deployment.
- **Approver & Date:** Phase 13 engineering implementation record (2026-11-27); final limits pending `D-15`.

### Recorded Phase 14 Decisions

- **ID:** `D-P14-01`
- **Choice:** Standardize frontend package management and CI/container builds exclusively on `npm ci` + `apps/web/package-lock.json` (retiring legacy `pnpm` instructions), enable `eslint . --max-warnings 0` via ESLint v9 flat config (`apps/web/eslint.config.js`), and run Vitest with `--pool=vmThreads` on Windows.
- **Rationale:** Matches existing committed lockfile (`package-lock.json`) and eliminates CI/Dockerfile/Windows worker-pool drift.
- **Approver & Date:** Phase 14 engineering stabilization record (2026-11-27).

- **ID:** `D-P14-02`
- **Choice:** Expose sanitized `GET /ready` (probing PostgreSQL `SELECT 1` and private object storage `health_check()`, returning `503` without secrets on outage) and `PLATFORM_ADMIN`-restricted `GET /api/v1/admin/metrics`, paired with `RequestIdLogFilter` + `JsonLogFormatter` under `APP_ENV=production`.
- **Rationale:** Enables safe load-balancer/container readiness checks (`services/api/Dockerfile`, `docker-compose.yml`) and prevents `APP_ENV=production` `KeyError` crashes when non-request loggers emit records lacking `request_id`.
- **Approver & Date:** Phase 14 engineering stabilization record (2026-11-27).

- **ID:** `D-P14-03`
- **Choice:** Keep Phase 14 release strictly scoped as a **Controlled Synthetic-Data Release (`GO`)** while formally marking **Real Government Pilot / Public Production Launch as `NO-GO`** until governance approvals (`D-01`–`D-15`, `D-17`, `D-22`) and technical pre-pilot blockers (`PRE_PILOT_BLOCKERS.md`: ClamAV `D-09`, `zod`/`react-router-dom` security upgrades, external SAST/CVE/pentest, multi-worker prod benchmarks, assistive accessibility sign-off) are completed.
- **Rationale:** Separates verified synthetic engineering readiness (Gate 8) from unresolved legal/security/hosting governance required by `AGENTS.md` and `DECISIONS.md §5`.
- **Approver & Date:** Phase 14 release verification record (2026-11-27); final pilot launch authorization remains `Pending`.

### Recorded Phase 15.2 Decisions (Experimental Synthetic Baseline Only)

- **ID:** `D-P15_2-01`
- **Choice:** Select `rapidocr-onnxruntime==1.2.3` (`ch_PP-OCRv3` ONNX via `onnxruntime==1.32.0`, Apache-2.0) + `pdfplumber==0.11.11` / `pypdfium2==5.15.2` + `opencv-python==5.1.0.95` inside isolated `ml/.venv` as the CPU-only ProofExtract engine, verified via SHA-256 `model_manifest.json` and executed inside a stripped-environment subprocess (`worker_adapter.py`) with `PROOFEXTRACT_ENABLED=False` and `AI_PROVIDER="disabled"` by default.
- **Rationale:** Satisfies host constraints (Windows 11 CPU-only, no system `tesseract` binary, no CUDA configured, Apache-2.0 license compliance vs AGPL `PyMuPDF`, zero credential leakage to ML worker) while keeping `D-17` (production AI enablement) and `D-18` (production human-review/pilot sign-off) strictly **Pending**.
- **Approver & Date:** Phase 15.2 engineering research record (2026-11-27); production enablement (`D-17`, `D-18`) remains `Pending`.

### Recorded Phase 15.3 Decisions (Deterministic ExplainMyAlert & Persistence)

- **ID:** `D-P15_3-01`
- **Choice:** Add immutable versioned `finding_explanations` table (`0012_phase15_3_explainmyalert.py`, `FORCE ROW LEVEL SECURITY` + `REVOKE UPDATE, DELETE` on `trustsetu_app`, composite FK to `findings`) paired with deterministic rule-specific templates (`RULE-01`–`RULE-06`, `en`/`hi`/`mr`) executed without API keys (`EXPLAINMYALERT_ENABLED=True`), while keeping optional LLM usage disabled by default (`EXPLAINMYALERT_LLM_ENABLED=False`, `AI_PROVIDER="disabled"`) and hard-blocked in production until `D-19` approval.
- **Rationale:** Satisfies Step 24–26 versioned historical explanation preservation (`context_fingerprint` + `template_version` + `language` idempotent reuse and non-destructive stale snapshots) and zero-LLM operational reliability while preventing unauthorized external egress of private ledger facts.
- **Approver & Date:** Phase 15.3 engineering record (2026-11-28); optional LLM enablement (`D-19`) and real-data pilot (`D-17`) remain `Pending`.

### Recorded Phase 15.4 Decisions (AskJANVISHWAS Retrieval, Vector Index & Gated Citizen AI)

- **ID:** `D-P15_4-01`
- **Choice:** Because stock `postgres:16-alpine` (`trustsetu360-db-1`) includes `pg_trgm` without `pgvector`, implement AskJANVISHWAS retrieval using authoritative SQL queries over `public_snapshots WHERE status = 'published'` paired with pure-Python Okapi BM25 + `LocalCosineVectorIndex` (exact float32 L2-normalized vectors from CPU `fastembed==0.9.1` ONNX models `BAAI/bge-small-en-v1.5` and `paraphrase-multilingual-MiniLM-L12-v2`, zero PyTorch bloat) combined via Reciprocal Rank Fusion (`rrf_k=60`) and synchronous invalidation hooks in `publication_service.py`.
- **Rationale:** Avoids bespoke vector-database infrastructure or Postgres image forks while keeping exact `Decimal`/INR fidelity, instant retraction consistency, and sub-30 ms hybrid latency at 100 NGOs.
- **Approver & Date:** Phase 15.4 engineering record (2026-11-29).

- **ID:** `D-P15_4-02`
- **Choice:** Expose `POST /api/v1/public/ngos/{organization_id}/questions`, `POST /api/v1/public/questions`, and `DELETE /api/v1/public/conversations/{conversation_id}` using deterministic/hybrid grounded responses by default, enforce `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False` (`503 GOVERNANCE_APPROVAL_REQUIRED` in production), `ASKJANVISHWAS_LLM_ENABLED=False` (`DisabledProvider`), and `30 req/min` per-IP rate limits (`429 + Retry-After`).
- **Rationale:** Fails closed on production activation (`D-20`) and external/live LLM inference (`D-19`) until governance sign-offs are recorded.
- **Approver & Date:** Phase 15.4 engineering record (2026-11-29); `D-17`, `D-18`, `D-19`, and `D-20` remain `Pending`.

### Recorded Phase 15.7 Decisions (Centralized AI Governance, Approved P1 Scope & Windows Runtime)

- **ID:** `D-P15_7-01`
- **Choice:** Enforce all `10` AI capabilities through a single fail-closed service (`services/api/src/trustsetu/modules/ai_governance/policy.py`), persist transactional model versions/events in PostgreSQL (`0013_model_registry.py`) alongside cross-thread/cross-process `filelock` + SHA-256 hash-chained `ml/mlops/io_utils.py`, and expose `/admin/ai-ops` solely to `PLATFORM_ADMIN` with zero private NGO financial access and no production activation control.
- **Rationale:** Eliminates distributed flag drift, prevents concurrent file-registry corruption or self-deadlocks on Windows, and hard-blocks `real_ngo_private` / `APP_ENV="production"` while `D-17`–`D-22` remain `Pending`.
- **Approver & Date:** Phase 15.7 engineering integration record (2026-12-02); `D-17`–`D-22` remain `Pending`.

- **ID:** `D-P15_7-02`
- **Choice:** Implement approved P1 Project Milestones (`US-17` / `FR-05.6`, `0014_phase15_7_project_milestones.py`) and Authorized Reporting CSV/JSON Exports (`REV-06`, `modules/reporting/router.py`), while explicitly deferring Donor/CSR Portal (`US-16`, marked `Pending` in `PRD §25 D-05` and conflicting with `DECISIONS.md` `D-05`) and `PUB-08`.
- **Rationale:** Honors `AGENTS.md` rule against unapproved scope expansion when `PRD` and `DECISIONS.md` conflict on `D-05`.
- **Approver & Date:** Phase 15.7 engineering record (2026-12-02); `PRD §25 D-05` reconciliation remains `Pending`.

- **ID:** `D-P15_7-03`
- **Choice:** Provide an explicit Windows `SelectorEventLoop` entrypoint in `services/api/src/trustsetu/main.py` (`if __name__ == "__main__"`) and guard `numpy` imports lazily in `ml/src/ml/retrieval/embeddings.py` so AskJANVISHWAS pure-Python BM25/structured Q&A runs cleanly inside `services/api/.venv` without heavy ML wheel dependencies.
- **Rationale:** Resolves live Windows Uvicorn `ProactorEventLoop` + `psycopg` async `500` errors and decoupled `services/api/.venv` runtime crashes discovered during full-stack integration and Edge CDP E2E testing.
- **Approver & Date:** Phase 15.7 stabilization record (2026-12-02).

### Recorded Phase 16 Decisions (External Integrations, Discovery & Notifications)

- **ID:** `D-P16-01`
- **Choice:** Classify discovered Government of India portals strictly by official public evidence (`ngo_darpan`, `fcra_online`, `e_anudaan`, `mca21` -> `NO_PUBLIC_API`; `pfms`, `gstn_gsp` -> `GOVERNMENT_APPROVAL_REQUIRED`; `api_setu`, `entity_locker` -> `ACCESS_PENDING`; `data_gov_in` -> `API_KEY_REQUIRED`) and enforce fail-closed blocking while PRD `D-16` remains `Pending`, confining automated HTTP contract testing strictly to `synthetic_gov_sandbox` (`APP_ENV != "production"`).
- **Rationale:** Honors `AGENTS.md §8`/`§11` and `PRD §14.1`: prohibits scraping, fabricated government responses, or unapproved credentials while proving contract, SSRF, retry, circuit-breaker, and reconciliation flows synthetically.
- **Approver & Date:** Phase 16 engineering discovery record (2026-12-02); `D-16` remains `Pending`.

- **ID:** `D-P16-02`
- **Choice:** Extend `source_records` and `public_snapshot_items` check constraints (`0015`, `0016`) to distinguish `API_RETRIEVED` alongside `NGO_SUBMITTED`, `EXTERNAL_SOURCE_OBSERVED`, `REVIEWED_FOR_CONSISTENCY`, `NOT_ASSESSED`, and `NOT_APPLICABLE`, enforce `ON DELETE SET NULL` on nullable org outbox/sync FKs (`0017`), and route workflow alerts through `notification_outbox` (`local_capture` email in dev/testing, fail-closed disabled SMS gate).
- **Rationale:** Ensures clear provenance attribution without false government-certification claims or ledger overwriting while validating webhook & notification pipelines safely offline.
- **Approver & Date:** Phase 16 engineering record (2026-12-02).

## 5. Implementation gate

Before production or real-data pilot: resolve D-01 to D-15, D-17 and D-22, document actual tests and run a restore exercise. Defer D-18 to D-21 until the P1/P2 release gates (`D-17`, `D-18`, and `D-19` remain **Pending**; ProofExtract and external/live LLM inference default to disabled in all environments and hard-blocked in `APP_ENV="production"`).
