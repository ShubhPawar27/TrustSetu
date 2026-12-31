# TrustSetu360 × JANVISHWAS — Performance Optimization Report (Step 12)

**Date:** 2026-12-30

## 1. Optimization Implemented in Step 12

- **Release Packager Traversal (`scripts/build_release_zip.py`):**
  - **Before:** `REPO_ROOT.rglob("*")` scanned inside `node_modules/`, `.venv/`, and `.git/` and bundled bulk generated synthetic datasets → stalled `> 120s` and produced **`254.02 MB`** (`1,729` files).
  - **After:** In-place directory pruning via `os.walk` + excluding regeneratable bulk synthetic dataset paths → completes in **`14s`** and produces **`18.45 MB`** (`1,213` files, **92.7% smaller**, extraction & SHA-256 verified).
- **Load Benchmark Fail-Fast (`scripts/run_step12_load_benchmark.py`):**
  - **Before:** Returned exit code `0` even when backend was unreachable (`100%` error rate, `max_safe_concurrency=0`).
  - **After:** Exits `1` if `max_safe_concurrency == 0` or any baseline endpoint reports `cold_status == 0`.

## 2. Prioritized Future Backend / Frontend Opportunities (Backlog — No Unneeded Churn in Step 12)

1. **Cold-start warmup:** Pre-compile OpenAPI schema (`611.11 ms` cold → `9.30 ms` warm) and prime DB pool on startup (`/api/v1/public/ngos`: `513.41 ms` cold → `6.15 ms` warm).
2. **`/api/v1/public/analytics` (`59.72 ms` warm avg):** Add short-TTL cache (`30–60s`) or materialized summary refresh on disclosure publish/retract.
3. **Frontend bundle chunks (`vite build`, `17.51s`):** Main entry `index-*.js` is `335.81 kB` (`105.71 kB` gzip) and `BarChart-*.js` is `385.53 kB` (`106.22 kB` gzip); route-level lazy loading already keeps page chunks small (`1–34 kB`).
4. **Benchmark status breakdown:** Record HTTP status histograms (`200` vs `429` vs `5xx`) in `run_step12_load_benchmark.py` for Step 13 staging runs.
