"""
ml/mlops/retention.py — MLOps Retention & Archival Policy Enforcement (Phase 15.6).

Preserves active/production-approved model artifacts and append-only audit logs.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ml.mlops.config import MlopsConfig


class RetentionManager:
    """Prunes expired transient files while protecting audit trails and active artifacts."""

    def __init__(self, config: MlopsConfig | None = None) -> None:
        self.config = config or MlopsConfig()

    def prune_transient_dir(self, target_dir: Path, max_age_days: int, *, dry_run: bool = True) -> dict[str, Any]:
        if not target_dir.exists():
            return {"scanned": 0, "pruned": 0, "dry_run": dry_run}
        cutoff = time.time() - (max_age_days * 86400)
        scanned = 0
        pruned = 0
        for p in target_dir.rglob("*"):
            if not p.is_file():
                continue
            scanned += 1
            if p.name in ("lifecycle_events.jsonl", "registry.json", "index.json", "index.jsonl"):
                continue
            if p.stat().st_mtime < cutoff:
                pruned += 1
                if not dry_run:
                    p.unlink()
        return {"scanned": scanned, "pruned": pruned, "dry_run": dry_run}
