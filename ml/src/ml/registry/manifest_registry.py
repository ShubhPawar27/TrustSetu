"""
ml/registry/manifest_registry.py — Versioned artifact/dataset manifest registry stub

Per MLOPS.md §3-4: A JSON manifest registry with SHA-256 verification and
rollback target tracking is sufficient; no standalone registry server is needed.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ManifestRegistry:
    """Register and verify versioned dataset/model manifests."""

    def __init__(self, registry_dir: Path) -> None:
        self.registry_dir = registry_dir
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.registry_dir / "registry_index.json"

    def _load_index(self) -> dict[str, Any]:
        if self.index_path.exists():
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        return {"entries": []}

    def register(
        self,
        artifact_id: str,
        version: str,
        task: str,
        artifact_path: Path,
        preprocessing_version: str,
        approver: str = "PENDING_REVIEW",
        rollback_target: str = "disabled",
    ) -> dict[str, Any]:
        if not artifact_path.exists():
            raise FileNotFoundError(f"Artifact not found: {artifact_path}")
        checksum = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        entry = {
            "artifact_id": artifact_id,
            "version": version,
            "task": task,
            "artifact_path": str(artifact_path),
            "artifact_checksum": checksum,
            "preprocessing_version": preprocessing_version,
            "approver": approver,
            "rollback_target": rollback_target,
            "registered_at": datetime.now(timezone.utc).isoformat(),
        }
        idx = self._load_index()
        idx["entries"] = [
            e for e in idx["entries"]
            if not (e["artifact_id"] == artifact_id and e["version"] == version)
        ]
        idx["entries"].append(entry)
        self.index_path.write_text(json.dumps(idx, indent=2), encoding="utf-8")
        return entry

    def verify_entry(self, artifact_id: str, version: str) -> bool:
        idx = self._load_index()
        for e in idx["entries"]:
            if e["artifact_id"] == artifact_id and e["version"] == version:
                p = Path(e["artifact_path"])
                if not p.exists():
                    return False
                return hashlib.sha256(p.read_bytes()).hexdigest() == e["artifact_checksum"]
        return False
