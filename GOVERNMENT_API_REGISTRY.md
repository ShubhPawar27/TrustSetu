# GOVERNMENT_API_REGISTRY.md — Seeded Catalog Specification

**Source Module:** `services/api/src/trustsetu/modules/integrations/providers/registry.py` (`DEFAULT_PROVIDER_CATALOG`)  
**Table:** `integration_providers` (`0015_phase16_external_integrations.py`)

| Provider Key | Display Name | Official Portal URL | Allowed Hosts | Auth Type | Secret Binding |
|---|---|---|---|---|---|
| `ngo_darpan` | NGO DARPAN (NITI Aayog) | `https://ngodarpan.gov.in` | `ngodarpan.gov.in` | `none` | None |
| `fcra_online` | FCRA Online Services (MHA) | `https://fcraonline.gov.in` | `fcraonline.gov.in`, `fcraonline.nic.in` | `none` | None |
| `pfms` | PFMS (CGA / NIC) | `https://pfms.nic.in` | `pfms.nic.in` | `mtls_planned` | None |
| `e_anudaan` | e-Anudaan Grant Portals | `https://e-anudaan.gov.in` | `e-anudaan.gov.in` | `none` | None |
| `api_setu` | API Setu Partner Gateway (MeitY) | `https://partners.apisetu.gov.in` | `partners.apisetu.gov.in`, `apisetu.gov.in`, `sandbox.api-setu.in` | `oauth2_client_credentials` | `ENV:EXT_API_SETU_CLIENT_SECRET` |
| `entity_locker` | EntityLocker / DigiLocker (MeitY) | `https://digilocker.gov.in` | `digilocker.gov.in`, `apisetu.gov.in` | `oauth2_client_credentials` | `ENV:EXT_API_SETU_CLIENT_SECRET` |
| `data_gov_in` | Open Government Data (data.gov.in) | `https://data.gov.in` | `api.data.gov.in`, `data.gov.in` | `api_key` | `ENV:EXT_DATA_GOV_API_KEY` |
| `mca21` | MCA21 Corporate & Section-8 Registry | `https://www.mca.gov.in` | `www.mca.gov.in`, `mca.gov.in` | `none` | None |
| `gstn_gsp` | GSTN Developer & GSP Ecosystem | `https://developer.gst.gov.in` | `developer.gst.gov.in`, `www.gst.gov.in` | `oauth2_client_credentials` | None |
| `synthetic_gov_sandbox` | Synthetic Integration Contract Sandbox (NON-PRODUCTION) | `http://127.0.0.1` | `127.0.0.1`, `localhost` | `hmac_webhook` | None |
