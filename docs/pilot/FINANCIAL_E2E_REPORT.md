# TrustSetu360 × JANVISHWAS — Financial End-to-End Verification Report (Step 09)

**Date:** 2026-12-30  
**Status:** **`VERIFIED`**

## 1. Automated Playwright E2E (`scripts/run_step08_playwright.py`, Exit `0`, `1.6m`)

Executed against isolated disposable clone `trustsetu_e2e_step08` + disposable MinIO bucket `private-evidence-e2e-step08` (`PROOFEXTRACT_ENABLED=true`, `AI_PROVIDER=disabled`), torn down cleanly in `finally`.

| Test Case | Verified Scope | Result | Time |
|---|---|---|---|
| `J01 & J02` | Admin user provisioning + Org Profile verification | **PASS** | `13.1s` |
| `J03, J04, J05, J15 & J16` | Grant creation (`+ Record Grant`), reload persistence, Funding Receipts, Expenditures (`₹7,60,000`), JSON report export | **PASS** | `21.5s` |
| `J06 & J07` | Invoice PDF upload + **live ProofExtract subprocess** + bounding boxes + human review UI | **PASS** | `14.0s` |
| `J08 & J09` | AnomalyLab `exp_15_5_001` & `exp_15_7_002` + live SHA-256 verify + Integrations taxonomy + Reviewer queue | **PASS** | `17.4s` |
| `J10–J14` | Disclosures, Moderator queue, Public Profile, Hindi/Marathi toggles, AskJANVISHWAS grounded citation (`1,200,000` / `1,000,000` / `760,000` / `240,000`, date `2026-12-02`) | **PASS** | `16.7s` |
| `J17` | Unauthenticated redirect, NGO blocked from `/admin/ai-ops`, cross-org denial | **PASS** | `4.2s` |
| `Viewports` | Zero horizontal overflow at `375px`, `768px`, `1366px`, `1920px` | **PASS** | `5.3s` |

## 2. Complete Step 09 Regression Suite

| Suite | Exit | Result | Duration |
|---|---|---|---|
| Backend `pytest` (`COVERAGE_CORE=sysmon`) | `0` | **`300 passed, 0 failed, 72 warnings`** (**`86%` coverage**, `12,901` stmts) | `205.44s` |
| Financial Integrity Unit Tests (`test_step09_financial_integrity.py`) | `0` | **`4 passed, 0 failed`** | `8.89s` |
| Backend `mypy src` | `0` | **`0` issues across `146` source files** | `24s` |
| Backend `ruff check src tests --statistics` | `1` | `1,556` advisories (`1,395` `E501`, `42` `S608`, `32` `E402`) | — |
| ML `pytest` | `0` | **`124 passed, 0 failed`** | `108.58s` |
| AskJANVISHWAS Step 09 Probes (`run_step09_ml_eval.py`) | `0` | **`8/8 PASS` (`100%`, up from `4/8`)** | `<1s` |
| Frontend `tsc` / `eslint` / `vitest` / `vite build` | `0` | `0` / `0` / `18/18` (`73/73` tests) / `9.78s` | `1m18s` |
| Security Scan (`scripts/security_check.py`) | `0` | **`7/7 PASS`** (`880` files scanned, `0` secrets) | `38s` |
| Local Stack (`start-local.ps1` + `check-health.ps1`) | `0` | Healthy (`db`, `minio`, `Alembic 0020`, `/health`, `/ready`, `/openapi.json`, `5173`) | `21s` |

## 3. Financial Edge Cases Verified in Automated Tests

- **CWAI Exact Arithmetic:** `1,200,000.00` award, `1,000,000.00` received, `760,000.00` posted (`240k+280k+140k+60k+40k`), `40,000.00` draft excluded, `4,250.50` void excluded, **`240,000.00`** remaining received funds.
- **Partial Release:** `award=1,000,000`, `receipt=350,000`, no posted exp → `undisbursed=650,000`, `recognized_expenditure=None`, `remaining_received_funds=None`.
- **Float Rejection:** `to_decimal_money(123.45)` raises `TypeError`.
- **Zero-Award Upstream IATI:** Emits `warning`, NOT `error`, so missing upstream commitments remain visible without corrupting validation.
- **Backup & Restore:** Verified previously in Step 03 (`restore_platform.py` golden assertions match exact `1200000.00` / `1000000.00` / `760000.00`); primary `trustsetu` preserved untouched throughout Step 09.
