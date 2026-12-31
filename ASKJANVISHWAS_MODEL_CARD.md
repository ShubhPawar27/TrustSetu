# ASKJANVISHWAS MODEL CARD

**Model System:** AskJANVISHWAS Grounded Public Disclosure Assistant (v15.4.0)  
**Primary Runtime Mode:** Deterministic Structured Extraction + Hybrid BM25 / CPU ONNX Cosine Retrieval (`fastembed` `0.9.1` + `onnxruntime` `1.32.0`)  
**Optional Generative LLM:** Disabled by default (`DisabledProvider`, gated on Decisions D-19 & D-20)

---

## 1. Retrieval Embedding Models Evaluated

| Model | License | Dimension | Raw Normalization | English MRR | Multilingual (HI/MR) MRR | Query p50 | Role |
|---|---|---|---|---|---|---|---|
| `BAAI/bge-small-en-v1.5` (`Qdrant/bge-small-en-v1.5-onnx-Q`) | MIT | 384 | Unit L2 (`1.0`) | `1.0000` | `0.0000` | `15.28 ms` | Primary English dense retrieval |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (`Qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q`) | Apache-2.0 | 384 | Unnormalized (`4.1779` raw — explicitly L2 normalized by wrapper) | `1.0000` | `0.5000` | `16.22 ms` | Optional EN/HI/MR dense retrieval |

No PyTorch runtime is installed (`ml/.venv` uses `onnxruntime` CPU only).

## 2. Intended Use & Hard Non-Goals

- **Intended Use:** Helping citizens explore approved, currently published TrustSetu360 × JANVISHWAS NGO transparency snapshots (`grant_award`, `funds_received`, `expenditure_total`, categories, projects, sources, reporting periods, registration/FCRA availability).
- **Non-Goals / Prohibited Outputs:** Never outputs fraud probabilities, NGO trustworthiness scores, compliance endorsements, unpublished drafts, retracted history, private bank balances, vendor invoices, beneficiaries, or internal reviewer notes.

## 3. Limitations & Abstention Behavior

- Returns `unavailable` / `insufficient_evidence` when reporting periods, categories, or disclosures are absent; never coerces missing figures to `0.00`.
- Multilingual Devanagari (HI/MR) dense semantic recall (`0.50`) relies heavily on deterministic parser + BM25 Devanagari tokens for financial accuracy; live LLM paraphrase quality remains unbenchmarked (`Experiment E: BLOCKED / NOT_RUN`).
