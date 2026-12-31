# TrustSetu360 × JANVISHWAS — Authenticated Browser QA Report (Step 06B)

**Date:** 2026-12-28  
**Tool:** `@playwright/test` `1.66.1` (`channel: 'chrome'`, headless Chromium, `1440x900` desktop + `375x812` mobile)  
**Runner:** `scripts/run_step06b_playwright.py` (`EXIT=0`, **`11 passed, 0 failed, 0 skipped` in `2.7m`**)  
**Isolation:** Disposable PostgreSQL DB `trustsetu_e2e_step06b` + disposable MinIO bucket `private-evidence-e2e-step06b` (both dropped cleanly after run; primary `trustsetu` & `private-evidence` untouched).  
**Credentials:** Random runtime ephemeral passwords set solely inside `trustsetu_e2e_step06b` and passed via child environment variables (`never logged or persisted`).

## 1. Journey-by-Journey Results

| Journey | Role(s) | Automated Checks Verified | Duration | Result | Screenshot |
|---|---|---|---|---|---|
| **Journey 10** | Anonymous Citizen | `/` (`1440x900` & `375x812` zero horizontal overflow), footer excludes `/demo`, `/ngos` excludes `[SYNTHETIC DEMO]`, `/ngos/11111111-...` (`₹12,00,000.00` / `₹7,60,000.00` + data table toggle), `...0999` graceful unavailable notice, `/ask` Hindi banner + English INR citations (`CIT-01`), `0` 5xx / console errors | `20.6s` | **VERIFIED** | `j10_home_desktop.png`, `j10_ask_grounded.png` |
| **Journey 01** | NGO Admin | Wrong password rejected (`401` + UI error), valid login redirects off `/login`, reload preserves session, logout clears access to `/dashboard/:orgId` (redirects back to `/login`) | `12.8s` | **VERIFIED** | — |
| **Journey 02** | NGO Admin | `/dashboard/:orgId` Compliance Readiness card + Notifications card (marks unread notification read if present), `/profile`, `/members`, `/sources`, `0` 5xx / console errors | `15.2s` | **VERIFIED** | `j02_ngo_dashboard.png` |
| **Journey 03** | NGO Finance | `/projects`, `/projects/:projectId` Export JSON/CSV visible, create milestone (`Step 06B PW Milestone`), reload persists from PostgreSQL, update milestone progress modal, `0` 5xx / console errors | `14.4s` | **VERIFIED** | `j03_project_milestone.png` |
| **Journey 04** | NGO Finance | `/grants` (`12,00,000`), `/grants/:grantId` Export JSON/CSV visible, `/expenditures` (`7,60,000`), `0` 5xx / console errors | `10.4s` | **VERIFIED** | `j04_grant_detail.png` |
| **Journey 05** | NGO Finance | `/documents` upload `step06b_ocr_invoice.pdf` (`766 B`) to isolated MinIO bucket, navigate inside `<main>` to UUID document detail page, ProofExtract panel rendered, trigger extraction when enabled | `12.6s` | **VERIFIED** | `j05_document_proofextract.png` |
| **Journey 06** | NGO Finance | `/imports` Multi-Format Data Ingestion & Universal Ingestion Panel loaded, clicked `Insert Manual Entry Template`, `0` 5xx / console errors | `8.4s` | **VERIFIED** | `j06_imports_page.png` |
| **Journey 07** | NGO Finance | `/reconciliations` GrantTrace rules & summary loaded, clicked finding detail if present, ExplainMyAlert panel check, `0` 5xx / console errors | `7.1s` | **VERIFIED** | `j07_reconciliation.png` |
| **Journey 08** | NGO Admin & Moderator | `/dashboard/:orgId/disclosures` loaded, signed out, signed in as `moderator@janvishwas.org`, `/moderation/disclosures` queue rendered inside `<main>`, `0` 5xx / console errors | `9.4s` | **VERIFIED** | `j08_ngo_disclosures.png`, `j08_moderator_queue.png` |
| **Journey 09** | Reviewer | `/review/dashboard` workload rendered, `/review/cases` queue loaded, opened case detail Export JSON check if listed, `0` 5xx / console errors | `8.7s` | **VERIFIED** | `j09_reviewer_dashboard.png` |
| **Journey 11 & 12** | Platform Admin | `/admin` (`Platform Overview` tab), `/admin/integrations`, `/admin/ai-ops` (`NO-GO`, `disabled`, registered models visible, clicked live `Verify SHA-256` -> HTTP `200`), `0` 5xx / console errors | `34.0s` | **VERIFIED** | `j11_admin_overview.png`, `j11_admin_integrations.png`, `j12_admin_ai_ops.png` |

## 2. Selector Defects Caught & Fixed While Building Playwright Suite

1. **Modal Submit Label (`Journey 05`):** Upload modal submit button is `"Upload Document"` (not `"Upload"`).
2. **Sidebar Link Collision (`Journey 05`):** Broad `/Step 06B E2E Proof Invoice|View/i` clicked `"View Public JANVISHWAS Portal →"` in the sidebar; scoped strictly to `page.locator('main')`.
3. **Mobile Hidden Label (`Journeys 08, 11`):** Broad `getByText(/Moderation|Admin/i).first()` matched the hidden mobile drawer badge; scoped strictly to `page.locator('main')`.
4. **ESM `__dirname` (`playwright.config.ts` & `step06b_journeys.pw.ts`):** `apps/web/package.json` uses `"type": "module"`; replaced with `path.dirname(fileURLToPath(import.meta.url))`.

## 3. Evidence Locations

- JSON report: `d:\Projects\TrustSetu360\docs\evidence\step06b\playwright-results.json`
- Screenshots (`14` PNG files): `d:\Projects\TrustSetu360\docs\evidence\step06b\screenshots\`
