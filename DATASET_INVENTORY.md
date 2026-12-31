# DATASET_INVENTORY.md — Generated Synthetic Datasets & Evaluation Artifacts

**Version:** `15.1.0` · **Generated At:** 2026-11-27 · **Classification:** `SYNTHETIC_ONLY` (`is_synthetic=True`)

> **Notice:** Raw, processed, golden, and evaluation JSON payloads are excluded from Git via `ml/.gitignore` and reproduced deterministically via `python -m ml.scripts.pipeline`. Manifests (`ml/datasets/manifests/*.json`) and reports (`ml/reports/*.json`) are version-controlled.

---

## 1. Core Financial Datasets

| Dataset / Profile | Seed | Storage Location | Record Counts |
|---|---|---|---|
| **Financial (`small`)** | `42` | `ml/datasets/raw/financial/small/` | `100` orgs, `193` projects, `293` grants, `600` receipts, `1,036` allocations, `3,934` expenditures (`3,646` posted, `288` superseded) |
| **Financial (`large`, target scale)** | `200` | `ml/datasets/raw/financial/large/` | `1,000` orgs, `5,000` projects, `10,000` grants, `20,000` receipts, `30,000` allocations, `108,064` expenditures (`100,000` posted, `8,064` superseded) |
| **Processed Financial (`small`)** | `42` | `ml/datasets/processed/financial/small/` | `3,934` validated expenditures, `293` Decimal grant totals |
| **Processed Financial (`large`)** | `200` | `ml/datasets/processed/financial/large/` | `108,064` validated expenditures, `10,000` Decimal grant totals |
| **Financial Features (`small`)** | `42` | `ml/datasets/processed/features/small/features.json` | `3,934` 12-feature vectors + `category_vocab.json` |
| **Golden Financial Fixture** | Deterministic | `ml/datasets/golden/golden_fixture.json` | `1` org, `1` project, `1` grant (`1200000.00` award, `1000000.00` received, `760000.00` spent) |

---

## 2. Document & Annotation Datasets (ProofExtract)

| Dataset | Seed | Storage Location | Record Counts |
|---|---|---|---|
| **Synthetic PDFs** | `42` | `ml/datasets/raw/documents/` | `100` PDFs (`31` invoice, `27` grant_agreement, `22` project_report, `20` payment_voucher), all watermarked `"SYNTHETIC TEST DOCUMENT"` |
| **Field Ground Truth** | `42` | `ml/datasets/raw/annotations/annotations_00000000.json` | `100` enriched `DocumentAnnotation` records (SHA-256 `8ffe3fba...`) |
| **Preprocessed Pages** | — | `ml/datasets/processed/documents/` | `100` rendered grayscale normalized PNG page artifacts + `preprocessing_manifest.json` |

---

## 3. Evaluation & Public Datasets

| Dataset | Storage Location | Record Counts & Scope |
|---|---|---|
| **AskJANVISHWAS Public Corpus** | `ml/datasets/processed/public_corpus/corpus.json` | `25` published entries filtered out of `40` synthetic snapshots (`retracted`/`superseded` excluded; checksum `845decd9e0a91fbf...`) |
| **AskJANVISHWAS Q&A Eval Set** | `ml/datasets/evaluation/askjanvishwas_qa.json` | `200` Q&A cases across 10 categories (factual, unavailable field, missing period, retraction check, prompt injection) |
| **ExplainMyAlert Eval Cases** | `ml/datasets/evaluation/explain_my_alert_cases.json` | `27` cases covering Golden `RULE-01`, `RULE-01`..`RULE-06`, and `2` adversarial cases (accusatory phrasing, invented operand) |
| **ProofExtract Eval Cases** | `ml/datasets/evaluation/proofextract_cases.json` | `4` deterministic extraction metric calibration cases |
| **AnomalyLab Research Splits** | `ml/datasets/evaluation/anomaly_lab/` | `3,646` posted expenditures partitioned into `train` (`2,533` ordinary / `111` injected), `val` (`508` / `23`), `test` (`456` / `15`) |
| **Legacy Smoke Fixture** | `datasets/synthetic/csv_import_sample.csv` | Core P0 CSV import fixture preserved untouched |
