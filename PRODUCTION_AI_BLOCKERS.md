# PRODUCTION_AI_BLOCKERS.md — Authoritative Pre-Production AI & Pilot Blockers

**Date:** 2026-12-02 · **Current Production AI Verdict:** **NO-GO**

Although all synthetic development and staging verification gates for Phase 15.7 **PASSED**, the following governance, legal, security, and operational blockers **MUST** be closed and formally signed off in `docs/DECISIONS.md` before enabling **any** AI capability against real NGO data or public citizen traffic:

| Blocker ID | Category | Blocking Issue | Required Action Before `GO` |
|---|---|---|---|
| **D-17** | Legal / Data Governance | Real NGO private data access not yet authorized (`real_ngo_private` hard-blocked `503` in `ai_governance/policy.py`). | Legal/DPDP compliance review, NGO data processing agreements (DPAs), and explicit Product Owner approval. |
| **D-18** | OCR Compute & Operations | P1 ProofExtract OCR worker compute sizing, privacy retention, and mandatory human-review SLAs pending sign-off. | Approve CPU worker concurrency/timeout budget and audit retention window (`D-12`). |
| **D-19** | External LLM Security | Live external LLM provider (`AI_PROVIDER != "disabled"`), jurisdiction/data-residency, cost caps, and zero-training DPA pending. | Approve vetted provider contract, key vault rotation, and token budget alerts (`AI_PROVIDER="disabled"` until signed). |
| **D-20** | Public Citizen Q&A Governance | AskJANVISHWAS public Q&A launch approval, Hindi/Marathi human-reviewed legal disclaimers, and taxonomy sign-off pending. | Formal PO/Governance approval + remove pre-launch `noindex, nofollow` only when authorized (`D-06`/`D-07`). |
| **D-21** | AnomalyLab P2 Policy | AnomalyLab remains offline-research-only (`IsolationForest` synthetic AP `0.3296`, `0.125` legitimate unusual FPR). Real-data evaluation & anti-bias governance unapproved. | Complete real-data offline pilot study (post `D-17`), calibrate thresholds, and confirm human-only triage rule (`D-21`). |
| **D-22** | Infrastructure & Security Hardening | Production hosting, TLS termination, multi-worker Redis/rate-limit alignment, ClamAV malware scanning (`D-09`), `npm audit` prod CVE upgrades (`PRE_PILOT_BLOCKERS.md`), and external pentest/SAST pending. | Complete infrastructure & security sign-off (`D-09`, `D-22`). |
| **D-05 Conflict** | Product Scope Reconciliation | `PRD §25 D-05` marks Donor Module `Pending`, whereas `docs/DECISIONS.md` `D-05` records Reviewer assignment authority (`US-16` Donor Portal omitted). | PO decision reconciliation before building any Donor/CSR module. |
