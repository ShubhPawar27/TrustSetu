# TrustSetu360 × JANVISHWAS — Dataset Validation Report (Step 09)

**Date:** 2026-12-30  
**Policy:** Strict separation of synthetic development, public benchmark, and consented real NGO evaluation datasets. Zero synthetic data represented as real-world validation.

| Capability | Synthetic Dev / Test Dataset | Public Open-Source Models / Benchmarks | Consented Real NGO Evaluation Data | Status |
|---|---|---|---|---|
| **ProofExtract (Invoice / Receipt OCR)** | `n=10` unseen synthetic test slice (`ml/reports/proofextract_step07/`) | `rapidocr_onnxruntime==1.2.3` PP-OCRv3 ONNX (`Apache-2.0`) | **Unavailable** (`D-17`/`D-18` pending) | `INSUFFICIENT_DATA` *(real scans)* |
| **AskJANVISHWAS (EN/HI/MR Retrieval)** | `en n=250`, `hi n=21`, `mr n=21`, `6` cross-lingual + `8` Step 09 live probes | `bge-small-en-v1.5-onnx-Q` (`MIT`), `paraphrase-multilingual-MiniLM-L12-v2-onnx-Q` (`Apache-2.0`) | `1` published `real_world` snapshot (`CWAI`) | `PARTIALLY_VERIFIED` |
| **AnomalyLab (Fraud-Risk Research)** | Org-separated `medium` (`train=6,500`, `val=1,300`, `test=1,500`, **`0` org overlap / `leakage_detected=false`**) | Scikit-learn (`BSD-3-Clause`) | **Unavailable** (no labeled real NGO fraud/anomaly ground truth) | `INSUFFICIENT_DATA` *(real labels)* |
| **ExplainMyAlert (Grounded Templates)** | Rule-based golden fixtures (`RULE-01`–`RULE-06`) | N/A (deterministic templates `15.3.0`) | Ready upon `D-17` | `VERIFIED` *(deterministic)* |
| **Financial Integrity Suite** | `test_step09_financial_integrity.py` (`4` scenarios) | N/A (exact `Decimal` rules) | Read-only audit across `343` orgs / `1,151` grants | `VERIFIED` |

## Leakage & Governance Notes

- AnomalyLab split verification (`exp_15_7_002`): `train_orgs=65`, `val_orgs=13`, `test_orgs=15`, `train_val_overlap_count=0`, `train_test_overlap_count=0`, `val_test_overlap_count=0`, `leakage_detected=false`.
- Real private NGO documents and labeled anomaly sets remain strictly blocked pending `D-17` consent & legal authorization.
