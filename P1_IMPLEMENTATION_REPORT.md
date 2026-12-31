# P1_IMPLEMENTATION_REPORT.md — Approved P1 Features vs. Deferred Scope

**Date:** 2026-12-02 · **Status:** Approved P1 Deliverables Implemented & Verified; Conflicting / Pending P1 Items Deferred

---

## 1. Approved & Implemented P1 Features

### 1.1 Project Milestones & Progress Tracking (`US-17` / `FR-05.6` / `NGO-13`)
- **Database (`0014_phase15_7_project_milestones.py`):** Table `project_milestones` with `id UUID PK`, composite scoped FKs `project_milestones_org_project_fk` -> `projects(organization_id, id)` and `project_milestones_org_doc_ver_fk` -> `document_versions(organization_id, id)`, `progress_percent` (`0..100`), status enum (`planned`, `in_progress`, `completed`, `delayed`, `cancelled`), explicit provenance `progress_source_status` (`NGO_SUBMITTED`, `REVIEWED_FOR_CONSISTENCY`, `NOT_ASSESSED`), PostgreSQL RLS `project_milestones_org_isolation`, and least-privilege grants (`SELECT, INSERT, UPDATE` to `trustsetu_app`, `DELETE`/`TRUNCATE` revoked).
- **Backend (`services/api/src/trustsetu/modules/projects/router.py`):**
  - `GET /api/v1/organizations/{org_id}/projects/{project_id}/milestones` (NGO members + scoped Reviewers read-only).
  - `POST /api/v1/organizations/{org_id}/projects/{project_id}/milestones` (NGO Admin/Finance write; Reviewer `403`).
  - `PATCH /api/v1/organizations/{org_id}/projects/{project_id}/milestones/{milestone_id}` (NGO Admin/Finance write; immutable audit events recorded).
- **Frontend (`apps/web/src/pages/ngo/ProjectDetailPage.tsx`):** P1 Project Milestones panel, `+ Add Milestone` modal, and explicit `NGO_SUBMITTED` provenance badge.

### 1.2 Authorized Reporting & CSV / JSON Exports (`REV-06` / Release `1.1`)
- **Backend (`services/api/src/trustsetu/modules/reporting/router.py`):**
  - `GET /api/v1/organizations/{org_id}/grants/{grant_id}/export?format=csv|json`
  - `GET /api/v1/organizations/{org_id}/projects/{project_id}/export?format=csv|json`
  - `GET /api/v1/review/cases/{case_id}/export?format=csv|json` (restricted strictly to assigned Reviewer / Platform Admin scoping rules; `403` to NGO Finance/Moderator/unrelated users).
- **Financial & Security Safeguards:**
  - Exact `Decimal` INR string formatting preserving Golden numbers (`1200000.00`, `1000000.00`, `760000.00`, `440000.00`, `240000.00`, `200000.00`).
  - Neutral spreadsheet formula-injection sanitization (`sanitize_csv_cell()` prefixing `'=` / `'@` / `'+` / `'-` / tab / CR payloads — verified on `=CMD|'/C calc'!A0` -> `'=CMD...`).
  - Mandatory non-certification disclaimer watermark included in every CSV and JSON export.
- **Frontend:** `Export Summary (CSV)` on `GrantDetailPage.tsx`, `Export Report (CSV)` on `ProjectDetailPage.tsx`, and `Export Case (CSV)` on `CaseDetailPage.tsx`.

### 1.3 Gated P1 AI Features (`US-13` ProofExtract, `US-14` ExplainMyAlert, `US-15` AskJANVISHWAS)
- Fully wired end-to-end under centralized `ai_governance/policy.py` with `AI_PROVIDER="disabled"`, human-in-the-loop confirmation, and production `NO-GO` gates until `D-17`–`D-20` close.

---

## 2. Explicitly Deferred Scope (Not Implemented Per Governance Rules)

| PRD / Spec Item | Reason Deferred | Current Enforcement |
|---|---|---|
| **Donor / CSR Monitoring Portal (`US-16`)** | `PRD §25 D-05` explicitly marks Donor module `Pending`, conflicting with `docs/DECISIONS.md` `D-05` (which records `D-05` as Reviewer assignment authority). Requires PO reconciliation & formal schema/RBAC approval. | No donor roles, routes, or tables created. |
| **Extended Public Comparison / Filter `PUB-08`** | Pending PO & citizen transparency taxonomy approval (`D-07`, `D-20`). | Deferred cleanly. |
