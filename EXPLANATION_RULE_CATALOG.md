# Explanation Rule Catalog — Phase 15.3 (`TEMPLATE_VERSION = "15.3.0"`)

All 6 deterministic GrantTrace rules (`RULESET_VERSION = "1.0.0"`) have dedicated templates in [templates.py](file:///d:/Projects/TrustSetu360/ml/src/ml/explanation/templates.py).

| Rule | Title | Calculation / Trigger Explained | Key Edge Cases Distinguished | Review Guidance Boundaries |
|---|---|---|---|---|
| **`RULE-01`** | Duplicate Invoice Reference | `COUNT(posted expenditures grouped by UPPER(TRIM(invoice_reference))) >= 2` | Single vs installment/split payments, missing evidence links | Explicitly notes matching references may be legitimate; no fraud or loss claim |
| **`RULE-02`** | Budget Category Overspend | `difference = SUM(posted_category_exp) - SUM(is_current_allocations)` | Missing allocation row treated as unavailable, distinct from explicit `INR 0.00` allocation | Prohibits recommending fund freezes or grant cancellation |
| **`RULE-03`** | Out-of-Period Expenditure | `expense_date < start_date OR expense_date > end_date` (inclusive boundaries) | Distinguishes `before start` vs `after end`, project vs grant boundaries | Notes approved extensions or typo corrections; no illegality assertion |
| **`RULE-04`** | Missing Required Evidence | Qualifying expenditure requires `>= 1` active `EvidenceLink` | `absent`, `awaiting_scanning` (`uploaded`/`scanning`), `quarantined`/`failed`, `storage_unavailable`, `not_configured`, ProofExtract OCR state (`unconfirmed_candidate` vs `human_confirmed`) | Storage outage & OCR errors never prove missing physical vouchers |
| **`RULE-05`** | Balance Mismatch | `difference = reported_amount - calculated_amount` (exact Decimal, no tolerance) | Covers all 5 `balance_type` concepts; distinguishes `remaining_received_funds` from verified bank balances; skips missing values cleanly | Preserves exact sign convention & historical snapshot drift notice |
| **`RULE-06`** | Invalid Transaction Input | Ingestion/CSV schema validation (`explain_invalid_input`) | `INVALID_AMOUNT`, `INVALID_CURRENCY`, `INVALID_DATE`, `PRECISION_EXCEEDED`, `MISSING_REQUIRED_FIELD` | Distinct from persisted findings; returns remediation steps without ledger writes |
