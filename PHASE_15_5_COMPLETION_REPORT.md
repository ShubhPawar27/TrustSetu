# PHASE 15.5 COMPLETION REPORT — AnomalyLab

**Project:** TrustSetu360 × JANVISHWAS  
**Phase:** 15.5 — AnomalyLab (Offline Synthetic Financial Anomaly Research)  
**Date:** 2026-11-30  
**Offline Research Verdict:** **PASS** · **Production Verdict:** **NO-GO** (Offline synthetic research only; `D-21` & `D-17` remain Pending)

---

## 1. Executive Summary

AnomalyLab was implemented and executed end-to-end as an isolated, reproducible offline research system inside [`ml/src/ml/anomaly/`](file:///d:/Projects/TrustSetu360/ml/src/ml/anomaly/) with **zero** production model deployment, **zero** real NGO data access, **zero** NGO fraud/trustworthiness scores, and **zero** automated financial or reviewer mutations.

- **Profiles Verified:** `small` (`1,000` posted), `medium` (`9,300` posted across `93` orgs / `930` grants / `1,860` receipts / `2,790` allocations), `standard` (`92,600` posted).
- **Features & Leakage Control:** `16` causal, Decimal/paise-backed candidate features (`F01`–`F16`) fit strictly on `train` (`6,500` train / `1,300` val / `1,500` test; `0` cross-org overlap) + separate time-forward split (`7,440` train_time / `1,860` test_time).
- **Models Evaluated:** Statistical baselines (`Z-score`, `IQR`, `MAD`), `IsolationForest` (`16` bounded tuning trials + `3`-seed stability), `LocalOutlierFactor` (`novelty=True`), `OneClassSVM` (`rbf`), and `MLPRegressor` Autoencoder.
- **Preferred Research Model (by validation AP):** `IsolationForest` (`n_estimators=300`, `max_samples=512`, `max_features=0.75`, `bootstrap=False`) achieving held-out **AP `0.3296`**, **PR-AUC `0.3243`**, **ROC-AUC `0.8022`**, **F1 `0.4602`** (`Precision 0.4483`, `Recall 0.4727`, `FPR 0.0221`), vs best statistical baseline `Z-score` (AP `0.1126`, F1 `0.1343`, ROC-AUC `0.7570`).
- **Artifacts & Inference:** Saved checksum-verified bundle in [`ml/artifacts/anomalylab/exp_15_5_001/`](file:///d:/Projects/TrustSetu360/ml/artifacts/anomalylab/exp_15_5_001/manifest.json) (`reload_max_abs_diff = 0.0`) and batch inference CSV/Parquet/JSON in [`ml/reports/anomalylab/`](file:///d:/Projects/TrustSetu360/ml/reports/anomalylab/batch_predictions_summary.json).
