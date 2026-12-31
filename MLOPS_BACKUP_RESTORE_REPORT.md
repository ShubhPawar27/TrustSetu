# MLOPS_BACKUP_RESTORE_REPORT.md — TrustSetu360 × JANVISHWAS

**Module:** [`ml/src/ml/mlops/backup_restore.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/backup_restore.py)

## 1. Backup Scope

`BackupRestoreManager` bundles:
- `registry/` (model registry, dataset registry, append-only `lifecycle_events.jsonl`)
- `experiments/` (run JSONs and `index.jsonl`)
- `artifact_store/` (private immutable model binaries)
- `monitoring/` (`alerts.jsonl`)
- `backup_manifest.json` (SHA-256 and byte count per file)

## 2. Executed Disaster Recovery Drill

Executed via [`run_mlops_e2e_benchmark.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/scripts/run_mlops_e2e_benchmark.py) into an isolated temporary restore root:
- `file_count`: `24`
- `verified_files`: `24`
- `backup_ms`: `357.892 ms`
- `restore_ms`: `102.144 ms`
- `restored_integrity_valid`: `true` (verified via `ModelRegistry.verify_model_integrity("anomalylab_iforest", "15.5.0")` on restored store)
