# FRONTEND_FUNCTIONAL_AUDIT.md — TrustSetu360 × JANVISHWAS UI & Workflow Audit

**Date:** 2026-12-02 · **Build:** Vite `5.4.21` (`814` modules transformed in `9.06s`) · **Tests:** Vitest `53/53` across `13` files · **ESLint:** `0` warnings (`--max-warnings 0`) · **TSC:** `0` errors

---

## 1. Workspace & Screen Verification Inventory

| Role / Workspace | Primary Routes | Phase 15.7 Enhancements & Verified Controls | Test / Browser Evidence |
|---|---|---|---|
| **Citizen (JANVISHWAS)** | `/`, `/explore`, `/ngos/:id`, `/ask` | Verified-language fallback banner when toggling `हिन्दी`/`मराठी` in `AskAssistantPanel.tsx`; grounded INR cards + `[CIT-xx]` provenance links; mobile `375px` responsive layout; safe unavailable view on unpublished/retracted `404` | `phase15_4.test.tsx`, `phase15_7.test.tsx`, `phase13.test.tsx`, Edge CDP `J1.1`–`J1.5` (`0` overflow) |
| **NGO Admin & Finance** | `/dashboard/:orgId/*` (Projects, Grants, Expenditures, Imports, Documents, Reconciliations, Clarifications, Disclosures, Profile, Members) | **P1 Project Milestones** card + `+ Add Milestone` modal + inline completion toggle (`ProjectDetailPage.tsx`); **Export Summary (CSV)** (`GrantDetailPage.tsx`) & **Export Report (CSV)** (`ProjectDetailPage.tsx`); **ProofExtract `bbox` coordinates** + immutable suggestion comparison (`ProofExtractPanel.tsx`) | `phase15_2.test.tsx`, `phase15_7.test.tsx`, `phase7`–`phase12` Vitest, Edge CDP `J2.1`–`J2.3` (`03_ngo_project_milestones_modal.png`) |
| **Institutional Reviewer** | `/review/dashboard`, `/review/cases`, `/review/cases/:id` | **Export Case (CSV)** button (`CaseDetailPage.tsx`), `ExplainMyAlertPanel` deterministic explanation + editable suggested clarification question prefill (`Ask` human confirmation required before submitting) | `phase11.test.tsx`, `phase15_3.test.tsx`, Edge CDP `J3` |
| **Publication Moderator** | `/moderation/disclosures`, `/moderation/disclosures/:id` | Public-only preview parity, source metadata checklist, explicit approve/return/retract modal confirmation | `phase12.test.tsx`, Edge CDP `J4` |
| **Platform Admin** | `/admin`, `/admin/ai-ops` | Restricted **AI Operations & Governance** workspace (`AiOperationsPage.tsx`, nav link in `AdminShell.tsx`): `Production AI: NO-GO` banner, safety posture cards, `D-17`–`D-22` pending register, 10-capability policy matrix, registered models table, live `Verify SHA-256`, staging `Rollback` modal, immutable lifecycle audit log, bounded latency telemetry. Zero private NGO ledger access | `phase15_7.test.tsx`, Edge CDP `J5` (`04_admin_ai_ops_verified.png`) |

---

## 2. Design & Safety Contract Checks

- Every visible action maps to an authorized backend endpoint; no fake buttons or mocked local persistence.
- `Card` prop contract fixed (`headerAction` on `ProjectDetailPage.tsx`, verified via `tsc --noEmit`).
- Mobile `375px` visual note: public top nav `Sign in` wraps cleanly onto two lines without horizontal overflow (`scrollWidth: 388 == innerWidth: 388`).
- `US-16` Donor/CSR dashboard deliberately omitted from navigation and routes (`PRD §25 D-05` Pending).
