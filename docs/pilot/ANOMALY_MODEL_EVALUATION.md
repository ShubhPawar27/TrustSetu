# TrustSetu360 × JANVISHWAS — AnomalyLab Model Evaluation (Step 07)

**Date:** 2026-12-28  
**Experiment ID:** `exp_15_7_002` (immutable baseline `exp_15_5_001` preserved intact)  
**Artifact:** `ml/reports/anomalylab_step07/exp_15_7_002_comparison.json`  
**Script:** [run_step07_anomalylab_eval.py](file:///d:/Projects/TrustSetu360/ml/src/ml/scripts/run_step07_anomalylab_eval.py)  
**Split (Strict Org-Separated, Zero Leakage):** `train=6,500`, `val=1,300`, `test=1,500` (`medium` synthetic profile, `seed=2026`, `16` features).

## 1. Root Cause of High `legitimate_unusual` FPR (`0.40` val / `0.333` test)

The `legitimate_unusual` class consists of `authorized_emergency_procurement` transactions: legitimately large amounts **with valid invoice/evidence (`F15=1`), zero duplicates (`F14=0`), and within-budget category utilization (`F09<=1.0`)**. Unsupervised `IsolationForest` alone flags magnitude outliers regardless of supporting evidence.

## 2. Six-Model Comparative Results (Held-Out Test @ `val fpr <= 0.05` Threshold)

| Model | Kind | Precision | Recall | F1 | PR-AUC | ROC-AUC | Overall FPR | **`legitimate_unusual` FPR** | `unknown` Flagged |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`MAD_Baseline`** | Statistical | `0.065` | `0.091` | `0.076` | `0.081` | `0.727` | `0.050` | **`0.000`** | `0` |
| **`IsolationForest_exp15_5_001`** | Unsupervised ML | `0.276` | `0.527` | `0.362` | `0.324` | `0.802` | `0.053` | `0.333` | `1` |
| **`LocalOutlierFactor_n35`** | Unsupervised ML | `0.024` | `0.036` | `0.029` | `0.045` | `0.569` | `0.056` | `0.083` | `1` |
| **`Unsupervised_IF_LOF_Ensemble`** | Ensemble | `0.196` | `0.382` | `0.259` | `0.127` | `0.783` | `0.059` | `0.125` | `0` |
| **`Evidence_Aware_IF_Ensemble`** | **Hybrid Unsupervised + Context** | `0.161` | `0.255` | `0.197` | `0.162` | `0.753` | `0.051` | **`0.042`** | `1` |
| **`Regularized_LogReg_Research`** | Supervised (Synthetic Upper Bound) | `0.294` | `0.582` | `0.390` | **`0.543`** | **`0.820`** | `0.053` | `0.667` | `0` |

## 3. Honest Trade-Off Analysis

- **Target `legitimate_unusual FPR <= 0.05`:** **Achieved by `Evidence_Aware_IF_Ensemble` (`0.042`, down from `0.333` test / `0.400` val)** without suppressing alerts to zero (`25.5%` recall at `5.1%` overall FPR), by applying a transparent domain multiplier (`0.45x` when documented, non-duplicate, within-budget; `1.35x` missing invoice, `1.50x` duplicate, `1.25x` overspend).
- **Recall Trade-Off:** Lowering `legitimate_unusual` FPR via soft evidence weighting lowered raw recall (`0.527` → `0.255`) and `PR-AUC` (`0.324` → `0.162`), because some injected anomalies (`round_number_unusual`, `end_of_period_cluster`) also carried invoice references.
- **Supervised Upper Bound:** Even `Regularized_LogReg_Research` (`PR-AUC = 0.543`, `ROC-AUC = 0.820`) flagged `66.7%` of `legitimate_unusual` records.
- **Conclusion:** **AnomalyLab MUST remain `offline_research_only` pending `D-17`/`D-21` and real consented NGO evaluation.** Never automatically declare any NGO fraudulent; deterministic `GrantTrace` + human review remain authoritative.
