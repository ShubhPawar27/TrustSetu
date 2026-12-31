# TrustSetu360 × JANVISHWAS — Real-World Data Quality Report (Step 09)

**Date:** 2026-12-30  
**Status:** **`VERIFIED`** (provenance & isolation) · **`PARTIALLY_VERIFIED`** (upstream IATI zero-commitment placeholders & `1` duplicate `(source_type, source_url)` row)

## 1. Exact Database Counts (`real_world` vs `synthetic_demo`)

| Table | `real_world` | `synthetic_demo` | Total |
|---|---|---|---|
| `organizations` | `243` | `100` | `343` |
| `projects` | `852` | `250` | `1,102` |
| `grants` | `851` | `300` | `1,151` |
| `funding_receipts` | `1,898` | `1,750` | `3,648` |
| `grant_installments` | `974` | `1,750` | `2,724` |
| `expenditures` | `2,108` | `1,500` | `3,608` |
| `documents` | `1` | `500` | `501` |
| `findings` | `5` | `150` | `155` |
| `review_cases` | `0` | `100` | `100` |

## 2. Source Provenance Audit (`1,352` `source_records`)

| `source_type` | Rows | Earliest | Latest | Missing URL | Classification |
|---|---|---|---|---|---|
| `IATI_PUBLIC_XML` | `500` | `2026-12-04` | `2026-12-04` | `0` | International development data (`Public / Development Partner`) |
| `SYNTHETIC_DEMO_EVIDENCE` | `500` | `2026-12-04` | `2026-12-04` | `500` | Synthetic demo only (isolated) |
| `WORLD_BANK_INDIA` | `350` | `2026-12-04` | `2026-12-04` | `0` | International open data (`CC BY 4.0`) |
| `NGO_DARPAN` | `1` | `2026-12-04` | `2026-12-04` | `1` | Manual observation (no public REST API) |
| `NGO_ANNUAL_REPORT` | `1` | `2026-12-02` | `2026-12-02` | `0` | CWAI annual report citation |

- **Duplicate `(source_type, source_url)` check:** `1` duplicate pair detected across non-empty URLs (low impact; flagged for future dedup review).
- **12 `data_sources` registered with explicit licenses:** `world_bank_india` (`CC BY 4.0`), `iati_public_xml` (`IATI Open Data`), `un_sdg_india` (`UN Open Data Terms`), `data_gov_in` (`GODL`), `api_setu`/`pfms` (`AUTHORIZED_GOVERNMENT` restricted), and portal-only sources (`ngo_darpan`, `fcra_online`, `mca_csr`, `e_anudaan`, `tribal_ngo_grants`).

## 3. Data Quality Boundaries Enforced

- International development partners (`241` rows) are NOT labeled as registered Indian NGOs.
- All `809` negative IATI financial transactions are persisted separately under `external_financial_adjustments` (`mapping_version = '2.0.0'`, Forced RLS enabled).
- UN SDG aggregate indicators are never transformed into NGO expenditure transactions.
- `synthetic_demo` never leaks into public `JANVISHWAS` search or profiles (`0` synthetic published snapshots).
