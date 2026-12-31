# USER MANUAL — TrustSetu360 × JANVISHWAS (P0 Roles & Workflows)

**Date:** 2026-11-27 · **Audience:** Anonymous Citizens, NGO Admins, NGO Finance Officers, Assigned Reviewers, Publication Moderators

---

## 1. Citizen / Public User (JANVISHWAS Portal — No Login Required)

1. Open `/` (`JanvishwasHomePage`) or `/ngos` (`NgoDirectoryPage`).
2. Filter published NGO profiles by text search (`search`), `State`, `District`, or `Sector`, and sort by `Recently Published` or `Name (A-Z)`.
3. Open an NGO profile (`/ngos/:organizationId`) to inspect:
   - **Overview & Reporting Period:** Only explicitly moderator-approved snapshot data is visible; unpublished drafts or retracted profiles return an unavailable notice (`404`).
   - **Funding & Expenditure Summary & Charts:** Grant awards, received cash, and recognized expenditure are displayed separately. Undisclosed values explicitly read **`Not available`** (never fabricated as `₹0.00`). Click **`View data table`** on any chart for an accessible tabular breakdown.
   - **Registrations & FCRA:** Self-declared references and FCRA availability carry explicit source status labels (`NGO submitted`, `Reviewed for consistency`, `External source observed`, `Not assessed`); absence of FCRA data never implies non-compliance.
   - **Source Attribution:** Every disclosed item displays its frozen source label, observation status badge, and observation date.

---

## 2. NGO Admin (`/dashboard/:orgId`)

1. Sign in at `/login` (`admin@communitywater.org` in synthetic demo).
2. **Organization & Team:** View/edit NGO profile (`Profile`) and manage organization team (`Team`: invite/assign `NGO_ADMIN` or `NGO_FINANCE`, revoke memberships—the last active NGO Admin is protected against removal).
3. **Clarification Responses (`Clarifications`):** View active clarification requests opened by Assigned Reviewers (internal reviewer notes remain hidden), enter written replies, and attach existing or newly uploaded non-quarantined supporting documents.
4. **Controlled Disclosures (`Disclosures`):**
   - Click **`Create Disclosure Draft`** to start a snapshot draft and set public identity/reporting period.
   - Add allowlisted public items bound to same-organization `SourceRecord`s (`Add Disclosed Fact`). PII, bank details, and private `storage_key`s are automatically rejected.
   - Compare **Exact JANVISHWAS Public Preview** side-by-side with any live published version diff, then click **`Submit for Moderation`**.

---

## 3. NGO Finance Officer (`/dashboard/:orgId`)

1. Sign in (`finance@communitywater.org` in demo) to access NGO financial workflows (read-only for team/disclosures).
2. **Projects & Grants:** Create projects, grants (award amount in `INR`), funding receipts (with idempotency protection), and budget allocations/revisions (preserving immutable revision history).
3. **Documents & Sources:** Upload private PDF/JPG/PNG documents (`Documents`), track immutable versions (`v1`, `v2`, …) + SHA-256 checksums, download files privately, record `SourceRecord`s (`Sources`), and link evidence (`EntityEvidenceSection`).
4. **Expenditures & CSV Import:**
   - Create draft or posted expenditures (`Expenditures`). Posted rows are immutable; adjustments use **`Create Correction`** (`POST .../corrections`) with a mandatory written reason and optional `carry_forward_evidence`.
   - Use **`Imports`** for 5-step CSV upload → preview → validate (exact row-level errors + CSV error export) → confirm → atomic commit.
5. **GrantTrace Reconciliation (`Reconciliation`):** Run deterministic GrantTrace evaluations (`RULE-01`–`RULE-06`), inspect `Stale Evaluation` warnings when ledgers change, submit `Reported Balances` (`RULE-05`), inspect explainable findings (`FindingDetailPage`), and open review cases when needed.

---

## 4. Assigned Reviewer (`/review/dashboard`)

1. Sign in (`reviewer@audit.gov.in` in demo) to view only organizations, grants, or projects within active `ReviewerAssignment` scope.
2. Inspect assigned **Review Cases** (`/review/cases`), read linked findings, ledger snapshots, and private documents (`DocumentViewerModal`), and verify source statuses. (Finance/document mutation controls are hidden and blocked server-side.)
3. Execute valid state transitions: **`Start Review`**, **`Request Clarification`** (routes case to NGO Admin), **`Add Internal Note`** (never visible to NGOs), or record a reasoned terminal decision (**`Resolve`**, **`Mark Unsubstantiated`**, or **`Escalate`** with mandatory written rationale). Historical decisions are immutable.

---

## 5. Publication Moderator (`/moderation/disclosures`)

1. Sign in (`moderator@janvishwas.org` in demo) to inspect **Publication Moderation Queue** (`Submitted`, `Returned`, `Published`, `Superseded`, `Retracted`).
2. Note strict Moderator privacy boundary: inspection covers public snapshot fields, allowlist privacy checks, source metadata, and diff against any live published version—never private vouchers or storage paths.
3. Take explicit governance action: **`Approve & Publish`** (atomically supersedes prior published snapshot and makes new snapshot live), **`Return for Correction`** (with written feedback), or **`Retract Publication`** (with written reason + confirmation checkbox, removing live public visibility immediately).
