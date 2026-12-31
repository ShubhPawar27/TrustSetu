# DATASET_GENERATION_GUIDE.md — Reproducible Synthetic Dataset Generation

**Version:** `15.1.0` · **CLI Entrypoint:** `python -m ml.scripts.pipeline`

---

## 1. Environment Setup

```powershell
cd d:\Projects\TrustSetu360\ml
C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(Note: Because `ml/` is isolated from `services/api/.venv`, run CLI commands from `d:\Projects\TrustSetu360\ml` with `PYTHONPATH` including `ml\src`, `ml`, and `ml\.venv\Lib\site-packages` if invoking system Python directly.)*

---

## 2. Configuration Profiles

Defined in `ml/configs/generation_config.py` and `ml/configs/generation_config.json`:

| Profile | Seed | Orgs | Projects/Org | Grants/Project | Receipts/Grant | Allocations/Grant | Expenditures/Grant |
|---|---|---|---|---|---|---|---|
| `small` | `42` | `100` | `1..3` | `1..2` | `1..3` | `2..5` | `5..20` |
| `medium` | `100` | `500` | `2..5` | `1..3` | `1..4` | `3..7` | `10..40` |
| `large` | `200` | `1000` | `5..5` | `2..2` | `2..2` | `3..3` | `10..10` |

---

## 3. Step-by-Step Pipeline Execution

```powershell
# 1. Generate raw synthetic financial entities
python -m ml.scripts.pipeline generate-financial --profile small   # or --profile large

# 2. Generate synthetic PDF documents (native + simulated scans) and annotations
python -m ml.scripts.pipeline generate-documents --count 100

# 3. Validate schema compliance, referential integrity, and PDF checksums (fails closed)
python -m ml.scripts.pipeline validate --dataset all --profile small

# 4. Preprocess financial records & compute Decimal grant totals
python -m ml.scripts.pipeline preprocess-financial --profile small

# 5. Render & normalize document pages (grayscale, autocontrast, noise filter)
python -m ml.scripts.pipeline preprocess-documents

# 6. Build train-only fit financial features (zero leakage)
python -m ml.scripts.pipeline build-features --profile small

# 7. Export published-only public corpus & AskJANVISHWAS Q&A evaluation suite
python -m ml.scripts.pipeline export-public-corpus

# 8. Build Golden Fixture, ExplainMyAlert, ProofExtract & AnomalyLab evaluation datasets
python -m ml.scripts.pipeline generate-eval-cases --profile small

# 9. Partition datasets cleanly (org-grouped 70/15/15 & template-grouped)
python -m ml.scripts.pipeline split --strategy org-grouped --profile small
python -m ml.scripts.pipeline split --strategy template-grouped --profile small

# 10. Generate SHA-256 dataset manifests & register bundle
python -m ml.scripts.pipeline generate-manifests --profile small

# 11. Emit data quality & distribution report
python -m ml.scripts.pipeline quality-report --profile small
```
