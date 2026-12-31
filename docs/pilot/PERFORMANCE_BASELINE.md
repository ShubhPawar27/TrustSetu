# TrustSetu360 × JANVISHWAS — Performance Baseline Report (Step 12)

**Date:** 2026-12-30  
**Target:** Local loopback `http://127.0.0.1:8000` (single Uvicorn worker, `selector_loop_factory`, PostgreSQL `16.16` local container, read-only endpoints only)  
**Raw Evidence:** [`docs/evidence/step12/perf_load_results.json`](../evidence/step12/perf_load_results.json)  
**Script:** [`scripts/run_step12_load_benchmark.py`](../../scripts/run_step12_load_benchmark.py)

## 1. Cold vs. Warm Single-Client Latency (1 cold + 10 warm requests each)

| Endpoint | Path | Cold HTTP | Cold (ms) | Warm Avg (ms) | Warm p50 (ms) | Warm p95 (ms) | Warm p99 (ms) | Error % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `health` | `/health` | `200` | `8.15` | `5.69` | `5.73` | `9.08` | `9.08` | `0.0%` |
| `ready` | `/ready` | `200` | `21.04` | `22.98` | `21.92` | `34.91` | `34.91` | `0.0%` |
| `public_ngos` | `/api/v1/public/ngos` | `200` | `513.41` | `6.15` | `5.46` | `10.96` | `10.96` | `0.0%` |
| `public_facets` | `/api/v1/public/ngos/facets` | `200` | `89.75` | `12.23` | `5.59` | `41.50` | `41.50` | `0.0%` |
| `public_analytics` | `/api/v1/public/analytics` | `200` | `69.94` | `59.72` | `56.59` | `85.76` | `85.76` | `0.0%` |
| `public_cwai_profile` | `/api/v1/public/ngos/11111111-1111-1111-1111-111111111111` | `200` | `61.51` | `4.99` | `4.34` | `8.21` | `8.21` | `0.0%` |
| `openapi` | `/api/v1/openapi.json` | `200` | `611.11` | `9.30` | `8.61` | `13.43` | `13.43` | `0.0%` |

## 2. Observations

- **Warm steady-state is fast:** Public directory, facets, CWAI profile, health, and OpenAPI all serve in **`4.99–22.98 ms` average** (`p95 <= 41.50 ms`).
- **Cold-start spikes:** First hit to `/api/v1/openapi.json` (`611.11 ms`) and `/api/v1/public/ngos` (`513.41 ms`) reflects lazy OpenAPI schema generation and initial SQLAlchemy connection-pool/query compilation.
- **Aggregate query:** `/api/v1/public/analytics` averages `59.72 ms` (`p95 = 85.76 ms`), the heaviest read-only public endpoint.
- *Disclaimer:* Single-worker loopback measurements on a `7.75 GB` laptop cannot be extrapolated directly to production multi-worker capacity.
