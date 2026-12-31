# VENDOR_TERMS_AND_PRIVACY_REVIEW.md — External Provider Terms & DPDP Gate

**Phase:** 16 · **Date:** 2026-12-02

| Provider | Terms / License Status | PII Risk Level | Fail-Closed Technical Gate |
|---|---|---|---|
| **API Setu / EntityLocker** | Pending Partner Portal registration (`partners.apisetu.gov.in`) | High (institutional KYC / entity docs) | `terms_approved=false`, `privacy_approved=false`, `oauth_consent` mandatory |
| **NGO DARPAN / FCRA / PFMS / e-Anudaan** | Public web portals only; automated scraping prohibited | Medium–High | `NO_PUBLIC_API` / `GOVERNMENT_APPROVAL_REQUIRED` hard-blocked |
| **data.gov.in** | Open Government Data License India requires attribution review | Low (aggregate datasets) | `API_KEY_REQUIRED`; developer key `EXT_DATA_GOV_API_KEY` unprovisioned |
| **MCA21 / GSTN** | Institutional/GSP agreements required | High | `NO_PUBLIC_API` / `GOVERNMENT_APPROVAL_REQUIRED` |
| **Email SMTP Relay** | No external commercial provider approved yet (`PRD §14.2 P1`) | Medium (user emails/alerts) | `NOTIFICATION_EMAIL_MODE=local_capture` locally; SMTP host unconfigured fails closed |
| **SMS Gateway** | DLT & vendor contract unapproved | High (phone PII) | `NOTIFICATION_SMS_ENABLED=false` hard-blocks (`blocked_disabled`) |
