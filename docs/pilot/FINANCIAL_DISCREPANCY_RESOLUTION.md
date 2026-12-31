# TrustSetu360 × JANVISHWAS — ₹20,000 Financial Discrepancy Resolution (Step 09)

**Date:** 2026-12-30  
**Status:** **`VERIFIED` — FALSE ALARM / VISUAL MISREADING (ZERO DATABASE OR ACCOUNTING ERROR)**  
**Organization:** `Community Water Access Initiative` (`11111111-1111-1111-1111-111111111111`, `environment_scope = 'real_world'`)

## 1. Exact Root Cause Investigation

Read-only inspection of primary PostgreSQL (`trustsetu`, Alembic `0020`), seed source [`scripts/seed_demo.py`](../../scripts/seed_demo.py), snapshot projection logic, [`ml/src/ml/retrieval/answer_engine.py`](../../ml/src/ml/retrieval/answer_engine.py), and a zoomed PIL crop of `docs/evidence/step08/screenshots/j14_ask_grounded.png` saved to [`docs/evidence/step09/j14_expenditure_zoom.png`](../evidence/step09/j14_expenditure_zoom.png) proved **zero discrepancy exists**:

| Record Source | Grant Award | Funds Received | Recognized (Posted) Expenditure | Remaining Received Balance |
|---|---|---|---|---|
| PostgreSQL `grants` (`aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa`) | `1,200,000.00 INR` | — | — | — |
| PostgreSQL `funding_receipts` (`2` rows: `600,000.00` + `400,000.00`) | — | `1,000,000.00 INR` | — | — |
| PostgreSQL `expenditures` (`status='posted'`, `5` rows: `240k + 280k + 140k + 60k + 40k`) | — | — | **`760,000.00 INR`** | **`240,000.00 INR`** |
| PostgreSQL `public_snapshot_items` (`99999999-...`, `v1`) | `1,200,000.00 INR` | `1,000,000.00 INR` | **`760,000.00 INR`** | — |
| `AskJANVISHWAS` `answer_engine.py` (`recv_dec - exp_dec`) | `1,200,000.00 INR` | `1,000,000.00 INR` | **`760,000.00 INR`** | **`240,000.00 INR`** |
| Step 08 E2E assertion (`step08_e2e.pw.ts:274`) | — | — | Asserted `/760,000\.00/` (**PASS**) | — |
| Zoomed screenshot [`j14_expenditure_zoom.png`](../evidence/step09/j14_expenditure_zoom.png) | `INR 1,200,000.00` | `INR 1,000,000.00` | **`INR 760,000.00`** | **`INR 240,000.00`** |

**Excluded non-posted CWAI rows (correctly NOT counted in `Recognized Expenditure`):**
- `2` `draft` rows (`25,000.00` RULE-03 out-of-period + `15,000.00` RULE-01 duplicate invoice = `40,000.00 INR`)
- `1` `void` row (`4,250.50 INR`)

**Why the false alarm occurred:** In the downscaled full-page Step 08 screenshot `j14_ask_grounded.png`, the glyph `6` in `INR 760,000.00` visually resembled an `8`, causing a manual reading of `780,000.00` (`1,000,000 - 780,000 = 220,000`). Primary `trustsetu` required **zero modification** and no republication was necessary.

## 2. Preventive Fixes & Regression Tests Implemented

1. Created deterministic Decimal audit module [`services/api/src/trustsetu/modules/accounting/integrity_audit.py`](../../services/api/src/trustsetu/modules/accounting/integrity_audit.py).
2. Added regression tests [`services/api/tests/unit/test_step09_financial_integrity.py`](../../services/api/tests/unit/test_step09_financial_integrity.py) (`4/4 PASSED`, `STEP09_FIN_UNIT=0`) asserting exact `1,200,000 / 1,000,000 / 760,000 / 240,000` CWAI math and automatic detection of stale snapshot mismatches (`STALE_SNAPSHOT_EXPENDITURE_TOTAL`).
3. Cleaned raw ISO timestamp rendering in [`AskAssistantPanel.tsx`](../../apps/web/src/features/askjanvishwas/components/AskAssistantPanel.tsx) (`fact.source_date.slice(0, 10)` → `2026-12-02`) to improve financial card readability. Verified in refreshed `docs/evidence/step08/screenshots/j14_ask_grounded.png`.
