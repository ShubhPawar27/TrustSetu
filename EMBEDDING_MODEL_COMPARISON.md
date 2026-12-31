# EMBEDDING MODEL COMPARISON — Phase 15.4 AskJANVISHWAS

**Benchmark Source:** [`ml/reports/askjanvishwas/askjanvishwas_eval_report.json`](ml/reports/askjanvishwas/askjanvishwas_eval_report.json)  
**Corpus Evaluated:** `262` provenance-bound public chunks (`24` published synthetic NGOs)  
**Hardware / Runtime:** CPU-only `onnxruntime` via `fastembed==0.9.1`, `OMP_NUM_THREADS=2`, `HF_HUB_OFFLINE=1`

---

## 1. Side-by-Side Empirical Results

| Metric | `BAAI/bge-small-en-v1.5` (Quantized ONNX) | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (Quantized ONNX) |
|---|---|---|
| License | MIT | Apache-2.0 |
| Embedding Dim | `384` | `384` |
| Raw Output L2 Norm | `1.0000` (already normalized) | `4.1779` (unnormalized — L2 normalized in `ONNXEmbeddingEngine`) |
| 262-Chunk Batch Encode Time | `21,618.14 ms` | `19,984.88 ms` |
| Single Query p50 Latency | `15.28 ms` | `16.22 ms` |
| Single Query p95 Latency | `749.44 ms` | `116.34 ms` |
| English Recall@1 | `1.0000` | `1.0000` |
| English MRR | `1.0000` | `1.0000` |
| Multilingual (HI/MR) Recall@1 | `0.0000` | `0.5000` |
| Multilingual (HI/MR) MRR | `0.0000` | `0.5000` |
| Overall Probe MRR | `0.5556` | `0.7778` |

## 2. Scale Benchmark (`BAAI/bge-small-en-v1.5` + BM25 Hybrid RRF)

| Corpus Scale | Chunks | BM25 Fit Time | ONNX Sample Encode (`64` chunks) | Matrix Index Build | BM25 Query p50 | Hybrid RRF Query p50 | Hybrid RRF Query p95 |
|---|---|---|---|---|---|---|---|
| `100` NGOs | `1,090` | `79.66 ms` | `5,360.90 ms` | `6.52 ms` | `4.43 ms` | `25.64 ms` | `28.26 ms` |
| `1,000` NGOs | `10,916` | `773.24 ms` | `5,804.93 ms` | `46.19 ms` | `58.43 ms` | `184.62 ms` | `580.99 ms` |

## 3. Architectural Takeaway

- **Why stock PostgreSQL uses Local Cosine Vector Index + SQL/BM25:** Container `postgres:16-alpine` lacks `pgvector`, making exact float32 `numpy` cosine search + SQL/`pg_trgm` zero-extension, deterministic, and sub-30 ms at 100 NGOs (`<200 ms` p50 even at 1,000 NGOs / ~11k chunks).
- **Important Bug Found & Fixed:** Unnormalized ONNX embeddings (`paraphrase-multilingual-MiniLM-L12-v2` norm `4.1779`) skew dot-product similarity unless explicitly L2-normalized per row (`l2_normalize` in `ml/src/ml/retrieval/embeddings.py`).
