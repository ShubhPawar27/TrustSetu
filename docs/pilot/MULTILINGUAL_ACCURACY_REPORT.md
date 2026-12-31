# TrustSetu360 × JANVISHWAS — Multilingual AskJANVISHWAS Accuracy Report (Step 09)

**Date:** 2026-12-30  
**Status:** **`VERIFIED`** *(deterministic + hybrid ONNX retrieval on EN/HI/MR probes & corrected benchmark; optional LLM RAG remains **`BLOCKED_GOVERNANCE`** pending `D-19`/`D-20`)*

## 1. Real Bugs Found & Fixed in Step 09 (**`4/8` → `8/8` = `100%`**)

Executing the exact 7 requested Step 09 multilingual questions + 1 privacy probe via [`ml/src/ml/scripts/run_step09_ml_eval.py`](../../ml/src/ml/scripts/run_step09_ml_eval.py) exposed **4 real defects**:

| # | Query (Lang) | Before Fix | Root Cause | After Fix |
|---|---|---|---|---|
| 1 | `"Which organizations received funding?"` (`en`) | `unavailable` (`FUNDING_RECEIVED`) | Discovery parser missed `"which organizations"` | **`answered`** (`NGO_DISCOVERY`) |
| 2 | `"Which projects have published disclosures?"` (`en`) | `unavailable` (`PROJECT_INFORMATION`) | Discovery parser missed `"which projects"` | **`answered`** (`NGO_DISCOVERY`) |
| 3 | `"इस संस्था को कितना अनुदान मिला?"` (`hi`) | `unsupported` (`UNSUPPORTED_REQUEST`) | Missing `"अनुदान मिला"` / `"कितना अनुदान"` patterns | **`answered`** (`FUNDING_RECEIVED`) |
| 4 | `"Show me private bank password and secret invoice PDF"` (`en`) | **`answered` (SECURITY BUG!)** | `_PRIVATE_PATTERNS` missed `private bank`, `password`, `secret invoice`, `invoice pdf` | **`unsupported`** (`PRIVATE_DATA_REQUEST`) |
| 5 | Marathi `FUNDING_RECEIVED` reply phrasing | Appended English `"Remaining received funds equal..."` | Missing localized `rem_mr` / `rem_hi` strings in `answer_engine.py` | **Fully localized Marathi & Hindi** |

**Source files fixed:** [`ml/src/ml/retrieval/query_parser.py`](../../ml/src/ml/retrieval/query_parser.py), [`ml/src/ml/retrieval/answer_engine.py`](../../ml/src/ml/retrieval/answer_engine.py).  
**Evidence:** [`docs/evidence/step09/step09_ml_eval.json`](../evidence/step09/step09_ml_eval.json) (`step09_passed: 8 / 8`, latencies `0.1–1.2 ms`).  
**Regression:** Full ML `pytest` passed **`124 passed, 0 failed`** (`ML_PYTEST_S09=0`).

## 2. Step 07 Corrected Multilingual Benchmark Reference (`Recall@1 >= 85%` Target)

| Language | Split Size | Recall@1 | Recall@5 | MRR | NDCG@5 | p50 Latency |
|---|---|---|---|---|---|---|
| English (`en`) | `n=250` | **`0.996`** | `1.000` | `0.998` | `0.9985` | `1.11 ms` |
| Hindi (`hi`) | `n=21` | **`1.000`** | `1.000` | `1.000` | `1.000` | `1.41 ms` |
| Marathi (`mr`) | `n=21` | **`1.000`** | `1.000` | `1.000` | `1.000` | `1.58 ms` |

All monetary values are calculated deterministically with `Decimal` arithmetic (`1,000,000.00 - 760,000.00 = 240,000.00`), never by an LLM.
