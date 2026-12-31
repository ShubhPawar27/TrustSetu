# SYNTHETIC_VS_REAL_INTEGRATION_BOUNDARY.md — Synthetic Sandbox vs Live Government APIs

## 1. Mandatory Separation Controls

1. **Database Marker (`is_synthetic`):** Both `integration_providers.is_synthetic` and `external_source_observations.is_synthetic` explicitly record whether data originated from `synthetic_gov_sandbox` or a live provider.
2. **Production Kill-Switch (`SYNTHETIC_BLOCKED_IN_PRODUCTION`):** Whenever `APP_ENV == "production"`, `evaluate_provider_execution`, `SyntheticGovAdapter`, `admin_update_provider`, and `process_inbound_webhook` unconditionally reject any synthetic operation with HTTP `403`.
3. **Host Allowlist Isolation:** `synthetic_gov_sandbox` allows only local loopback (`127.0.0.1` / `localhost`) in non-production environments; all non-synthetic providers forbid `http://`, localhost, and private/metadata IPs (`SSRF_POLICY_VIOLATION`).
4. **UI & Disclosure Labeling:** Private workspace observation cards render `[SYNTHETIC DATA]` badges on synthetic rows; public JANVISHWAS snapshots require NGO disclosure drafting & explicit `PUBLICATION_MODERATOR` approval regardless of source origin.
