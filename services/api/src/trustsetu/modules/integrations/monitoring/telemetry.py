"""
Bounded-Cardinality Operational Telemetry & Prometheus Metrics for Phase 16 Integrations.

Security invariant: Never include NGO IDs, URLs, API keys, or amounts in Prometheus labels.
"""
from __future__ import annotations

import threading
from typing import Any


class IntegrationTelemetry:
    """Thread-safe in-process metrics for external integrations and notifications."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sync_total: dict[tuple[str, str, str], int] = {}
        self._latency_sum_ms: dict[str, float] = {}
        self._latency_count: dict[str, int] = {}
        self._notification_total: dict[tuple[str, str], int] = {}
        self._webhook_total: dict[tuple[str, str], int] = {}

    def record_sync(self, *, provider_key: str, operation: str, status: str, latency_ms: int | None) -> None:
        with self._lock:
            key = (provider_key[:32], operation[:32], status[:32])
            self._sync_total[key] = self._sync_total.get(key, 0) + 1
            if latency_ms is not None:
                pk = provider_key[:32]
                self._latency_sum_ms[pk] = self._latency_sum_ms.get(pk, 0.0) + max(0, latency_ms)
                self._latency_count[pk] = self._latency_count.get(pk, 0) + 1

    def record_notification(self, *, channel: str, status: str) -> None:
        with self._lock:
            key = (channel[:32], status[:32])
            self._notification_total[key] = self._notification_total.get(key, 0) + 1

    def record_webhook(self, *, provider_key: str, status: str) -> None:
        with self._lock:
            key = (provider_key[:32], status[:32])
            self._webhook_total[key] = self._webhook_total.get(key, 0) + 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_latency_ms = {
                pk: round(self._latency_sum_ms[pk] / self._latency_count[pk], 2)
                for pk in self._latency_count
                if self._latency_count[pk] > 0
            }
            return {
                "sync_counts": [
                    {"provider_key": k[0], "operation": k[1], "status": k[2], "count": v}
                    for k, v in sorted(self._sync_total.items())
                ],
                "avg_latency_ms_by_provider": avg_latency_ms,
                "notification_counts": [
                    {"channel": k[0], "status": k[1], "count": v}
                    for k, v in sorted(self._notification_total.items())
                ],
                "webhook_counts": [
                    {"provider_key": k[0], "status": k[1], "count": v}
                    for k, v in sorted(self._webhook_total.items())
                ],
            }

    def render_prometheus_text(self) -> str:
        lines = [
            "# HELP trustsetu_integration_sync_total Count of external integration sync attempts by bounded outcome",
            "# TYPE trustsetu_integration_sync_total counter",
        ]
        with self._lock:
            for (pk, op_name, status), count in sorted(self._sync_total.items()):
                lines.append(
                    f'trustsetu_integration_sync_total{{provider="{pk}",operation="{op_name}",status="{status}"}} {count}'
                )
            lines.append("# HELP trustsetu_integration_latency_ms_avg Average latency in milliseconds per provider")
            lines.append("# TYPE trustsetu_integration_latency_ms_avg gauge")
            for pk, cnt in sorted(self._latency_count.items()):
                avg = round(self._latency_sum_ms[pk] / cnt, 2) if cnt > 0 else 0.0
                lines.append(f'trustsetu_integration_latency_ms_avg{{provider="{pk}"}} {avg}')
            lines.append("# HELP trustsetu_notification_outbox_total Notification outbox events by channel and status")
            lines.append("# TYPE trustsetu_notification_outbox_total counter")
            for (ch, st), count in sorted(self._notification_total.items()):
                lines.append(f'trustsetu_notification_outbox_total{{channel="{ch}",status="{st}"}} {count}')
        return "\n".join(lines) + "\n"


_TELEMETRY_SINGLETON = IntegrationTelemetry()


def get_integration_telemetry() -> IntegrationTelemetry:
    return _TELEMETRY_SINGLETON
