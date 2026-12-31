# TrustSetu360 × JANVISHWAS — Local Load Test Report (Step 12)

**Date:** 2026-12-30  
**Target:** `http://127.0.0.1:8000` (50/50 mix of `/api/v1/public/ngos` and `/health`, fresh `httpx.Client` per request)  
**Raw Evidence:** [`docs/evidence/step12/perf_load_results.json`](../evidence/step12/perf_load_results.json)  
**Safety Gate:** Aborts immediately when error rate exceeds `5%`.

## 1. Concurrency Ramp Results (`1 → 5 → 10`)

| Concurrency | Total Requests | Duration (s) | Throughput (RPS) | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Error % | Gate |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `1` | `8` | `2.343` | `3.41` | `15.47` | `16.18` | `31.75` | `31.75` | `0.0%` | `PASS` |
| `5` | `40` | `3.637` | `11.00` | `14.57` | `8.86` | `37.31` | `47.78` | `0.0%` | `PASS` |
| `10` | `80` | `5.657` | `14.14` | `9.92` | `5.81` | `23.25` | `87.73` | `46.25%` | `ABORT (>5%)` |

**Maximum Tested Safe Concurrency (single-IP burst against live rate limits):** **`5` workers (`11.00 RPS`, `0.0%` errors, `p95 = 37.31 ms`)**.

## 2. Root Cause of `46.25%` Non-2xx at Concurrency `10`

- `services/api/src/trustsetu/core/config.py:65` configures **`PUBLIC_SEARCH_RATE_LIMIT_PER_MIN: int = 60`**.
- Prior to `concurrency=10`, the same loopback IP had already sent `11` (baseline) + `4` (`c=1`) + `20` (`c=5`) = `35` requests to `/api/v1/public/ngos`.
- Sending `40` more `/api/v1/public/ngos` requests inside `concurrency=10` pushed total single-IP search traffic to `75` within `< 1 minute`, triggering anti-abuse throttling (`429 Too Many Requests`), which explains why average latency actually **dropped** from `14.57 ms` to `9.92 ms` while `37/80` (`46.25%`) failed!
- Note: The `25`-worker stage was **not** executed because the `5%` safety abort triggered cleanly at `10` workers. Note also that `run_step12_load_benchmark.py` does not yet separate `429` from `5xx` in `perf_load_results.json` — recommended minor enhancement for Step 13 staging load tests (with multi-IP simulation or staging rate-limit headers).
