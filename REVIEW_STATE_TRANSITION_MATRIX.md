# REVIEW_STATE_TRANSITION_MATRIX.md — TrustSetu360 × JANVISHWAS

**Source of truth:** [`services/api/src/trustsetu/modules/review_cases/state_machine.py`](services/api/src/trustsetu/modules/review_cases/state_machine.py)

---

## 1. Authorized Transition Table (`TRANSITION_MATRIX`)

| Action | Actor Kind | Allowed From Statuses | Target Status | `review_events.event_type` | Message / Rationale | Terminal (`closed_at`) | Audit Event Type |
|---|---|---|---|---|---|---|---|
| `start_review` | `REVIEWER` | `new` | `under_review` | `review_started` | Optional | No | `review_case.review_started` |
| `request_clarification` | `REVIEWER` | `under_review`, `response_received` | `clarification_requested` | `clarification_requested` | Mandatory (422 if blank) | No | `review_case.clarification_requested` |
| `submit_ngo_response` | `NGO` | `clarification_requested` | `response_received` | `ngo_response` | Mandatory (422 if blank) | No | `review_case.ngo_response_submitted` |
| `resolve` | `REVIEWER` | `under_review`, `response_received` | `resolved` | `resolved` | Mandatory (422 if blank) | Yes | `review_case.resolved` |
| `mark_unsubstantiated` | `REVIEWER` | `under_review`, `response_received` | `unsubstantiated` | `unsubstantiated` | Mandatory (422 if blank) | Yes | `review_case.marked_unsubstantiated` |
| `escalate` | `REVIEWER` | `under_review`, `response_received` | `escalated` | `escalated` | Mandatory (422 if blank) | Yes | `review_case.escalated` |
| `add_note` | `REVIEWER` | `new`, `under_review`, `clarification_requested`, `response_received` | *(unchanged)* | `note` *(hidden from NGO)* | Mandatory (422 if blank) | No | `review_case.note_added` |

---

## 2. Rejection & Concurrency Invariants

| Condition | HTTP Status | Error Code | Notes |
|---|---|---|---|
| Case already in `resolved`, `unsubstantiated`, or `escalated` | `409` | `STATE_CONFLICT` | Terminal states are immutable across actions, NGO responses, and admin reassignments |
| Transition invalid for current status or actor kind | `409` | `STATE_CONFLICT` | e.g., `new -> resolve`, `clarification_requested -> resolve`, NGO calling `resolve` |
| Missing/whitespace rationale on required action | `422` | `VALIDATION_ERROR` | Verified for all 6 message-requiring actions |
| Stale `expected_version` vs `review_cases.version` | `409` | `STATE_CONFLICT` | Optimistic lock + `SELECT ... FOR UPDATE` prevents double final decisions under concurrency |
| Quarantined / infected / failed `document_version_id` | `422` | `VALIDATION_ERROR` | Malware/integrity policy enforced on attachment |
| Cross-organization `document_version_id` or unrelated case ID | `404` | `RESOURCE_NOT_FOUND` | Tenant concealment |
| Unassigned / out-of-scope / revoked reviewer | `403` | `ACCESS_DENIED` | Immediate revocation check on every request |
