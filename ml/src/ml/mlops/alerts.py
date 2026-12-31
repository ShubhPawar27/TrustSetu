"""
ml/mlops/alerts.py — Non-Sensitive Structured MLOps Alerting (Phase 15.6).
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ml.mlops.security import redact_sensitive_fields


class AlertManager:
    """Emits deduplicated, non-sensitive MLOps alerts to JSONL."""

    def __init__(self, monitoring_dir: Path, cooldown_seconds: int = 300) -> None:
        self.monitoring_dir = monitoring_dir
        self.monitoring_dir.mkdir(parents=True, exist_ok=True)
        self.alerts_path = self.monitoring_dir / "alerts.jsonl"
        self.cooldown_seconds = cooldown_seconds
        self._last_sent: dict[str, float] = {}

    def emit_alert(
        self,
        *,
        capability: str,
        severity: str,  # "INFO" | "WARNING" | "CRITICAL"
        alert_type: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        dedup_key = f"{capability}:{severity}:{alert_type}"
        now_mono = time.monotonic()
        last = self._last_sent.get(dedup_key)
        if last is not None and (now_mono - last) < self.cooldown_seconds:
            return None

        self._last_sent[dedup_key] = now_mono
        alert = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "capability": capability,
            "severity": severity.upper(),
            "alert_type": alert_type,
            "message": message,
            "details": redact_sensitive_fields(details or {}),
            "auto_retrain_enabled": False,
            "auto_promote_enabled": False,
        }
        with self.alerts_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(alert) + "\n")
        return alert

    def list_alerts(self, capability: str | None = None) -> list[dict[str, Any]]:
        if not self.alerts_path.exists():
            return []
        items: list[dict[str, Any]] = []
        for line in self.alerts_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if capability and row.get("capability") != capability:
                continue
            items.append(row)
        return items
