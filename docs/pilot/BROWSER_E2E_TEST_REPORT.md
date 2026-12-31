# TrustSetu360 × JANVISHWAS — Browser E2E Test Report (Step 06)

**Date:** 2026-12-28  
**Frontend:** `http://localhost:5173` (Vite dev server)  
**Backend (Public Pass):** `http://127.0.0.1:8000` (FastAPI with `WindowsSelectorEventLoopPolicy`, `trustsetu`, `AI_PROVIDER=disabled`)  
**Browser Tool:** Antigravity built-in browser subagent (`6bff3ad7-43ad-44cb-becc-b9b7e13c995f` public pass; `377d116a-a045-4bef-8f02-31aab00a89b6` auth gate check)

## 1. Execution Summary

| Journey | Scope | Browser Status | Alternative Automated Coverage |
|---|---|---|---|
| **Journey 10** | Public Citizen Portal (`/`), Directory (`/ngos`), Real-World Profile (`/ngos/11111111-...`), Unavailable Profile (`...0999`), AskJANVISHWAS (`/ask` English & Hindi), `/guide`, `/privacy`, `/login` (read-only), Swagger (`/api/v1/docs`) | **PASS** (Desktop `1440x900` & Mobile `375x812`) | `test_phase13_janvishwas.py`, `test_phase15_4_askjanvishwas.py`, `phase13.test.tsx`, `phase15_4.test.tsx` |
| **Journeys 01–09, 11–12** | Authenticated interactive UI click-throughs (NGO Admin, NGO Finance, Documents/ProofExtract OCR, Imports/ExplainValidation, GrantTrace/ExplainMyAlert, Disclosures, Reviewer, Moderator, Platform Admin) | **NOT RUN (Paused at `/login`)** | `verify_backend.bat --isolated-e2e` (`21/21`), `verify_tenant_isolation.bat` (`8/8`), Backend pytest (`296/296`), Frontend Vitest (`73/73`) |

> **Why Journeys `01`–`09` and `11`–`12` were not clicked through interactively:**  
> To preserve primary `trustsetu` data, a disposable clone `trustsetu_e2e_step06` was created with valid upload fixtures (`step06_ocr_invoice.pdf`, `step06_expenditures.csv`), and the browser verifier navigated to `http://localhost:5173/login` with `admin@communitywater.org` pre-filled. Per agent security policy, credentials/passwords are omitted from browser subagent prompts and authentication checks are never bypassed; after reloading `/login`, `/api/v1/auth/me` remained `401 Unauthorized`. The temporary E2E servers were stopped and the disposable `trustsetu_e2e_step06` clone was dropped cleanly, leaving primary `trustsetu` untouched (`343` orgs, `1,102` projects, `1,151` grants, `3,648` receipts, `3,608` expenditures, `25` notifications).

## 2. Verified Findings — Journey 10 (Public Citizen Portal)

Host-verified origins: `http://localhost:5173`, `http://127.0.0.1:8000` (no blocked origins).  
Console errors across all visited pages: **`0`**. HTTP `500` responses: **`0`**.  
Expected non-2xx responses: `GET /api/v1/auth/me` -> `401` (signed-out citizen session), `GET /api/v1/public/ngos/00000000-0000-0000-0000-000000000999` -> `404` (expected missing profile).

1. **Home (`http://localhost:5173/` — `1440x900` & `375x812`)**:
   - Title: `TrustSetu – Bridging Citizens and Governance`.
   - Rendered TrustSetu emblem/wordmark, tagline `"Building Trust. Connecting Citizens. Empowering Governance."`, and live API record `"Community Water Access Initiative"` (`Maharashtra · Amravati · Rural Water & Sanitation`, period `2026-04-01 to 2027-03-31`, published `2 Dec 2026`).
   - Analytics section `"Published Disclosures by Sector & Geography"` showed `1 approved real-world snapshot(s)` (`Rural Water & Sanitation · 1`, `Maharashtra · 1`); zero `[SYNTHETIC DEMO]` organizations appeared.
   - Step 06 footer fix verified: `Explore NGOs`, `Ask JANVISHWAS`, `Reader’s guide & FAQ`, `Disclosure privacy`, and `Workspace access` present; `"Simulated workspace"` (`/demo`) link removed.
   - Mobile `375x812`: zero horizontal overflow (`360px` container within `375px` viewport, horizontal scroll delta `0`).
2. **Public NGO Directory (`http://localhost:5173/ngos`)**:
   - All `7` filters/facets rendered (`NGO Name`, `State`, `District`, `Sector`, `Sort Order`, `Financial Year`, `Funding Type`); `1 published NGO found · Page 1 of 1` (`Community Water Access Initiative`), zero synthetic orgs.
3. **Published Transparency Profile (`http://localhost:5173/ngos/11111111-1111-1111-1111-111111111111`)**:
   - Snapshot `v1`, `₹12,00,000.00` approved award, `₹10,00,000.00` funding received, `₹7,60,000.00` recognized expenditure, source attribution labels, and explicit non-certification disclaimer.
   - Both accessible `View data table` toggles switched cleanly to `Show bar chart` and rendered HTML `<table>` equivalents.
   - Unavailable ID `00000000-0000-0000-0000-000000000999` rendered graceful alert `"Published NGO profile unavailable"` without crashing.
4. **AskJANVISHWAS (`http://localhost:5173/ask` — `1440x900` & `375x812`)**:
   - `हिन्दी` toggle displayed the verified English fallback/multilingual note banner.
   - Grounded English query `"What is the total expenditure and funds received by Community Water Access Initiative?"` returned `POST /api/v1/public/questions` `200` with `INR 1,200,000.00` `[CIT-01]`, `INR 1,000,000.00` `[CIT-02]`, `INR 760,000.00` `[CIT-03]`, `INR 240,000.00` `[CIT-04]`, and citations `[CIT-01]`–`[CIT-05]`.
   - Out-of-scope query `"Which verified NGOs exist?"` returned `200` with safe `"Outside Public Scope"` refusal and zero fabricated claims.
   - Mobile `375x812`: zero horizontal overflow.
5. **Static Pages & Swagger**:
   - `/guide` (`Reading a public disclosure`), `/privacy` (`Public disclosure privacy`), `/login` (`Sign in to TrustSetu`, `Forgot password?` -> `/reset-password`), and `http://127.0.0.1:8000/api/v1/docs` (`TrustSetu360 × JANVISHWAS API 0.1.0 OAS 3.1`) all rendered cleanly.

## 3. Evidence Artifact Path

- Host-verified latest screenshot from Journey 10 run: `C:/Users/Dell/.gemini/antigravity/brain/45925ccc-df19-475a-a08d-5503d1c0319b/browser_evidence/6bff3ad7-43ad-44cb-becc-b9b7e13c995f/final_step_26.png`
