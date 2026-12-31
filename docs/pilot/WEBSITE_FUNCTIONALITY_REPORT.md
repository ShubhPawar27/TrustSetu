# TrustSetu360 × JANVISHWAS — Website Functionality Report (Step 08)

**Date:** 2026-12-29

## 1. Key Step 08 UI/UX & Integration Improvements

1. **Admin External Integrations ([`AdminIntegrationsPage.tsx`](../../apps/web/src/pages/admin/AdminIntegrationsPage.tsx)):**
   - Added standardized Step 08 status taxonomy (`CONNECTED`, `AVAILABLE`, `API_KEY_REQUIRED`, `APPROVAL_REQUIRED`, `MANUAL_IMPORT_ONLY`, `UNAVAILABLE`, `ERROR`) mapped transparently alongside underlying classifications.
   - Visual QA catch fixed: mapped `PUBLIC_DATA_AVAILABLE` → **`AVAILABLE`** and `NO_PUBLIC_API` / `ACCESS_PENDING` / `GOVERNMENT_APPROVAL_REQUIRED` accurately (no longer mislabeled `UNAVAILABLE`).
2. **Admin AI Operations ([`AiOperationsPage.tsx`](../../apps/web/src/pages/admin/AiOperationsPage.tsx)):**
   - Added live **Step 07 AnomalyLab Benchmark Comparison table (`exp_15_7_002`)** backed by actual artifact JSON via `/api/v1/admin/ai-ops/overview`.
   - Added truthful **`ollama_local` loopback runtime probe** card under Optional LLM Provider Configuration Status.
   - Visual QA catch fixed: changed full-page skeleton guard from `if (loading)` → `if (loading && !overview)` so clicking `Verify SHA-256` keeps overview data visible while refreshing cleanly.
3. **API Types & Settings:**
   - Extended `AiOpsOverviewDto` in [`apps/web/src/lib/api.ts`](../../apps/web/src/lib/api.ts).
   - Added `EXT_IATI_SUBSCRIPTION_KEY` to [`services/api/src/trustsetu/core/config.py`](../../services/api/src/trustsetu/core/config.py).

## 2. Responsive Viewport Verification (Playwright, Native Chrome)

| Viewport | Resolution | Horizontal Overflow | Screenshot |
|---|---|---|---|
| Mobile | `375×812` | **None (`false`)** | `docs/evidence/step08/screenshots/viewport_home_mobile_375.png` |
| Tablet | `768×1024` | **None (`false`)** | `docs/evidence/step08/screenshots/viewport_home_tablet_768.png` |
| Laptop | `1366×768` | **None (`false`)** | `docs/evidence/step08/screenshots/viewport_home_laptop_1366.png` |
| Desktop | `1920×1080` | **None (`false`)** | `docs/evidence/step08/screenshots/viewport_home_desktop_1920.png` |

## 3. Branding & Accessibility Verification

- Official **TrustSetu** transparent logo rendered cleanly across desktop & mobile headers, hero, and footer (`#064E1B` dark green + `#FF9933` saffron orange + tagline *"Building Trust. Connecting Citizens. Empowering Governance."*).
- Zero `NYAYASETU` references anywhere in application code.
- Accessible data-table fallbacks, labeled form controls, and honest empty/disabled/unavailable states verified.
- Screenshot visual inspection notes: `j07_proofextract_live.png`, `j08_admin_integrations.png`, `j14_ask_grounded.png`, and `viewport_home_mobile_375.png` inspected directly. Note: pre-existing `j14_ask_grounded.png` displays a `₹20,000` arithmetic inconsistency from the seeded snapshot fixture (`1,000,000 - 780,000` vs stored `240,000`), documented in `REAL_DATA_DASHBOARD_REPORT.md` without altering primary `trustsetu`.
