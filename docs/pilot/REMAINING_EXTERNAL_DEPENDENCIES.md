# TrustSetu360 × JANVISHWAS — Remaining External Dependencies (Step 08)

**Date:** 2026-12-29

| Category | Dependency | Current Status | Blocks | Owner Action Required |
|---|---|---|---|---|
| **Governance** | `D-01`–`D-22` (incl. `PRD-D-05`, `PRD-D-16`) | Pending | Production AI, real NGO data, live gov APIs, staging host | Formal owner sign-off in `docs/DECISIONS.md` |
| **Gov API Keys** | `EXT_DATA_GOV_API_KEY` | Placeholder only | Live `data.gov.in` sync | Obtain key from `data.gov.in` |
| **Gov / Partner Keys** | `EXT_IATI_SUBSCRIPTION_KEY` | Placeholder only | IATI Datastore API v3 (open XML already works) | Register for IATI subscription key |
| **Gov / Partner Keys** | `EXT_API_SETU_CLIENT_SECRET` | Placeholder only | API Setu & EntityLocker OAuth2 | Institutional partner onboarding (MeitY) |
| **Institutional MoUs** | PFMS mTLS, FCRA, e-Anudaan, MoTA | Unavailable / restricted | Automated govt disbursement reconciliation | Government department agreements |
| **Optional Local LLM** | Ollama runtime + pulled model | Not installed on host | Optional local generative phrasing | Install Ollama + pull license-approved small model (`<=3B–4B` quantized for `7.7 GB` RAM) only if desired |
| **External LLM DPA** | OpenAI / VertexAI keys + `D-19` DPA | Disabled (`AI_PROVIDER=disabled`) | Cloud generative explanations/RAG | Legal DPA, residency & budget sign-off |
| **Malware Scanning** | ClamAV daemon (`MALWARE_SCAN_POLICY=clamav_required`) | Optional blueprint (`infrastructure/clamav/docker-compose.clamav.yml`) | Production upload hardening | Start ClamAV sidecar in staging/production |
| **Consented Real Evaluation Data** | Real NGO invoices/scans (EN/HI/MR) & labeled ledger anomalies | Unavailable (`D-17`) | True real-world OCR & AnomalyLab validation | Consented pilot dataset onboarding |
| **Staging / Production Infra** | India-region PostgreSQL `16`, TLS, WAF, KMS, S3 (`D-22`) | Local Docker only | Pilot staging & production launch | Cloud provisioning & security review |
| **Out-of-Scope Tooling** | `gsd-core` / Chrome DevTools MCP | Absent/blocked in local IDE | GSD workflow automation | Not a runtime blocker; native tools & `@playwright/test` used |
