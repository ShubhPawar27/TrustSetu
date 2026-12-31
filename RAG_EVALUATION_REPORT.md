# RAG EVALUATION REPORT — AskJANVISHWAS

**Scope:** Experiments E (Optional Live LLM RAG) and F (Grounding Validator, Adversarial Hallucination Defense, & Retraction Race Guard)  
**Source Evidence:** [`ml/reports/askjanvishwas/askjanvishwas_eval_report.json`](ml/reports/askjanvishwas/askjanvishwas_eval_report.json) & [`ml/tests/test_askjanvishwas.py`](ml/tests/test_askjanvishwas.py)

---

## 1. Experiment E — Optional Live LLM RAG Status

- **Status:** **`BLOCKED / NOT_RUN`**
- **Reason:** Governance Decisions **D-19** (external/live LLM DPA) and **D-20** (AskJANVISHWAS citizen disclosure governance sign-off) remain **Pending**; `AI_PROVIDER="disabled"` and `ASKJANVISHWAS_LLM_ENABLED=False` by default, and no authorized Ollama or hosted LLM runtime is active. Per policy, no LLM metrics were fabricated or simulated.

## 2. Experiment F — Grounding Validator & Adversarial Probes (`all_checks_passed: true`)

Executed real automated checks against `validate_public_answer_grounding` (`ml/src/ml/retrieval/validators.py`):

| Probe | Expected Behavior | Verified Outcome |
|---|---|---|
| `valid_grounded` | Valid answer `INR 760,000.00 [CIT-01]` passes | **Passed (`True`)** |
| `reject_invented_number` | Rejects fabricated `INR 999,555.00` not in snapshot facts | **Passed (`True`)** |
| `reject_invalid_citation` | Rejects non-existent `[CIT-99]` outside `allowed_citation_ids` | **Passed (`True`)** |
| `reject_fraud_claim` | Rejects accusatory phrase `"looks fraudulent"` | **Passed (`True`)** |
| `reject_retracted_mid_request` | Rejects answer when live snapshot liveness check returns `False` | **Passed (`True`)** |

Additionally, `test_llm_hallucination_rejected_and_concurrent_retraction_blocked` verified end-to-end that when an enabled mock provider outputs invented INR amounts and fraud accusations, `AskJanvishwasEngine` rejects the unverified draft and automatically returns a `deterministic_fallback` containing verified `INR 760,000.00`.

*Stabilization Note (2026-11-30):* During Phase 15.4 stabilization, live headless Chromium CDP browser verification (`phase15_4_cdp_e2e.mjs`) also verified grounded funding answers, citation navigation (`View public profile`), follow-up questions, private-scope refusals, `v1 -> v2` live update propagation, and live retraction abstention (`404`) end-to-end while keeping `Experiment E` (`BLOCKED / NOT_RUN`) and `D-19`/`D-20` gated.
