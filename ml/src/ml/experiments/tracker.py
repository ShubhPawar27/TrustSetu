"""
ml/experiments/tracker.py — Lightweight local experiment manifest stub

Records experiment metadata (seed, dataset manifest hash, feature schema version,
latency/metrics) to local JSON files. Per MLOPS.md, no MLflow server is introduced.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ExperimentTracker:
    """Write lightweight JSON experiment run manifests."""

    def __init__(self, experiments_dir: Path) -> None:
        self.experiments_dir = experiments_dir
        self.experiments_dir.mkdir(parents=True, exist_ok=True)

    def record_run(
        self,
        experiment_id: str,
        capability: str,
        dataset_version: str,
        dataset_hash: str,
        feature_schema_version: str,
        seed: int,
        metrics: dict[str, Any],
        notes: str = "",
    ) -> Path:
        payload = {
            "experiment_id": experiment_id,
            "capability": capability,
            "dataset_version": dataset_version,
            "dataset_hash": dataset_hash,
            "feature_schema_version": feature_schema_version,
            "seed": seed,
            "metrics": metrics,
            "notes": notes,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "status": "offline_research_only",
        }
        out_path = self.experiments_dir / f"{experiment_id}.json"
        out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        return out_path
