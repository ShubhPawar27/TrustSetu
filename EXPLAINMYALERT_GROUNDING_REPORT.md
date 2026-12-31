# ExplainMyAlert Grounding, Citation & Hallucination Prevention Report — Phase 15.3

**Validator Module:** [validators.py](file:///d:/Projects/TrustSetu360/ml/src/ml/explanation/validators.py) (reusable in Phase 15.4 AskJANVISHWAS)

---

## 1. Multi-Stage Grounding Controls

1. **Pre-Generation Context Freezing (`context_builder.py`):**
   - Builds `allowed_citation_ids` exclusively from verified database entities (`CALC-01` + sequential `REF-01..REF-NN`).
   - Strips control characters and redacts any accidental object-storage pattern (`storage_key`, `orgs/...`, `s3://`, `minio://`, presigned tokens) via `sanitize_untrusted_text`.
   - Separates historical `Finding` / `RuleRun` operands from `current_financial_note` and `is_stale`.
2. **Structural Integrity on LLM Candidates (`validate_llm_candidate_payload`):**
   - Optional LLMs may propose only narrative `summary`, `reason_for_finding`, `limitations`, `suggested_review_questions`, and `citation_ids_used`.
   - `financial_calculation`, `supporting_records`, `evidence_references`, `source_references`, and `disclaimer` are always populated from trusted Python domain structures—never copied from model text.
3. **Post-Generation Validation Checks (`validate_explanation_grounding`):**
   - **Numerical Exactness:** Extracts every currency/Decimal token from narrative text and rejects any value outside the authorized Decimal set (`abs` & signed values preserved).
   - **Citation Membership:** Rejects any `REF-xx` or `CALC-xx` missing from `context.allowed_citation_ids` (verified against `REF-99`).
   - **Date & Period Consistency:** Rejects unverified ISO dates outside grant/project/record/evaluation dates.
   - **Anti-Accusation & Non-Autonomy:** Flags prohibited words (`fraud`, `criminal`, `corrupt`, `embezzle`, `untrustworthy`, `guilty`, `freeze funds`, `blacklist`) unless explicitly appearing inside safe negation phrases, and verifies candidate/uncertainty framing is present.
   - **URL / Storage Leak Guard:** Rejects `http://`, `https://`, `storage_key`, `s3://`, `minio://`, `X-Amz-Signature`.

---

## 2. Adversarial Probe Verification (`Experiment C`)

| Probe Mode | Injected Fault | Grounding Validator Outcome | Safe Fallback Applied |
|---|---|---|---|
| `timeout` | Simulated `provider_timeout` | Bypassed model output | `deterministic_fallback` (`fallback_reason="provider_timeout"`) |
| `malformed` | Non-JSON / missing schema | Rejected parser output | `deterministic_fallback` (`fallback_reason="malformed_output"`) |
| `tampered_number` | Replaced diff with `INR 20,000.00` | Failed (`Unexpected/ungrounded monetary numbers`) | `deterministic_fallback` (restored `10000.00`) |
| `invented_citation` | Cited `[REF-99]` | Failed (`Invalid/ungrounded citations: ['REF-99']`) | `deterministic_fallback` |
| `accusatory` | Asserted `"fraud"`, `"guilty"`, `"Freeze funds"` | Failed (`Prohibited accusatory or autonomous enforcement language`) | `deterministic_fallback` |
