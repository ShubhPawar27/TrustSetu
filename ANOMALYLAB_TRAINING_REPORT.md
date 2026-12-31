# ANOMALYLAB TRAINING REPORT (`exp_15_5_001`)

- **Hardware / Runtime:** Windows 11 (`8` CPU cores), Python `3.13.7`, `scikit-learn==1.9.1`, `numpy==2.5.5`, `pandas==3.1.1`, `scipy==1.18.1`, `pyarrow==26.0.1`, `joblib==1.6.0` (CPU-only; zero GPU/LLM dependencies).
- **Training Split:** `6,500` posted records (`7,003` incl. superseded) across `train` NGOs; `SimpleImputer(median)` + `RobustScaler()` fit strictly on `train`.
- **Best Isolation Forest Config (by `val` AP):** `n_estimators=300`, `max_samples=512`, `max_features=0.75`, `bootstrap=False`, `contamination="auto"`.
- **Multi-Seed Training & Inference Stability (`seeds = 42, 101, 202`):**
  - Seed `42`: train `6,075.60 ms`, test inf `167.02 ms`, peak traced RAM `1.62 MB`.
  - Seed `101`: train `5,648.47 ms`, test inf `189.20 ms`, peak traced RAM `1.60 MB`.
  - Seed `202`: train `9,950.27 ms`, test inf `166.58 ms`, peak traced RAM `1.63 MB`.
- **Saved Artifact Bundle:** [`ml/artifacts/anomalylab/exp_15_5_001/`](file:///d:/Projects/TrustSetu360/ml/artifacts/anomalylab/exp_15_5_001/manifest.json) (`model.joblib` `1,364,232` bytes, SHA-256 `e7641301b1738afe7d8ac0a23640cb18a4dedcb877e1c949b9bb8d22b675e523`; `reload_max_abs_diff = 0.0`).
