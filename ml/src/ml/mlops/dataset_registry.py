"""
ml/mlops/dataset_registry.py — Dataset Registry, Lineage, and Checksum Verification (Phase 15.6).

Maintains immutable dataset version records with per-file SHA-256 checksums,
split provenance, schema versions, and synthetic-only enforcement.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ml.mlops.config import MlopsConfig
from ml.mlops.io_utils import atomic_write_text, lock_for
from ml.mlops.security import (
    MlopsSecurityError,
    authorize_mlops_action,
    sanitize_identifier,
    validate_synthetic_only_dataset,
)


def _sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


class DatasetRegistry:
    """Versioned dataset registry with SHA-256 verification and D-17 synthetic guard."""

    def __init__(self, registry_dir: Path, config: MlopsConfig | None = None) -> None:
        self.registry_dir = registry_dir
        self.datasets_dir = self.registry_dir / "datasets"
        self.datasets_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.datasets_dir / "index.json"
        self.config = config or MlopsConfig()

    def _load(self) -> dict[str, Any]:
        if self.index_path.exists():
            return dict(json.loads(self.index_path.read_text(encoding="utf-8")))
        return {"datasets": []}

    def _save(self, data: dict[str, Any]) -> None:
        atomic_write_text(self.index_path, json.dumps(data, indent=2))

    def register_dataset(
        self,
        *,
        dataset_id: str,
        version: str,
        capability: str,
        files: list[Path],
        schema_version: str,
        generator_seed: int | None = None,
        split_manifest_path: Path | None = None,
        is_synthetic: bool = True,
        contains_real_ngo_data: bool = False,
        contains_pii: bool = False,
        data_quality_passed: bool = True,
        license_name: str = "SYNTHETIC_INTERNAL_RESEARCH",
        actor_role: str = "ML_ENGINEER",
        row_counts: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        authorize_mlops_action(actor_role, "register_dataset")
        did = sanitize_identifier(dataset_id, "dataset_id")
        ver = sanitize_identifier(version, "version")
        cap = sanitize_identifier(capability, "capability")

        validate_synthetic_only_dataset(
            is_synthetic=is_synthetic,
            contains_real_ngo_data=contains_real_ngo_data,
            contains_pii=contains_pii,
            config=self.config,
        )

        if not files:
            raise ValueError("Dataset registration requires at least one file.")

        with lock_for(self.index_path):
            idx = self._load()
            for existing in idx["datasets"]:
                if existing["dataset_id"] == did and existing["version"] == ver:
                    raise MlopsSecurityError(
                        f"Dataset '{did}' version '{ver}' is already registered and immutable."
                    )

            file_entries: list[dict[str, Any]] = []
            bundle_hasher = hashlib.sha256()
            for f in files:
                if not f.exists():
                    raise FileNotFoundError(f"Dataset file not found: {f}")
                sha, byte_count = _sha256_file(f)
                bundle_hasher.update(f"{f.name}:{sha}".encode("utf-8"))
                file_entries.append(
                    {
                        "filename": f.name,
                        "path": str(f.resolve()),
                        "sha256": sha,
                        "bytes": byte_count,
                        "rows": (row_counts or {}).get(f.name),
                    }
                )

            split_sha = None
            if split_manifest_path is not None:
                if not split_manifest_path.exists():
                    raise FileNotFoundError(f"Split manifest not found: {split_manifest_path}")
                split_sha, _ = _sha256_file(split_manifest_path)

            entry = {
                "dataset_id": did,
                "version": ver,
                "capability": cap,
                "schema_version": schema_version,
                "generator_seed": generator_seed,
                "is_synthetic": is_synthetic,
                "contains_real_ngo_data": contains_real_ngo_data,
                "contains_pii": contains_pii,
                "data_quality_passed": bool(data_quality_passed),
                "license": license_name,
                "split_manifest_path": str(split_manifest_path.resolve()) if split_manifest_path else None,
                "split_manifest_sha256": split_sha,
                "files": file_entries,
                "bundle_checksum": bundle_hasher.hexdigest(),
                "registered_at": datetime.now(timezone.utc).isoformat(),
            }
            idx["datasets"].append(entry)
            self._save(idx)
            return entry

    def get_dataset(self, dataset_id: str, version: str) -> dict[str, Any]:
        idx = self._load()
        for d in idx["datasets"]:
            if d["dataset_id"] == dataset_id and d["version"] == version:
                return dict(d)
        raise FileNotFoundError(f"Dataset '{dataset_id}' version '{version}' not found.")

    def verify_dataset(self, dataset_id: str, version: str) -> dict[str, Any]:
        entry = self.get_dataset(dataset_id, version)
        mismatched: list[str] = []
        missing: list[str] = []
        verified = 0
        for f in entry["files"]:
            p = Path(f["path"])
            if not p.exists():
                missing.append(f["filename"])
                continue
            actual_sha, actual_bytes = _sha256_file(p)
            if actual_sha != f["sha256"] or actual_bytes != f["bytes"]:
                mismatched.append(f["filename"])
            else:
                verified += 1
        valid = len(mismatched) == 0 and len(missing) == 0 and entry.get("data_quality_passed", False)
        return {
            "dataset_id": dataset_id,
            "version": version,
            "bundle_checksum": entry["bundle_checksum"],
            "verified_files": verified,
            "total_files": len(entry["files"]),
            "missing": missing,
            "mismatched": mismatched,
            "data_quality_passed": entry.get("data_quality_passed", False),
            "valid": valid,
        }

    def list_datasets(self, capability: str | None = None) -> list[dict[str, Any]]:
        idx = self._load()
        items = idx["datasets"]
        if capability:
            items = [d for d in items if d.get("capability") == capability]
        return list(items)
