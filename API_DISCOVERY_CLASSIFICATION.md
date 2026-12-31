# API_DISCOVERY_CLASSIFICATION.md — Formal Classification Rubric

**Phase:** 16 · **Date:** 2026-12-02

| Classification Code | Definition | Automated Outbound Network Calls Allowed? | Primary MVP Workflow |
|---|---|---|---|
| `NO_PUBLIC_API` | Official web portal exists, but no public third-party REST/SOAP endpoint documentation is published. | **No** (`403`) | Manual portal verification + timestamped `SourceRecord` |
| `DOCUMENTATION_PENDING` | Public endpoint rumored or partial, lacking authoritative official schema/OpenAPI specification. | **No** (`403`) | Manual record + await official spec |
| `ACCESS_PENDING` | Official partner portal & sandbox framework exist (e.g. `partners.apisetu.gov.in`, `EntityLocker`), awaiting organizational onboarding and keys. | **No** (`403`) | Manual record + complete Partner Pack |
| `GOVERNMENT_APPROVAL_REQUIRED` | Departmental or licensed intermediary authorization required (e.g., CGA PFMS `helpdesk-pfms@gov.in`, licensed GSTN GSP). | **No** (`403`) | Authorized bulk/manual statement upload |
| `API_KEY_REQUIRED` | Open platform offers REST endpoint (`api.data.gov.in`) pending developer registration and license review. | **No** (`403` until key & review complete) | Context dataset evaluation only |
| `REQUIREMENT_NOT_APPROVED` | Feature outside approved P0/current scope (e.g., commercial SMS vendor / DLT, direct banking rails). | **No** (`blocked_disabled`) | Remain disabled |
| `LOCAL_DEV_ENABLED` | Safe non-external local testing channel (`NOTIFICATION_EMAIL_MODE=local_capture`). | Local DB capture only | Dev & automated E2E notification verification |
| `SYNTHETIC_CONTRACT_ONLY` | Local synthetic contract HTTP server / fixture (`synthetic_gov_sandbox`). | **Non-prod only** (`APP_ENV != production`) | Contract, circuit-breaker & regression testing |
| `SANDBOX_AUTHORIZED` | Approved institutional sandbox credentials bound and verified. | Sandbox hosts only | Pre-production integration verification |
| `PRODUCTION_AUTHORIZED` | Full `D-16`, legal, DPDP, STQC/VAPT sign-off completed. | Approved hosts only | Production pilot |
