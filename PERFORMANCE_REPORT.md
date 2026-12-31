# PERFORMANCE REPORT — TrustSetu360 × JANVISHWAS (Phase 14)

**Date:** 2026-11-27 · **Scope:** Live API Sequential & Concurrent Read Benchmarks + GrantTrace Scale Benchmark (`Step 23`)

---

## 1. Live HTTP Read-Path Benchmark (`phase14_load_bench.py`)

Measured against live FastAPI (`uvicorn` single worker, `run_server.py`, `APP_ENV=development` with SQLAlchemy `echo=True` SQL stdout logging enabled, backed by local Docker PostgreSQL + MinIO). Note: `k6` was unavailable locally; async `httpx` + `asyncio` measured both sequential (`concurrency=1`, `20` req/route) and light concurrent (`concurrency=8`, `40` req/route, `480` total requests) loads.

### Error Rate & Target Comparison (`< 500 ms` p95 Target)

- **Sequential (`concurrency=1`):** `max_p95_ms = 171.06 ms`, `total_errors = 0`, **PASS** across all `12` routes (`< 500 ms`).
- **Concurrent (`concurrency=8` on single-worker `APP_ENV=development`):** `total_errors = 0` (`480/480` HTTP `200`), **7/12 routes `< 500 ms`**, **5 private multi-query routes `> 500 ms`** (`auth_me`, `financial_summary`, `documents_list`, `reviewer_cases`, `expenditures_list`) due to single-worker dev synchronous SQL `echo=True` I/O serialization.

| Route | Endpoint | `c=1` p50 (ms) | `c=1` p95 (ms) | `c=8` p50 (ms) | `c=8` p95 (ms) | `c=8` RPS | Errors | `< 500 ms` (`c=1` / `c=8`) |
|---|---|---|---|---|---|---|---|---|
| `health` | `/health` | `3.99` | `6.02` | `13.44` | `27.60` | `438.70` | `0` | PASS / PASS |
| `ready` | `/ready` | `16.40` | `21.52` | `106.79` | `216.49` | `63.02` | `0` | PASS / PASS |
| `auth_me` | `/api/v1/auth/me` | `27.13` | `37.83` | `225.03` | `700.95` | `26.52` | `0` | PASS / FAIL (`echo=True`) |
| `financial_summary` | `/organizations/{id}/financial-summary` | `78.90` | `171.06` | `443.15` | `555.10` | `17.02` | `0` | PASS / FAIL (`echo=True`) |
| `projects_list` | `/organizations/{id}/projects` | `44.60` | `51.42` | `258.48` | `339.38` | `29.33` | `0` | PASS / PASS |
| `grants_list` | `/organizations/{id}/grants` | `48.38` | `66.09` | `311.81` | `358.98` | `24.86` | `0` | PASS / PASS |
| `expenditures_list` | `/organizations/{id}/expenditures` | `63.04` | `75.34` | `566.19` | `1205.69` | `10.71` | `0` | PASS / FAIL (`echo=True`) |
| `documents_list` | `/organizations/{id}/documents` | `57.33` | `70.03` | `437.55` | `539.37` | `17.28` | `0` | PASS / FAIL (`echo=True`) |
| `reviewer_cases` | `/api/v1/review/cases` | `36.04` | `42.20` | `248.85` | `886.43` | `19.93` | `0` | PASS / FAIL (`echo=True`) |
| `moderator_disclosures` | `/api/v1/moderation/disclosures` | `61.58` | `72.59` | `351.44` | `467.66` | `21.52` | `0` | PASS / PASS |
| `public_ngos_search` | `/api/v1/public/ngos` | `9.33` | `15.47` | `38.09` | `69.38` | `177.00` | `0` | PASS / PASS |
| `public_ngo_profile` | `/api/v1/public/ngos/{id}` | `9.11` | `10.57` | `42.92` | `51.56` | `174.68` | `0` | PASS / PASS |

*Note on root cause & production configuration:* Under `APP_ENV=production`, SQLAlchemy `echo` is `False` (`core/database.py:27`) and multi-worker ASGI deployment eliminates single-loop serialization. Public JANVISHWAS citizen endpoints achieve `69.38 ms` / `51.56 ms` p95 (`~175 RPS`) even under 8 concurrent workers on single-process dev mode. Re-measuring under production configuration (`APP_ENV=production`, `echo=False`) is required before scaling pilot concurrency (`D-22`).

---

## 2. GrantTrace Deterministic Scale Optimization (`Step 23`)

Optimized `services/api/src/trustsetu/modules/reconciliation/input_snapshot.py` by projecting `11` required `Expenditure` columns instead of full ORM row hydration and replacing the large `EvidenceLink` `IN (...)` parameter list with a SQL `JOIN`.

Measured in `pytest tests/unit/test_fingerprints.py tests/unit/test_granttrace_engine.py tests/integration/test_phase10_reconciliation.py -s` (`15 passed in 18.62s`):

| Expenditure Dataset Size | Before Optimization (Latency / Peak RAM) | After Phase 14 Optimization (Latency / Peak RAM) | Target / Outcome |
|---|---|---|---|
| `100` rows | `—` | **`197.01 ms`** / **`0.29 MB`** | **PASS** |
| `1,000` rows | `—` | **`513.59 ms`** / **`2.14 MB`** | **PASS** |
| `10,000` rows | `6360.05 ms` / `30.22 MB` | **`4352.21 ms`** / **`19.33 MB`** | **31.6% faster, 36% less memory** (`PASS`) |

---

## 3. Public Search & Scale Reference Metrics (Phase 13 `0010` Indexes)

Measured in `test_phase13_performance_100_published_and_mixed_workload_with_explain` (passes inside the `214/214` backend suite): uncached `0010` partial/trigram index scans executed in `p95 = 23.7 ms` (search), `26.5 ms` (filtered), `25.3 ms` (profile).
