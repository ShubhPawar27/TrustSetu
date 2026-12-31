# TrustSetu360 × JANVISHWAS — Real-World Data Dashboard Report (Step 08)

**Date:** 2026-12-29  
**Primary Database:** `trustsetu` (PostgreSQL `16`, Alembic revision `0020`, preserved read-only — zero synthetic E2E pollution).

## 1. Freshly Verified Primary Database Counts

| Entity / Table | Verified Live Count | Breakdown / Separation Guarantee |
|---|---|---|
| `organizations` | **`343`** | `real_world`: `243` (`241` `Public / Development Partner`, `1` `Society`, `1` `Trust`); `synthetic_demo`: `100` (`50` Public Charitable Trust, `50` Registered Society) |
| `projects` | **`1,102`** | `real_world`: `852`; `synthetic_demo`: `250` |
| `grants` | **`1,151`** | `INR`: `271` grants (`INR 3,721,700,000.00`); `USD`: `880` grants (`USD 78,279,362,698.00`) — strictly segregated by currency |
| `funding_receipts` | **`3,648`** | Exact `NUMERIC` precision; signed external adjustments tracked separately |
| `expenditures` | **`3,608`** | Posted/draft/superseded/void lifecycle preserved |
| `documents` | **`501`** | Private MinIO bucket `private-evidence` |
| `source_records` | **`1,352`** | Multi-source provenance records |
| `external_financial_adjustments` | **`809`** | Versioned mapping (`2.0.0`) distinguishing reductions, refunds, and adjustments |
| `data_sources` | **`12`** | Open public APIs vs CAPTCHA/auth-gated portals honestly classified |
| `public_snapshots` | **`1` published** | `real_world` only (`Community Water Access Initiative`); `0` `synthetic_demo` leakage |
| `ml_model_versions` | **`4`** | Registered in PostgreSQL registry (`manifest` + SHA-256) |
| `notification_outbox` | **`25`** | Local capture mode (`local_capture`; no external email/SMS egress) |
| `import_batches` | **`0`** | Primary DB untouched by test imports |
| `document_extractions` / `finding_explanations` | **`0` / `0`** | Primary DB clean (live ProofExtract E2E ran strictly inside disposable `trustsetu_e2e_step08`) |

## 2. Observed Data Integrity Note (Seeded Snapshot Fixture)

Visual review of `docs/evidence/step08/screenshots/j14_ask_grounded.png` confirmed that the seeded `Community Water Access Initiative` public snapshot (`v1`) stores:
- `Total Grant Award (FY 2026-27)`: `INR 1,200,000.00`
- `Funds Received to Date`: `INR 1,000,000.00`
- `Recognized Expenditure`: `INR 780,000.00`
- `Remaining Received Funds (Unspent Received)`: `INR 240,000.00`

*(Note: `1,000,000 - 780,000 = 220,000`, whereas the historical frozen snapshot item text stores `240,000.00` — an arithmetic discrepancy inside the pre-existing seeded snapshot item, NOT in the AskJANVISHWAS retrieval engine, which accurately quoted the stored item verbatim with `[CIT-02]`/`[CIT-03]`/`[CIT-04]`. Primary `trustsetu` was NOT altered during Step 08.)*

## 3. Financial Separation & Integrity Controls Verified

- INR and USD grants are never summed together without an authorized exchange rate.
- International development partners (`Public / Development Partner`: `241` rows) are never mislabeled as registered Indian NGOs.
- `synthetic_demo` records are strictly excluded from public `JANVISHWAS` search, directory, profiles, and `AskJANVISHWAS` retrieval.
- Empty/unavailable states render honestly when data or API credentials are absent.
