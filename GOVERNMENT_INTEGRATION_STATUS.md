# Government & Third-Party Integration Status — TrustSetu360 × JANVISHWAS

**Governance Decision Reference:** `D-16` (Production Government Integrations Go/No-Go)

| Portal / Provider | Integration Readiness | Live Connection Status | Exact Verification Evidence (4 Dec 2026) | Policy Behaviour |
|---|---|---|---|---|
| **World Bank Projects India API** | Production-ready Open API connector | **ACTIVE (Live)** | HTTP `200 OK`, `882` total India operations (`350` committed to `real_world`) | Syncs via `/api/v1/admin/ingestion/sync-public-source` |
| **IATI / UNICEF India XML Feed** | Production-ready IATI 2.03 XML stream parser | **ACTIVE (Live)** | HTTP `200 OK` (allowlisted redirect), `500` India activities & `4,979` transactions committed | Syncs cleanly with negative decommitments handled as refunds |
| **UN SDG API (India M49=356)** | Production-ready REST JSON connector | **ACTIVE (Live)** | HTTP `200 OK` across Goals 1, 3, 4, 6 | Syncs national SDG context series |
| **OGD India Catalog (`data.gov.in`)** | Read-only catalog API | **ACTIVE (Metadata)** / File downloads **BLOCKED (`403` / CAPTCHA)** | `dmspublic/v1/resources` `200 OK`; homepage has `captcha: true` | Catalog searchable via API; CSV/XLSX files accepted only via operator upload |
| **NITI Aayog NGO DARPAN** | Adapter contract + CSV/XLSX/Manual fallback | **BLOCKED (D-16 / Institutional Onboarding Required)** | Portal online (`200 OK`); no unauthenticated open bulk API | Manual DARPAN export upload supported; live sync fail-closed |
| **PFMS / FCRA Online / e-Anudaan / Tribal NGO / MCA CSR / API Setu** | Governance-gated provider framework (`integration_providers`) | **FAIL-CLOSED (Pending D-16 & Official Credentials)** | Timeouts / Login walls / `captcha: true` observed; no bypass attempted | Blocked in admin integration panel until authorized partner credentials & D-16 sign-off |

**Hard Rule:** This platform never circumvents CAPTCHAs, never guesses or spoofs government credentials, and never labels synthetic demonstration data as real government verification.
