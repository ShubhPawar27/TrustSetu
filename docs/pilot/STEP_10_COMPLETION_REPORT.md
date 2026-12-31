# TrustSetu360 × JANVISHWAS — Step 10 Completion Report

**Date:** 2026-12-30  
**Stage:** Step 10 — Staging Hardening Blueprint, Synthetic Currency Scaling, Zero-Commitment Transparency, Source Uniqueness Audit & Safe Lint Cleanup.  
**Production Verdict:** **`NO-GO`** pending Governance Decisions `D-01`–`D-22`, `PRD-D-05`, `PRD-D-16`, live staging host (`D-22`), and consented real NGO evaluation datasets.  
**Safety Posture:** `AI_PROVIDER=disabled`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`, `PROOFEXTRACT_ENABLED=false` (prod default), `NYAYASETU` excluded (`0` references).

## 1. Engineering Changes Implemented

1. **Synthetic USD Currency Scaling & Tranche-Ceiling Fix ([`scripts/seed_synthetic_demo_env.py`](../../scripts/seed_synthetic_demo_env.py)):**
   - Removed the currency-blind `max(5000.00, award/6)` tranche floor that pushed `71` synthetic INR and `9` synthetic USD grants over `award_amount`; now tracks cumulative disbursement per grant against `award_amount`.
   - Scaled synthetic expenditure generation by currency (`USD`: `50–25,000`, `INR`: `1,500–95,000`) and bounded each expense to `<= award / 6` so future isolated synthetic seeds stay solvent. *(Primary `trustsetu` left untouched.)*
2. **Explicit `Commitment Unavailable` & Currency-Accurate Display:**
   - [`apps/web/src/pages/ngo/GrantsPage.tsx`](../../apps/web/src/pages/ngo/GrantsPage.tsx): renders `Commitment Unavailable` badge when `Number(award_amount) <= 0` (covering the `40` upstream World Bank / IATI zero-commitment grants honestly).
   - [`apps/web/src/pages/ngo/GrantDetailPage.tsx`](../../apps/web/src/pages/ngo/GrantDetailPage.tsx): shows `Commitment unavailable from upstream source` warning tile for zero-award grants and replaces hardcoded `formatINR()` calls with currency-aware `formatMoney(..., grant.currency)` on receipts, allocations, and grant summaries.
3. **`source_records` Composite Uniqueness Diagnostic ([`scripts/check_source_record_uniqueness.py`](../../scripts/check_source_record_uniqueness.py)):**
   - Read-only check confirmed **`IATI_PUBLIC_XML`** legitimately shares `1` bulk country feed URL (`https://open.unicef.org/sites/transparency/files/countrydata/iatiActivity_India.xml`) across `500` distinct activities — **zero rows deleted**.
4. **India-Region Staging Blueprint (`STAGING_COMPOSE_CFG=0`):**
   - Created [`infrastructure/staging/docker-compose.staging.yml`](../../infrastructure/staging/docker-compose.staging.yml) and [`infrastructure/staging/.env.staging.example`](../../infrastructure/staging/.env.staging.example) with PostgreSQL `16`, ClamAV sidecar (`MALWARE_SCAN_POLICY=clamav_required`), internal-only data network, `no-new-privileges`, `read_only` API FS, and fail-closed AI/integration defaults.
5. **Ruff Safety Audit & Cleanup:**
   - Confirmed **`ruff check src --select S608`: `All checks passed!`** (zero SQL-injection advisories in `src/`; all `42` `S608` items are inside `tests/`).
   - Applied `3` safe `SIM117` auto-fixes (`1,556` → `1,552` advisories).

## 2. Fresh Step 10 Verification Matrix

| Check | Exit | Result |
|---|---|---|
| Backend `pytest` (`COVERAGE_CORE=sysmon`) | `0` | **`300 passed, 0 failed, 72 warnings`** (**`86%` coverage**, `287.10s`) |
| Backend `mypy src` | `0` | **`0` issues across `146` source files** |
| Backend `ruff check src --select S608` | `0` | **`0` issues** (`All checks passed!`) |
| Frontend `tsc` / `eslint` / `vitest` / `vite build` | `0` | `0` / `0` / `18/18` (`73/73` tests) / `30.14s` |
| Isolated Playwright E2E (`run_step08_playwright.py`) | `0` | **`7/7 PASS` (`1.7m`)** — `J01`–`J17` + 4 viewports |
| Security Audit (`scripts/security_check.py`) | `0` | **`7/7 PASS`** (`895` files scanned, `0` secrets) |
| Staging Compose Config (`docker compose config`) | `0` | **Valid YAML** |
| Live Local Stack (`scripts/check-health.ps1`) | `0` | **Healthy** (`db`, `minio`, `Alembic 0020`, `localhost:5173`, `127.0.0.1:8000`) |
