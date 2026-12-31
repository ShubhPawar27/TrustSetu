# FEATURE_ENGINEERING.md — Candidate Financial Feature Catalog

**Version:** `15.1.0` · **Implementation:** `ml/src/ml/features/financial_features.py` (`FeatureEngineer`)

---

## 1. Feature Engineering Guarantees

1. **Exact Decimal Input:** Monetary inputs are parsed with `decimal.Decimal`; log/ratio transforms convert to `float` only at feature-vector assembly time.
2. **Explicit Undefined Handling:** Division by zero (`award_amount == 0`, `allocated_amount == 0`), non-positive amounts (`amount <= 0`), and degenerate category dispersion (`MAD == 0`) return **`None`** — never `0.0` or arbitrary epsilon constants.
3. **Train-Only Fitting:** `FeatureEngineer.fit()` computes per-category medians, MADs, category vocabularies, and org correction rates strictly on the `train` split. Unseen categories map deterministically to `len(vocab)`.
4. **Causal Windowing:** Cumulative allocation utilization (`F03`) and 30-day transaction frequency (`F07`) filter strictly to prior/current dates (`<= exp_date` / `[exp_date - 30d, exp_date)`) to prevent future-information leakage.

---

## 2. Feature Catalog (12 Features)

| ID | Feature Key | Formula / Definition | Undefined (`None`) Condition | Leakage Risk Control |
|---|---|---|---|---|
| `F01` | `F01_log_amount` | `ln(1 + amount)` | `amount <= 0` | Point-in-time record value |
| `F02` | `F02_category_deviation` | `(amount - cat_median_train) / cat_mad_train` | `cat_mad_train` missing or `0` | Stats fit strictly on `train` split |
| `F03` | `F03_allocation_utilization` | `cumulative_posted_spend_to_date / allocated_amount` | `allocation_id` absent or `allocated_amount <= 0` | Excludes superseded & future dates |
| `F04` | `F04_receipt_coverage` | `grant_total_received / award_amount` | `award_amount <= 0` | Uses grant receipt total |
| `F05` | `F05_days_since_grant_start` | `(expenditure_date - grant_start_date).days` | Invalid/missing date | Deterministic calendar diff |
| `F06` | `F06_normalized_day_of_period` | `F05 / (grant_end_date - grant_start_date).days` | `duration <= 0` or invalid date | Uses approved grant period |
| `F07` | `F07_transaction_frequency_30d` | Count of same-grant expenditures in `[d - 30d, d)` | Invalid date | Strictly prior 30-day window |
| `F08` | `F08_has_invoice` | `1.0` if `invoice_reference` present else `0.0` | Never | Record-level boolean flag |
| `F09` | `F09_is_round_amount` | `1.0` if `amount % 1000 == 0` else `0.0` | Never | Modulo arithmetic on Decimal |
| `F10` | `F10_category_code` | Integer index in fixed training vocabulary (`0..5`, unseen=`6`) | Never | Fixed at `fit()` time |
| `F11` | `F11_correction_rate_org` | `org_superseded / org_total` (fit on `train`) | Unseen org in `val`/`test` -> `None` | Fit strictly on `train` split |
| `F12` | `F12_amount_to_grant_ratio` | `amount / award_amount` | `award_amount <= 0` | Point-in-time record ratio |

---

## 3. Explicitly Excluded Features

- Personal identities, email addresses, bank account details, or donor/beneficiary attributes.
- Future reviewer case outcomes (`review_cases.status`, `review_events`) or future disclosure retraction events.
- Any NGO trustworthiness, credibility, or fraud-propensity proxy.
