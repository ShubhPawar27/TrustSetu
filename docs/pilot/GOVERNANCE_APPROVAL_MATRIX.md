# TrustSetu360 × JANVISHWAS — Governance Approval Matrix (`D-01`–`D-22`, `PRD-D-05`, `PRD-D-16`)

**Date:** 2026-12-28  
**Duplicate IDs Resolved:** Legacy `PRD §25 D-05` → `PRD-D-05`; legacy `PRD §25 D-16` → `PRD-D-16` (preserving full history in `docs/PRD.md` and `docs/DECISIONS.md`). **Zero approvals fabricated; all Pending items remain Pending.**

| ID | Original Requirement | Recommended Option | Cost / Privacy Impact | Owner Approval | Status |
|---|---|---|---|---|---|
| **D-01** | Repository / modular monolith architecture | Retain modular monolith | Lowest ops cost; strong isolation | Tech Lead / PO | Pending |
| **D-02** | React / FastAPI / PostgreSQL stack | Retain current stack | Zero license cost | Tech Lead / PO | Pending |
| **D-03** | Authentication provider | Cookie session + CSRF (or approved IAM) | No third-party IdP PII sharing | Security / PO | Pending |
| **D-04** | Account / NGO provisioning | Platform admin provisions first NGO admin | Prevents open self-signup abuse | PO / Operations | Pending |
| **D-05** | Reviewer assignment authority *(canonical)* | Authorized admin with scoped assignments | Strict least-privilege data access | Legal / Audit Lead | Pending |
| **PRD-D-05** | Donor / CSR module release (`US-16`) | Defer past P0/MVP | Avoids unapproved external portal scope | Product Owner | Pending |
| **D-06** | Publication moderator role | Dedicated platform role | Separation of duties for disclosure | PO / Governance | Pending |
| **D-07** | Public disclosure allowlist | Aggregate funding & projects + source labels | Protects vendor/beneficiary PII | Legal / Privacy | Pending |
| **D-08** | Private object storage provider | S3-compatible private bucket + KMS | Managed storage cost; encrypted at rest | Ops / Security | Pending |
| **D-09** | File limits & malware scanning | `10 MB` cap + ClamAV `clamav_required` | Modest RAM/CPU sidecar cost | Ops / Security | Pending |
| **D-10** | Financial treatment of posted corrections | Append-only superseding entries | Full auditability (`REVOKE DELETE`) | Finance / Audit | Pending |
| **D-11** | Currency & precision | INR primary (`NUMERIC(18,2)`), USD isolated | Zero misleading cross-currency sums | Finance / PO | Pending |
| **D-12** | Record retention & deletion policy | Approve before real personal data | DPDP compliance requirement | Legal / DPO | Pending |
| **D-13** | Backup policy | Daily automated backups + restore drills | Object storage backup cost | Ops | Pending |
| **D-14** | RPO / RTO targets | Provisional `24h` / `4h` pilot | Drives hosting topology | Ops / Sponsor | Pending |
| **D-15** | Rate limits | `API.md` provisional limits | Protects public API from abuse | Ops / Security | Pending |
| **D-16** | Localization *(canonical)* | English MVP + Devanagari glossary fallback | Translation & QA effort for HI/MR | Product Owner | Pending |
| **PRD-D-16** | External government / API integrations | Open public feeds + CSV/XLSX; defer live gov APIs | Requires partner onboarding & keys | Sponsor / PO | Pending |
| **D-17** | Real NGO data access | Synthetic first; consented pilot later | DPDP consent & privacy gate | Legal / DPO / PO | Pending |
| **D-18** | P1 OCR / document intelligence | Native PDF or local CPU RapidOCR + human review | CPU queue sizing; no external egress | Security / PO | Pending |
| **D-19** | P1 LLM provider | Disabled (deterministic templates only) | Avoids API cost & private data egress | Security / Legal / Finance | Pending |
| **D-20** | Public Q&A (`AskJANVISHWAS`) | Hybrid BM25+Glossary+ONNX without LLM | Zero external LLM cost/egress | PO / Moderation | Pending |
| **D-21** | P2 anomaly experiments (`AnomalyLab`) | Keep offline research only (`exp_15_7_002`) | Prevents unvalidated alerts/bias | Audit / Risk Lead | Pending |
| **D-22** | Hosting / deployment target | India-region VPC / NIC / Gov cloud + TLS/WAF/KMS | Hosting & security budget | DevOps / Sponsor | Pending |
