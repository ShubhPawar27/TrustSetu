# ANOMALYLAB DATASET REPORT

**Source Corpus:** Validated Phase 15.1 `large` financial corpus (`ml/datasets/processed/financial/large/`, SHA-256 `1a83b7547d91b058560e6dab30cbdb69c92d665ccaf18269c9ed9f9900233cca`).

| Profile | Posted Expenditures |
|---|---|
| `small` | `1,000` |
| `medium` (Primary Training/Tuning Benchmark) | `9,300` (`10,037` total incl. superseded; `93` orgs, `930` grants, `1,860` receipts, `2,790` allocations) |
| `standard` | `92,600` |

## `medium` Org-Grouped Splits (`leakage_detected=False`, `0` org overlaps)

| Split | Ordinary | Injected Anomaly | Legitimate Unusual | Unknown | Total Posted | Total All |
|---|---|---|---|---|---|---|
| `train` | `6,062` | `308` | `96` | `34` | `6,500` | `7,003` |
| `val` | `1,219` | `55` | `20` | `6` | `1,300` | `1,417` |
| `test` | `1,415` | `55` | `24` | `6` | `1,500` | `1,617` |
| **Total** | **`8,696`** | **`418`** | **`140`** | **`46`** | **`9,300`** | **`10,037`** |

- **Time-Forward Split:** `train_time = 7,440` early records, `test_time = 1,860` later records.
- **Data-Use Restriction:** 100% synthetic (`is_synthetic=True`); zero labels derived from GrantTrace findings or reviewer decisions.
