# PHASE 15.4 STABILIZATION REPORT — TrustSetu360 × JANVISHWAS

**Date:** 2026-11-30  
**Scope:** Outstanding Phase 15.4 stabilization & verification without introducing new business functionality.  
**Governance Posture:** `D-19` & `D-20` remain **Pending**; Live LLM RAG (`Experiment E`) remains **`BLOCKED / NOT_RUN`**; Phase 15.5 (`AnomalyLab`) was **not** started.

---

## 1. Task 1 — OCR Worker `[WinError 5] Access is denied` Diagnosis & Fix

### Root Cause
1. **Windows Host / Defender & Sandbox Process Restriction (Host Environment):** Consecutive `CreateProcess` spawns on this Windows 11 host—especially via `.venv\Scripts\python.exe` launcher stubs—intermittently trigger `[WinError 5] Access is denied`. ACL inspection confirmed `C:\Users\Dell\AppData\Local\Temp` (`rwx: [true, true, true]`) and `C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe` are accessible; `ml\.venv\Scripts\python.exe` and `services\api\.venv\Scripts\python.exe` exist.
2. **Application Defects Fixed in [`services/api/src/trustsetu/modules/proofextract/worker_adapter.py`](services/api/src/trustsetu/modules/proofextract/worker_adapter.py):**
   - Previously `run_isolated_proofextract_worker` caught only `subprocess.TimeoutExpired`, allowing `PermissionError` / `OSError` to bubble into an unhandled HTTP 500 instead of raising `ProofExtractWorkerError("WORKER_LAUNCH_DENIED" | "WORKER_LAUNCH_FAILED")` for [`service.py`](services/api/src/trustsetu/modules/proofextract/service.py)'s fail-closed manual-entry fallback.
   - When `PROOFEXTRACT_WORKER_PYTHON` is unset, `_resolve_worker_python_and_env` now prefers `sys._base_executable` (while keeping stripped environment isolation and `ml/src` + `ml/.venv/Lib/site-packages` on `PYTHONPATH`), avoiding double `CreateProcess` through Windows venv launcher stubs.
   - Added bounded retry (`max_attempts=3`, linear `0.5s` / `1.0s` backoff) specifically on transient `PermissionError` before failing closed with `WORKER_LAUNCH_DENIED`.
3. **Tests Added & Executed:**
   - [`services/api/tests/unit/test_proofextract_worker_adapter.py`](services/api/tests/unit/test_proofextract_worker_adapter.py): `2/2` unit tests verify transient retry recovery and persistent `WORKER_LAUNCH_DENIED` fail-closed behavior.
   - Full backend suite (`services/api/tests`): **`221 passed, 0 failed`** (`222.86s`), including `test_phase15_2_end_to_end_synthetic_extraction_review_draft_and_isolation` and `test_phase15_2_scanned_png_rapidocr_end_to_end`.

### Authorized Verification Commands
- **Native Windows PowerShell (authorized user session):**
  ```powershell
  cd D:\Projects\TrustSetu360\services\api
  $env:PROOFEXTRACT_WORKER_PYTHON = "D:\Projects\TrustSetu360\ml\.venv\Scripts\python.exe"
  & "C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe" -c "__import__('sys').path.insert(0,'src');__import__('sys').path.insert(0,'.venv/Lib/site-packages');__import__('sys').exit(__import__('pytest').main(['tests/integration/test_phase15_2_proofextract.py','-v']))"
  ```
- **Linux CI (`ubuntu-latest`):**
  ```bash
  cd services/api
  pytest tests/unit/test_proofextract_worker_adapter.py tests/integration/test_phase15_2_proofextract.py -v
  ```

---

## 2. Task 2 — Real Headless Chrome CDP Browser E2E Verification

Executed headless Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe --headless=new --remote-debugging-port=9225`) via `phase15_4_cdp_e2e.mjs` against live Vite (`http://127.0.0.1:5173`) and Uvicorn/PostgreSQL (`http://127.0.0.1:8000`):

| E2E Flow | Verification Result |
|---|---|
| Open JANVISHWAS (`/` -> `/ngos`) & select published NGO (`Community Water Access Initiative`) | **PASS** |
| Ask funding question & verify exact INR amounts (`1,200,000.00`, `1,000,000.00`, `760,000.00`) | **PASS** (`Grounded Answer` + `[CIT-xx]`) |
| Click suggested follow-up question (`conversation_id` preserved) | **PASS** |
| Click citation link (`View public profile` on `/ask?org=...`) | **PASS** (navigates to `/ngos/11111111-1111-1111-1111-111111111111`) |
| Request bank account balance & internal reviewer notes | **PASS** (`Outside Public Scope`, zero `UTR-` exposure) |
| Live replacement `v1` (`250,000.00`) -> `v2` (`350,000.00`) on temporary fixture | **PASS** (`(v2)` & `350,000.00` reflected immediately) |
| Live moderator retraction of `v2` | **PASS** (`No active published public disclosure is currently available`, HTTP `404`) |
| Keyboard navigation (`Tab` -> `Skip to main content` -> `Enter` -> `#main-content`, input `Enter`) | **PASS** |
| Responsive layout (`320px`, `375px`, `1440px` on `/ask` & `/ngos/:id`) | **PASS** (`0` pageErrors, `0` unexpected 5xx; note pre-existing `PublicShell` single-row header measured `388px` min width at `320px`/`375px`) |

Temporary lifecycle test records (`Phase14 Workflow C Trust`) were cleanly removed after verification.

---

## 3. Task 3 — Retrieval Profiling & Optimization (`1,000` NGOs / `10,916` Chunks)

Profiler script [`ml/src/ml/scripts/profile_retrieval.py`](ml/src/ml/scripts/profile_retrieval.py) identified three bottlenecks in [`ml/src/ml/retrieval/embeddings.py`](ml/src/ml/retrieval/embeddings.py):
1. Python full-corpus `10,916`-chunk scan in `BM25KeywordRetriever` -> replaced with inverted `_postings`, precomputed `_idf`, `_org_docs`/`_state_docs`/`_sector_docs` indexes, and `heapq.nlargest`.
2. Fancy-index matrix slice copy (`16.8 MB`) + full `np.argsort` + first-query OpenBLAS cold init in `LocalCosineVectorIndex` -> replaced with contiguous zero-copy `self._matrix @ q` unfiltered fast path, precomputed `_org_indices`/`_state_indices`/`_sector_indices`, `np.argpartition` top-K selection, and matmul warmup in `build()`.
3. First-call ONNX Runtime JIT spike -> warmed up in `ONNXEmbeddingEngine._ensure_loaded()`.

| Metric (`1,000` NGOs / `10,916` Chunks) | Before | After (`after2` / `eval_v2`) |
|---|---|---|
| `eval_v2` `hybrid_unfiltered` (`p50` / `p95`) | `580.99 ms` p95 (4-query cold run) | **`29.76 ms` / `86.58 ms`** (20 warm queries) |
| `eval_v2` `hybrid_org_filtered` (`p50` / `p95`) | — | **`17.52 ms` / `24.86 ms`** |
| Stage Profiler `hybrid_unfiltered` (`p50` / `p95`) | `70.70 ms` / `124.83 ms` | **`30.26 ms` / `41.92 ms`** |
| Stage Profiler `hybrid_org_filtered` (`p50` / `p95`) | `28.55 ms` / `48.37 ms` | **`13.89 ms` / `21.29 ms`** |
| `bm25_search_unfiltered` (`p50` / `p95`) | `39.34 ms` / `167.62 ms` | **`14.30 ms` / `114.59 ms`** |
| `vector_sim_unfiltered` (`p50` / `p95`) | `18.68 ms` / `363.48 ms` | **`1.96 ms` / `51.76 ms`** |
| `vector_sim_org_filtered` (`p50` / `p95`) | `8.14 ms` / `17.17 ms` | **`0.27 ms` / `14.48 ms`** |

*(Live publication revalidation and exact Decimal/INR formatting remain untouched.)*

---

## 4. Task 4 — Separated Multilingual Evaluation (English / Hindi / Marathi)

Updated [`ml/src/ml/retrieval/eval_v2.py`](ml/src/ml/retrieval/eval_v2.py) to evaluate **`384`** total cases (`336` EN, `24` HI, `24` MR) and **`22`** dense probes (`10` EN, `6` HI, `6` MR) with strictly separated per-language metrics:

| Experiment / Language | Subset Size | Recall@1 | Recall@5 | MRR | Status / Intent Acc | Answerability F1 |
|---|---|---|---|---|---|---|
| Exp B (`bge-small-en-v1.5`): English | `10` probes | `1.0000` | `1.0000` | `1.0000` | — | — |
| Exp B (`bge-small-en-v1.5`): Hindi | `6` probes | `0.1667` | `0.1667` | `0.1667` | — | — |
| Exp B (`bge-small-en-v1.5`): Marathi | `6` probes | `0.0000` | `0.0000` | `0.0000` | — | — |
| Exp B (`paraphrase-multilingual-MiniLM-L12-v2`): English | `10` probes | `0.9000` | `1.0000` | `0.9500` | — | — |
| Exp B (`paraphrase-multilingual-MiniLM-L12-v2`): Hindi | `6` probes | `0.3333` | `0.5000` | `0.4167` | — | — |
| Exp B (`paraphrase-multilingual-MiniLM-L12-v2`): Marathi | `6` probes | `0.5000` | `0.5000` | `0.5000` | — | — |
| Exp C (`hybrid_rrf`): **English** | `336` QA (`250` ret) | `0.9960` | `1.0000` | `0.9980` | `1.0000` / `1.0000` | `1.0000` (`274/62/0/0`) |
| Exp C (`hybrid_rrf`): **Hindi** | `24` QA (`21` ret) | `0.2857` | `1.0000` | `0.5476` | `1.0000` / `1.0000` | `1.0000` (`21/3/0/0`) |
| Exp C (`hybrid_rrf`): **Marathi** | `24` QA (`21` ret) | `0.4286` | `1.0000` | `0.6429` | `1.0000` / `1.0000` | `1.0000` (`21/3/0/0`) |

---

## 5. Task 5 — Full Post-Edit Regression Summary

| Suite | Result |
|---|---|
| `ml/tests` (`pytest`) | **105 passed, 0 failed** (`180.29s`) |
| `services/api/tests` (`pytest`, all backend suites incl. OCR subprocess & AskJANVISHWAS PG E2E) | **221 passed, 0 failed** (`222.86s`) |
| `mypy` (`modules/proofextract` + `modules/askjanvishwas`) | **0 errors** across `11` source files |
| `apps/web` ESLint (`eslint . --max-warnings 0`) | **Exit 0**, `0` warnings |
| `apps/web` TypeScript + Vite build (`tsc && vite build`) | **Exit 0**, `813` modules built |
| `apps/web` Vitest (`12` test files) | **50 passed, 0 failed** (`52.81s`) |
| `scripts/security_check.py` | **7/7 PASSED** (`546` files scanned) |
| `scripts/verify_api_live.py` | **10/10 PASSED** (`87` OpenAPI paths) |
| Real Headless Chrome CDP (`phase15_4_cdp_e2e.mjs`) | **ALL E2E FLOWS PASSED** |
| Live LLM RAG (`Experiment E`) | **`BLOCKED / NOT_RUN`** (`D-19` & `D-20` Pending) |
