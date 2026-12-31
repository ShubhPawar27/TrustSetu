# TrustSetu360 × JANVISHWAS — Real-World Data End-to-End Report (Step 06B)

**Date:** 2026-12-28  
**Database Inspected:** Primary `trustsetu` (PostgreSQL `16.16`, Alembic `0020`, strictly read-only inspection)

## 1. Registered Data Sources (`data_sources` = `12`)

| Source Key | Classification / License | Auth / Access Status | Notes |
|---|---|---|---|
| `world_bank_india` | International Open Data / CC BY 4.0 | Open Public API | Development projects, USD commitments; never Indian NGO grants |
| `un_sdg_india` | International Open Data / UN Open Data | Open Public JSON API | Country statistical observations (M49=356), not NGO transactions |
| `iati_public_xml` | International Open Data / IATI Publisher | Open 2.03 XML feed (`open.unicef.org`) | India-filtered development activities & partner transactions |
| `iati_datastore` | International Open Data / IATI Standard | `API_KEY_REQUIRED` | Requires `EXT_IATI_SUBSCRIPTION_KEY` |
| `data_gov_in` | Indian Government / GODL | `API_KEY_REQUIRED` | Catalog open; bulk CSV downloads CAPTCHA/WAF gated |
| `ngo_darpan` | Indian Government / Portal Terms | `NO_PUBLIC_API` | Manual/authorized CSV/XLSX export upload only |
| `fcra_online`, `e_anudaan`, `mca_csr`, `tribal_ngo_grants` | Indian Government / Portal Terms | `NO_PUBLIC_API` | Authorized export/manual workflows only (zero scraping) |
| `pfms`, `api_setu` | Indian Government / Partner Agreement | Approval / Onboarding Pending | Blocked pending `D-16` & institutional approvals |

## 2. Database Provenance & Semantic Classification (`trustsetu`)

### Organizations (`343` total)
| `environment_scope` | `organization_type` | Count | Assessment |
|---|---|---:|---|
| `real_world` | `Public / Development Partner` | `241` | Correctly NOT classified as registered Indian NGOs |
| `real_world` | `Trust` | `1` | `Community Water Access Initiative` |
| `real_world` | `Society` | `1` | Real-world society record |
| `synthetic_demo` | `Public Charitable Trust` | `50` | Strictly isolated from public portal |
| `synthetic_demo` | `Registered Society` | `50` | Strictly isolated from public portal |

### Source Records (`1,352` total)
| `source_type` | `source_status` | Count | Sample Verified `source_url` |
|---|---|---:|---|
| `IATI_PUBLIC_XML` | `EXTERNAL_SOURCE_OBSERVED` | `500` | `https://open.unicef.org/sites/transparency/files/countrydata/iatiActivity_India.xml` (`2026-12-04`) |
| `SYNTHETIC_DEMO_EVIDENCE` | `NGO_SUBMITTED` | `500` | Isolated synthetic demo records |
| `WORLD_BANK_INDIA` | `API_RETRIEVED` | `350` | `https://projects.worldbank.org/en/projects-operations/project-detail/P507508` (`2026-12-04`) |
| `NGO_DARPAN` | `NGO_SUBMITTED` | `1` | CWAI authorized registration record |
| `NGO_ANNUAL_REPORT` | `NGO_SUBMITTED` | `1` | CWAI annual report record |

### Multi-Currency Grant Integrity (`1,151` total)
| Currency | Grants | Sum (Single Currency) | Isolation Status |
|---|---:|---:|---|
| `INR` | `271` | `3,721,700,000.00` | Isolated — never summed with USD |
| `USD` | `880` | `78,279,362,698.00` | Isolated — never summed with INR |

### IATI Signed Negative Adjustments (`external_financial_adjustments`, `mapping_version = 2.0.0`, `809` rows)
| IATI Transaction Type | Semantic Category | Currency | Count | Signed Sum |
|---|---|---|---:|---:|
| `1` | `cash_refund` | `USD` | `187` | `-217,131.00` |
| `2` | `commitment_reduction` | `USD` | `233` | `-331,915.00` |
| `4` | `expenditure_adjustment` | `USD` | `133` | `-666,816.00` |
| `11` | `commitment_reduction` | `USD` | `256` | `-387,626.00` |

### Public Disclosure Leakage Check (`public_snapshots`)
- `published` + `real_world`: **`1`** (`Community Water Access Initiative`, snapshot `v1`)
- `published` + `synthetic_demo`: **`0`** (zero synthetic leakage confirmed via SQL, API, and Playwright Journey 10)
- `external_source_observations`: `0` rows (no UN SDG observation rows committed into `external_source_observations` in this database snapshot; connector code verified via mocked unit test `test_connectors_url_allowlist_and_normalization`).
- `import_batches`: `0` rows in primary `trustsetu`.

## 3. End-to-End Trace Summary

`Source (World Bank / IATI XML / CWAI)` → `Connector (allowlist + size cap + retry)` → `Validation & Version 2.0.0 Semantic Mapping` → `PostgreSQL (source_records + external_financial_adjustments + grants)` → `FastAPI (/api/v1/public/*)` → `React Frontend (/ngos, /ngos/:id, /ask)` → `Approved Public Snapshot v1 (CWAI)`.
