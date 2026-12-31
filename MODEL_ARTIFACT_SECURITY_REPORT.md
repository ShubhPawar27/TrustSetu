# MODEL_ARTIFACT_SECURITY_REPORT.md — TrustSetu360 × JANVISHWAS

**Modules:** [`artifact_store.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/artifact_store.py), [`security.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/security.py)

## 1. Controls Implemented

- **Private Storage Isolation:** `LocalPrivateArtifactStore` (default) and `MinIOArtifactStore` (S3v4 private bucket `ml-artifacts-private`) store artifacts under opaque versioned keys (`{model_id}/v{version}/{filename}`), never exposed publicly.
- **Immutability:** Writing a different checksum to an existing `(model_id, version, filename)` raises `MlopsSecurityError`.
- **Integrity Verification:** Every read verifies SHA-256 against the registry manifest and raises `ArtifactIntegrityError` on mismatch or missing file.
- **Safe Serialization:** Raw `.pkl`, `.pickle`, `.pt`, `.pth`, `.bin`, `.ckpt` are rejected by `validate_safe_artifact_format()`. Only `.onnx`, `.json`, `.parquet`, `.csv`, `.txt`, `.md`, and manifest-verified `.joblib` are permitted.
- **Path Traversal Protection:** `sanitize_identifier()` and `safe_join()` reject `..` and non-alphanumeric path escapes.
