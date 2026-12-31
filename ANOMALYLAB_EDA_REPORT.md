# ANOMALYLAB EDA REPORT

**Source:** [`ml/reports/anomalylab/eda_summary.json`](file:///d:/Projects/TrustSetu360/ml/reports/anomalylab/eda_summary.json) (`medium` profile, `9,300` posted transactions).

- **Amount Distribution (INR):** `min = 506.54`, `p25 = 13,253.27`, `median = 26,285.76`, `mean = 29,049.83`, `p75 = 39,344.04`, `p95 = 49,445.40`, `max = 364,338.00`.
- **Grant Award Range (INR):** `min = 119,824.43`, `median = 2,521,283.30`, `max = 4,960,376.27` (`10` tx/grant).
- **Category Counts:** `programme=1,676`, `admin=1,618`, `equipment=1,568`, `travel=1,524`, `salaries=1,522`, `other=1,392`.
- **Scenario Counts:** `ordinary=8,696`, `authorized_emergency_procurement=140`, `duplicate_amount=75`, `missing_invoice_large=74`, `round_number_unusual=72`, `off_category_spike=68`, `admin_overspend=67`, `end_of_period_cluster=62`, `unassessed_incomplete_context=46`.
- **Missingness:** `invoice_reference` missing rate `16.02%`; all monetary/date fields `0.0%` missing.
- **Generated Plots:** `amount_histogram.png`, `amount_boxplot_by_category.png`, `scenario_distribution.png`, `temporal_distribution.png`, `feature_correlation_heatmap.png` under [`ml/reports/anomalylab/plots/`](file:///d:/Projects/TrustSetu360/ml/reports/anomalylab/plots/).
- **Synthetic Limitation:** Uniform grant tx density (`10` tx/grant) and synthetic multiplier injections do not capture real-world NGO seasonal heterogeneity or multi-year donor nuances.
