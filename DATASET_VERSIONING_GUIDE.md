# DATASET_VERSIONING_GUIDE.md — Manifests, Checksums & Lineage

**Version:** `15.1.0` · **Manifest Directory:** `ml/datasets/manifests/` · **Registry:** `ml/registry/manifest_registry.py`

---

## 1. Versioning & Git Policy

- Raw, interim, processed, and evaluation payloads (`ml/datasets/raw/`, `interim/`, `processed/`, `evaluation/`, `golden/*.json`) are **gitignored** to avoid repository bloat and accidental binary commits.
- Dataset manifests (`ml/datasets/manifests/*.json`) and data quality reports (`ml/reports/*.json`) **are version-controlled** so every experiment and CI run can verify reproducibility via exact SHA-256 checksums and generator seeds.

---

## 2. Manifest Structure

Every generated manifest (`manifest_{profile}.json`) records:
- `dataset`, `profile`, `dataset_version` (`15.1.0`), `seed`, `source_classification` (`SYNTHETIC_ONLY`)
- `generated_at` (UTC ISO-8601), `is_synthetic: true`
- `data_use_restrictions` & `known_limitations`
- `files[]`: list of `{path, sha256, size_bytes}` for every generated JSON artifact

Document manifests (`documents_manifest.json`) additionally capture `watermark`, `annotations_path`, `annotations_sha256`, and per-PDF `{doc_id, doc_type, sha256, size_bytes, path}`.

Split manifests (`split_manifest.json`) record `strategy`, `leakage` overlap verification counts, and per-split (`train`, `val`, `test`) SHA-256 hashes.

---

## 3. Integrity Verification & Registry

`ManifestRegistry` (`ml/src/ml/registry/manifest_registry.py`) maintains `ml/registry/registry_index.json` tracking `artifact_id`, `version`, `task`, `artifact_checksum`, `preprocessing_version`, `approver`, and `rollback_target`. Any checksum drift causes `verify_entry()` and `FinancialDatasetValidator.validate_checksums()` to return `False` / exit non-zero.
