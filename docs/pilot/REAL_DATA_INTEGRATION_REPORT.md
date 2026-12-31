# TrustSetu360 × JANVISHWAS — Real-World Data Integration Report (Step 07)

**Date:** 2026-12-28  
**Governance Gate:** `PRD-D-16` (`Pending`), `EXTERNAL_INTEGRATIONS_ENABLED=false` (default).

- **Registered `data_sources`:** `12` (`world_bank_india`, `un_sdg_india`, `iati_public_xml`, `iati_datastore`, `data_gov_in`, `ngo_darpan`, `fcra_online`, `e_anudaan`, `mca_csr`, `tribal_ngo_grants`, `pfms`, `api_setu`).
- **Stored Verified Real-World Data (`trustsetu`):**
  - `organizations`: `243` `real_world` (`241` `Public / Development Partner`, `1` `Trust`, `1` `Society`) vs `100` `synthetic_demo`.
  - `source_records` (`1,352`): `500` `IATI_PUBLIC_XML`, `350` `WORLD_BANK_INDIA`, `500` `SYNTHETIC_DEMO_EVIDENCE`, `1` `NGO_DARPAN`, `1` `NGO_ANNUAL_REPORT`.
  - `external_financial_adjustments` (`809`, `mapping_version = 2.0.0`): USD `cash_refund` (`187`), `commitment_reduction` (`489`), `expenditure_adjustment` (`133`).
  - `grants` currency isolation: `271` INR (`3,721,700,000.00`) separated from `880` USD (`78,279,362,698.00`).
  - `public_snapshots`: `1` published `real_world` snapshot (`CWAI`), `0` `synthetic_demo` leakage.
- **Step 07 Config Update:** Added `EXT_IATI_SUBSCRIPTION_KEY=` placeholder alongside `EXT_DATA_GOV_API_KEY=` and `EXT_API_SETU_CLIENT_SECRET=` in `.env.example` (zero real credentials committed).
- **Manual Workflows:** Authorized CSV/XLSX/JSON/XML/manual ingestion workflows remain operational for portals without public APIs (`ngo_darpan`, `fcra_online`, `e_anudaan`, `mca_csr`, `tribal_ngo_grants`).
