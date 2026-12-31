# ANOMALY_RESEARCH_DATASET_REPORT.md — AnomalyLab Offline Research Dataset

**Version:** `15.1.0` · **Module:** `ml/src/ml/anomaly/research_dataset.py` · **Injectors:** `AnomalyInjector`

---

## 1. Research Dataset Summary (`small` Baseline Bundle)

Generated cleanly in `ml/datasets/evaluation/anomaly_lab/`:

| Split | Orgs | Ordinary | Injected Anomaly | Legitimate Unusual | Unknown | Total |
|---|---|---|---|---|---|---|
| `train` | `70` | `2,533` | `111` | `0` | `0` | `2,644` |
| `val` | `15` | `508` | `23` | `0` | `0` | `531` |
| `test` | `15` | `456` | `15` | `0` | `0` | `471` |
| **Total** | **`100`** | **`3,497`** | **`149`** | **`0`** | **`0`** | **`3,646`** |

- **Leakage Verification:** `train_val_overlap_count=0`, `train_test_overlap_count=0`, `val_test_overlap_count=0`, `leakage_detected=False`.
- **Injected Scenarios (`SCENARIOS`):** `duplicate_amount`, `off_category_spike` (`8.0x`), `end_of_period_cluster` (`1.5x`), `round_number_unusual`, `missing_invoice_large` (`3.0x`, `invoice_reference=None`), `admin_overspend` (`4.0x`, category shift to `admin`).

---

## 2. Explicit Scope & Non-Claim Statement

- No statistical/ML anomaly models (`IsolationForest` or others) were trained in Phase 15.1.
- Synthetic `injected_anomaly` metrics validate test-harness discrimination and leakage boundaries only; they **must never** be reported as real-world NGO fraud detection accuracy.
- Real-data AnomalyLab research remains blocked pending `D-21` (data rights, de-identification audit, and reviewer protocol).
