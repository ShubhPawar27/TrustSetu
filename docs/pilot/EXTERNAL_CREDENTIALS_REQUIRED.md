# TrustSetu360 × JANVISHWAS — External Credentials & Infrastructure Required (Step 07)

**Date:** 2026-12-28  
**Rule:** Never commit real secrets to Git or print credential values in logs/reports. Configure solely via secret manager or server-side `.env`.

| Environment Variable | Required For | Portal / Authority | Current Status |
|---|---|---|---|
| `EXT_DATA_GOV_API_KEY` | OGD Platform India (`api.data.gov.in`) | `https://data.gov.in/` developer account | Empty placeholder in `.env.example` |
| `EXT_IATI_SUBSCRIPTION_KEY` | IATI Datastore API v3 | `https://docs.datastore.iatistandard.org/` developer portal | Added as empty placeholder in Step 07 |
| `EXT_API_SETU_CLIENT_SECRET` | API Setu / EntityLocker | MeitY NeGD Partner Agreement | Empty placeholder; onboarding pending (`PRD-D-16`) |
| `AI_API_KEY` / `AI_PROVIDER_BASE_URL` | Optional LLM provider (`ExplainMyAlert` / `AskJANVISHWAS`) | Approved vendor + DPA (`D-19`) | Disabled (`AI_PROVIDER="disabled"`) |
| `NOTIFICATION_SMTP_HOST` / SMTP creds | Outbound workflow emails | Approved mail relay | Dev uses `local_capture` |
| `CLAMAV_HOST` / `CLAMAV_PORT` | Fail-closed upload malware scan (`D-09`) | Sidecar `infrastructure/clamav/docker-compose.clamav.yml` | Optional blueprint created; local dev `MALWARE_SCAN_POLICY=disabled` |
| Production Hosting (`TLS`, `WAF`, `KMS`, S3) | India-region staging/prod (`D-08`, `D-22`) | Cloud / NIC / Gov cloud | Not provisioned |
