# TrustSetu360 × JANVISHWAS — Pre-Pilot Release Package Manifest (Step 12)

**Date:** 2026-12-30  
**Package:** `releases/trustsetu360-pre-pilot-v0.1.0.zip` *(ignored by `.gitignore`, NOT uploaded externally)*  
**Checksum File:** `releases/trustsetu360-pre-pilot-v0.1.0.sha256`  
**Packager:** [`scripts/build_release_zip.py`](../../scripts/build_release_zip.py)  
**Embedded Manifest:** `RELEASE_MANIFEST.json` inside ZIP archive (per-file byte size + SHA-256)

## Artifact Summary

| Field | Verified Value |
|---|---|
| Exact Path | `D:\Projects\TrustSetu360\releases\trustsetu360-pre-pilot-v0.1.0.zip` |
| Size | **`18.45 MB`** (`19,346,661` bytes) |
| SHA-256 | `c395d248b36f9fa43ace48fa16df885e5f4a730e27dea679991157f3a16363c9` |
| Packaged Files | **`1,213`** (+ `RELEASE_MANIFEST.json`) |
| Skipped Files | `16` (runtime/secret/disposable exclusions) |
| Optimization | Reduced from `254.02 MB` (`1,729` files) → `18.45 MB` (`1,213` files, **-92.7%**) |
| Secrets Present | **`0`** (`.env`, `.env.staging`, keys, certs strictly excluded) |
| Extraction & Hash Verify | **`true`** (100% of `1,213` extracted files matched SHA-256) |

## Excluded Bulk Generated Datasets (Regeneratable)

- `ml/datasets/proofextract_v2/documents/` (`~209.66 MB` compressed synthetic scans)
- `ml/datasets/raw/financial/large/` (`~10.25 MB` compressed)
- `ml/datasets/processed/financial/large/` (`~10.20 MB` compressed)
- `ml/datasets/processed/features/large/` (`~6.60 MB` compressed)

All source code, Alembic migrations `0001`–`0020`, PowerShell scripts, Docker/staging/ClamAV blueprints, consolidated docs, `ml/datasets/golden/`, and evaluation manifests (`annotations_v2.json`, `askjanvishwas_v2.json`, `explain_my_alert_v2.json`, `anomaly_lab/`) are **included**.
