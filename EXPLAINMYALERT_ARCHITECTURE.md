# ExplainMyAlert Architecture — Phase 15.3

```mermaid
flowchart TD
    UI["FindingDetailPage & CaseDetailPage (React/TS)"] -->|"GET/POST .../explanation"| API["FastAPI ExplainMyAlert Router"]
    API -->|"authorize_org_financial_read + Grant scope + RLS"| AUTH["Tenant & Reviewer Scope Guard"]
    AUTH -->|"Read Finding, RuleRun, FindingRecords, EvidenceLinks, DocumentExtraction"| CTX["backend/explainmyalert/service.py -> ml.explanation.context_builder"]
    CTX -->|"Canonical ExplanationContext + context_fingerprint (SHA-256)"| CACHE{"Idempotent Reuse Check (finding_explanations)"}
    CACHE -->|"Match found & not forced"| RET["Return Immutable Version + Live Staleness Note"]
    CACHE -->|"Generate new version"| ENG["ml.explanation.engine.ExplainMyAlertEngine"]
    ENG -->|"Default: use_optional_llm=False"| DET["Deterministic Rule Templates (RULE-01..RULE-06, en/hi/mr)"]
    ENG -->|"Optional gated LLM (D-19)"| PROV["BaseExplanationProvider (DisabledProvider by default)"]
    PROV -->|"Fail/Timeout/Blocked"| DET
    PROV -->|"Candidate JSON"| VAL["Grounding, Decimal, Citation, Date & Anti-Fraud Validator"]
    VAL -->|"Valid"| SAVE["Persist immutable v(N) in finding_explanations + audit_events"]
    VAL -->|"Rejected"| DET
    DET --> SAVE
    SAVE --> UI
```

## Core Design Principles

1. **Zero Duplication of GrantTrace Arithmetic:** ExplainMyAlert reads stored `Finding`, `RuleRun`, and `FindingRecord` snapshots and invokes `modules/accounting/calculations.py` & `modules/reconciliation/fingerprints.py` only to compute read-only current grant context and `is_stale` drift.
2. **Untrusted Data Isolation:** Transaction descriptions, invoice references, ProofExtract OCR summaries, and source names are sanitized via `sanitize_untrusted_text` and wrapped in `<UNTRUSTED_CONTEXT_DATA>` tags if passed to any future model provider.
3. **Immutable Explanation Versioning:** PostgreSQL `finding_explanations` enforces `FORCE ROW LEVEL SECURITY`, composite tenant FK to `findings`, and `REVOKE UPDATE, DELETE` for `trustsetu_app`, ensuring historical explanations from superseded runs remain intact when grant data changes later.
4. **Human Authority Intact:** Suggested review questions require explicit reviewer selection, editing, and submission through the existing `ReviewCase` action modal.
