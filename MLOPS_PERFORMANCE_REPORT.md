# MLOPS_PERFORMANCE_REPORT.md — TrustSetu360 × JANVISHWAS

**Benchmark Runner:** [`ml/src/ml/scripts/run_mlops_e2e_benchmark.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/scripts/run_mlops_e2e_benchmark.py)

## 1. Measured Latencies & Memory (Local Windows CPU Host)

| Operation | Measured Metric | Value |
|---|---|---|
| Dataset Registration (`anomalylab_synth_small`) | Wall time | `34.032 ms` |
| Artifact Store Write (3 files, ~1.37 MB total) | Wall time | `36.632 ms` |
| Cold Model Bundle Load (scikit-learn + joblib import & unpickle) | Wall time | `19,932.524 ms` |
| Experiment Tracking (`start_run` + `finish_run`, 10 runs, cached env) | `p50` / `p95` | `5.468 ms` / `2,247.161 ms` (first-run git cache) |
| Warm Controlled Inference (30 runs, 32 rows each) | `p50` / `p95` / `mean` | `145.814 ms` / `231.494 ms` / `158.078 ms` |
| Model Registry Query (`list_models`, 25 runs) | `p50` / `p95` | `1.164 ms` / `1.434 ms` |
| Backup Creation (24 files) / Isolated Restore | Wall time | `357.892 ms` / `102.144 ms` |
| Peak Traced Python Memory (`tracemalloc`) | Peak RSS delta | `66.291 MB` |
