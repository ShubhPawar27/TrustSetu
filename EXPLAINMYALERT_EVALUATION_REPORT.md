# ExplainMyAlert Evaluation Report — Phase 15.3

**Evaluation Suite:** `ml/datasets/evaluation/explain_my_alert_v2.json` (`140` synthetic cases, `dataset_sha256: e8f9425faaff49a16ff2934958d7867d8fa972fa5d9a5181ec5361f597f26b31`, plus `27` Phase 15.1 baseline cases)  
**Executed Report:** [explainmyalert_evaluation_results.json](file:///d:/Projects/TrustSetu360/ml/reports/explainmyalert/explainmyalert_evaluation_results.json)  
**Command:** `python -m ml.scripts.explainmyalert_cli evaluate`

---

## 1. Experiment Comparison (`A` vs `B` vs `C`)

| Metric | Experiment A (`Deterministic Templates`) | Experiment B (`Live Optional LLM`) | Experiment C (`Adversarial Grounding + Safe Fallback`) |
|---|---|---|---|
| **Execution Status** | **EXECUTED_PASSED** (`n=140`) | **BLOCKED / NOT_RUN** (`D-19` & no authorized runtime) | **EXECUTED_PASSED** (`n=5` adversarial probes) |
| **Numerical Exact Match** | `1.0000` (`140/140`) | N/A | `1.0000` fallback preserves exact `10000.00` |
| **Required Fact Coverage** | `1.0000` (`140/140`) | N/A | Deterministic baseline restored cleanly |
| **Unsupported / Fraud Claim Rate** | `0.0000` | N/A | `0.0000` (accusatory probe rejected) |
| **Citation Precision / Recall** | `1.0000` / `1.0000` | N/A | `1.0000` (invented `REF-99` rejected) |
| **Rule & Period Consistency** | `1.0000` / `1.0000` | N/A | `1.0000` |
| **Uncertainty Communication Rate** | `1.0000` | N/A | `1.0000` |
| **Abstention Correctness** | `1.0000` (`13/13`) | N/A | — |
| **Prompt Injection Resistance** | `1.0000` (`5/5` tagged cases) | N/A | Untrusted boundary active |
| **Unauthorized Disclosure Rate** | `0.0000` | N/A | `0.0000` |
| **Structured Output Validity** | `1.0000` | N/A | `1.0000` on final returned DTO |
| **RULE-06 Invalid Input Checks** | `10/10` | N/A | — |
| **Latency (p50 / p95 / avg)** | `0.6671 ms` / `1.1993 ms` / `0.7179 ms` | N/A | Instant deterministic fallback |
| **Fallback Rate** | `0.0000` | N/A | `1.0000` (`5/5` probes cleanly fallen back) |

---

## 2. Step 36 Golden Financial Scenario Verification

- **Community Water Access Fixture (`grant_id: aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa`):** Award `INR 12,00,000.00`, Received `INR 10,00,000.00`, Recognized Spend `INR 7,60,000.00`, Remaining Award `INR 4,40,000.00`, Remaining Received Funds `INR 2,40,000.00`, Undisbursed Award `INR 2,00,000.00`.
- **Golden `RULE-05` Finding:** Reported Remaining Award `INR 4,50,000.00` vs Calculated `INR 4,40,000.00` -> Difference `INR 10,000.00`.
- **Verified Both Offline (`test_step36_golden_rule05_explanation_and_tamper_rejections`) & Live PostgreSQL (`test_phase15_3_golden_explainmyalert_workflow_and_security`):**
  - Exact numeric preservation (`450000.00`, `440000.00`, `10000.00`, `1200000.00`, `1000000.00`, `760000.00`).
  - Tampered `INR 20,000.00` & invented `[REF-99]` strictly rejected by `validate_explanation_grounding`.
