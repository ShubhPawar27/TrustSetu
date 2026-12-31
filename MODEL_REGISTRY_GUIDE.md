# MODEL_REGISTRY_GUIDE.md — TrustSetu360 × JANVISHWAS

**Module:** [`ml/src/ml/mlops/model_registry.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/model_registry.py)

## 1. 9-State Lifecycle Machine

Supported states (`ModelLifecycleState`):
`EXPERIMENTAL` → `REGISTERED` → `VALIDATED` → `STAGING_APPROVED` → `PRODUCTION_APPROVED` → `ACTIVE` → `DEPRECATED` / `RETIRED` / `REVOKED`.

- `REVOKED` is terminal and excludes the model from serving and integrity validation.
- All transitions are validated against `ALLOWED_TRANSITIONS` and recorded in append-only `lifecycle_events.jsonl`.
- Every `(model_id, version)` entry is immutable once registered and binds `training_run_id`, `dataset_checksum`, `feature_schema_version`, `preprocessing_version`, `threshold_version`, `rollback_target`, and `model_card_path`.
