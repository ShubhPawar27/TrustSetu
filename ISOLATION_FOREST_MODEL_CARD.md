# ISOLATION FOREST MODEL CARD (`exp_15_5_001`)

- **Model Type:** `sklearn.ensemble.IsolationForest` (`n_estimators=300`, `max_samples=512`, `max_features=0.75`, `bootstrap=False`, `random_state=42`).
- **Score Convention:** `anomaly_score = -decision_function(X)` (higher = more unusual).
- **Selected Validation Threshold (`val_f1_max`):** `0.061443` (research-only; never a regulatory/compliance threshold).
- **Intended Use:** Offline synthetic research on prioritization of unusual expenditure shapes.
- **Prohibited Uses:** Fraud probability estimation, NGO trustworthiness scoring, automated financial holds, automated reviewer case creation, or public disclosure.
- **Key Limitations:** Flags `3/24` (`12.5%`) legitimate unusual emergency procurements on held-out test (`8/33 = 24.24%` on time-forward split) and misses `28/50` sparse-history positives (`<= 1` prior 30d tx).
