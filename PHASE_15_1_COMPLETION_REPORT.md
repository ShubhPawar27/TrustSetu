# PHASE 15.1 COMPLETION REPORT — AI/ML Data Engineering & Evaluation Foundation

**Date:** 2026-11-27 · **Phase Status:** **COMPLETE (`PASS`)** · **Release Version:** `v0.12.0` (Offline Synthetic AI/ML Data Engineering Baseline)

---

## 1. Phase 15.1 Verdict & Executive Summary

- **Phase 15.1 Verdict:** **`PASS`** (strictly offline synthetic R&D foundation; **zero models trained or deployed**; **zero production ledger/API AI integration**; real NGO data processing remains **BLOCKED** pending `D-17`–`D-21`).
- **Phase 14 Prerequisites Verified:**
  - Confirmed all 4 independent release decisions in `PHASE_14_COMPLETION_REPORT.md` (`Gate 8 = PASS`, Controlled Synthetic Release = `GO`, Real Pilot = `NO-GO`, Phase 15 Technical Foundation = `READY` / Real Data = `NOT READY`).
  - Verified PG + MinIO coordinated DR drill (`BACKUP_RESTORE_REPORT.md`: `RESTORE_DRILL_PASSED`, `rls_cross_tenant_rows=0`, `6/6` MinIO objects restored; `1` pre-existing integration artifact `orgs/test/p10_inv.pdf` documented under `--allow-missing-db-objects`).
  - Added `.github/workflows/security_scan.yml` defining Ubuntu CI scanner runs (`gitleaks`, `semgrep`, `pip-audit`, `npm audit`, `trivy`) for tools unavailable on local Windows host.

---

## 2. Isolated ML Environment & Dependencies

- **Location:** `ml/.venv` (completely isolated from `services/api/.venv` and `apps/web/node_modules`)
- **Manifests:** `ml/pyproject.toml`, `ml/requirements.txt`, `ml/requirements.lock`
- **Execution Mode:** CPU-only Python `3.13.7` (`numpy 2.5.5`, `pandas 3.1.1`, `pyarrow 26.0.1`, `pydantic 2.14.4`, `pydantic-settings 2.16.3`, `scikit-learn 1.9.1`, `fpdf2 2.9.0`, `pillow 13.0.0`, `pypdf 7.2.0`, `Faker 40.63.0`, `click 8.5.1`, `matplotlib 3.11.2`, `pytest 9.2.0`, `pytest-cov 7.1.0`). Zero TensorFlow, PyTorch, HuggingFace Transformers, hosted LLM SDKs, Redis, Kafka, or vector DB packages installed.

---

## 3. Actual Generated Synthetic Datasets & Storage Locations

| Dataset | Profile / Scope | Storage Location | Exact Observed Counts |
|---|---|---|---|
| **Financial (`small`)** | `seed=42`, `v15.1.0` | `ml/datasets/raw/financial/small/` | `100` NGOs, `193` projects, `293` grants, `600` receipts, `1,036` allocations, `3,934` expenditures (`3,646` posted, `288` superseded) |
| **Financial (`large`)** | `seed=200`, `v15.1.0` | `ml/datasets/raw/financial/large/` | `1,000` NGOs, `5,000` projects, `10,000` grants, `20,000` receipts, `30,000` allocations, `108,064` expenditures (`100,000` posted, `8,064` superseded) |
| **Processed Financial** | `small` & `large` | `ml/datasets/processed/financial/{small,large}/` | `3,934` & `108,064` normalized expenditures + `293` & `10,000` Decimal grant totals |
| **Golden Financial Fixture** | Deterministic | `ml/datasets/golden/golden_fixture.json` | Award `1200000.00`, Received `1000000.00`, Spent `760000.00`, Remaining Award `440000.00`, Remaining Received `240000.00`, Undisbursed `200000.00` |
| **Synthetic PDFs** | `count=100`, `seed=42` | `ml/datasets/raw/documents/` | `100` watermarked `"SYNTHETIC TEST DOCUMENT"` PDFs (`31` invoice, `27` grant_agreement, `22` project_report, `20` payment_voucher) |
| **Document Annotations** | `count=100`, `seed=42` | `ml/datasets/raw/annotations/annotations_00000000.json` | `100` enriched `DocumentAnnotation` records (SHA-256 `8ffe3fba...`) |
| **Preprocessed Documents** | `count=100` | `ml/datasets/processed/documents/` | `100 / 100` normalized grayscale PNG page artifacts + `preprocessing_manifest.json` |
| **Financial Features (`small`)** | `v15.1.0` | `ml/datasets/processed/features/small/features.json` | `3,934` 12-feature vectors + `category_vocab.json` |
| **AskJANVISHWAS Corpus** | `v15.1.0` | `ml/datasets/processed/public_corpus/corpus.json` | `25 / 40` published snapshots (`15` retracted/superseded excluded; SHA-256 `845decd9e0a91fbf...`) |
| **AskJANVISHWAS Q&A Suite** | `v15.1.0` | `ml/datasets/evaluation/askjanvishwas_qa.json` | `200` Q&A cases (factual + unanswerable + missing year + retracted + prompt injection) |
| **ExplainMyAlert Eval Cases** | `seed=314`, `v15.1.0` | `ml/datasets/evaluation/explain_my_alert_cases.json` | `27` cases (`RULE-01`–`RULE-06`, Golden `RULE-01`, and `2` adversarial safety cases) |
| **ProofExtract Eval Cases** | `v15.1.0` | `ml/datasets/evaluation/proofextract_cases.json` | `4` metric calibration cases |
| **AnomalyLab Research Splits** | `seed=999`, `v15.1.0` | `ml/datasets/evaluation/anomaly_lab/` | `3,646` posted rows (`train`: `2,533` ordinary / `111` injected; `val`: `508` / `23`; `test`: `456` / `15`) |
| **Dataset Manifests & Registry** | `v15.1.0` | `ml/datasets/manifests/`, `ml/registry/registry_index.json` | `manifest_small.json` (`27` files), `manifest_large.json` (`25` files), `documents_manifest.json` |

---

## 4. Data Quality, Splitting & Feature Engineering Verification

- **`validate --dataset all --profile small`:** Financial `5 passed, 0 warnings, 0 failures` (`PASS`); Documents `2 passed, 0 failures` (`PASS`).
- **`validate --dataset financial --profile large`:** `5 passed, 0 warnings, 0 failures` (`PASS` across `108,064` expenditures).
- **Splitting Results (`OrgGroupedSplitter`, 70/15/15):**
  - `small`: `train=2,649` (`70` orgs), `val=631` (`15` orgs), `test=654` (`15` orgs) — **`leakage_detected=False`** (`0` cross-split org overlaps).
  - `large`: `train=75,649` (`700` orgs), `val=16,208` (`150` orgs), `test=16,207` (`150` orgs) — **`leakage_detected=False`** (`0` cross-split org overlaps).
  - `template-grouped` docs (`small`): `train=71`, `val=15`, `test=14`.
- **Feature Catalog (`F01`–`F12`, `ml/src/ml/features/financial_features.py`):** `F01_log_amount`, `F02_category_deviation`, `F03_allocation_utilization`, `F04_receipt_coverage`, `F05_days_since_grant_start`, `F06_normalized_day_of_period`, `F07_transaction_frequency_30d`, `F08_has_invoice`, `F09_is_round_amount`, `F10_category_code`, `F11_correction_rate_org`, `F12_amount_to_grant_ratio`. Fit strictly on `train`, causal date bounds, explicit `None` on undefined denominators.

---

## 5. Executed Commands & Observed Test Results

| Command | Observed Outcome |
|---|---|
| `python -m pytest tests/ -q --tb=short` (inside `ml/`) | **`79 passed in 9.83s`** (0 failed, 0 warnings across 7 test files) |
| `ml.scripts.pipeline` (all 11 subcommands on `small` + `large`) | All exited `0` (`generate-financial large` generated `108,064` rows in `8.51s`; `generate-documents --count 100` in `3.55s`) |
| `python -m pytest tests/unit/ -q --tb=short` (inside `services/api/`) | **`149 passed in 17.77s`** (core API unit suite intact) |
| `python scripts/security_check.py` | **`PASSED (7/7 checks across 414 files, zero secrets found)`** |
| `python scripts/verify_api_live.py` (against live `:8000`) | **`10/10 PASSED`** (`77` OpenAPI paths) |
| Live Health Checks (`:8000/ready` & `:5173/`) | `:8000/ready` -> `200 {"status":"ready","checks":{"database":"ok","object_storage":"ok"}}`; `:5173/` -> `200` |

---

## 6. ProofExtract Readiness & Remaining Governance Blockers

- **ProofExtract Readiness:** Technical synthetic fixture corpus (`100` watermarked PDFs + `100` field annotations + `100` grayscale normalized page renders + `proofextract_metrics.py`) is **READY** for Phase 15.2 baseline parser implementation on synthetic data.
- **Remaining Governance & Operational Blockers:**
  1. **`D-17`–`D-21` Pending:** Real NGO financial records and private MinIO PDFs remain **explicitly blocked** from AI pipelines.
  2. **Pre-Pilot Security Scanners (`NOT_RUN` locally on Windows):** `semgrep`, `gitleaks`, `pip-audit`, `trivy`, `k6`, and local `ruff.exe` (quarantined by Windows Defender) remain configured for Ubuntu CI execution (`.github/workflows/security_scan.yml`).
  3. **No Production AI Deployment:** `AI_PROVIDER = "disabled"` remains enforced in `services/api/src/trustsetu/core/config.py`.
