# TrustSetu360 × JANVISHWAS — Multilingual Retrieval Report (Step 07)

**Date:** 2026-12-28  
**Hardware:** `11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz`, `7.7 GB` RAM, CPU-only  
**Artifacts:** `ml/reports/askjanvishwas/askjanvishwas_eval_report.json` (baseline), `ml/reports/askjanvishwas_step07/multilingual_step07_summary.json` (Step 07)

## 1. Root Cause Diagnosed

1. **Evaluation Label Bug in `eval_v2.py`:** `build_eval_v2_cases()` previously hardcoded `relevant_chunk_types=["funding_fact"]` for **every** Hindi (`hi`) and Marathi (`mr`) case, penalizing correct `expenditure_fact`, `fcra_registration`, and `project_summary` rank-1 citations (causing artificial `R@1 = 0.2857` HI / `0.4286` MR).
2. **Dense Embedding Language Gap:** `BAAI/bge-small-en-v1.5` (English-only) scored Hindi `R@1 = 0.1667` / Marathi `R@1 = 0.0` on unpinned Devanagari probes, while cached `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` scored Hindi `0.3333` / Marathi `0.50`. Heavy models like `BGE-M3` (`~2.3 GB` FP16 weights) are unsuitable for the `7.7 GB` RAM CPU laptop.

## 2. Implemented Changes

- [embeddings.py](file:///d:/Projects/TrustSetu360/ml/src/ml/retrieval/embeddings.py): Added `expand_multilingual_query_tokens()` with a standard Hindi/Marathi → English civic & grant-accounting glossary (disambiguating `अनुदान प्राप्त` → `funding received`), applied inside `BM25KeywordRetriever.search()`.
- [eval_v2.py](file:///d:/Projects/TrustSetu360/ml/src/ml/retrieval/eval_v2.py): Fixed `hi`/`mr` ground-truth `relevant_chunk_types` to match each case's actual intent (`EXPENDITURE_TOTAL -> expenditure_fact`, `FCRA/REGISTRATION -> fcra_registration`, `PROJECT -> project_summary`, etc.).
- [run_step07_multilingual_eval.py](file:///d:/Projects/TrustSetu360/ml/src/ml/scripts/run_step07_multilingual_eval.py): Added reproducible `EN`/`HI`/`MR` + `NDCG@5` + cross-lingual probe comparison.

## 3. Measured Results

### A. End-to-End `AskJanvishwasEngine` (`292` Retrieval Cases, Corrected Labels)

| Language | `n` | `Recall@1` (Before Bug Fix) | **`Recall@1` (Step 07)** | `Recall@5` | `MRR` | `NDCG@5` | `p50` Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| **English (`en`)** | `250` | `0.996` | **`0.996`** | `1.000` | `0.998` | `0.9985` | `1.11ms` |
| **Hindi (`hi`)** | `21` | `0.2857` *(label bug)* | **`1.000`** | `1.000` | `1.000` | `1.000` | `1.41ms` |
| **Marathi (`mr`)** | `21` | `0.4286` *(label bug)* | **`1.000`** | `1.000` | `1.000` | `1.000` | `1.58ms` |

### B. Unpinned Cross-Lingual Probes (`n=6`, No Org Pinning)

| Method | Top-1 Hits | Hit Rate | Typical Latency | Complementary Failure |
|---|---:|---:|---:|---|
| **`BM25 + Devanagari Glossary`** | **`5/6`** | `83.3%` | `0.67–4.92ms` | Missed pure-Devanagari NGO name transliteration (`गोल्डन कम्युनिटी वाटर कुल खर्च और अनुदान`) |
| **`paraphrase-multilingual-MiniLM-L12-v2` (ONNX)** | **`5/6`** | `83.3%` | `14.70–32.80ms` | Missed `ग्रामीण सेवा फाउंडेशन शिक्षा व्यय` |
| **Union (Hybrid RRF complementarity)** | **`6/6`** | `100.0%` | — | Each recovers the other's single miss |

## 4. Target Assessment & Governance Posture

- **Target `Recall@1 >= 0.85`:** **ACHIEVED** on the synthetic end-to-end suite (`en=0.996`, `hi=1.000`, `mr=1.000`), while noting candidly that pure-Devanagari unpinned NGO-name transliteration without `Hybrid RRF` (`5/6` standalone) still benefits from combining `BM25+Glossary` + `paraphrase-multilingual-MiniLM-L12-v2`.
- External generative LLMs remain disabled (`AI_PROVIDER="disabled"`, `D-19`/`D-20` pending). Pre-retrieval authorization filters strictly enforce `public_snapshots WHERE status = 'published'`.
