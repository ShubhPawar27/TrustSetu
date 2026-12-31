# ANOMALYLAB FEATURE CATALOG (`schema_version = 15.5.0`)

Implemented in [`ml/src/ml/anomaly/features_v2.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/features_v2.py). All monetary ratios use `Decimal` / integer paise; undefined denominators return `NaN` (`None`) and are imputed strictly with `train` medians (`SimpleImputer(strategy="median")` + `RobustScaler()`).

| ID | Feature Key | Formula / Source | Causal & Leakage Guard |
|---|---|---|---|
| `F01` | `F01_transaction_amount` | `float(amount)` (`> 0`) | Point-in-time record value |
| `F02` | `F02_log_amount` | `ln(1 + amount)` | Point-in-time transform |
| `F03` | `F03_hist_comparable_median` | Train-split category median (`global_median` fallback) | Fit strictly on `train` |
| `F04` | `F04_amount_to_hist_median_ratio` | `amount / F03` | Denominator `<= 0` -> `NaN` |
| `F05` | `F05_hist_amount_deviation` | `(amount - F03) / cat_mad_train` | `MAD == 0` -> `NaN` |
| `F06` | `F06_rolling_tx_frequency_30d` | Same-grant posted tx count in `[d - 30d, d)` | Strictly prior window |
| `F07` | `F07_award_utilization` | Cumulative grant spend `<= d / award_amount` | Excludes future tx |
| `F08` | `F08_received_fund_utilization` | Cumulative grant spend `<= d / receipts <= d` | Uses `receipt_date <= d` |
| `F09` | `F09_budget_category_utilization` | Cumulative allocation spend `<= d / allocated_amount` | Excludes future tx |
| `F10` | `F10_hist_category_deviation` | Same-grant prior category `(amt - med) / mad` | Falls back to `F05` if `< 2` prior tx |
| `F11` | `F11_days_since_grant_start` | `(expenditure_date - grant_start_date).days` | Calendar difference |
| `F12` | `F12_days_until_grant_end` | `(grant_end_date - expenditure_date).days` | Calendar difference |
| `F13` | `F13_days_since_prev_comparable_tx` | Days since prior same-grant, same-category tx | `NaN` on first tx |
| `F14` | `F14_prev_matching_invoice_count` | Prior same-grant tx matching `invoice_reference` | Strictly prior tx only |
| `F15` | `F15_has_evidence_or_invoice` | `1.0` if `invoice_reference` non-empty else `0.0` | Record field only |
| `F16` | `F16_hist_correction_frequency` | Train-org superseded rate (or causal grant rate if unseen org) | No future corrections |

**Excluded:** `org_id`, `expenditure_id`, personal/bank identifiers, `label`, `scenario_code`, future transactions, and GrantTrace/reviewer outcomes.
