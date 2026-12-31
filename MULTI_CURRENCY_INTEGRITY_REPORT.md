# Multi-Currency Financial Integrity Report — Phase 17.1

**Platform:** TrustSetu (`TrustSetu360 × JANVISHWAS`)  
**Authority:** `AGENTS.md §6`, `D-11` (`INR` operational default; non-`INR` permitted strictly on `international_development` / international public datasets with explicit conversion rules)

---

## 1. Currency & Decimal Audit Findings

| Domain Table / Scope | Currency Representation | Precision | Phase 17.1 Hardening Applied |
|---|---|---|---|
| `grants` (`real_world`: `850` `USD`, `1` `INR`) | ISO-4217 3-letter uppercase (`grant_currency_iso_check`) | `NUMERIC(18,2)` (`award_amount`, `sanctioned_amount`, `released_amount`, `refunds_amount`) & `NUMERIC(18,6)` (`inr_conversion_rate`) | Added nullable FX provenance columns in Migration `0019`: `fx_rate_source`, `fx_rate_effective_date`, `fx_conversion_direction`, `fx_rounding_policy`, `converted_inr_award_amount` |
| `funding_receipts` (`real_world`: `1,896` `USD`, `2` `INR`) | Explicit `receipt.currency` (`CHAR(3)`) | `NUMERIC(18,2)` | Fixed `_receipt_response()` in `grants/router.py` so `GET /grants/{id}/receipts` returns actual `receipt.currency` instead of hardcoded `"INR"` |
| `grant_installments` (`real_world`: `974` `USD`) | Explicit `installment.currency` (`CHAR(3)`) | `NUMERIC(18,2)` | Separated planned IATI commitments (`tcode = 2, 11`) from released disbursements (`tcode = 3`) and incoming receipts (`tcode = 1`) |
| `expenditures` (`real_world`: `2,100` `USD`, `8` `INR`) | Explicit `expenditure.currency` (`CHAR(3)`) | `NUMERIC(18,2)` | `list_expenditures()` summary checks distinct currencies; sets `"currency": "MIXED"` and `recognized_expenditure = None` rather than misleadingly summing heterogeneous currencies |
| `external_financial_adjustments` (`809` IATI rows) | Explicit `currency` (`CHAR(3)`) | `NUMERIC(18,2)` signed | Preserves signed USD adjustments (`-$1,603,488.00`) without fabricating INR conversions |

---

## 2. Safeguards Enforced in `calculations.py` & `grants/router.py`

1. **Zero Fabricated Exchange Rates:** All ingested World Bank (`350`) and UNICEF IATI (`500`) USD grants preserve `inr_conversion_rate = NULL` and `converted_inr_award_amount = NULL` until an institutional source rate is explicitly provided.
2. **Conversion Provenance & Deterministic Rounding:** When an organization records an international grant with `inr_conversion_rate > 0`, `grants/router.py` stores `fx_rate_source`, `fx_rate_effective_date`, `fx_conversion_direction = 'foreign_to_inr'`, `fx_rounding_policy = 'ROUND_HALF_UP_2DP'`, and exact `Decimal` product `converted_inr_award_amount` quantized to `0.01` (`ROUND_HALF_UP`).
3. **No Cross-Currency Direct Addition:** `get_organization_financial_summary()` in [`calculations.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/accounting/calculations.py) emits `totals_by_currency` grouped strictly by ISO currency. When `len(currencies_seen) > 1`, it sets `mixed_currencies = True`, `currency = "MIXED"`, and keeps flat cross-currency totals explicitly `None`.
4. **No Double-Counting Across Lifecycle Stages:** Public commitments (`IATI 2 / 11` → `grant_installments` planned), disbursements (`IATI 3` → `grant_installments` released), incoming cash (`IATI 1` → `funding_receipts`), and expenses (`IATI 4` → `expenditures`) remain structurally separated and are never summed into combined totals.
