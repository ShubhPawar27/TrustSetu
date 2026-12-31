# FULL_SYSTEM_E2E_REPORT.md — End-to-End Business, AI, Financial & Recovery Verification

**Project:** TrustSetu360 × JANVISHWAS · **Date:** 2026-12-02 · **Status:** **PASSED (Synthetic End-to-End Baseline)**

---

## 1. Automated End-to-End Business + AI Lifecycle (`test_phase15_7_end_to_end_golden_synthetic_lifecycle`)

Executed against live PostgreSQL `16` (`0014`), FastAPI ASGI (`trustsetu.main:app`), isolated CPU ProofExtract worker, GrantTrace engine, ExplainMyAlert, Review Case engine, Controlled Disclosure moderation, AskJANVISHWAS, and MinIO private object storage:

1. **Tenant Onboarding & Project Milestone (`US-17`):** Created isolated synthetic NGO `Maharashtra / Pune`, project `Rural Safe Drinking Water Pilot`, and milestone `Pump Installation Phase 1` (`progress_percent=75`, `progress_source_status="NGO_SUBMITTED"`).
2. **Grants, Receipts & Allocations:** Created Grant (`award_amount="1200000.00"`), Funding Receipt (`"1000000.00"`), and Budget Allocation (`"900000.00"` `Equipment`).
3. **Private Evidence Upload -> ProofExtract -> Human Confirm -> Draft -> Post:** Uploaded `golden_invoice_2026_001_native.pdf` to private MinIO; ran `ProofExtract` (verified `bbox` coordinate metadata preserved alongside `extracted_fields`); submitted human confirmation preserving immutable original extraction; created `status="draft"` expenditure (`"45000.00"`), posted it plus `"715000.00"` civil works = **`"760000.00"`** recognized posted expenditure.
4. **Golden Financial Arithmetic Verification (`Grant Export JSON & CSV`):**
   - `award_amount`: **`1200000.00`**
   - `funds_received`: **`1000000.00`**
   - `recognized_expenditure`: **`760000.00`**
   - `remaining_award`: **`440000.00`**
   - `remaining_received_funds`: **`240000.00`**
   - `undisbursed_award`: **`200000.00`**
5. **GrantTrace -> ExplainMyAlert -> Reviewer Clarification:** Submitted `ReportedBalance` (`"450000.00"` remaining award); GrantTrace raised `RULE-05` (`difference_amount="10000.00"`); ExplainMyAlert generated grounded deterministic explanation; Platform Admin assigned Reviewer; Reviewer opened case, started review, and sent clarification question using ExplainMyAlert's editable suggested question (`status="clarification_requested"`).
6. **Controlled Disclosure -> AskJANVISHWAS -> Replace -> Retract:** NGO Admin created & submitted `v1` disclosure (`760000.00`); Publication Moderator approved & published `v1`; AskJANVISHWAS answered `"760,000.00"` with `[CIT-*]` citations in both English (`en`) and Hindi (`hi`). NGO submitted & Moderator published `v2`, then Moderator retracted `v2` -> AskJANVISHWAS immediately returned **`404`** (abstaining cleanly without leaked/stale snapshot data).

---

## 2. Live Browser E2E Verification (`cdp_browser_e2e_15_7.mjs`)

- **Browser Engine Note:** The IDE `webview_browser` runner timed out (`OP_TIMEOUT` / `SCRIPT_ERROR: script timed out after 30000ms`), so live browser verification was executed directly via headless **Microsoft Edge (`msedge.exe`)** over Chrome DevTools Protocol (`127.0.0.1:9230`) against live Vite (`http://localhost:5173`) and live FastAPI (`http://localhost:8000` running under Windows `SelectorEventLoop` via `python -m trustsetu.main`).
- **Observed Result:** **All 5 Journeys (`11` explicit assertions) PASSED**, `0` HTTP 500s, `0` uncaught exceptions, `0` console errors:
  - Citizen `/` & `/ask`: verified Hindi fallback banner (`हिन्दी` -> `"Multilingual note: English is the primary verified baseline..."`), English Q&A returning `760,000.00` + citations (`01_ask_desktop.png`), mobile `375x812` zero overflow (`scrollWidth: 388 == innerWidth: 388`, `02_ask_mobile_375.png`), `/ngos/11111111-...` Golden INR `7,60,000`, and `/ngos/00000000-...999` safe `"Published NGO profile unavailable"`.
  - NGO Finance (`finance@communitywater.org`): Grant Detail (`12,00,000` + `Export Summary (CSV)`), Project Detail (`Export Report (CSV)`, `Project Milestones`, `+ Add Milestone` modal `03_ngo_project_milestones_modal.png`), Document Detail (`ProofExtract` panel).
  - Reviewer (`reviewer@audit.gov.in`): `/review/dashboard`.
  - Moderator (`moderator@janvishwas.org`): `/moderation/disclosures`.
  - Platform Admin (`platform@trustsetu.org`): `/admin/ai-ops` showing `Production AI: NO-GO`, `D-17`–`D-22`, 10 capability rows, live `Verify SHA-256` -> `"PASSED (SHA-256 verified)"` (`04_admin_ai_ops_verified.png`), and `Rollback` modal open/cancel.

---

## 3. Clean Install & Coordinated Backup / Restore Drills

- **Clean Install (`scripts/verify_clean_install.py` on empty `trustsetu_clean_verify` + `trustsetu-clean-verify`):** `CLEAN_INSTALL_VERIFICATION_PASSED: 31 tables, 2 views, 0014 head, idempotent seed, ready=200.` (`APP_ENV=production` seeding strictly rejected).
- **Backup & Restore (`scripts/backup_platform.py` + `scripts/restore_platform.py`):**
  - Backup: `rev=0014`, `46` MinIO objects, `495,727` DB bytes, `10.327s`.
  - Isolated Restore (`trustsetu_restore_drill` + `trustsetu-restore-drill`): **`RESTORE_DRILL_PASSED`**, `31` tables, `2` views, `46` bucket objects verified, `2` document versions SHA-256 matched (`0` missing keys), Golden math `1200000.00 / 1000000.00 / 760000.00`, `1` published NGO, `0` cross-tenant RLS rows, duration `36.958s`.
  - *(Hygiene fixes discovered & resolved during DR drill: removed 4 orphaned `user.login` `audit_events` rows left by deleted test users, updated `test_phase15_7_full_integration.py` cleanup to purge test `audit_events` by `actor_user_id` + MinIO test objects, and purged 1 leftover Phase 10 `p10_inv.pdf` stub row.)*
