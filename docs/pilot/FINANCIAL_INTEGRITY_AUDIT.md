# TrustSetu360 × JANVISHWAS — Financial Integrity Audit (Step 09)

**Date:** 2026-12-30  
**Scope:** Primary PostgreSQL `trustsetu` (read-only audit across all `343` orgs, `1,151` grants, `3,648` receipts, `2,724` installments, `3,608` expenditures, `809` external adjustments).  
**Status:** **`VERIFIED`** for `real_world` INR / core ledger invariants · **`PARTIALLY_VERIFIED`** for upstream IATI zero-commitment rows & `synthetic_demo` generator USD/INR sizing.

## 1. Automated 13-Point PostgreSQL Integrity Audit

| Check Name | Issues Found | Classification | Root Cause / Action |
|---|---|---|---|
| `synthetic_published_snapshots` | **`0`** | `VERIFIED` | Zero synthetic leakage into `JANVISHWAS` |
| `grant_date_inverted` | **`0`** | `VERIFIED` | All `end_date >= start_date` |
| `negative_or_zero_receipts` | **`0`** | `VERIFIED` | All positive |
| `negative_or_zero_expenditures` | **`0`** | `VERIFIED` | All non-void positive |
| `receipt_currency_mismatch` | **`0`** | `VERIFIED` | Strict currency match with grant |
| `expenditure_currency_mismatch` | **`0`** | `VERIFIED` | Strict currency match with grant |
| `org_mismatch_receipt_grant` | **`0`** | `VERIFIED` | Composite tenant FKs hold |
| `org_mismatch_exp_grant` | **`0`** | `VERIFIED` | Composite tenant FKs hold |
| `duplicate_tx_refs_same_org` | **`0`** | `VERIFIED` | Unique per organization |
| `dup_receipt_refs_same_grant` | **`0`** | `VERIFIED` | Unique per grant |
| `negative_or_zero_grants` | **`40`** | `PARTIALLY_VERIFIED` | **All 40** are `real_world | USD` (`award_amount = 0.00`) from upstream IATI/World Bank records omitting commitment totals — flagged `warning` (not error) by `integrity_audit.py` |
| `receipts_exceed_award` | **`155`** | `PARTIALLY_VERIFIED` | `75` `real_world | USD` (incl. 40 zero-commitment activities), `71` `synthetic_demo | INR`, `9` `synthetic_demo | USD` |
| `posted_exp_exceed_award` | **`42`** | `PARTIALLY_VERIFIED` | `12` `real_world | USD`, `30` `synthetic_demo | USD` (synthetic generator assigned INR-scale expenses to USD grants) |

## 2. Anti-Double-Counting & Decimal Precision Controls

- **Exact `Decimal` only:** `to_decimal_money()` rejects `float` with `TypeError` (verified by `test_step09_financial_integrity.py`).
- **Installments vs Receipts:** `grant_installments` holds `2,724` rows (`1,400` marked `received`), while `funding_receipts` holds `3,648` rows. `calculations.py` sums **`funding_receipts` only**, preventing double-counting.
- **Currency Segregation:** Verified SQL totals by `(environment_scope, currency)` — zero cross-currency summation:
  - `real_world | INR`: `1` grant (`1,200,000.00`), received `1,000,000.00`, posted exp `760,000.00`
  - `real_world | USD`: `850` grants (`78,276,544,698.00`), received `99,420,242.00`, posted exp `238,569,097.00`
  - `synthetic_demo | INR`: `270` grants (`3,720,500,000.00`), received `3,631,483,333.20`, posted exp `58,371,424.00`
  - `synthetic_demo | USD`: `30` grants (`2,818,000.00`), received `2,762,999.90`, posted exp `7,116,980.00`
- **External Financial Adjustments (`809` rows, `mapping_version='2.0.0'`, `0` superseded, Forced RLS enabled):**
  - Type `11` → `commitment_reduction`: `256` (`-387,626.00 USD`)
  - Type `2` → `commitment_reduction`: `233` (`-331,915.00 USD`)
  - Type `1` → `cash_refund`: `187` (`-217,131.00 USD`)
  - Type `4` → `expenditure_adjustment`: `133` (`-666,816.00 USD`)
- **Formatting Note:** `AskAssistantPanel` / `answer_engine.py` uses international grouping (`INR 1,200,000.00`), while `NgoTransparencyProfilePage` uses Indian grouping (`₹12,00,000.00`). Both represent exact identical `Decimal` values.

## 3. New Automated Audit Module

Implemented [`services/api/src/trustsetu/modules/accounting/integrity_audit.py`](../../services/api/src/trustsetu/modules/accounting/integrity_audit.py) + [`services/api/tests/unit/test_step09_financial_integrity.py`](../../services/api/tests/unit/test_step09_financial_integrity.py) (`4/4 PASSED`).
