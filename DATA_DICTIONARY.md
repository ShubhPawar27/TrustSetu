# Data Dictionary — TrustSetu360 × JANVISHWAS (Migration 0018)

All monetary columns use `NUMERIC(18,2)` serialized in JSON responses as fixed 2-decimal strings (`"150000.00"`). All timestamps use UTC `TIMESTAMPTZ`.

## 1. Core Financial & Identity Terminology (`AGENTS.md` §3 & Phase 17 Extensions)

| Domain Field | Table(s) | Type / Unit | Exact Definition |
|---|---|---|---|
| `award_amount` | `grants` | `NUMERIC(18,2)` + `CHAR(3)` | Total grant ceiling committed/awarded in explicit ISO currency |
| `sanctioned_amount` | `grants`, `grant_installments` | `NUMERIC(18,2)` (nullable on `grants`) | Sanctioned amount per sanction order / tranche |
| `released_amount` | `grants`, `grant_installments` | `NUMERIC(18,2)` (nullable) | Cumulative or tranche amount released by funder |
| `funds_received` | Computed (`funding_receipts`) | Decimal string | Sum of recorded `funding_receipts.amount` for the grant/org |
| `undisbursed_award` | Computed | Decimal string | `award_amount - funds_received` |
| `disbursement_gap` | Computed (`calculations.py`) | Decimal string or `null` | `sanctioned_amount - released_amount` when `released_amount` is known |
| `recognized_expenditure` | Computed (`expenditures`) | Decimal string or `null` | Sum of current `status = 'posted'` expenditures only (`null` when 0 posted records exist) |
| `remaining_award` | Computed | Decimal string or `null` | `award_amount - recognized_expenditure` |
| `remaining_received_funds` | Computed | Decimal string or `null` | `funds_received - recognized_expenditure` |
| `unspent_balance` | Computed (`calculations.py`) | Decimal string or `null` | `opening_balance + funds_received + other_inflows - recognized_expenditure - refunds_amount - other_outflows` |
| `budget_variance` | Computed (`calculations.py`) | Decimal string or `null` | `total_allocated - recognized_expenditure` when both positive/present |
| `evidence_coverage_pct` | Computed (`calculations.py`) | Decimal string or `null` | Percentage `(posted expenditures with >=1 EvidenceLink) / (posted expenditures) * 100` |
| `inr_conversion_rate` | `grants` | `NUMERIC(18,6)` (nullable) | Explicit conversion factor required for non-INR `international_development` grants |
| `funding_category` | `grants` | `VARCHAR(50)` | `'indian_gov_grant' | 'csr' | 'international_development' | 'domestic_philanthropy' | 'other'` |
| `financial_year` | `grants`, `grant_installments`, `funding_receipts`, `expenditures`, `public_snapshots` | `VARCHAR(20)` | Indian financial year (`FY YYYY-YY`, April 1 – March 31) |
| `environment_scope` | `organizations`, `funding_agencies`, `government_schemes`, `donors`, `grants`, `funding_receipts`, `expenditures`, `documents`, `source_records`, `ingestion_batches`, `public_snapshots` | `VARCHAR(20)` | `'real_world'` or `'synthetic_demo'` |
| `data_origin` | `funding_receipts`, `expenditures`, `source_records`, `data_sources`, `ingestion_batches` | `VARCHAR(40)` | `'OFFICIAL_PUBLIC' | 'AUTHORIZED_GOVERNMENT' | 'INTERNATIONAL_PUBLIC' | 'NGO_SUBMITTED' | 'THIRD_PARTY_PUBLIC' | 'SYNTHETIC_DEMO'` |

## 2. Phase 17 Ingestion & Reference Tables

- `funding_agencies`: Canonical government ministries, CSR corporates, multilateral donors (`agency_type`, `country_code`, `license_info`, `environment_scope`).
- `government_schemes`: Scheme codes, ministries, FY, official URLs linked optionally to `grants.scheme_id`.
- `donors`: Donor entities (`government`, `corporate_csr`, `international_donor`, `foundation`, `individual`, `other`).
- `organization_registrations`: Multi-registration records (`DARPAN_ID`, `12A/80G`, `FCRA`, `Trust/Society`) with `source_record_id`.
- `organization_addresses`: Registered, operational, or correspondence addresses (`state`, `district`, `pincode`, `country_code`).
- `grant_installments`: Tranche releases (`installment_number`, `tranche_reference`, `sanctioned_amount`, `released_amount`, `release_date`, `status`).
- `data_sources`: Authoritative registry of 12 real-world & portal sources (`source_key`, `status`, `license_name`, `auth_requirement`, `supported_formats`).
- `ingestion_batches` & `raw_ingestion_records`: Immutable audit log of staged, validated, duplicate, failed, committed, and rolled-back multi-format ingestion payloads (`payload_sha256`, `normalized_payload`).
