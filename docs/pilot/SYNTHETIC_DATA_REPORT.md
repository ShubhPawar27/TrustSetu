# TrustSetu360 × JANVISHWAS — Step 04 Synthetic Data Architecture & Seeding Report

**Date:** 2026-12-27  
**Seeder Script:** [seed_step04_synthetic.py](file:///d:/Projects/TrustSetu360/scripts/seed_step04_synthetic.py)  
**Isolated Target Verified:** `trustsetu_step04_20261227` (plus isolated teardown-protected fixture mode on `trustsetu_full_pytest`)  
**Primary Dev Database (`trustsetu`):** `0` rows modified (`19,161` rows across `47` tables preserved before and after Step 04).

---

## 1. Fail-Closed Safety Guards

- `validate_isolated_target(db_url, app_env)` unconditionally aborts with `RuntimeError` when `APP_ENV == "production"` or when the target DB name resolves to `trustsetu`, `postgres`, an empty database name, or any unapproved database outside `trustsetu_step04_*` / `trustsetu_full_pytest`.
- Passwords for all `14` synthetic accounts use `@step04.example.org` RFC-compliant synthetic domains and are generated dynamically per process via `secrets.token_urlsafe(14)`, hashed with bcrypt at runtime, and **never persisted in source code or logged**.
- `simulate_failure=True` raises `RuntimeError("SIMULATED_SEED_FAILURE_BEFORE_COMMIT")` mid-transaction to prove atomic PostgreSQL rollback leaves `0` partial records (`ROLLBACK_ZERO_PARTIAL_ROWS=True`).

---

## 2. Two Independent Synthetic NGO Ecosystems Seeded

| Property | Organization A | Organization B |
|---|---|---|
| Legal Name | `Community Water Access Initiative` | `Rural Education Development Foundation` |
| State / District / Sector | `Maharashtra` / `Pune` (Baramati cluster) / `Water and Sanitation` | `Maharashtra` / `Nashik` / `Education` |
| `environment_scope` / `data_origin` | `synthetic_demo` / `SYNTHETIC_DEMO` | `synthetic_demo` / `SYNTHETIC_DEMO` |
| Reporting Period & Beneficiaries | `2026-12-05` to `2027-12-05` (`2,000` planned beneficiaries, `10` villages) | `2026-12-05` to `2027-12-05` (`1,500` rural students) |
| Primary Grant Awarded | `1200000.00` INR (`Grant A1` + `Grant A2` standby = two grants in Org A; golden Grant A1 verified independently) | `1500000.00` INR (`Grant B1`) |
| Cash Receipts (`funding_receipts`) | `600000.00` + `400000.00` = **`1000000.00`** INR | `700000.00` + `400000.00` = **`1100000.00`** INR |
| Posted Expenditures (`status='posted'`) | `300000.00 + 260000.00 + 200000.00` = **`760000.00`** INR (`3` posted) | `400000.00 + 250000.00` = **`650000.00`** INR (`2` posted) |
| Excluded Non-Posted Rows | `50000.00` (`draft`) + `100000.00` (`superseded`) | `35000.00` (`draft`) |
| Derived Financial Balances | `remaining_award=440000.00`, `remaining_received_funds=240000.00`, `undisbursed_award=200000.00` | `remaining_award=850000.00`, `remaining_received_funds=450000.00`, `undisbursed_award=400000.00` |
| Private MinIO Evidence PDFs | `step04-test/<target_db>/orgs/<org_a>/docs/<doc_a1>/v1/evidence_a1.pdf` (`Grant A1`) & `evidence_a2.pdf` (`Grant A2`) | `step04-test/<target_db>/orgs/<org_b>/docs/<doc_b1>/v1/evidence_b1.pdf` (`Grant B1`) |
| Findings / Cases / Snapshots | `2` findings (`finding_a1`, `finding_a2`), `2` cases (`case_a1` w/ confidential `note`, `case_a2`), `2` snapshots (`snap_a1` published `synthetic_demo`, `snap_a2` draft) | `1` finding (`finding_b1`), `1` case (`case_b1`), `2` snapshots (`snap_b1` draft, `snap_b2` retracted) |

---

## 3. Seeded Synthetic Record Counts & Repeat-Run Idempotency (`trustsetu_step04_20261227`)

Executed cleanly via [verify_tenant_isolation.bat](file:///d:/Projects/TrustSetu360/verify_tenant_isolation.bat) and standalone seeder runs:
- **Purge -> Run 1:** `inserted=84, existing=0`
- **Run 2 (Idempotent Re-Run):** `inserted=0, existing=84`, exact `counts_after` equality across all `22` tracked domain tables (`users=14`, `platform_roles=2`, `organizations=2`, `organization_memberships=9`, `reviewer_assignments=4`, `projects=3`, `grants=3`, `funding_receipts=4`, `budget_allocations=2`, `expenditures=8`, `documents=3`, `document_versions=3`, `evidence_links=3`, `source_records=3`, `rule_runs=3`, `findings=3`, `finding_records=2`, `review_cases=3`, `review_events=3`, `public_snapshots=4`, `public_snapshot_items=1`, `organization_registrations=2`; total `84` seeded domain rows + `16` audit events logged during verification runs).
- **Synthetic vs Real-World Isolation:** JANVISHWAS public endpoints filter `PublicSnapshot.environment_scope == "real_world"` unconditionally (`janvishwas/repository.py`), so even `snap_a1` (`status='published'`, `environment_scope='synthetic_demo'`) returns `404` on `/public/ngos/{org_a}` and never appears in public search or AskJANVISHWAS.
