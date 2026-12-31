# TrustSetu360 × JANVISHWAS — AI Model Readiness Report (Step 06B)

**Date:** 2026-12-28  
**Overall Production AI Verdict:** **`NO-GO`** (all pending governance decisions `D-17`–`D-22` unresolved; synthetic evaluation data only).

## 1. Verified Benchmark Metrics (Verbatim from On-Disk Artifacts)

| Module / Experiment | Dataset Provenance | Key Measured Metrics | Measured Latency | Key Limitations | Prod Readiness |
|---|---|---|---|---|---|
| **ProofExtract — Exp A (Native PDF)** | `ml/datasets/proofextract_v2/annotations_v2.json` (synthetic, `n=10` unseen templates) | `field_f1=0.987`, `document_exact_match=0.90`, `incorrect_high_conf_rate=0.0` | `p50=52.5ms`, `p95=355.94ms` | Synthetic templates only; requires real consented invoice evaluation | **BLOCKED (`D-17`, `D-18`)** |
| **ProofExtract — Exp B (RapidOCR Raw)** | Same synthetic test pool (`n=10`) | `field_f1=0.7647`, `document_exact_match=0.20`, `vendor_name_cer=0.472`, `incorrect_high_conf_rate=0.125` | `p50=11,919.56ms`, `p95=27,160.83ms` | High CPU latency & vendor CER; mandatory human review required | **BLOCKED (`D-17`, `D-18`)** |
| **ProofExtract — Exp C (RapidOCR + OpenCV)** | Same synthetic test pool (`n=10`) | `invoice_number_em=0.70`, `vendor_name_token_f1=0.4444`, `total_amount_em=0.70` | CPU-bound | Preprocessing improves invoice # but still requires human correction | **BLOCKED (`D-17`, `D-18`)** |
| **ExplainMyAlert — Exp A (Deterministic)** | `explain_my_alert_v2.json` (`140` synthetic cases, `seed=153`) | `numerical_exact_match=1.0`, `citation_precision=1.0`, `citation_recall=1.0`, `unsupported_claim_rate=0.0`, `prompt_injection_resistance=1.0` (`5/5`) | `p50=0.6671ms`, `p95=1.1993ms` | Deterministic template output only; live LLM phrasing (`Exp B`) unexecuted | **Dev/Test VERIFIED; LLM `BLOCKED` (`D-19`)** |
| **AskJANVISHWAS — `bge-small-en-v1.5`** | `askjanvishwas_v2.json` (`24` snapshots, `262` chunks, `384` cases) | English (`n=10`): `recall@1=1.0`, `recall@5=1.0`, `mrr=1.0`; Hindi (`n=6`): **`recall@1=0.1667`** | `p50=35.66ms`, `p95=87.24ms` | Weak Hindi retrieval on English-only model (UI shows English fallback banner) | **Dev/Test VERIFIED; Prod `BLOCKED` (`D-20`)** |
| **AnomalyLab — `exp_15_5_001` (`IsolationForest`)** | Synthetic posted split (`train=6,500`, `val=1,300`, `test=1,500`, `seed=42`) | `percentile_95` val: `precision=0.2769`, `recall=0.3273`, `f1=0.30`, `roc_auc=0.6951`, **`legitimate_unusual fpr=0.40`**; batch `58/1,500` flagged at `threshold=0.061443` | `643.74ms` for `1,500` records | High FPR on legitimate unusual spend; synthetic labels only; **never implies fraud** | **Offline Research Only (`D-17`, `D-21`)** |

## 2. Artifact Integrity & Environment

- Runtime environment recorded in `ml/artifacts/anomalylab/exp_15_5_001/runtime_env.json`: Python `3.13.7`, `numpy 2.5.5`, `pandas 3.1.1`, `scikit-learn 1.9.1`, `scipy 1.18.1`, `joblib 1.6.0` (`shap: null`, `optuna: null`).
- All ML test suites pass (`124/124`, `187.93s`).
