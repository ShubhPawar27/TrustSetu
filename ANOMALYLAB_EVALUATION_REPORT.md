# ANOMALYLAB EVALUATION REPORT

*Note: All metrics reflect synthetic `injected_anomaly` test-harness evaluation, not real-world NGO fraud detection.*

## 1. Held-Out Org-Grouped Test Set (`1,500` records, `55` positives, threshold `0.061443`)

- **Precision:** `0.4483` · **Recall:** `0.4727` · **F1:** `0.4602`
- **Average Precision:** `0.3296` · **PR-AUC:** `0.3243` · **ROC-AUC:** `0.8022`
- **FPR:** `0.0221` · **FNR:** `0.5273`
- **Confusion Matrix:** `TP = 26`, `FP = 32`, `FN = 29`, `TN = 1,413`
- **Top-K:** `Precision@25 = 0.4000` (`Recall@25 = 0.1818`), `Precision@50 = 0.4800` (`Recall@50 = 0.4364`)
- **Legitimate Unusual (`n=24`):** `3` flagged (`FPR = 0.1250`) · **Unknown (`n=6`):** `0` flagged (`0.0000`)

## 2. Time-Forward Evaluation (`train_time = 7,440`, `test_time = 1,860`, `96` positives)

- **Precision:** `0.4394` · **Recall:** `0.3021` · **F1:** `0.3580`
- **Average Precision:** `0.2985` · **PR-AUC:** `0.2932` · **ROC-AUC:** `0.8254`
- **Confusion Matrix:** `TP = 29`, `FP = 37`, `FN = 67`, `TN = 1,727`
- **Legitimate Unusual (`n=33`):** `8` flagged (`FPR = 0.2424`)
