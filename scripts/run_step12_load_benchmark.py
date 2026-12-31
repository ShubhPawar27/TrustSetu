"""
Controlled Local Load & Performance Benchmark (Step 12).

Safety rules:
- Targets ONLY loopback http://127.0.0.1:8000 (refuses external hosts).
- Read-only public/health endpoints only (zero mutation of primary `trustsetu`,
  zero third-party API calls, zero notifications).
- Escalates concurrency safely across 1 -> 5 -> 10 -> 25 workers and aborts
  immediately if error rate exceeds 5%.
"""
from __future__ import annotations

import json
import math
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "http://127.0.0.1:8000"
ENDPOINTS = [
    ("health", "/health"),
    ("ready", "/ready"),
    ("public_ngos", "/api/v1/public/ngos"),
    ("public_facets", "/api/v1/public/ngos/facets"),
    ("public_analytics", "/api/v1/public/analytics"),
    ("public_cwai_profile", "/api/v1/public/ngos/11111111-1111-1111-1111-111111111111"),
    ("openapi", "/api/v1/openapi.json"),
]
OUT_PATH = Path(__file__).resolve().parents[1] / "docs" / "evidence" / "step12" / "perf_load_results.json"


def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(math.ceil((p / 100.0) * len(s))) - 1))
    return round(s[idx], 2)


def _fetch(client: httpx.Client, path: str) -> tuple[int, float]:
    t0 = time.perf_counter()
    try:
        resp = client.get(f"{BASE_URL}{path}", timeout=10.0)
        return resp.status_code, (time.perf_counter() - t0) * 1000.0
    except Exception:
        return 0, (time.perf_counter() - t0) * 1000.0


def main() -> int:
    assert BASE_URL.startswith("http://127.0.0.1"), "Refusing non-loopback target"
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    # 1. Cold vs Warm single-endpoint baseline
    baseline: list[dict[str, Any]] = []
    with httpx.Client() as client:
        for name, path in ENDPOINTS:
            code_cold, ms_cold = _fetch(client, path)
            warm_ms: list[float] = []
            errors = 0 if 200 <= code_cold < 400 else 1
            for _ in range(10):
                c, ms = _fetch(client, path)
                warm_ms.append(ms)
                if not (200 <= c < 400):
                    errors += 1
            baseline.append(
                {
                    "endpoint": name,
                    "path": path,
                    "cold_status": code_cold,
                    "cold_ms": round(ms_cold, 2),
                    "warm_avg_ms": round(statistics.mean(warm_ms), 2),
                    "warm_p50_ms": _pct(warm_ms, 50),
                    "warm_p95_ms": _pct(warm_ms, 95),
                    "warm_p99_ms": _pct(warm_ms, 99),
                    "error_pct": round((errors / 11.0) * 100.0, 2),
                }
            )

    # 2. Controlled concurrency ramp: 1 -> 5 -> 10 -> 25 workers (read-only /health & /api/v1/public/ngos)
    load_levels: list[dict[str, Any]] = []
    max_safe_concurrency = 0
    for workers in (1, 5, 10, 25):
        total_reqs = workers * 8
        latencies: list[float] = []
        errors = 0
        t_start = time.perf_counter()

        def _worker_task(i: int) -> tuple[int, float]:
            path = "/api/v1/public/ngos" if (i % 2 == 0) else "/health"
            with httpx.Client() as c:
                return _fetch(c, path)

        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_worker_task, idx) for idx in range(total_reqs)]
            for f in as_completed(futs):
                code, ms = f.result()
                latencies.append(ms)
                if not (200 <= code < 400):
                    errors += 1

        elapsed_s = max(0.001, time.perf_counter() - t_start)
        err_pct = round((errors / total_reqs) * 100.0, 2)
        load_levels.append(
            {
                "concurrency": workers,
                "total_requests": total_reqs,
                "duration_s": round(elapsed_s, 3),
                "rps": round(total_reqs / elapsed_s, 2),
                "avg_ms": round(statistics.mean(latencies), 2),
                "p50_ms": _pct(latencies, 50),
                "p95_ms": _pct(latencies, 95),
                "p99_ms": _pct(latencies, 99),
                "error_pct": err_pct,
            }
        )
        if err_pct <= 5.0:
            max_safe_concurrency = workers
        else:
            break

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "target": BASE_URL,
        "baseline": baseline,
        "load_levels": load_levels,
        "max_tested_safe_concurrency": max_safe_concurrency,
        "notes": "Read-only local loopback benchmark only; do not extrapolate directly to production capacity.",
    }
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT_PATH), "max_safe_concurrency": max_safe_concurrency, "load_levels": load_levels}, indent=2))
    if max_safe_concurrency == 0 or any(b["cold_status"] == 0 for b in baseline):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
