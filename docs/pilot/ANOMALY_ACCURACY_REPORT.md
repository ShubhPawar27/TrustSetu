# TrustSetu360 × JANVISHWAS — AnomalyLab Accuracy Report (Step 09)

**Date:** 2026-12-30  
**Status:** **`PARTIALLY_VERIFIED`** *(offline synthetic research verified; real labeled NGO fraud/anomaly ground truth **`INSUFFICIENT_DATA`**, online scoring **`BLOCKED_GOVERNANCE`** pending `D-21`)*

## 1. Leakage-Free Org-Separated Comparison (`exp_15_7_002`)

Source: `docs/evidence/step09/step09_ml_eval.json` (derived from `ml/reports/anomalylab_step07/exp_15_7_002_comparison.json`).  
Splits: `train=6,500` (`65` orgs), `val=1,300` (`13` orgs), `test=1,500` (`15` orgs). **`leakage_detected = false`** (`0` overlap across all pairs). `16` features.

| Model | Kind | Precision | Recall | F1 | PR-AUC | ROC-AUC | FPR | Legit-Unusual FPR *(Target `<=0.05`)* |
|---|---|---|---|---|---|---|---|---|
| `MAD_Baseline` | statistical | `0.065` | `0.091` | `0.076` | `0.081` | `0.727` | `0.050` | **`0.000`** |
| `IsolationForest_exp15_5_001` | unsupervised | `0.276` | `0.527` | `0.362` | `0.324` | `0.802` | `0.053` | `0.333` |
| `LocalOutlierFactor_n35` | unsupervised | `0.024` | `0.036` | `0.029` | `0.045` | `0.569` | `0.056` | `0.083` |
| `Unsupervised_IF_LOF_Ensemble` | ensemble | `0.196` | `0.382` | `0.259` | `0.127` | `0.783` | `0.059` | `0.125` |
| `Evidence_Aware_IF_Ensemble` | ensemble | `0.161` | `0.255` | `0.197` | `0.162` | `0.753` | `0.051` | **`0.042`** |
| `Regularized_LogReg_Research` | supervised | `0.294` | `0.582` | `0.390` | `0.543` | `0.820` | `0.053` | `0.667` |

## 2. Target Assessment & Governance

- **Proposed Target `Legitimate-unusual FPR <= 5%`:** Only `Evidence_Aware_IF_Ensemble` (`4.2%`, `25.5%` recall) and `MAD_Baseline` (`0.0%`, `9.1%` recall) meet the false-positive cap without suppressing alerts completely. Standalone `IsolationForest` (`33.3%`) and `LogReg` (`66.7%`) over-flag legitimate unusual disbursements.
- **Artifact Integrity:** `exp_15_5_001` `8/8` SHA-256 checksums verified (`production_deployment_allowed = false`).
- **UI Visibility:** Full comparison table now rendered live in `/admin/ai-ops` (`docs/evidence/step08/screenshots/j08_admin_ai_ops.png`).
- **Safety:** Never declares any organization fraudulent; strictly offline research only (`D-21` pending).
