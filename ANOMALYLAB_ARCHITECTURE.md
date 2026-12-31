# ANOMALYLAB ARCHITECTURE

1. **Isolation Boundary:** Lives strictly in `ml/src/ml/anomaly/`, `ml/artifacts/anomalylab/`, `ml/reports/anomalylab/`, and `ml/tests/`. Core `services/api/` has zero AnomalyLab endpoints, zero production model loading, and `AI_PROVIDER="disabled"`.
2. **Pipeline Modules:**
   - [`dataset_profiles.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/dataset_profiles.py): Configurable `small`/`medium`/`standard` synthetic profiles, 4-class labeling (`ordinary`, `injected_anomaly`, `legitimate_unusual`, `unknown`), org-grouped 70/15/15 splitting, and chronological time-forward splitting.
   - [`eda.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/eda.py): Summary statistics, missing-value analysis, and Matplotlib PNG distributions.
   - [`features_v2.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/features_v2.py): 16 causal features (`F01`–`F16`) + train-only `SimpleImputer(strategy="median")` + `RobustScaler()`.
   - [`baselines.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/baselines.py) & [`models.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/models.py): `Z-score`, `IQR`, `MAD`, `IsolationForest` tuning, `LOF`, `OneClassSVM`, `MLPRegressor` Autoencoder, and validation thresholding.
   - [`explainability.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/explainability.py) & [`error_analysis.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/error_analysis.py): Leave-one-feature-out median perturbation + FP/FN/legitimate-unusual diagnostics.
   - [`artifacts.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/artifacts.py), [`inference.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/inference.py), & [`mlops.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/mlops.py): SHA-256 verified `joblib` loading, batch CSV/Parquet/JSON scoring, and offline PSI/KS drift checks.
