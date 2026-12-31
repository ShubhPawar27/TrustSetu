# ANOMALYLAB ERROR ANALYSIS

From [`ml/src/ml/anomaly/error_analysis.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/error_analysis.py) on `test` (`n=1,500`):

- **False Negatives (`29` total) by Scenario:** `duplicate_amount=9`, `end_of_period_cluster=6`, `round_number_unusual=5`, `admin_overspend=4`, `missing_invoice_large=3`, `off_category_spike=2`.
- **Sparse History Weakness:** `28/50` positive anomalies with `<= 1` prior 30-day transaction were missed (`F06 <= 1.0`), showing tree isolation weakens when grant history is sparse.
- **Rare Category False Positives:** `11/446` negative `admin`/`other` records were flagged.
- **Legitimate Unusual False Positives (`3/24`):** Authorized emergency procurements (`INR 109,738.66`, `142,173.44`, `123,364.26` — all `has_invoice=True`) were flagged due to high amount/category deviation, proving human review is mandatory.
- **GrantTrace Overlap:** `12/250` records carrying invoice-missing/duplicate heuristic signals were flagged by `IsolationForest` (descriptive comparison only; GrantTrace rules are not ground truth).
- **Drift Check (`train` vs `test`):** Score PSI `1.9157`, KS `0.3635` (`auto_retrain_enabled=False`, `auto_promote_enabled=False`).
