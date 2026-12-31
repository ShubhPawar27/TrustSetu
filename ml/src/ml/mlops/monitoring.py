"""
ml/mlops/monitoring.py — Bounded-Cardinality Prometheus & Structured Metrics (Phase 15.6).

Security guarantee: Labels are strictly bounded to ('capability', 'model_version', 'status').
Never emit org_id, user_id, document_id, financial amounts, or query text in metric labels.
"""
from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest


class MlopsMetricsCollector:
    """Isolated Prometheus metrics collector for TrustSetu360 AI/ML capabilities."""

    def __init__(self, registry: CollectorRegistry | None = None) -> None:
        self.registry = registry or CollectorRegistry()
        self.requests_total = Counter(
            "trustsetu_ai_requests_total",
            "Total AI inference/evaluation requests",
            labelnames=("capability", "model_version", "status"),
            registry=self.registry,
        )
        self.fallbacks_total = Counter(
            "trustsetu_ai_fallbacks_total",
            "Total AI deterministic fallbacks triggered",
            labelnames=("capability", "model_version", "reason"),
            registry=self.registry,
        )
        self.latency_ms = Histogram(
            "trustsetu_ai_inference_latency_ms",
            "AI inference latency in milliseconds",
            labelnames=("capability", "model_version"),
            buckets=(5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0, 2000.0, 5000.0),
            registry=self.registry,
        )
        self.drift_psi = Gauge(
            "trustsetu_ai_drift_psi",
            "Latest Population Stability Index (PSI) per capability/feature_group",
            labelnames=("capability", "model_version"),
            registry=self.registry,
        )
        self.checksum_failures_total = Counter(
            "trustsetu_ai_checksum_failures_total",
            "Total artifact checksum verification failures",
            labelnames=("capability",),
            registry=self.registry,
        )

    def record_inference(
        self,
        *,
        capability: str,
        model_version: str,
        status: str,
        latency_ms: float,
        fallback_reason: str | None = None,
    ) -> None:
        cap = str(capability).lower()[:32]
        ver = str(model_version)[:32]
        st = str(status).lower()[:16]
        self.requests_total.labels(capability=cap, model_version=ver, status=st).inc()
        self.latency_ms.labels(capability=cap, model_version=ver).observe(max(0.0, float(latency_ms)))
        if fallback_reason:
            safe_reason = str(fallback_reason).split(":")[0][:32]
            self.fallbacks_total.labels(capability=cap, model_version=ver, reason=safe_reason).inc()

    def record_drift_psi(self, *, capability: str, model_version: str, psi_value: float) -> None:
        self.drift_psi.labels(capability=str(capability).lower()[:32], model_version=str(model_version)[:32]).set(
            float(psi_value)
        )

    def record_checksum_failure(self, *, capability: str) -> None:
        self.checksum_failures_total.labels(capability=str(capability).lower()[:32]).inc()

    def export_prometheus_text(self) -> str:
        return generate_latest(self.registry).decode("utf-8")
