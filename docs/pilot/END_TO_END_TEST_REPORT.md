# TrustSetu360 × JANVISHWAS — End-to-End Test Report (Step 08)

**Date:** 2026-12-29  
**Browser Engine:** Native Google Chrome via `@playwright/test` (`1.66.1`), isolated disposable DB `trustsetu_e2e_step08` + disposable MinIO bucket `private-evidence-e2e-step08` (`PROOFEXTRACT_ENABLED=true`, `AI_PROVIDER=disabled`).  
**Orchestrator:** [`scripts/run_step08_playwright.py`](../../scripts/run_step08_playwright.py) | **Spec:** [`apps/web/e2e/step08_e2e.pw.ts`](../../apps/web/e2e/step08_e2e.pw.ts).

## 1. Playwright E2E Results (`STEP08-E2E: 7/7 PASSED`, Exit `0`, `1.1m`)

| Test Case | Journeys Covered | Result | Time | Key Evidence |
|---|---|---|---|---|
| `J01 & J02` | Register/provision test NGO user (Admin UI), Org Profile check | **PASS** | `7.8s` | `POST /api/v1/admin/users` `<300`, `j02_org_profile.png` |
| `J03, J04, J05, J15 & J16` | Record Grant (`+ Record Grant`), persist across `reload()`, Funding Receipts UI, Expenditures Ledger, Report Export JSON | **PASS** | `8.9s` | `j04_grant_receipts.png`, `j05_expenditures.png` |
| `J06 & J07` | Upload evaluation invoice PDF (`step08_eval_invoice.pdf`), execute **live ProofExtract subprocess**, display bounding boxes & field review UI | **PASS** | `8.2s` | `POST .../extractions` persisted (`291592b0-...`), `GET` `HTTP 200`, `j07_proofextract_live.png` |
| `J08 & J09` | AnomalyLab `exp_15_5_001` & `exp_15_7_002` table + live SHA-256 verify (`POST .../verify` `200 OK`), Integrations standardized taxonomy, Reviewer queue | **PASS** | `18.7s` | `j08_admin_ai_ops.png`, `j08_admin_integrations.png`, `j09_reviewer_cases.png` |
| `J10, J11, J12, J13 & J14` | NGO Disclosures, Moderator Queue, Public Profile, Hindi/Marathi language toggles, AskJANVISHWAS grounded citation (`[CIT-01]`) | **PASS** | `8.7s` | `j12_public_profile.png`, `j14_ask_grounded.png` |
| `J17` | Unauthenticated `/dashboard/*` → `/login`, NGO blocked from `/admin/ai-ops`, cross-org UUID denied | **PASS** | `3.7s` | Zero `5xx` errors |
| `Responsive Viewports` | Horizontal overflow audit across **`375px`, `768px`, `1366px`, `1920px`** | **PASS** | `4.5s` | Zero horizontal overflow; 4 viewport screenshots captured |

## 2. Full Step 08 Regression Matrix

| Check | Result | Time | Notes |
|---|---|---|---|
| **Backend `pytest` (`COVERAGE_CORE=sysmon`)** | **`296 passed, 0 failed, 72 warnings`** (Exit `0`) | `291.45s` | **True async coverage: `86%`** (`12,801` stmts, `1,813` missed) |
| **Backend `mypy src`** | **`0` issues in `145` files** (Exit `0`) | `9s` | Fixed 9 strict annotations in `ai_governance/router.py` |
| **Backend `ruff check src tests --statistics`** | `1,533` advisories (`1,372` `E501`, `42` `S608`, `32` `E402`) | — | Non-blocking baseline debt |
| **ML `pytest`** | **`124 passed, 0 failed`** (Exit `0`) | `99.45s` | Includes Step 07 & MLOps concurrency tests |
| **Frontend `tsc --noEmit`** | **PASS** (Exit `0`) | — | Clean after Step 08 edits |
| **Frontend `eslint src`** | **PASS** (Exit `0`) | — | Clean after Step 08 edits |
| **Frontend `vitest run`** | **`18/18` files, `73/73` tests PASS** (Exit `0`) | — | Run before minor UI status/skeleton tweaks (re-verified by `tsc`/`eslint`/`vite build`) |
| **Frontend `vite build`** | **PASS** (Exit `0`) | `10.72s` | Clean production bundle (`FE_RECHECK TSC=0 ESLINT=0 BUILD=0`) |
| **Security Scan (`scripts/security_check.py`)** | **`7/7` PASS** (Exit `0`) | `42s` | `866` files scanned, `0` secrets found |
| **Live AI/ML Smoke (`scripts/verify-models.ps1`)** | **`4/4` PASS (`all_ok: true`)** (Exit `0`) | `47s` | AnomalyLab, AskJANVISHWAS EN/HI/MR, ExplainMyAlert/Ollama probe, ProofExtract |
| **One-Command Startup (`start-local.ps1` + `check-health.ps1`)** | **PASS** (Exit `0`) | `23s` | Live on `http://localhost:5173` & `http://127.0.0.1:8000` |
| **Primary `trustsetu` Isolation** | **PASS** | — | Disposable `trustsetu_e2e_step08` & `private-evidence-e2e-step08` deleted in `finally` |
