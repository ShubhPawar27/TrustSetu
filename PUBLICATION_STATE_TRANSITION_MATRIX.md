# PUBLICATION_STATE_TRANSITION_MATRIX.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Authoritative Module:** `services/api/src/trustsetu/modules/disclosures/state_machine.py` + `0009_phase12_disclosures.py`

---

## 1. Allowed State Transitions

| Action | From Status | To Status | Authorized Actor | Reason Required? | Optimistic Lock & Concurrency Guard | Audit Event(s) |
|---|---|---|---|---|---|---|
| Create Draft | *(new)* | `draft` | `NGO_ADMIN` | No | `version = 1`; monotonic `version_number` | `disclosure.draft_created` |
| Edit Draft / Manage Items | `draft`, `returned` | `draft` / `returned` | `NGO_ADMIN` | No | `SELECT ... FOR UPDATE` + optional `expected_version`; increments `version` | `disclosure.draft_updated`, `disclosure.item_added`, `disclosure.item_updated`, `disclosure.item_removed` |
| Submit (`submit`) | `draft` | `submitted` | `NGO_ADMIN` | No (`confirm=true` default) | `SELECT ... FOR UPDATE` + optional `expected_version`; clears prior `moderation_reason` | `disclosure.submitted` |
| Resubmit (`submit`) | `returned` | `submitted` | `NGO_ADMIN` | No | `SELECT ... FOR UPDATE` + optional `expected_version`; clears `moderation_reason` | `disclosure.resubmitted` |
| Return (`return_for_correction`) | `submitted` | `returned` | `PUBLICATION_MODERATOR` | **Yes** (`422` if blank) | `SELECT ... FOR UPDATE` + optional `expected_version` | `disclosure.returned` |
| Approve & Publish (`approve`) | `submitted` | `published` (prior `published` → `superseded`) | `PUBLICATION_MODERATOR` | No (`confirm=true` default) | `FOR UPDATE` on snapshot + parent `Organization`; flush `superseded` before `published`; partial unique index `public_snapshots_one_published_uq` | `disclosure.superseded` (if prior), `disclosure.approved` |
| Retract (`retract`) | `published` | `retracted` | `PUBLICATION_MODERATOR` | **Yes** (`422` if blank + `confirm=true`) | `FOR UPDATE` on snapshot + parent `Organization`; sets `retracted_by`, `retracted_at`, `moderation_reason` | `disclosure.retracted` |

## 2. Rejected Transitions & Enforcement Codes

- **Role violations:**
  - `NGO_FINANCE` attempting draft write, item mutation, or `submit`: `403 ACCESS_DENIED`.
  - `NGO_ADMIN` / `NGO_FINANCE` / `PLATFORM_ADMIN` / `REVIEWER` attempting `/moderation/disclosures*`: `403 ACCESS_DENIED`.
  - Cross-tenant or non-member users accessing `/organizations/{org_id}/disclosures*`: `404 NOT_FOUND` (concealment).
- **State conflicts (`409 STATE_CONFLICT`):**
  - Editing or adding/removing items when status is `submitted`, `published`, `superseded`, or `retracted`.
  - Submitting when already `submitted`, `published`, `superseded`, or `retracted`.
  - Approving or returning a `draft`, `returned`, `published`, `superseded`, or `retracted` snapshot.
  - Retracting any snapshot not currently in `published` status.
- **Database Trigger Enforcement (`0009_phase12_disclosures.py`):**
  - `trg_public_snapshots_immutability` rejects `DELETE` on `submitted`, `published`, `superseded`, or `retracted` rows, rejects any update to `superseded` / `retracted` rows, and rejects modifying content fields (`public_name`, `public_state`, `reporting_period_*`, `approved_by`, etc.) on `published` rows (allowing only transition to `superseded` or `retracted`).
  - `trg_public_snapshot_items_immutability` rejects `INSERT`, `UPDATE`, or `DELETE` on `public_snapshot_items` whenever the parent snapshot is not in `draft` or `returned` status.
  - `REVOKE DELETE ON public_snapshots FROM trustsetu_app` blocks hard deletion at the least-privilege DB role level.
