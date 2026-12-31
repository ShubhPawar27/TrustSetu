# ANOMALYLAB EXPLAINABILITY REPORT

- **Method:** [`ml/src/ml/anomaly/explainability.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/explainability.py) computes exact leave-one-feature-out train-median replacement perturbation deltas (`score_orig - score_perturbed`) alongside raw feature values and `train` median/IQR statistics.
- **SHAP Evaluation:** `shap` is not installed (`None`); deterministic perturbation on the `16`-feature `IsolationForest` pipeline avoids external C++ build/version drift while preserving exact additive sensitivity metadata.
- **Safety & Non-Causation:** Every explanation lists explicit `legitimate_alternative` hypotheses (e.g., authorized bulk procurement, advance pre-financing, split tranche payments) and explicitly prohibits causal or fraud claims.
