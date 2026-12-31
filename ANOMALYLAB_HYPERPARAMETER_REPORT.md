# ANOMALYLAB HYPERPARAMETER & THRESHOLD REPORT

- **Optimization Objective:** Maximize **Validation Average Precision (`val_ap`)** across `16` bounded `IsolationForest` configurations (`Optuna` evaluated and omitted in favor of deterministic bounded search).
- **Best Configuration (`trial` selected on `val`):** `n_estimators=300`, `max_samples=512`, `max_features=0.75`, `bootstrap=False` (`val_ap=0.2776`, `val_f1=0.3368`). Full 16-trial telemetry is persisted in [`ml/reports/anomalylab/anomalylab_full_report.json`](file:///d:/Projects/TrustSetu360/ml/reports/anomalylab/anomalylab_full_report.json).
- **Threshold Selection (`threshold_version = 15.5.0`):** Evaluated `percentile_95`, `review_capacity_5pct`, `fpr_constrained_5pct`, and `val_f1_max` on `val` ONLY; selected `val_f1_max` (`threshold = 0.061443`). This threshold is strictly an experimental synthetic cutoff.
