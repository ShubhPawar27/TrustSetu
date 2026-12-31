# FULL_AI_INTEGRATION_REPORT.md — End-to-End AI Subsystem Integration

**Project:** TrustSetu360 × JANVISHWAS · **Date:** 2026-12-02 · **Status:** Synthetic Integration Verified (`Production AI: NO-GO`)

---

## 1. Unified Architecture Summary

All four AI/ML subsystems operate behind a single authoritative capability-policy and operational-governance control plane (`services/api/src/trustsetu/modules/ai_governance/`) while preserving strict separation between deterministic core financial arithmetic and optional AI assistance:

| Subsystem | Role & PRD Ref | Backend Integration Module | ML Implementation Package | Frontend Integration | Fail-Closed Isolation Boundary |
|---|---|---|---|---|---|
| **ProofExtract** | Invoice/receipt field suggestion (`US-13`) | `modules/proofextract/` | `ml/src/ml/document_ai/` | `ProofExtractPanel.tsx` in `DocumentDetailPage.tsx` (with `bbox` coords) | Writes only immutable `document_extractions` + `document_extraction_corrections`; expenditure creation strictly creates `status='draft'` (`0` direct ledger posting). Runs OCR inside stripped-env worker subprocess. |
| **ExplainMyAlert** | Rule finding explanation & reviewer clarification assist (`US-14`) | `modules/explainmyalert/` | `ml/src/ml/explanation/` | `ExplainMyAlertPanel.tsx` in `FindingDetailPage.tsx` & `CaseDetailPage.tsx` | Reads deterministic `findings` & `rule_runs`; never mutates financial balances, finding amounts, or case status; prefilled clarification questions require explicit human submission. |
| **AskJANVISHWAS** | Public snapshot transparency Q&A (`US-15`) | `modules/askjanvishwas/` | `ml/src/ml/retrieval/` | `AskAssistantPanel.tsx` on `/ask` & `NgoTransparencyProfilePage.tsx` | Queries exclusively `public_snapshots WHERE status='published'`; post-generation live DB revalidation prevents race leaks on concurrent retraction; optional `numpy` guard keeps BM25/structured Q&A operational in `services/api/.venv`. |
| **AnomalyLab** | Offline anomaly prioritization research (`US-18`, P2) | Governance-registered metadata only (`anomalylab_iforest`) | `ml/src/ml/anomaly/` | Read-only registry/checksum/rollback visibility in `/admin/ai-ops` (`PLATFORM_ADMIN`) | Completely isolated from live user-facing NGO, Reviewer, and Public API routes (`assert_capability_allowed("anomalylab_offline")` returns HTTP `503`). |

---

## 2. Shared Control Plane Contracts

1. **Capability Policy (`ai_governance/policy.py`):** Every AI entry point (`proofextract/service.py`, `explainmyalert/service.py`, `askjanvishwas/service.py`) invokes `assert_capability_allowed(...)` prior to performing AI inference.
2. **Runtime Telemetry (`ai_governance/telemetry.py`):** Records execution counters, deterministic fallback counts, abstentions, validation failures, checksum failures, and p50/p95/max latencies with bounded labels (`capability`, `model_version`, `status`, `reason`)—never emitting organization IDs, user IDs, raw questions, or MinIO `storage_key`s. Note: `prometheus_client` is installed in `ml/.venv`; in `services/api/.venv` where `prometheus_client` is optional/absent, `/admin/ai-ops/metrics` fails safely with `# prometheus_client not installed` while retaining live in-memory telemetry summaries.
3. **Cache Invalidation on Lifecycle Events:** `rollback_registered_model` automatically calls `get_askjanvishwas_index_manager().invalidate_all()` whenever an `askjanvishwas*` model version changes state. `disclosures/publication_service.py` invalidates organization vectors & conversation sessions synchronously upon approval or retraction.
4. **Core Finance Continuity:** Verified (`test_phase15_7_core_finance_operational_when_ai_disabled` & `test_phase15_7_failure_handling_and_manual_fallback`) that disabling every AI flag leaves grants, receipts, allocations, manual expenditure drafts, CSV imports, GrantTrace rules, review workflows, and disclosures 100% functional.
