# DATA_DRIFT_REPORT.md — TrustSetu360 × JANVISHWAS

**Module:** [`ml/src/ml/mlops/drift.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/drift.py)

## 1. Drift Metrics Supported

- Population Stability Index (PSI) — warning `>= 0.15`, critical `>= 0.25`
- Two-Sample Kolmogorov-Smirnov (KS) test (`ks_pvalue < 0.01`)
- Jensen-Shannon Divergence (JSD)
- Wasserstein Distance
- Missing-Value Rate Delta

## 2. Observed E2E Synthetic Shift Benchmark

Executed via [`run_mlops_e2e_benchmark.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/scripts/run_mlops_e2e_benchmark.py) comparing `N(0, 1)` reference (`n=200`, 5 features) against shifted `N(1.2, 1.4)` (`n=200`, 5 features):
- `overall_status`: `CRITICAL`
- `max_psi`: `7.5148`
- `drifted_features`: `["f_0", "f_1", "f_2", "f_3", "f_4"]`
- `auto_retrain_enabled`: `false`
- `auto_promote_enabled`: `false`
- Structured `FEATURE_DRIFT` alert emitted (`alert_emitted: true`).
