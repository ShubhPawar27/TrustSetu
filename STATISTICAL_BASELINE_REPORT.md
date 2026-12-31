# STATISTICAL BASELINE REPORT (`Z-score`, `IQR`, `MAD`)

Implemented in [`ml/src/ml/anomaly/baselines.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/baselines.py), fit strictly on `train` `F02_log_amount` grouped by `category` with explicit zero-variance / zero-IQR / zero-MAD guards.

| Baseline | Val AP | Val F1 | Test AP | Test F1 | Test ROC-AUC | Test `legitimate_unusual` FPR |
|---|---|---|---|---|---|---|
| **Z-score** | `0.0855` | `0.1176` | `0.1126` | `0.1343` | `0.7570` | `0.0000` (`0/24`) |
| **IQR** | `0.0786` | `0.0672` | `0.0998` | `0.1061` | `0.7518` | `0.0000` (`0/24`) |
| **MAD** | `0.0716` | `0.0504` | `0.0836` | `0.0758` | `0.7270` | `0.0000` (`0/24`) |

*Observation:* Univariate amount baselines achieve `0.0000` FPR on `legitimate_unusual` transactions at their validation-selected thresholds, but miss multi-feature anomalies (`admin_overspend`, `end_of_period_cluster`, `missing_invoice_large`), yielding lower AP (`0.0836`–`0.1126`) than `IsolationForest` (`0.3296`).
