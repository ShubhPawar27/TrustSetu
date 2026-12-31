# EXPERIMENT_TRACKING_GUIDE.md — TrustSetu360 × JANVISHWAS

**Module:** [`ml/src/ml/mlops/tracking.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/tracking.py)

## 1. Tracked Metadata

Each run (`ExperimentTrackerV2.start_run` / `finish_run`) records:
- `run_id`, `experiment_id`, `capability`
- `dataset_id`, `dataset_version`, `dataset_checksum`
- `feature_schema_version`, `seed`, `hyperparameters` (with automatic secret redaction)
- `runtime_env` (cached Python version, OS platform, Git commit, CPU count)
- `metrics`, `artifact_refs`, `duration_ms`, `status`, `is_synthetic_research_only`

## 2. Resilience & Run Comparison

- **Immutability:** Existing `run_id` files cannot be overwritten.
- **Spool Recovery:** If appending to `index.jsonl` fails due to transient I/O errors, summaries spool to `experiments/spool/*.jsonl` and recover via `flush_spool()`.
- **Comparison:** `compare_runs(run_id_a, run_id_b)` verifies dataset/schema parity and computes metric deltas.
