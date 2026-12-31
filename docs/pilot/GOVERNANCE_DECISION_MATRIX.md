# TrustSetu360 × JANVISHWAS — Governance Decision Matrix (`D-16`–`D-22`)

**Date:** 2026-12-28  
**Authority:** `docs/DECISIONS.md` and `docs/PRD.md`. **No unresolved decision has been approved by the agent.**

## 1. Specification ID Conflicts Identified

1. **`D-16` Collision:**
   - `docs/PRD.md:1725` defines `D-16` as **"Whether real external integrations are required"** (Default: `None for MVP`, Status: `Pending`).
   - `docs/DECISIONS.md:38` defines `D-16` as **"Localization"** (Default: `English MVP`, Status: `Pending`).
   - *Action Required:* Owner must disambiguate IDs (`D-16a`/`D-16b` or renumber) before sign-off.
2. **`D-05` Collision:**
   - `docs/PRD.md §25 D-05` references `US-16` Donor/CSR Workspace (`Pending`).
   - `docs/DECISIONS.md:27` defines `D-05` as **Reviewer assignment authority** (`Pending`).
   - *Current Safeguard:* `US-16` Donor/CSR Portal and `PUB-08` remain strictly `NOT_IMPLEMENTED` / deferred.

## 2. Decision Matrix (`D-16` through `D-22`)

| ID | Exact Pending Decision | Available Options | Recommended Option | Technical Implications | Required Credentials / Approvals | Responsible Decision Maker | Remaining Blocker |
|---|---|---|---|---|---|---|---|
| **D-16** *(PRD)* | Whether real external government/API integrations are required | (a) None for MVP (manual/CSV); (b) Open public APIs only; (c) Approved govt exchange | (b) Open public feeds + manual CSV/XLSX for MVP; defer govt exchange | Controls `EXTERNAL_INTEGRATIONS_ENABLED` and `data_gov_in` / `pfms` / `api_setu` adapters | Institutional MoUs, `EXT_DATA_GOV_API_KEY`, `EXT_IATI_SUBSCRIPTION_KEY`, API Setu partner credentials | Product Owner / Ministry Sponsor | ID collision with `DECISIONS.md D-16`; no live govt API approvals |
| **D-16** *(DECISIONS)* | Localization scope | (a) English MVP; (b) Bilingual EN+HI; (c) EN+HI+MR | (a) English MVP with explicit fallback notice for HI/MR | UI translations, Devanagari fonts, multilingual AskJANVISHWAS retrieval (`MiniLM-L12-v2`) | Editorial translation review sign-off | Product Owner | Weak Hindi recall (`0.1667`) on `bge-small-en-v1.5` |
| **D-17** | Real data access | (a) Synthetic only; (b) Consented pilot NGO cohort | (a) Until privacy/DPDP/retention approvals complete | Unlocks non-synthetic `real_ngo_private` AI capability checks | Legal/privacy consent agreements, `D-12` retention policy | Legal / Data Protection Officer / Product Owner | No real private NGO data consent & retention sign-off |
| **D-18** | P1 OCR / document intelligence provider | (a) Native PDF only; (b) Local CPU `rapidocr_onnxruntime` (Apache-2.0); (c) Cloud OCR | (a) or (b) with mandatory human confirmation | Sets `PROOFEXTRACT_ENABLED`, worker CPU scaling, SLA for `11.9s` median scan OCR | Privacy review, compute sizing, `D-17` | Security / Ops / Product Owner | High OCR latency & vendor CER (`0.472`) on synthetic scans |
| **D-19** | P1 LLM provider | (a) Disabled (deterministic templates only); (b) Self-hosted open-weight; (c) Approved hosted API | (a) Keep disabled for MVP/pilot | Controls `AI_PROVIDER`, egress allowlists, cost caps, DPA | Vendor DPA, security review, cost budget, `D-17` | Security / Legal / Finance | No hosted LLM vendor approved; `AI_PROVIDER="disabled"` |
| **D-20** | Public Q&A (`AskJANVISHWAS`) | (a) Structured SQL + BM25; (b) Hybrid BM25 + ONNX RRF; (c) RAG + LLM | (b) Hybrid without external LLM over published snapshots | Sets `ASKJANVISHWAS_ALLOW_IN_PRODUCTION` | Public accuracy sign-off, EN/HI/MR QA, `D-19` if LLM added | Product Owner / Moderation Lead | Pending production activation approval |
| **D-21** | P2 anomaly experiments (`AnomalyLab`) | (a) Deterministic GrantTrace only; (b) Offline research `IsolationForest`; (c) Reviewer-only experimental flag | (a) Operational; (b) Research only | Prevents unvalidated ML scores from entering reviewer queues | Independent evaluation on consented real data, bias/FPR review (`40%` leg. unusual FPR) | Risk / Audit Governance Lead | High FPR on legitimate unusual transactions; synthetic only |
| **D-22** | Hosting / deployment target | (a) Local Docker Compose; (b) Managed cloud VPC / NIC / Gov cloud | (b) Approved India-region host with TLS, S3 KMS, ClamAV | Sets TLS, WAF, backups (`D-13`), RPO/RTO (`D-14`), monitoring | Cloud/NIC security clearance, budget, infra sign-off | DevOps / Infrastructure Owner | No approved staging/production host provisioned |
