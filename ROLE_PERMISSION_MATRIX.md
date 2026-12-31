# ROLE_PERMISSION_MATRIX.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Date:** 2026-11-24 · **Authority:** PRD.md §6, API.md §2.1, SECURITY.md §2

This document defines the authoritative server-side role and permission matrix across all operational workspaces. All authorization checks are enforced server-side; UI role displays are presentation-only.

---

## 1. Roles Definition

| Role Identifier | Role Type | Description |
|---|---|---|
| `ANONYMOUS` | Unauthenticated | Public citizen viewing published disclosures on JANVISHWAS |
| `NGO_ADMIN` | Organization Role | Full management of assigned NGO: profile, team/members, projects, grants |
| `NGO_FINANCE` | Organization Role | Financial operations for assigned NGO: expenditures, receipts, CSV import |
| `REVIEWER` | Scoped Assignment | External/institutional reviewer assigned to specific Org, Grant, or Project |
| `PUBLICATION_MODERATOR` | Platform Role | Reviews submitted snapshots, approves or returns disclosures |
| `PLATFORM_ADMIN` | Platform Role | Platform administration, user account provisioning, role assignments, NGO onboarding |

---

## 2. Global Role-Permission Matrix

| Resource / Action | Endpoint / Operation | Anonymous | NGO Admin | NGO Finance | Reviewer | Publication Moderator | Platform Admin |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Public Directory** | `GET /public/ngos` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Public Disclosure** | `GET /public/ngos/{id}` | ✅ (Published only) | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Auth: Sign In** | `POST /auth/login` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Auth: Sign Out** | `POST /auth/logout` | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Auth: Current Identity** | `GET /auth/me` | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Auth: Change Password** | `POST /auth/change-password` | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Auth: Request Password Reset**| `POST /auth/request-password-reset` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Auth: Reset Password** | `POST /auth/reset-password` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **NGO: List Accessible** | `GET /organizations` | ❌ | ✅ (Own orgs) | ✅ (Own orgs) | ✅ (Scoped orgs) | ❌ | ✅ (All orgs) |
| **NGO: View Private Profile** | `GET /organizations/{id}` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped org) | ❌ | ✅ |
| **NGO: Create / Onboard** | `POST /organizations` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **NGO: Update Profile** | `PATCH /organizations/{id}` | ❌ | ✅ (Own org) | ❌ | ❌ | ❌ | ❌ |
| **Team: List Members** | `GET /organizations/{id}/members` | ❌ | ✅ (Own org) | ❌ | ❌ | ❌ | ✅ |
| **Team: Assign Member** | `POST /organizations/{id}/members` | ❌ | ✅ (Own org) | ❌ | ❌ | ❌ | ❌ |
| **Team: Revoke Member** | `DELETE /organizations/{id}/members/{mid}` | ❌ | ✅ (Protected) | ❌ | ❌ | ❌ | ❌ |
| **Admin: List Users** | `GET /admin/users` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Admin: Provision User** | `POST /admin/users` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Admin: View User Detail** | `GET /admin/users/{id}` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Admin: Activate/Disable User** | `PATCH /admin/users/{id}/status` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ (Non-self) |
| **Admin: Assign Platform Role** | `POST /admin/users/{id}/platform-roles` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Admin: Revoke Platform Role** | `DELETE /admin/users/{id}/platform-roles/{rid}` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ (Protected) |
| **Admin: List Reviewer Scopes** | `GET /admin/reviewer-assignments` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Admin: Assign Reviewer Scope**| `POST /admin/reviewer-assignments` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Admin: Revoke Reviewer Scope**| `DELETE /admin/reviewer-assignments/{aid}`| ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Projects: List / Detail** | `GET /organizations/{id}/projects[/{pid}]` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped) | ❌ | ❌ (404 Concealed) |
| **Projects: Create / Edit** | `POST/PATCH /organizations/{id}/projects` | ❌ | ✅ (Own org) | ✅ (Own org) | ❌ (403 Denied) | ❌ | ❌ (404 Concealed) |
| **Grants: List / Detail** | `GET /organizations/{id}/grants[/{gid}]` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped) | ❌ | ❌ (404 Concealed) |
| **Grants: Create / Edit** | `POST/PATCH /organizations/{id}/grants` | ❌ | ✅ (Own org) | ✅ (Own org) | ❌ (403 Denied) | ❌ | ❌ (404 Concealed) |
| **Funding Receipts: List / Add** | `GET/POST /organizations/{id}/grants/{gid}/receipts` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ Read / ❌ Write | ❌ | ❌ (404 Concealed) |
| **Budget Allocations: List / History** | `GET .../allocations`, `.../history` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped) | ❌ | ❌ (404 Concealed) |
| **Budget Allocations: Create / Revise**| `POST .../allocations`, `.../revisions` | ❌ | ✅ (Own org) | ✅ (Own org) | ❌ (403 Denied) | ❌ | ❌ (404 Concealed) |
| **Financial Summary & Audit** | `GET /organizations/{id}/financial-summary`, `/audit-events` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ (Org-scoped) | ❌ | ❌ (404 Concealed) |
| **Documents & Versions: List / Detail / Download** | `GET .../documents[/{did}[/versions[/{vid}/download]]]` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped to linked grant/project; 403 outside) | ❌ | ❌ (404 Concealed) |
| **Documents & Versions: Upload / Replace** | `POST .../documents`, `POST .../documents/{did}/versions` | ❌ | ✅ (Own org) | ✅ (Own org) | ❌ (403 Denied) | ❌ | ❌ (404 Concealed) |
| **Evidence Links: List / Link Target** | `GET/POST /organizations/{id}/evidence-links` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ Read (Scoped) / ❌ Write (403) | ❌ | ❌ (404 Concealed) |
| **Source Provenance: List / Create** | `GET/POST /organizations/{id}/sources`, `GET .../sources/{sid}` | ❌ | ✅ (`NGO_SUBMITTED` / `NOT_ASSESSED` only; 403 otherwise) | ✅ (`NGO_SUBMITTED` / `NOT_ASSESSED` only; 403 otherwise) | ✅ (Scoped; `REVIEWED_FOR_CONSISTENCY` / `EXTERNAL_SOURCE_OBSERVED` / `NOT_ASSESSED`) | ❌ | ❌ (404 Concealed) |
| **Expenditure Ledger & Corrections** | `GET/POST/PATCH .../expenditures`, `POST .../corrections` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ Read (Scoped) / ❌ Write (403) | ❌ | ❌ (404 Concealed) |
| **CSV Expenditure Imports** | `GET/POST .../imports`, `.../validate`, `.../commit`, `.../template` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ Org-scoped Read / ❌ Write & Grant-scoped (403) | ❌ | ❌ (404 Concealed) |
| **GrantTrace Reconciliation** | `POST .../grants/{gid}/reconciliations`, `POST .../reported-balances` | ❌ | ✅ (Own org) | ✅ (Own org) | ❌ (403 Denied) | ❌ | ❌ (404 Concealed) |
| **Reconciliation & Findings Read** | `GET .../reconciliations*`, `GET .../findings/{fid}`, `GET .../reported-balances` | ❌ | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped to assigned grant/org; 403 outside) | ❌ | ❌ (404 Concealed) |
| **Review Cases: Open from Finding** | `POST .../findings/{fid}/review-case`, `POST /review/cases` | ❌ (401 Unauth) | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped to finding) | ❌ (403 Denied) | ✅ (May set initial reviewer) |
| **Review Cases: Admin Metadata & Assign** | `GET /admin/review-cases`, `POST /review/cases/{id}/assign` | ❌ (401/403) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (403 Denied) | ✅ (Non-financial metadata only) |
| **Review Cases: Scoped Queue, Detail & Actions** | `GET /review/workload`, `GET /review/cases*`, `POST /review/cases/{id}/actions` | ❌ (401 Unauth) | ❌ (403 Denied) | ❌ (403 Denied) | ✅ (Assigned & Active Scope covering finding) | ❌ (403 Denied) | ❌ (403 unless assigned) |
| **Platform Admin: Operational Metrics** | `GET /admin/metrics` | ❌ (401) | ❌ (403) | ❌ (403) | ❌ (403) | ❌ (403) | ✅ (Aggregate telemetry only) |
| **Review Cases: NGO Clarifications & Response** | `GET /organizations/{id}/review-cases*`, `POST .../responses` | ❌ (404 Concealed) | ✅ (Own org; notes hidden) | ✅ (Own org; notes hidden) | ❌ (403 Read via `/review/cases`) | ❌ (404 Concealed) | ❌ (404 Concealed) |
| **Disclosures: Read Drafts & Eligible Facts** | `GET /organizations/{id}/disclosures*`, `.../eligible-facts` | ❌ (401/404) | ✅ (Own org) | ✅ (Own org; read-only) | ❌ (403 Denied) | ❌ (404 Concealed) | ❌ (404 Concealed) |
| **Disclosures: Create / Edit Draft & Items** | `POST/PATCH /organizations/{id}/disclosures*`, `.../items*` | ❌ (401) | ✅ (Own org; `draft`/`returned`) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (404 Concealed) | ❌ (404 Concealed) |
| **Disclosures: Submit for Moderation** | `POST /organizations/{id}/disclosures/{sid}/submit` | ❌ (401) | ✅ (Own org) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (404 Concealed) | ❌ (404 Concealed) |
| **Moderation: Queue, Detail & Decisions** | `GET /moderation/disclosures*`, `POST .../approve`, `.../return`, `.../retract` | ❌ (401) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (403 Denied) | ✅ (Non-draft snapshots; public fields only) | ❌ (403 Denied) |
| **P1 Project Milestones: Read** | `GET /organizations/{id}/projects/{pid}/milestones` | ❌ (401) | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped project) | ❌ (403/404) | ❌ (404 Concealed) |
| **P1 Project Milestones: Create / Edit** | `POST/PATCH /organizations/{id}/projects/{pid}/milestones*` | ❌ (401) | ✅ (Own org) | ✅ (Own org) | ❌ (403 Denied) | ❌ (403/404) | ❌ (404 Concealed) |
| **P1 Reporting Exports (CSV/JSON)** | `GET .../grants/{gid}/export`, `.../projects/{pid}/export` | ❌ (401) | ✅ (Own org) | ✅ (Own org) | ✅ (Scoped) | ❌ (403/404) | ❌ (404 Concealed) |
| **P1 Review Case Export (CSV/JSON)** | `GET /review/cases/{cid}/export` | ❌ (401) | ❌ (403 Denied) | ❌ (403 Denied) | ✅ (Assigned Reviewer) | ❌ (403 Denied) | ✅ (Metadata if permitted) |
| **AI Operations & Governance (`/admin/ai-ops`)** | `GET /admin/ai-ops/{overview,metrics}`, `POST .../models/{id}/{verify,rollback}` | ❌ (401) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (403 Denied) | ✅ (Policy, integrity, staging rollback; zero NGO ledgers) |
| **Admin External Integrations Ops (`/admin/integrations`)** | `GET /admin/integrations/{overview,providers,metrics}`, `PATCH .../providers/{k}`, `POST .../{health-check,notifications/dispatch}` | ❌ (401) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (403 Denied) | ❌ (403 Denied) | ✅ (Discovery catalog, D-16 policy gates, outbox; zero NGO financials) |
| **Inbound Signed Webhooks** | `POST /admin/integrations/providers/{k}/webhooks/inbound` | 🔒 (HMAC-SHA256 + replay window) | 🔒 (HMAC-SHA256) | 🔒 (HMAC-SHA256) | 🔒 (HMAC-SHA256) | 🔒 (HMAC-SHA256) | 🔒 (HMAC-SHA256) |
| **Org External References & Consent** | `GET/POST .../integrations/references`, `PATCH .../consent` | ❌ (401) | ✅ (Own org) | ✅ (Own org) | ✅ Read / ❌ Write (403) | ❌ (404 Concealed) | ❌ (404 Concealed) |
| **Org External Sync & Financial Observations** | `POST .../integrations/sync`, `GET .../observations`, `POST .../observations/{id}/review` | ❌ (401) | ✅ (Own org) | ✅ (Own org) | ✅ (Grant/Org scoped; human review) | ❌ (404 Concealed) | ❌ (404 Concealed) |

---

## 3. Core Security Rules & Invariants

1. **Deny by Default:** Any route or action without an explicit server-side grant is forbidden (403 Forbidden).
2. **Concealment of Unauthorized Resources:** When an unauthenticated or unauthorized user requests a private resource by ID, the API returns **404 Resource Not Found** rather than 403 Forbidden to prevent enumeration and existence disclosure.
3. **Strict Separation of Platform Admin from Financial Data:** `PLATFORM_ADMIN` manages users, platforms roles, and reviewer assignments, but has **no read or write access to private NGO financial transactions**.
4. **Last Admin Invariant:**
   - The last active `NGO_ADMIN` for an organization **cannot be revoked** (enforces `409 STATE_CONFLICT`).
   - The last active `PLATFORM_ADMIN` **cannot revoke their own role** or be revoked (enforces `409 STATE_CONFLICT`).
   - A `PLATFORM_ADMIN` cannot deactivate their own user account (`409 STATE_CONFLICT`).
5. **No Open Registration:** All accounts are created via authorized provisioning by `PLATFORM_ADMIN`.
6. **Rate Limiting & Brute-Force Lockout:** 5 consecutive failed sign-in attempts lock the account for 15 minutes (`429 ACCOUNT_LOCKED`).
7. **Append-Only Audit Trail:** All mutations (user provisioning, status changes, org onboarding, member assignment/revocation, platform role assignment/revocation, reviewer scope changes) generate immutable rows in `audit_events`.
8. **Step 04 Membership Expiry & Reviewer Scope Hardening (2026-12-27):** Active organization memberships must satisfy `revoked_at IS NULL`, `invitation_status == 'active'`, and unexpired `invitation_expires_at` (`active_membership_filters()`, `BUG-04-01`). Grant- and project-scoped reviewers are denied org-wide `profile-summary` (`BUG-04-02`), out-of-scope ProofExtract extractions (`BUG-04-03`), and out-of-scope external observation reviews (`BUG-04-04`). See [docs/pilot/ROLE_PERMISSION_MATRIX.md](file:///d:/Projects/TrustSetu360/docs/pilot/ROLE_PERMISSION_MATRIX.md).
