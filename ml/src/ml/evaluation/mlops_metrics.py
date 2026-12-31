"""
ml/evaluation/mlops_metrics.py — MLOps reproducibility, latency & integrity metrics

Per MLOPS.md:
- Verify deterministic reproducibility across identical seeds/inputs
- Measure CPU execution latency percentiles (p50, p95, max)
- Verify dataset/artifact SHA-256 checksums
- Track RSS memory usage without external MLOps platform
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Callable, Any


def measure_latency(fn: Callable[[], Any], repeats: int = 5) -> dict[str, float]:
    """Measure CPU execution latency (ms) across `repeats` invocations."""
    timings_ms: list[float] = []
    for _ in range(max(1, repeats)):
        t0 = time.perf_counter()
        fn()
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
    sorted_t = sorted(timings_ms)
    n = len(sorted_t)
    p50 = sorted_t[n // 2]
    p95_idx = min(n - 1, int(0.95 * n))
    return {
        "repeats": float(n),
        "p50_ms": round(p50, 3),
        "p95_ms": round(sorted_t[p95_idx], 3),
        "max_ms": round(sorted_t[-1], 3),
        "min_ms": round(sorted_t[0], 3),
    }


def check_reproducibility(fn: Callable[[], Any]) -> dict[str, Any]:
    """Run fn twice and verify identical serialized SHA-256 outputs."""
    out1 = json.dumps(fn(), sort_keys=True, default=str).encode("utf-8")
    out2 = json.dumps(fn(), sort_keys=True, default=str).encode("utf-8")
    h1 = hashlib.sha256(out1).hexdigest()
    h2 = hashlib.sha256(out2).hexdigest()
    return {
        "is_reproducible": h1 == h2,
        "hash_run_1": h1,
        "hash_run_2": h2,
        "metric_version": "15.1.0",
    }


def verify_artifact_checksums(entries: list[dict]) -> dict[str, Any]:
    """Verify SHA-256 checksums of a list of {path, sha256} entries."""
    verified = 0
    mismatched: list[str] = []
    missing: list[str] = []
    for entry in entries:
        p = Path(entry.get("path", ""))
        expected = entry.get("sha256", "")
        if not p.exists():
            missing.append(str(p))
            continue
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        if actual != expected:
            mismatched.append(str(p))
        else:
            verified += 1
    return {
        "total": len(entries),
        "verified": verified,
        "mismatched": mismatched,
        "missing": missing,
        "all_valid": len(mismatched) == 0 and len(missing) == 0,
    }


def get_process_memory_mb() -> float | None:
    """Return current process memory usage in MB if available via psutil/stdlib."""
    try:
        import psutil
        return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)
    except Exception:
        return None
