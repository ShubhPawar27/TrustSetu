"""
ml/mlops/backup_restore.py — MLOps Backup & Isolated Restore Verification (Phase 15.6).

Creates SHA-256-verified backup bundles of:
- Model Registry + append-only lifecycle audit log
- Dataset Registry
- Experiment Tracker runs & index
- Private Artifact Store binaries
And supports isolated restore + full checksum verification.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ml.mlops.config import MlopsConfig
from ml.mlops.security import authorize_mlops_action


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class BackupRestoreManager:
    """Creates and verifies MLOps registry + artifact backups."""

    def __init__(self, config: MlopsConfig | None = None) -> None:
        self.config = config or MlopsConfig()

    def create_backup(
        self,
        *,
        backup_name: str,
        actor_role: str = "ML_ENGINEER",
        backups_root: Path | None = None,
    ) -> dict[str, Any]:
        authorize_mlops_action(actor_role, "create_backup")
        b_root = (backups_root or self.config.backups_dir).resolve()
        dest_dir = b_root / backup_name
        if dest_dir.exists():
            shutil.rmtree(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)

        sources = {
            "registry": self.config.registry_dir,
            "experiments": self.config.experiments_dir,
            "artifact_store": self.config.local_store_root,
            "monitoring": self.config.monitoring_dir,
        }
        manifest_files: list[dict[str, Any]] = []
        for label, src in sources.items():
            if not src.exists():
                continue
            target_sub = dest_dir / label
            shutil.copytree(src, target_sub, dirs_exist_ok=True)
            for f in sorted(target_sub.rglob("*")):
                if f.is_file():
                    rel = f.relative_to(dest_dir).as_posix()
                    manifest_files.append(
                        {
                            "relative_path": rel,
                            "sha256": _sha256_file(f),
                            "bytes": f.stat().st_size,
                        }
                    )

        manifest = {
            "backup_name": backup_name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "file_count": len(manifest_files),
            "files": manifest_files,
        }
        (dest_dir / "backup_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return {"backup_dir": str(dest_dir), **manifest}

    def restore_backup(
        self,
        *,
        backup_dir: Path,
        restore_root: Path,
        actor_role: str = "RELEASE_APPROVER",
    ) -> dict[str, Any]:
        authorize_mlops_action(actor_role, "restore_backup")
        manifest_path = backup_dir / "backup_manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"Backup manifest missing: {manifest_path}")

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mismatched: list[str] = []
        missing: list[str] = []
        verified = 0

        for item in manifest["files"]:
            src_file = backup_dir / item["relative_path"]
            if not src_file.exists():
                missing.append(item["relative_path"])
                continue
            if _sha256_file(src_file) != item["sha256"]:
                mismatched.append(item["relative_path"])
                continue
            verified += 1

        if missing or mismatched:
            raise RuntimeError(f"Backup integrity check failed: missing={missing}, mismatched={mismatched}")

        restore_root.mkdir(parents=True, exist_ok=True)
        for sub in ("registry", "experiments", "artifact_store", "monitoring"):
            src_sub = backup_dir / sub
            if src_sub.exists():
                shutil.copytree(src_sub, restore_root / sub, dirs_exist_ok=True)

        return {
            "restored_to": str(restore_root),
            "verified_files": verified,
            "total_files": len(manifest["files"]),
            "integrity_ok": True,
        }
