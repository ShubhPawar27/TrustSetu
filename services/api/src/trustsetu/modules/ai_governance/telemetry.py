"""
Operational AI telemetry & bounded-cardinality Prometheus metrics (Steps 17, 30).

Security guarantee: Metric labels are strictly bounded to ('capability', 'model_version', 'status', 'reason').
NEVER emit org_id, user_id, document_id, financial amounts, or user questions as metric labels.
"""
from __future__ import annotations

import threading
from typing import Any

try:
    from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest
    _HAS_PROMETHEUS = True
except ImportError:  # pragma: no cover - optional fallback if package omitted
    _HAS_PROMETHEUS = False


class AiOperationalTelemetry:
    """Thread-safe AI metrics collector with optional Prometheus exposition."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counts: dict[str, int] = {}
        self._fallbacks: dict[str, int] = {}
        self._abstentions: dict[str, int] = {}
        self._validation_failures: dict[str, int] = {}
        self._checksum_failures: dict[str, int] = {}
        self._latencies: dict[str, list[float]] = {}
        self._prom_registry: Any = None

        if _HAS_PROMETHEUS:
            self._prom_registry = CollectorRegistry()
            self._prom_requests = Counter(
                "trustsetu_ai_requests_total",
                "Total AI requests by capability, version, and status",
                labelnames=("capability", "model_version", "status"),
                registry=self._prom_registry,
            )
            self._prom_fallbacks = Counter(
                "trustsetu_ai_fallbacks_total",
                "Total AI deterministic fallbacks by capability, version, and reason",
                labelnames=("capability", "model_version", "reason"),
                registry=self._prom_registry,
            )
            self._prom_latency = Histogram(
                "trustsetu_ai_inference_latency_ms",
                "AI operation latency in milliseconds",
                labelnames=("capability", "model_version"),
                buckets=(5.0, 15.0, 50.0, 100.0, 250.0, 500.0, 1000.0, 2500.0, 5000.0),
                registry=self._prom_registry,
            )
            self._prom_checksum_failures = Counter(
                "trustsetu_ai_checksum_failures_total",
                "Total artifact integrity failures",
                labelnames=("capability",),
                registry=self._prom_registry,
            )

    def record_execution(
        self,
        *,
        capability: str,
        model_version: str,
        status: str,
        latency_ms: float,
        fallback_reason: str | None = None,
        abstained: bool = False,
        validation_failed: bool = False,
    ) -> None:
        cap = str(capability).lower()[:32]
        ver = str(model_version)[:32]
        st = str(status).lower()[:24]
        dur = max(0.0, float(latency_ms))

        with self._lock:
            key = f"{cap}:{st}"
            self._counts[key] = self._counts.get(key, 0) + 1
            buf = self._latencies.setdefault(cap, [])
            buf.append(dur)
            if len(buf) > 500:
                del buf[: len(buf) - 500]
            if fallback_reason:
                safe_reason = str(fallback_reason).split(":")[0][:32]
                fb_key = f"{cap}:{safe_reason}"
                self._fallbacks[fb_key] = self._fallbacks.get(fb_key, 0) + 1
            if abstained:
                self._abstentions[cap] = self._abstentions.get(cap, 0) + 1
            if validation_failed:
                self._validation_failures[cap] = self._validation_failures.get(cap, 0) + 1

        if _HAS_PROMETHEUS:
            self._prom_requests.labels(capability=cap, model_version=ver, status=st).inc()
            self._prom_latency.labels(capability=cap, model_version=ver).observe(dur)
            if fallback_reason:
                safe_reason = str(fallback_reason).split(":")[0][:32]
                self._prom_fallbacks.labels(capability=cap, model_version=ver, reason=safe_reason).inc()

    def record_checksum_failure(self, *, capability: str) -> None:
        cap = str(capability).lower()[:32]
        with self._lock:
            self._checksum_failures[cap] = self._checksum_failures.get(cap, 0) + 1
        if _HAS_PROMETHEUS:
            self._prom_checksum_failures.labels(capability=cap).inc()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            latency_summary: dict[str, dict[str, float]] = {}
            for cap, vals in self._latencies.items():
                if not vals:
                    continue
                s = sorted(vals)
                n = len(s)
                latency_summary[cap] = {
                    "count": float(n),
                    "p50_ms": round(s[n // 2], 2),
                    "p95_ms": round(s[min(n - 1, int(0.95 * (n - 1)))], 2),
                    "max_ms": round(s[-1], 2),
                }
            return {
                "prometheus_enabled": _HAS_PROMETHEUS,
                "request_counts": dict(self._counts),
                "fallback_counts": dict(self._fallbacks),
                "abstention_counts": dict(self._abstentions),
                "validation_failure_counts": dict(self._validation_failures),
                "checksum_failure_counts": dict(self._checksum_failures),
                "latency_summary_ms": latency_summary,
            }

    def export_prometheus_text(self) -> str:
        if not _HAS_PROMETHEUS or self._prom_registry is None:
            return "# prometheus_client not installed\n"
        raw: bytes = generate_latest(self._prom_registry)
        return raw.decode("utf-8")

    def reset(self) -> None:
        with self._lock:
            self._counts.clear()
            self._fallbacks.clear()
            self._abstentions.clear()
            self._validation_failures.clear()
            self._checksum_failures.clear()
            self._latencies.clear()


_TELEMETRY = AiOperationalTelemetry()


def get_ai_telemetry() -> AiOperationalTelemetry:
    return _TELEMETRY
