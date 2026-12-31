# TrustSetu360 × JANVISHWAS — Model Performance Report (Step 08)

**Date:** 2026-12-29  
**Policy:** Zero fabricated metrics. All values below originate from executed Step 07 benchmark JSONs and Step 08 live smoke verification (`scripts/verify-models.ps1`). Synthetic benchmark scores are NOT production guarantees.

## 1. ProofExtract (`v15.7.0`, `n=10` unseen synthetic test slice)

Source: `ml/reports/proofextract_step07/benchmark_results.json`

| Experiment | Vendor Name CER | Vendor F1 | Invoice # EM | Total Amt EM | Overall Field F1 | Doc EM | p50 Latency |
|---|---|---|---|---|---|---|---|
| Exp B (`RapidOCR Raw`) | `0.4720` → **`0.0000`** | `0.3175` → **`1.0000`** | `0.60` → **`1.00`** | `0.80` → **`0.90`** | `0.7647` → **`0.9870`** | `0.20` → **`0.90`** | `13995.08 ms` |
| Exp C (`contrast_deskew + bilateral`) | `0.4566` → **`0.0991`** | `0.4444` → **`0.8889`** | `0.70` → **`1.00`** | `0.70` → **`1.00`** | **`0.9744`** | **`0.90`** | `13225.85 ms` |
| Exp D (`binarize_clean`) | `0.2068` | — | — | — | `0.9474` | `0.80` | — |
| Exp E (`multipage_hybrid`) | `0.2715` → **`0.2601`** | — | `0.90` → **`1.00`** | — | `0.8421` → `0.8462` | `0.40` | — |

**Step 08 Live Smoke (`native_pdf`):** `1381.2 ms` (`3/3` PP-OCRv3 ONNX verified). Real scanned Hindi/Marathi Devanagari NGO invoices remain **unmeasured** pending consented documents (`D-17`/`D-18`).

## 2. AskJANVISHWAS Multilingual (`v15.7.0`)

Source: `ml/reports/askjanvishwas_step07/multilingual_step07_summary.json`

| Language | Split Size | Recall@1 | Recall@5 | MRR | NDCG@5 | p50 Latency |
|---|---|---|---|---|---|---|
| English (`en`) | `n=250` | `0.996` | `1.000` | `0.998` | `0.9985` | `1.11 ms` |
| Hindi (`hi`, corrected labels) | `n=21` | `1.000` | `1.000` | `1.000` | `1.000` | `1.41 ms` |
| Marathi (`mr`, corrected labels) | `n=21` | `1.000` | `1.000` | `1.000` | `1.000` | `1.58 ms` |

Cross-lingual unpinned probes (`n=6`): `BM25+Glossary` **`5/6`**, `paraphrase-multilingual-MiniLM-L12-v2` ONNX **`5/6`**, complementary union **`6/6`**.  
**Step 08 Live Smoke:** `2/2` ONNX verified; EN `47.2 ms`, HI `0.66 ms`, MR `0.45 ms` (all `answered`).

## 3. AnomalyLab (`exp_15_7_002` vs `exp_15_5_001`)

Source: `ml/reports/anomalylab_step07/exp_15_7_002_comparison.json` (org-separated synthetic `medium`: `train=6,500`, `val=1,300`, `test=1,500`, `0` leakage; `16` features). Surfaced live inside `/admin/ai-ops`.

| Model | Precision | Recall | F1 | PR-AUC | ROC-AUC | FPR | Legit-Unusual FPR |
|---|---|---|---|---|---|---|---|
| `MAD_Baseline` | `0.065` | `0.091` | `0.076` | `0.081` | `0.727` | `0.050` | `0.000` |
| `IsolationForest_exp15_5_001` | `0.276` | `0.527` | `0.362` | `0.324` | `0.802` | `0.053` | `0.333` |
| `LocalOutlierFactor_n35` | `0.024` | `0.036` | `0.029` | `0.045` | `0.569` | `0.056` | `0.083` |
| `Unsupervised_IF_LOF_Ensemble` | `0.196` | `0.382` | `0.259` | `0.127` | `0.783` | `0.059` | `0.125` |
| `Evidence_Aware_IF_Ensemble` | `0.161` | `0.255` | `0.197` | `0.162` | `0.753` | `0.051` | **`0.042`** |
| `Regularized_LogReg_Research` | `0.294` | `0.582` | `0.390` | `0.543` | `0.820` | `0.053` | `0.667` |

**Step 08 Live Smoke (`exp_15_5_001`):** `8/8` checksums verified, `decision_function=0.1436`, **`65.99 ms`**. Offline research only (`D-21` pending; no online scoring API).

## 4. Regression Suite Evidence

- **ML `pytest`:** **`124 passed, 0 failed`** in `99.45s` (`ML_PYTEST=0`).
- **Security Scan (`scripts/security_check.py`):** **`7/7 passed`** (`866` files scanned, `0` secrets).
