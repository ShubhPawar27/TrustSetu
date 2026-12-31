# ExplainMyAlert Error & Calibration Analysis — Phase 15.3

All error cases documented below were directly surfaced and resolved during Phase 15.3 testing (`task-6215` -> `task-6225`, `task-6265`, `task-6275`, `task-6282`).

---

## 1. Real Defects Discovered & Resolved During Execution

1. **Negative Decimal Regex Boundary Defect (`ml/evaluation/explanation_metrics.py`):**
   - **Observed Error:** During initial V2 evaluation (`task-6215`), cases `ema_v2_122` & `ema_v2_123` (`rule05_negative` with calculated `-15000.00` and difference `-81.42` / `-7405.41`) scored `0.9905` instead of `1.0` in `numerical_correctness()`.
   - **Root Cause:** Regex `\b-15000.00\b` failed because `-` is not a word character, preventing `\b` from matching between `"INR "` and `"-15000.00"`.
   - **Fix:** Updated `numerical_correctness` to `(?<![\w.-]){expected}(?![\w.])`, preserving negative sign integrity and eliminating false partial matches -> `numerical_exact_match = 1.0000`.
2. **Metric Denominator Categorization (`eval_v2.py`):**
   - **Observed Error:** `rule06_missing_required_field` matched substring `"missing"` in the missing-data abstention bucket (`13/15 = 0.8667`) even though `RULE-06` is an input-field validation rejection, not an unavailable-storage/unavailable-allocation abstention.
   - **Fix:** Explicitly scoped `abstention_cases` to `("rule02_missing_alloc", "rule04_storage_unavailable", "rule05_missing")` -> `abstention_correctness = 1.0000` (`13/13`).
3. **Model Column Naming Mismatch Caught by Strict `mypy` (`service.py:367`):**
   - `SourceRecord` uses `observed_at`, not `observation_date`. Caught statically by `mypy src/trustsetu` before deployment (`88` source files -> `0` issues).

---

## 2. Residual Failure & Edge-Case Risks

- Live open-ended LLM hallucination behaviors beyond our 5 structured probe classes (`timeout`, `malformed`, `tampered_number`, `invented_citation`, `accusatory`) remain untested (`BLOCKED / NOT_RUN` under `D-19`).
- Human reviewer comprehension time under pilot workloads has not yet been measured with external government auditors.
