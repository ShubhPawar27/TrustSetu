# ANOMALYLAB MODEL COMPARISON

All 7 models were evaluated on identical `train` (`6,500`), `val` (`1,300`), and held-out `test` (`1,500`, `55` injected anomalies, `24` legitimate unusual, `6` unknown) partitions.

| Model | Val AP | Val F1 | Test AP | Test F1 | Test ROC-AUC | Test `legit_unusual` FPR |
|---|---|---|---|---|---|---|
| **Isolation Forest** | **`0.2776`** | **`0.3368`** | **`0.3296`** | **`0.4602`** | **`0.8022`** | `0.1250` (`3/24`) |
| **Z-score (Baseline)** | `0.0855` | `0.1176` | `0.1126` | `0.1343` | `0.7570` | **`0.0000`** (`0/24`) |
| **MLP Autoencoder** | `0.0811` | `0.1176` | `0.0947` | `0.1127` | `0.7463` | `0.0833` (`2/24`) |
| **IQR (Baseline)** | `0.0786` | `0.0672` | `0.0998` | `0.1061` | `0.7518` | **`0.0000`** (`0/24`) |
| **MAD (Baseline)** | `0.0716` | `0.0504` | `0.0836` | `0.0758` | `0.7270` | **`0.0000`** (`0/24`) |
| **One-Class SVM** (`rbf`) | `0.0554` | `0.1008` | `0.0516` | `0.0662` | `0.5241` | `0.1250` (`3/24`) |
| **LOF (`novelty=True`)** | `0.0501` | `0.0180` | `0.0450` | `0.0290` | `0.5780` | `0.0833` (`2/24`) |

- **Preferred Model Selection:** `IsolationForest` is selected strictly on the pre-defined validation objective (`Val AP = 0.2776`, >2.9x higher than all baselines and alternative models), while noting that `Z-score` achieves zero false positives on `legitimate_unusual` records.
