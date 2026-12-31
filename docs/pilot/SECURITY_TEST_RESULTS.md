# TrustSetu360 × JANVISHWAS — Step 04 Security & Isolation Test Results

**Date:** 2026-12-27  
**Baseline Migration:** `0019 (head)` (`47` PostgreSQL tables, `33` RLS policies / `13` `FORCE RLS`)  
**Primary Dev Database Impact:** `0` changes (`trustsetu` remains `19,161` rows across `47` tables)

---

## 1. Freshly Executed Verification Commands & Exact Outcomes

| Command / Suite | Scope | Target | Outcome | Duration | Exit Code |
|---|---|---|---|---|---|
| `services/api/.venv/Scripts/python.exe -m mypy src` | Static strict type checking across all backend modules | `144` Python source files | **PASS (`0` issues)** | — | `0` |
| `services/api/.venv/Scripts/python.exe -m pytest -v --tb=short` | Full backend unit (`166`) + integration (`113`, incl. `22` new Step 04 security/tenant tests across `8` files) | `trustsetu_full_pytest` + MinIO `private-evidence` | **279 passed, 0 failed, 0 skipped** (`72` httpx deprecation warnings) | `308.39s` | `0` |
| Dedicated Step 04 Integration Suites (`8` files) | `test_tenant_isolation`, `test_role_permissions`, `test_reviewer_scope`, `test_financial_isolation`, `test_storage_isolation`, `test_public_data_isolation`, `test_synthetic_seeding`, `test_audit_integrity` | `trustsetu_full_pytest` + MinIO `private-evidence` | **22 passed, 0 failed, 0 skipped** | `56.81s` | `0` |
| `ml/.venv/Scripts/python.exe -m pytest -v --tb=short` | Offline ML, ProofExtract, ExplainMyAlert, AskJANVISHWAS, AnomalyLab & MLOps governance suites | `ml/tests/` | **121 passed, 0 failed, 0 skipped** | `206.40s` | `0` |
| `services/api/.venv/Scripts/python.exe scripts/security_check.py` | `.gitignore`, `.env.example`, secret regex scan (`801` files), runtime DB privileges, auth schema & audit redaction | Repository (`801` scanned files) | **7/7 PASSED (0 critical findings)** | — | `0` |
| `.\verify_infra.bat` | Docker Desktop (`29.9.3`), PostgreSQL `16.16`, MinIO HTTP health, bucket privacy, dev/test separation | `trustsetu360-db-1`, `trustsetu360-minio-1` | **PASS** | — | `0` |
| `.\verify_database.bat dev` & `.\verify_database.bat test` | ORM/PG parity (`46` tables), `23` `NUMERIC` precision cols, `PK=47/FK=145/UQ=41/CHECK=154/Idx=173`, `33` RLS tables, `trustsetu_app` role | `trustsetu` (`dev`) & `trustsetu_full_pytest` (`test`) | **PASS / PASS** | — | `0` |
| `.\verify_tenant_isolation.bat` | End-to-end automated verifier on isolated Step 04 DB + MinIO + ASGI API | `trustsetu_step04_20261227` | **8/8 PASSED** | — | `0` |

---

## 2. Step 04 Security & Isolation Test Coverage Breakdown (`22` New Tests)

| Test Module | Assertions Verified | Result |
|---|---|---|
| [test_tenant_isolation.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_tenant_isolation.py) | Positive Org A/B ops (`3` tests); `18`-endpoint cross-tenant read denial (`404` concealment); cross-org writes & FK injection denial; `extra="forbid"`; Multi-Org switching & immediate Org B revocation denial | `3/3 PASS` |
| [test_role_permissions.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_role_permissions.py) | Disabled login blocked (`401`); revoked & expired invite (`BUG-04-01`) blocked across org routes; NGO Finance/Admin separation; `PLATFORM_ADMIN` & `PUBLICATION_MODERATOR` denied private ledgers (`403`/`404`); AI capability & AskJANVISHWAS tenant isolation; PostgreSQL RLS pooled TX rollback reset (`trustsetu_app`) | `4/4 PASS` |
| [test_reviewer_scope.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_reviewer_scope.py) | Org-wide reviewer internal `note` visibility vs NGO redaction & ledger mutation `403`; Project-A1 & Grant-A1 scoped access vs `403` on out-of-scope project/grant/`profile-summary` (`BUG-04-02`)/ProofExtract (`BUG-04-03`)/observation (`BUG-04-04`)/other-reviewer case; immediate denial on assignment revocation | `3/3 PASS` |
| [test_financial_isolation.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_financial_isolation.py) | Exact Decimal math (`12L/10L/7.6L` Org A, `15L/11L/6.5L` Org B); draft/superseded exclusion; >2dp/<=0 rejections (`422`); historical correction chain (`status='superseded'`); isolated pagination totals; `trustsetu_app` `DELETE` prohibition | `2/2 PASS` |
| [test_storage_isolation.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_storage_isolation.py) | MinIO `step04-test/<target_db>/...` object exists; anonymous HTTP GET to MinIO `403`; upload->download roundtrip + SHA-256 checksum; zero `storage_key` leak; unauth `401`; cross-org `404`; Grant-A1 `200` vs Grant-A2 `403` download; revoked user denied | `3/3 PASS` |
| [test_public_data_isolation.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_public_data_isolation.py) | `synthetic_demo` published snapshot `404` on JANVISHWAS; temp `real_world` draft/submitted/returned hidden (`404`), approved visible without private email/notes, AskJANVISHWAS citation safe, retract immediately `404`; `janvishwas_public` DB role blocked from private tables | `3/3 PASS` |
| [test_synthetic_seeding.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_synthetic_seeding.py) | Production/`trustsetu`/`postgres`/unknown DB refusal; mid-TX simulated failure atomic rollback; repeat seed (`84 -> 0` inserted); `synthetic_demo` metadata & integration catalog (`PRODUCTION_VERIFIED` absent) | `2/2 PASS` |
| [test_audit_integrity.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_audit_integrity.py) | Login lockout (`5` failures -> `429 ACCOUNT_LOCKED`); request `request_id` audit correlation (`expenditure.posted`, user status); `_sanitize_payload` `"[REDACTED]"` & DB secret absence; denied mutation writes zero forged success; `trustsetu_app` `UPDATE`/`DELETE` prohibited on `audit_events` & `review_events` | `2/2 PASS` |
