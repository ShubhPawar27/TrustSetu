# ASKJANVISHWAS ERROR ANALYSIS

**Scope:** Real failure modes discovered and fixed during Phase 15.4 engineering & evaluation (`360`-case benchmark + backend integration + live HTTP checks)

---

## 1. Empirical Issues Found & Resolved During Phase 15.4

1. **Unnormalized Multilingual ONNX Vectors:** Raw embeddings from `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` had L2 norm `4.1779` rather than `1.0`. Resolved by enforcing `l2_normalize()` inside `ONNXEmbeddingEngine`.
2. **Non-English English-Only Dense Recall (`0.00` MRR on `bge-small-en-v1.5` for Hindi/Marathi):** `BAAI/bge-small-en-v1.5` scores `1.0000` MRR on English queries and `0.0000` on Devanagari Hindi/Marathi queries, whereas `paraphrase-multilingual-MiniLM-L12-v2` reaches `0.5000` multilingual MRR. Keeping Devanagari keyword tokenization in `query_parser.py` + `BM25KeywordRetriever` protects Hindi/Marathi accuracy.
3. **Organization Key & Status Mismatch Between Public Projection & Engine (`id` vs `organization_id`, `is_preview=False`):**
   - `build_enhanced_public_profile()` outputs `organization["id"]` (not `organization_id`) and omits `publication["status"]` when `is_preview=False`.
   - Resolved in `corpus_builder.py` & `answer_engine.py` (accepting `organization_id` or `id`) and `index_manager.py` (attaching verified DB `snap.status`).
4. **Regex Edge Bugs Caught in Benchmark Iteration 1 (`12/360` initial misses -> `0/360`):**
   - Word boundary `\b` after `*` in `select\s+\*` failed to match `SELECT * FROM users`.
   - Substring `"initiative"` inside NGO name `"Sahyadri Watershed Initiative"` falsely triggered `PROJECT_INFORMATION`.
   - Exact sector string equality failed `"Water"` against `"Water & Sanitation"`.
   - Unknown category name (`"Aviation category"`) needed regex extraction so missing category returns `unavailable` rather than all categories.
   - `retraction_correctness()` expects strictly `retracted`/`superseded` cases, not `draft`/`submitted`/`returned`/`approved`.
5. **Compound Question Priority (`FUNDING_RECEIVED` vs `EXPENDITURE_TOTAL`):** Live test of `"What is the total expenditure and remaining received funds?"` matched `"received"` ahead of `"expenditure"` in deterministic single-intent order and still returned grounded `INR 1,000,000.00` + `INR 240,000.00`. Future multi-intent decomposition is queued for optional P1 enhancements.
6. **Host Environment Execution Limits Observed Honestly:** `test_phase15_2_scanned_png_rapidocr_end_to_end` hit host `[WinError 5] Access is denied` in `subprocess.run`, and `chrome_devtools` MCP was unavailable to run automated Chromium UI actions.
