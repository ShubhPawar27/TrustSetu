# DISCLOSURE_WORKFLOW.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Phase:** 12 (Controlled Disclosure & Publication Moderation) · **Status:** Implemented (`v0.9.0`)

---

## 1. End-to-End Controlled Disclosure Lifecycle

1. **Snapshot Drafting (`draft`, `NGO_ADMIN` only):**
   - `NGO_ADMIN` opens **Public Disclosures** (`NGO-11` `/dashboard/:organizationId/disclosures`) and creates a new draft snapshot via `POST /api/v1/organizations/{org_id}/disclosures`.
   - `organization_id` is derived strictly from the authorized route path; `version_number` increments monotonically per organization (`MAX(version_number) + 1`).
   - Editable public metadata fields default from `Organization` (`public_name`, `public_state`, `public_district`, `public_sector`, `public_description`) and require bounded `reporting_period_start` and `reporting_period_end` before submission.
2. **Fact Assembly & Authoritative Provenance Binding (`NGO-12`):**
   - `GET /api/v1/organizations/{org_id}/disclosures/eligible-facts` exposes verified financial totals from `modules/accounting/calculations.py` (`total_awarded`, `total_received`, `recognized_expenditure` computed solely from `status = 'posted'` expenditures, `remaining_award`, `remaining_received_funds`), project summaries, registration reference, and authorized `SourceRecord`s.
   - Missing expenditures are surfaced as `null` / `"Not available"`, never coerced to `0`.
   - Each disclosed item (`POST .../items`) requires a same-organization `source_record_id` (`source_records_org_id_uq`), freezes `public_source_name`, `public_source_status`, `public_source_date`, and SSRF-validated `public_source_url` onto `public_snapshot_items`, and rejects any attempt to escalate `public_source_status` beyond the underlying `SourceRecord.source_status` (`D-06` / `FR-03.8`).
   - Subsequent edits to `SourceRecord` after item capture do not rewrite frozen `public_snapshot_items` provenance.
3. **Pre-Submission Preview & Privacy Validation:**
   - `DisclosureDetailDto.public_preview` renders via `build_public_profile_projection(..., is_preview=True)` — the exact same projection function used by `/api/v1/public/ngos/{organization_id}`.
   - `evaluate_snapshot_privacy_checks` verifies restricted PII/banking/credential/storage patterns (`PRIVACY_TEXT_SCAN`), explicit reporting period bounds (`REPORTING_PERIOD_BOUNDED`), non-empty public items (`NON_EMPTY_PUBLIC_FACTS`), and safe URLs (`PUBLIC_SOURCE_URLS_SAFE`).
4. **Submission & Moderation Queue (`draft`/`returned` → `submitted`):**
   - `NGO_ADMIN` explicitly confirms submission via `POST .../submit` (`expected_version` optimistic check supported). Drafts cannot be mutated while `submitted` (`409 STATE_CONFLICT`).
   - Submitted snapshots appear in the `PUBLICATION_MODERATOR` queue (`GET /api/v1/moderation/disclosures`, `ADM-01`), whereas `draft` snapshots remain strictly excluded from moderation queues and public discovery (`AT-13`).
5. **Publication Moderation (`ADM-02`, `PUBLICATION_MODERATOR` only):**
   - **Return for Correction (`submitted` → `returned`):** Requires a nonblank written `reason` (`422` otherwise). Returns snapshot to `EDITABLE_STATUSES` so `NGO_ADMIN` can revise and resubmit.
   - **Approve & Publish (`submitted` → `published`):**
     - Acquires `SELECT ... FOR UPDATE` on both the target `PublicSnapshot` and parent `Organization` row (`publication_service.py`) to serialize concurrent publications per organization.
     - Re-runs allowlist, privacy text scan, reporting period, source provenance, and `calculations.py` financial consistency checks inside org RLS context.
     - Atomically marks any active `published` snapshot for that organization `superseded` (`flush()` before activating the new row so partial unique index `public_snapshots_one_published_uq` is respected), sets `status = 'published'`, `approved_by`, `approved_at`, `published_at`, appends `disclosure.superseded` & `disclosure.approved` `audit_events`, and commits.
     - Synchronously invalidates `PublicSnapshotCache` **post-commit** so `/api/v1/public/ngos` and `/api/v1/public/ngos/{id}` serve the new snapshot immediately.
   - **Retract Publication (`published` → `retracted`):**
     - Requires explicit confirmation and nonblank `reason`. Marks snapshot `retracted` (`retracted_by`, `retracted_at`, `moderation_reason`), appends `disclosure.retracted` audit event, commits, and invalidates public cache so public endpoints immediately exclude the profile and return `404` (`AT-14`).

## 2. Governance Open Gates (Not Silently Decided)

Per `DECISIONS.md` and `AGENTS.md`:
- `D-06` (public verification badge wording standardization) and `D-07` (legal/privacy sign-off on exact public field list for pilot go-live) remain documented open governance sign-offs before production launch with real NGO data.
- `D-12` (retention schedule and formal legal retraction policy) remains subject to deployment governance approval.
