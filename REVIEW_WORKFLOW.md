# REVIEW_WORKFLOW.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Phase:** 11 (`0.8.0`) · **Date:** 2026-11-26

This document defines the institutional review and clarification workflow implemented for **Phase 11 — Reviewer Cases and Clarification** across backend modules (`services/api/src/trustsetu/modules/review_cases/`) and frontend screens (`apps/web/src/pages/reviewer/`, `apps/web/src/pages/ngo/`, `apps/web/src/pages/admin/`).

---

## 1. Core Principles

1. **Neutral Review Candidates Only:** Every case originates from a single deterministic GrantTrace finding (`UNIQUE(finding_id)`). Case views always display: *"This finding is a review candidate and does not establish fraud or misconduct."* No fraud scores, trustworthiness ratings, automatic fund freezes, or simulated government seals exist.
2. **Historical Integrity:** `ReviewCaseDetailDto` preserves the historical `RuleRun` and `Finding` evaluation snapshot (`observed_amount`, `expected_amount`, `difference_amount`, `calculation_details`, `input_fingerprint`, `finding_fingerprint`) verbatim while also surfacing subsequent live `Expenditure` corrections (`superseded_by`) and CSV batch provenance (`origin_import_*`, without exposing `storage_key`).
3. **Scoped Reviewer Authorization (`D-05`):**
   - Only `PLATFORM_ADMIN` can assign or reassign reviewers (`POST /api/v1/review/cases/{case_id}/assign`) via non-financial case assignment metadata (`GET /api/v1/admin/review-cases`).
   - Reviewers must hold an active `ReviewerAssignment` (`revoked_at IS NULL`) covering the organization, grant, or all supporting project scopes of the finding. Grant-wide findings (`RULE-05` or receipt-linked) cannot be assigned to project-scoped reviewers.
   - Revoking a `ReviewerAssignment` immediately denies access (`403 ACCESS_DENIED`) to workload metrics, queue listings, case detail, case events, actions, and case-attached private document downloads.
4. **Confidentiality of Internal Working Notes:**
   - Reviewers can record internal institutional working notes (`action: "add_note"` -> `event_type: "note"`).
   - NGO endpoints (`/api/v1/organizations/{org_id}/review-cases*`) exclude internal `note` events cleanly (`include_internal_notes=False`), and NGOs receive only neutral finding context, clarification questions, responses, attachments, and finalized decisions.
5. **Immutable Audit Trail:**
   - Every transition uses row-level locking (`SELECT ... FOR UPDATE`), optional optimistic version check (`review_cases.version`), atomic state + `review_events` + `audit_events` commit, and PostgreSQL privileges (`REVOKE DELETE ON review_cases` and `REVOKE UPDATE, DELETE ON review_events` from `trustsetu_app`).

---

## 2. End-to-End Lifecycle

1. **Case Creation (Idempotent):** Opened from a completed GrantTrace finding (`POST /api/v1/organizations/{org_id}/findings/{finding_id}/review-case` or `POST /api/v1/review/cases`). Exactly one `ReviewCase` is created in status `new` (`201 Created`; subsequent requests return `200 OK` with `created: false`).
2. **Scoped Assignment:** Platform Admin assigns an eligible active reviewer (`POST /api/v1/review/cases/{case_id}/assign`), recording an immutable `assigned` `ReviewEvent` and `AuditEvent`.
3. **Review Initiation:** Assigned reviewer opens the case in `ReviewerDashboard` (`REV-01`) / `CaseQueue` (`REV-02`) / `CaseDetailPage` (`REV-03`), reviews historical operands, live ledger provenance, and private MinIO evidence, and triggers `start_review` (`new` -> `under_review`).
4. **Clarification Loop (Multi-Round):** Reviewer triggers `request_clarification` (`under_review` / `response_received` -> `clarification_requested`) with a mandatory question. NGO Finance / NGO Admin sees the request in `ClarificationsPage` (`NGO-10`), optionally uploads or selects a verified private `DocumentVersion` (non-quarantined, same org), and calls `POST /api/v1/organizations/{org_id}/review-cases/{case_id}/responses`, anchoring `parent_event_id` to the `clarification_requested` event and creating a `review_case_id` `EvidenceLink`.
5. **Final Adjudication (Immutable Terminal Decision):** From `under_review` or `response_received`, the assigned reviewer executes `resolve`, `mark_unsubstantiated`, or `escalate` with mandatory rationale, setting `closed_at` and locking the case permanently against further mutations (`409 STATE_CONFLICT`).
