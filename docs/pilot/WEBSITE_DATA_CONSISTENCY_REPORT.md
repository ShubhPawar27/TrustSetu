# TrustSetu360 × JANVISHWAS — Website Data Consistency Report (Step 09)

**Date:** 2026-12-30  
**Evidence:** Refreshed screenshots under `docs/evidence/step08/screenshots/` (`j08_admin_ai_ops.png`, `j08_admin_integrations.png`, `j14_ask_grounded.png`, `j07_proofextract_live.png`, `j12_public_profile.png`) + `j14_expenditure_zoom.png`.

## 1. End-to-End Monetary Consistency (`CWAI`)

| Surface | Award | Received | Expenditure | Remaining Received | Date Format | Currency |
|---|---|---|---|---|---|---|
| PostgreSQL `trustsetu` | `1,200,000.00` | `1,000,000.00` | `760,000.00` | `240,000.00` | ISO Date | `INR` |
| Backend `calculations.py` | `1,200,000.00` | `1,000,000.00` | `760,000.00` | `240,000.00` | ISO Date | `INR` |
| Public Profile `/ngos/:id` | `₹12,00,000.00` | `₹10,00,000.00` | `₹7,60,000.00` | `₹2,40,000.00` | Formatted | `INR` |
| AskJANVISHWAS `/ask` | `INR 1,200,000.00` | `INR 1,000,000.00` | `INR 760,000.00` | `INR 240,000.00` | **`2026-12-02`** *(fixed!)* | `INR` |

## 2. Visual QA Improvements Verified in Step 09

1. **`j14_ask_grounded.png`:** Raw microsecond ISO timestamps (`2026-12-02T06:20:10.030556+00:00`) replaced by clean `2026-12-02` dates (`AskAssistantPanel.tsx`).
2. **`j08_admin_integrations.png`:** Standardized Step 08 badges now accurately show **`AVAILABLE`** for `World Bank`, `IATI Open XML`, and `UN SDG`; **`API_KEY_REQUIRED`** for `data.gov.in`, `IATI Datastore v3`, `API Setu`, `EntityLocker`, `GSTN`; **`APPROVAL_REQUIRED`** for `PFMS`; **`MANUAL_IMPORT_ONLY`** for `NGO DARPAN`, `FCRA`, `MCA21`, `e-Anudaan`, `MoTA`.
3. **`j08_admin_ai_ops.png`:** Full dashboard remains visible during post-verify refresh (no skeleton flash), showing live **`Step 07 Benchmark Comparison`**, **`OLLAMA_LOCAL: UNAVAILABLE`**, and real **`PROOFEXTRACT`** latency telemetry (`6521.64 ms`).
4. **Responsive Viewports:** Zero horizontal overflow verified across `375px`, `768px`, `1366px`, and `1920px`.
