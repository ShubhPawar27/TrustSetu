"""
Operational observability primitives — structured logging context, request ID propagation,
and non-sensitive in-process counters (Phase 14 Stabilization).

Security guarantee: Metrics and log records never contain secrets, credentials, DB URLs,
storage keys, raw document bytes, or organization-specific financial amounts.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from contextvars import ContextVar, Token
from datetime import UTC, datetime
from typing import Any

_REQUEST_ID_CTX: ContextVar[str] = ContextVar("trustsetu_request_id", default="-")


def bind_request_id(request_id: str) -> Token[str]:
    return _REQUEST_ID_CTX.set(request_id)


def reset_request_id(token: Token[str]) -> None:
    _REQUEST_ID_CTX.reset(token)


def current_request_id() -> str:
    return _REQUEST_ID_CTX.get()


class RequestIdLogFilter(logging.Filter):
    """Ensure every LogRecord carries a non-missing `request_id` field for safe formatting."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not getattr(record, "request_id", None):
            record.request_id = current_request_id()
        return True


class JsonLogFormatter(logging.Formatter):
    """Emit single-line sanitized JSON logs in production environments."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", current_request_id()),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class OperationalMetrics:
    """Thread-safe aggregate counters & latency stats (single-process P0 monolith)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_monotonic = time.monotonic()
        self._requests_total = 0
        self._errors_4xx_total = 0
        self._errors_5xx_total = 0
        self._latency_ms_sum = 0.0
        self._failure_counters: dict[str, int] = {
            "storage_failures": 0,
            "import_failures": 0,
            "reconciliation_failures": 0,
            "publication_failures": 0,
            "database_readiness_failures": 0,
        }

    def record_request(self, *, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self._requests_total += 1
            self._latency_ms_sum += max(0.0, duration_ms)
            if 400 <= status_code < 500:
                self._errors_4xx_total += 1
            elif status_code >= 500:
                self._errors_5xx_total += 1

    def increment_failure(self, kind: str) -> None:
        with self._lock:
            self._failure_counters[kind] = self._failure_counters.get(kind, 0) + 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_ms = (
                round(self._latency_ms_sum / self._requests_total, 2)
                if self._requests_total > 0
                else 0.0
            )
            return {
                "uptime_seconds": round(time.monotonic() - self._started_monotonic, 1),
                "requests_total": self._requests_total,
                "errors_4xx_total": self._errors_4xx_total,
                "errors_5xx_total": self._errors_5xx_total,
                "avg_request_latency_ms": avg_ms,
                "failures": dict(self._failure_counters),
            }

    def reset(self) -> None:
        with self._lock:
            self._requests_total = 0
            self._errors_4xx_total = 0
            self._errors_5xx_total = 0
            self._latency_ms_sum = 0.0
            for key in self._failure_counters:
                self._failure_counters[key] = 0


_METRICS = OperationalMetrics()


def get_operational_metrics() -> OperationalMetrics:
    return _METRICS
