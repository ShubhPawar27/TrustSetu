# TrustSetu360 × JANVISHWAS — Model Registry Summary (Step 07)

**Date:** 2026-12-28  
**Persistence:** PostgreSQL `ml_model_versions` (`4` rows) + append-only `ml_model_events` (`SELECT ... FOR UPDATE`), plus checksummed local artifacts under `ml/artifacts/`.  
**Policy:** `auto_retrain_enabled=false`, `auto_promote_enabled=false`, `production_deployment_allowed=false` on all models.

| `model_id` | Version | Framework | Lifecycle State | Checksum Status | Rollback Target | Pending Decisions |
|---|---|---|---|---|---|---|
| `proofextract_ocr` | `15.2.0` *(extractor `15.7.0`)* | `rapidocr_onnxruntime==1.2.3` | `STAGING_APPROVED` | Verified via additive layout check (Step 06) | `native_pdf_only` | `D-17`, `D-18` |
| `explainmyalert_grounded` | `15.3.0` | `deterministic_template` | `STAGING_APPROVED` | Metadata manifest only | `deterministic_templates` | `D-17`, `D-19` |
| `askjanvishwas_hybrid` | `15.4.0` *(glossary `15.7.0`)* | `fastembed+onnxruntime==1.32.0` | `STAGING_APPROVED` | `2/2` ONNX SHA-256 verified via `verify_local_manifest_checksums()` | `deterministic_keyword_search` | `D-19`, `D-20` |
| `anomalylab_iforest` | `15.5.0` *(comparison `exp_15_7_002`)* | `scikit-learn==1.9.1` | `STAGING_APPROVED` | `8/8` artifact files SHA-256 verified | `deterministic_granttrace_only` | `D-17`, `D-21` |
