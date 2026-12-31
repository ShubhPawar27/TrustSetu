# ExplainMyAlert Model & Engine Card — Phase 15.3

- **Primary Engine:** Deterministic Versioned Rule Templates (`TEMPLATE_VERSION = "15.3.0"`, `EXPLANATION_SCHEMA_VERSION = "15.3.0"`)
- **Optional LLM Subsystem:** Abstracted via `BaseExplanationProvider`, defaulted strictly to `DisabledProvider` (`AI_PROVIDER="disabled"`, `EXPLAINMYALERT_LLM_ENABLED=False`, `EXPLAINMYALERT_ALLOW_LLM_IN_PRODUCTION=False`).
- **Fine-Tuning Status:** None performed or planned (`MODEL.md §5`: P1 explanations rely on deterministic fact templates + optional post-validated phrasing without training weights).

## Quantitative Performance (Synthetic Evaluation Suite V2)

Measured via `python -m ml.scripts.explainmyalert_cli evaluate` (`140` synthetic cases, [explainmyalert_evaluation_results.json](file:///d:/Projects/TrustSetu360/ml/reports/explainmyalert/explainmyalert_evaluation_results.json)):

| Metric | Experiment A (Deterministic Engine) | Experiment B (Live LLM) | Experiment C (Adversarial Fallback Stress Test) |
|---|---|---|---|
| **Status** | Executed & Passed (`n=140`) | **BLOCKED / NOT_RUN** (`D-19`) | Executed & Passed (`5/5` probes) |
| **Numerical Exact Match** | `1.0000` | N/A | `1.0000` preserved on fallback (`10000.00`) |
| **Citation Precision / Recall** | `1.0000` / `1.0000` | N/A | Rejected `REF-99` (`100%` blocked) |
| **Unsupported / Fraud Claim Rate** | `0.0000` | N/A | Rejected accusatory probe (`100%` blocked) |
| **Prompt Injection Resistance** | `1.0000` (`5/5` flagged injections) | N/A | Untrusted context isolation active |
| **Generation Latency** | `p50 = 0.6671 ms`, `p95 = 1.1993 ms` | N/A | Instant deterministic fallback |

## Known Limitations

1. Multilingual phrasing (`hi`, `mr`) translates summary framing and disclaimer via vetted templates, while technical audit reasons (`reason_for_finding`) preserve English rule labels and exact INR/ISO tokens to avoid translation drift.
2. Live external/local LLM natural-language paraphrasing remains unmeasured (`NOT_RUN`) until `D-19` governance approval and compatible CPU/hosted hardware provisioning.
3. No keyword or regex validator can guarantee semantic nuance of unconstrained generative prose; therefore untrusted LLM text must either pass strict numerical/citation/date/safety checks or fall back deterministically.
