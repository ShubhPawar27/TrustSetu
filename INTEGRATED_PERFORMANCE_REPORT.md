# INTEGRATED_PERFORMANCE_REPORT.md — Observed End-to-End Runtime & Test Timings

**Date:** 2026-12-02 · **Scope:** Measured local Docker Desktop + Windows 11 single-host observations (not multi-worker cloud production load benchmarks).

---

## 1. Measured Subsystem & Workflow Latencies (Directly Observed)

| Subsystem / Operation | Scale / Context | Measured Result | Source |
|---|---|---|---|
| **GrantTrace Reconciliation (`RULE-01`–`RULE-05`)** | `100` / `1,000` / `10,000` transactions | Sub-second to single-second deterministic execution (`test_performance_benchmarks_100_1000_10000_rows`) | `GRANTTRACE_EVALUATION_REPORT.md` & `task-8736` (`PASSED`) |
| **AskJANVISHWAS 1,000-NGO Hybrid RRF** | `1,000` synthetic NGOs (`10,916` chunks) | Optimized `eval_v2` `p95 = 86.58 ms` unfiltered / `24.86 ms` org-filtered (profiler `41.92 ms` / `21.29 ms`) | `PHASE_15_4_STABILIZATION_REPORT.md` |
| **ExplainMyAlert Deterministic Engine** | `140` synthetic cases (`eval_v2`) | `p50 = 0.6671 ms`, `p95 = 1.1993 ms` | `EXPLAINMYALERT_EVALUATION_REPORT.md` |
| **Frontend Vite Production Build** | `814` transformed modules | Built cleanly in **`9.06 s`** (`index-DEzxAYYj.js` `1,129.99 kB` / `295.61 kB` gzip) | `task-8412` |
| **Full Backend Regression (`235` tests)** | Live PostgreSQL + MinIO + ASGI + RapidOCR worker | **`242.16 s`** (`0` failures, `0` skipped) | `task-8736` |
| **Full ML Regression (`121` tests)** | CPU ONNX + AnomalyLab + MLOps concurrency | **`87.11 s`** (`0` failures, `0` skipped) | `task-8680` |
| **Coordinated Backup (`rev=0014`)** | `46` MinIO objects + `495,727` B custom pg_dump | **`10.327 s`** | `task-8469` |
| **Isolated Restore Drill + Verification** | `31` tables, `2` views, `46` MinIO objects, Golden math + RLS | **`36.958 s`** | `task-8473` |
| **Windows Uvicorn Async Event Loop Fix** | `uvicorn` on Windows Python `3.13` (`psycopg` async) | Fixed `ProactorEventLoop` HTTP `500` regression by explicit `SelectorEventLoop` runner in `main.py` | `task-8506` -> `task-8639` (`0` HTTP 500s) |

## 2. Production Scale Caveats

- Single-node Uvicorn + in-process `AskJanvishwasIndexManager` and `AiOperationalTelemetry` are validated for single-process synthetic/demo workloads; multi-worker deployment requires Redis/shared rate-limit & cache invalidation alignment (`PRE_PILOT_BLOCKERS.md`).
- Large Vite bundle warning (`>500 kB` single chunk) remains non-blocking for demo; route-based `React.lazy` splitting is recommended prior to public pilot launch.
