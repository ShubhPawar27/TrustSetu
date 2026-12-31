# DATASET_REGISTRY_GUIDE.md — TrustSetu360 × JANVISHWAS

**Module:** [`ml/src/ml/mlops/dataset_registry.py`](file:///d:/Projects/TrustSetu360/ml/src/mlops/dataset_registry.py)

## 1. Registration & Integrity

- Datasets are registered immutably by `(dataset_id, version)` in `ml/registry/datasets/index.json`.
- Every file records its `sha256` checksum, byte size, and optional row count, plus an aggregate `bundle_checksum` and `split_manifest_sha256`.
- `verify_dataset(dataset_id, version)` recomputes SHA-256 and byte counts and fails closed on missing or modified files.

## 2. Decision D-17 Synthetic-Only Enforcement

- While `D-17` is pending (`allow_real_ngo_data=false`), `validate_synthetic_only_dataset()` blocks any dataset where `is_synthetic=False`, `contains_real_ngo_data=True`, or `contains_pii=True`.
