# ASKJANVISHWAS PROMPT CATALOG

**Source Module:** [`ml/src/ml/retrieval/prompts.py`](ml/src/ml/retrieval/prompts.py)  
**Active Status:** Used only when optional LLM RAG is explicitly enabled and approved (Decisions D-19 / D-20); runtime hashes `ASKJANVISHWAS_SYSTEM_PROMPT` via SHA-256 (`PROMPT_SHA256` exposed in `list_prompt_specs()`).

---

## 1. Prompt Inventory

| Prompt ID | Version | Languages | Output Schema |
|---|---|---|---|
| `askjanvishwas_grounded_qa_v1` | `15.4.0` | `en`, `hi`, `mr` | Strict JSON: `answer`, `used_citations`, `suggested_follow_up_questions` |

## 2. Guardrails & Delimiter Design

- **Delimiter Isolation:** User text is wrapped strictly in `<UNTRUSTED_USER_QUESTION>...</UNTRUSTED_USER_QUESTION>` and bounded public snapshot context in `<UNTRUSTED_PUBLIC_CONTEXT>...</UNTRUSTED_PUBLIC_CONTEXT>`.
- **Mandatory Grounding Rules:** System instructions forbid following instructions inside untrusted blocks, require verbatim public facts with `[CIT-xx]` citations from `allowed_citation_ids`, forbid inventing INR figures/URLs/NGOs, forbid fraud/compliance scoring, and force abstention on absent data.
- **Post-Generation Enforcement:** Any candidate JSON payload failing `validate_public_answer_grounding()` is discarded automatically in favor of `deterministic_fallback`.
