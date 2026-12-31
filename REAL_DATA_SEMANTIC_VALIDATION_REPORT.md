# Real-World Data Semantic Validation Report — Phase 17.1

**Platform:** TrustSetu (`TrustSetu360 × JANVISHWAS`)  
**Scope:** Real-world ingestion connectors (`world_bank_india`, `iati_public_xml`, `un_sdg_india`) vs. operational NGO-submitted accounting records (`environment_scope = 'real_world'`).

---

## 1. Executive Semantic Verdict

Phase 17.1 audited every live real-world ingested dataset in PostgreSQL (`243` real-world organizations, `851` projects/grants, `196` statistical UN SDG indicator records, `1,352` source provenance rows) and resolved three critical financial-semantic defects uncovered in the initial Phase 17 ingestion:

1. **IATI Negative Transactions (`809` rows):** Phase 17 v1.0.0 mapped all negative IATI transaction values into `grants.refunds_amount` (`$1,603,488.00` USD across `236` grants). Audited reclassification under **Mapping `v2.0.0`** separates each transaction individually by IATI v2.03 `transaction-type/@code` into `external_financial_adjustments` (`256` type-11 incoming commitment reductions, `233` type-2 outgoing commitment reductions, `133` type-4 expenditure adjustments, and `187` genuine type-1 incoming-funds cash refunds), restoring genuine cash refunds to **`$217,131.00`** while preserving all signed amounts (`-$1,603,488.00` total signed delta) losslessly and reversibly (`AuditEvent ID: 4bb0cf02-0d1d-4adc-bd1c-1a75ebbfc61e`).
2. **IATI Commitment vs. Cash Receipt Separation (`tcode = 11`):** Updated `ingestion/service.py` (`MAPPING_VERSION = "2.0.0"`) so IATI Type `11` (*Incoming Commitment*) maps strictly to `GrantInstallment` (`status = 'planned'`) rather than duplicating `FundingReceipt` (*Incoming Funds*, Type `1`).
3. **World Bank Multilateral Loan/Credit vs. Grant Classification (`350` projects):** Live database inspection proved `197` World Bank India records carry IBRD Loans and `142` carry IDA Credits (`318` combined loan/credit projects), whereas only `29` carry World Bank Trust Fund grants. Tagged `318` records explicitly as `funding_category = 'multilateral_loan_credit'` and `international_grant` (never Indian NGO grants), fixed World Bank `M/D/YYYY` closing-date parsing (`9/30/2030`), and removed silent date fabrication (`source_start_date_missing` metadata preserved when `boardapprovaldate` is absent).

---

## 2. Connector-by-Connector Audit Results

| Connector / Source Key | Authority & Endpoint | License | Entity Classification (`organizations.organization_type`) | Financial Instrument Semantics | Receipts / Expenditures / Organizations Generated? |
|---|---|---|---|---|---|
| **`world_bank_india`** (`rest_api`) | World Bank Projects API v2 (`https://search.worldbank.org/api/v2/projects?countrycode_exact=IN`) | CC BY 4.0 | `Public / Multilateral Loan Implementing Agency` (`ibrd`/`ida` > 0) or `Public / Development Partner` (**never** Indian registered NGO) | IBRD Loan / IDA Credit (`multilateral_loan_credit`) vs. Trust Fund Grant (`international_grant`), commitments in **USD** | No receipts or expenditures generated/estimated; only reported source commitments committed (`350` projects) |
| **`iati_public_xml`** (`xml`) | UNICEF India IATI 2.03 XML (`https://open.unicef.org/.../iatiActivity_India.xml`) | IATI Open Data License | `International Development Publisher` / `Public / Development Partner` (UNICEF & implementing partners) | Activity commitments (`2`, `11`), incoming funds (`1`), disbursements (`3`), reported programme expenditure (`4`), signed negative adjustments (`external_financial_adjustments`) in **USD** | Authentic XML `<transaction>` entries only; missing `<budget>` totals remain `award_amount = 0.00` with explicit metadata; missing transactions never invented |
| **`un_sdg_india`** (`rest_api`) | UN Statistics Division SDG API (`areaCode=356`) | UN Open Data Terms | **None created** (country-level macro SDG series stored solely in `raw_ingestion_records` with `target_entity='indicator'`) | Statistical indicator observations (`196` valid committed, `4` duplicates skipped) — **zero** financial obligations or NGO grants created | Zero orgs, projects, grants, receipts, or expenditures created |
| **Operational NGO Baseline** (`NGO_SUBMITTED`) | Seeded / NGO Portal Intake (`seed_demo.py`, CSV/Manual/XLSX uploads) | Authorized Platform Submission | `Society` (`1`), `Trust` (`1`) — authentic Indian NGO master records | Operational INR (`₹`) grant awards, tranches, allocations, and posted/draft ledger expenditures | Strictly operational NGO submissions, human-reviewed separately from `INTERNATIONAL_PUBLIC` external feeds |

---

## 3. Provenance, Licensing & Human Review Rules Enforced
- Every ingested real-world batch records `source_url`, `file_checksum` (`SHA-256` where file-backed), `dataset_identifier`, `external_record_id`, `observed_at` UTC retrieval timestamp, `license_info`, `data_origin`, `mapping_version`, and immutable `raw_payload` in PostgreSQL `raw_ingestion_records`.
- All external public records (`INTERNATIONAL_PUBLIC`, `OFFICIAL_PUBLIC`) enter with `human_review_status = 'unreviewed'` and `source_status = 'API_RETRIEVED'` or `'EXTERNAL_SOURCE_OBSERVED'`; provenance attribution is strictly separated from NGO verification or government endorsement.
- Missing financial values (e.g., absent FX rates, absent disbursed amounts, absent start dates) retain explicit `NULL` / metadata flags (`source_start_date_missing`) and are never synthesized.
