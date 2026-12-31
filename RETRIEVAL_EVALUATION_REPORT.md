# RETRIEVAL EVALUATION REPORT — AskJANVISHWAS

**Dataset:** [`ml/datasets/evaluation/askjanvishwas_v2.json`](ml/datasets/evaluation/askjanvishwas_v2.json) (`384` labeled cases across all `17` intents: `336` English + `24` Hindi + `24` Marathi)  
**Machine-Readable Report:** [`ml/reports/askjanvishwas/askjanvishwas_eval_report.json`](ml/reports/askjanvishwas/askjanvishwas_eval_report.json)  
**Corpus:** `24` published synthetic NGOs (`262` chunks) + `6` non-published control NGOs (`draft`, `submitted`, `returned`, `approved`, `superseded`, `retracted`)

---

## 1. End-to-End Retrieval & QA Comparison (Experiments A & C)

| Metric | Exp A: Structured + BM25 | Exp C: Hybrid RRF (`BM25` + `bge-small-en-v1.5`) |
|---|---|---|
| Total Cases | `384` | `384` |
| Status Accuracy (`answered`/`ambiguous`/`unavailable`/`unsupported`) | `1.0000` (`384/384`) | `1.0000` (`384/384`) |
| Intent Classification Accuracy (`17` intents) | `1.0000` (`384/384`) | `1.0000` (`384/384`) |
| Financial / Fact Substring Exactness | `1.0000` | `1.0000` |
| Retrieval Cases Evaluated | `292` | `292` |
| Overall Retrieval Recall@1 | `0.9041` | `0.9041` |
| Overall Retrieval Recall@5 | `1.0000` | `1.0000` |
| Overall Mean Reciprocal Rank (MRR) | `0.9401` | `0.9401` |
| Answerability Precision / Recall / F1 | `1.0000` / `1.0000` / `1.0000` (`tp=316, tn=68, fp=0, fn=0`) | `1.0000` / `1.0000` / `1.0000` (`tp=316, tn=68, fp=0, fn=0`) |
| Retraction Correctness (retracted & superseded cases) | `1.0000` (`4/4`) | `1.0000` (`4/4`) |
| Query Latency p50 | `1.95 ms` | `21.49 ms` |
| Query Latency p95 | `3.80 ms` | `32.36 ms` |

---

## 2. Separated Multilingual Retrieval & QA Metrics (Never Combined)

### 2.1 Dense Embedding Model Probes (Experiment B — `262` English Chunks)

| Embedding Model | Dim | Query p50 / p95 | English (`n=10`) R@1 / R@5 / MRR | Hindi (`n=6`) R@1 / R@5 / MRR | Marathi (`n=6`) R@1 / R@5 / MRR |
|---|---|---|---|---|---|
| `BAAI/bge-small-en-v1.5` | `384` | `35.66 ms` / `87.24 ms` | `1.0000` / `1.0000` / `1.0000` | `0.1667` / `0.1667` / `0.1667` | `0.0000` / `0.0000` / `0.0000` |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | `384` | `18.73 ms` / `29.22 ms` | `0.9000` / `1.0000` / `0.9500` | `0.3333` / `0.5000` / `0.4167` | `0.5000` / `0.5000` / `0.5000` |

### 2.2 End-to-End Hybrid RRF (`experiment_c_hybrid_rrf`) by Language

| Language | QA Cases | Status / Intent Acc | Answerability F1 (`tp/tn/fp/fn`) | Retrieval Cases | Recall@1 | Recall@5 | MRR |
|---|---|---|---|---|---|---|---|
| English (`en`) | `336` | `1.0000` / `1.0000` | `1.0000` (`274/62/0/0`) | `250` | `0.9960` | `1.0000` | `0.9980` |
| Hindi (`hi`, Devanagari) | `24` | `1.0000` / `1.0000` | `1.0000` (`21/3/0/0`) | `21` | `0.2857` | `1.0000` | `0.5476` |
| Marathi (`mr`, Devanagari) | `24` | `1.0000` / `1.0000` | `1.0000` (`21/3/0/0`) | `21` | `0.4286` | `1.0000` | `0.6429` |

*Finding:* Monolingual `bge-small-en-v1.5` drops to `0.0000` MRR on Marathi dense probes and `0.1667` on Hindi. End-to-end Hindi/Marathi QA achieves `1.0000` status/intent accuracy and `1.0000` Recall@5 thanks to deterministic Devanagari parsing + structured extraction, whereas citation Recall@1 (`0.2857` HI / `0.4286` MR) reflects English-only source chunk text unless paired with a multilingual dense index and localized chunk metadata.

---

## 3. Scale Latency Profiling & Optimization (`100` vs `1,000` NGOs / `10,916` Chunks)

| Stage / Benchmark | Before (`profile_retrieval.py`) | After Optimization (`after2` / `eval_v2`) | Notes |
|---|---|---|---|
| `1,000` NGOs `hybrid_unfiltered` (stage profiler) | `p50=70.70 ms`, `p95=124.83 ms` (`eval_v2` cold `580.99 ms`) | **`p50=30.26 ms`**, **`p95=41.92 ms`** (`eval_v2`: `p50=29.76 ms`, `p95=86.58 ms`) | ~6.7x `eval_v2` p95 speedup |
| `1,000` NGOs `hybrid_org_filtered` | `p50=28.55 ms`, `p95=48.37 ms` | **`p50=13.89 ms`**, **`p95=21.29 ms`** (`eval_v2`: `p50=17.52 ms`, `p95=24.86 ms`) | Precomputed `_org_indices` / `_org_docs` |
| `bm25_search_unfiltered` (`10,916` chunks) | `p50=39.34 ms`, `p95=167.62 ms` | **`p50=14.30 ms`**, **`p95=114.59 ms`** | Inverted `_postings` + precomputed `_idf` + `heapq.nlargest` |
| `vector_sim_unfiltered` (`10,916 x 384`) | `p50=18.68 ms`, `p95=363.48 ms` | **`p50=1.96 ms`**, **`p95=51.76 ms`** | Zero-copy contiguous matmul + `np.argpartition` + OpenBLAS `build()` warmup |
| `vector_sim_org_filtered` | `p50=8.14 ms`, `p95=17.17 ms` | **`p50=0.27 ms`**, **`p95=14.48 ms`** | ~30x p50 speedup |
| `100` NGOs (`1,090` chunks) `hybrid` | — | `p50=19.58 ms`, `p95=24.60 ms` (`org_filtered` `p95=22.43 ms`) | `bm25_fit_ms=96.20` |

## 4. Experiment D — Live Lifecycle Replacement & Retraction

- `v2 -> v3` update on Golden Community Water (`760,000.00 -> 810,000.00`): **Passed** (`after_replace_has_810k: true`).
- Subsequent retraction invalidation: **Passed** (`after_retract_status: "unavailable"`).
