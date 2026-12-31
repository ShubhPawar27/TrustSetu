# Source-to-Database Field Mapping Matrix — Phase 17.1

**Mapping Version:** `2.0.0` (Implemented in [`ingestion/connectors.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/connectors.py), [`ingestion/parsers.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/parsers.py), and [`ingestion/service.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/service.py))

---

## 1. World Bank Projects API v2 (`world_bank_india`)

| Source Field | Source Semantics | Transformation Rule (`v2.0.0`) | Target Table & Column | Currency / Period / Null Policy |
|---|---|---|---|---|
| `id` | World Bank Project ID (e.g. `P178253`) | Preserved verbatim (`max 160` chars) | `grants.sanction_reference`, `source_records.external_record_id` | External identifier (not internal PK) |
| `project_name` | Official World Bank activity title | Stripped (`max 255` chars) | `projects.name`, `grants.grant_name` | Required |
| `impagency` | Government ministry / public entity | Defaulted to `Public / Multilateral Loan Implementing Agency` or `Public / Development Partner` (never `NGO`) | `organizations.name`, `organizations.organization_type` | `organization_type` distinguishes non-NGO entities |
| `totalamt` | Total IBRD + IDA + Grant commitment | Comma-stripped exact `Decimal` (`NUMERIC(18,2)`) | `grants.award_amount`, `grants.sanctioned_amount` | `USD`, never summed with `INR` |
| `ibrdcommamt`, `ida_commitment_usd`, `grantamt` | Loan vs. Credit vs. Grant split | `ibrd > 0 or ida > 0` → `multilateral_loan_credit`; `grantamt > 0` → `international_grant` | `grants.funding_category` | Explicit instrument classification |
| `boardapprovaldate` | ISO approval date | Parsed ISO; sets `source_start_date_missing=true` if absent | `grants.start_date`, `grants.financial_year` (`derive_indian_fy` only if valid) | `financial_year = NULL` if date missing |
| `closingdate` | ISO or US `M/D/YYYY` (`9/30/2030`) | `_parse_wb_date()` parses ISO & `%m/%d/%Y` | `grants.end_date` | Explicit `NULL` if unavailable |
| `sector1.Name` | Primary World Bank sector | Fallback `Public Sector & Development` | `projects.sector`, `organizations.sector` | Non-financial classification |
| `url` | World Bank project detail permalink | Allowlist-validated HTTPS URL | `source_records.source_url` | Attribution (`CC BY 4.0`) |

---

## 2. UNICEF India IATI 2.03 XML (`iati_public_xml`)

| XML Element / Attribute | IATI Semantics | Transformation Rule (`v2.0.0`) | Target Table & Column | Signed / Null Handling |
|---|---|---|---|---|
| `iati-identifier` | Globally unique IATI activity ID | Preserved verbatim | `grants.sanction_reference`, `source_records.external_record_id` | Required |
| `reporting-org`, `participating-org[@role='1'/'4']` | Publisher & implementing partner | Publisher → `FundingAgency`; Role `4` → `Public / Development Partner` / `International Development Publisher` | `funding_agencies.name`, `organizations.name` | Never auto-classified as Indian registered NGO |
| `budget/value` | Activity budget planning amount | Summed via `Decimal` into `award_amount` if `> 0`; `0.00` otherwise | `grants.award_amount`, `grants.sanctioned_amount` | Original `@currency` (USD) |
| `transaction[@type='1']` (`> 0`) | **Incoming Funds** (cash received) | Mapped to incoming funds observation | `funding_receipts` (`data_origin='INTERNATIONAL_PUBLIC'`) | Original signed positive `Decimal`, original currency |
| `transaction[@type='1']` (`< 0`) | **Cash Refund / Reversal of Incoming Funds** | Preserved signed negative row & summed into `refunds_amount` | `external_financial_adjustments (semantic_category='cash_refund')`, `grants.refunds_amount` | Lossless signed negative `Decimal` |
| `transaction[@type='2']`, `transaction[@type='11']` (`> 0`) | **Outgoing / Incoming Commitments** | Mapped strictly to tranche plan (`status='planned'`); **never** counted as `FundingReceipt` | `grant_installments` | Prevents commitment/receipt double-counting |
| `transaction[@type='2']`, `transaction[@type='11']` (`< 0`) | **Commitment Reduction** | Stored individually; **never** added to `refunds_amount` | `external_financial_adjustments (semantic_category='commitment_reduction')` | Preserves negative signed amount & `iati_transaction_type` |
| `transaction[@type='3']` (`> 0` / `< 0`) | **Disbursement / Returned Disbursement** | Positive → `grant_installments (released)`; Negative → `external_financial_adjustments (returned_disbursement)` | `grant_installments` / `external_financial_adjustments` | Preserves signed value cleanly |
| `transaction[@type='4']` (`> 0` / `< 0`) | **Expenditure / Expenditure Adjustment** | Positive → `expenditures (status='posted')`; Negative → `external_financial_adjustments (expenditure_adjustment)` | `expenditures` / `external_financial_adjustments` | Never mapped into cash refunds |
| `transaction[@type='5'..'13']` | Interest, loan repayment, equity, pledges | Stored as lossless `other_financial_correction` / `decommitment` | `external_financial_adjustments` | Full signed preservation |

---

## 3. UN SDG India Indicators (`un_sdg_india`)

| Source Field | Source Semantics | Transformation Rule (`v2.0.0`) | Target Table & Column | Notes |
|---|---|---|---|---|
| `goal`, `series`, `indicator` | SDG Goal & Series identifier (`M49=356`) | Staged as `target_entity='indicator'` | `raw_ingestion_records.raw_payload`, `normalized_payload` | Zero organizations/grants/txns synthesized |
| `timePeriodStart`, `value` | Observation reference year & numeric metric | Retained in `normalized_payload` with `UNSDG-IN-G{goal}-{series}-{year}` external ID | `raw_ingestion_records` (`validation_status='committed'`) | Statistical reference context only |
