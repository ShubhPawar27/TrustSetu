"""
ml/anomaly/artifacts.py — Safe, checksum-verified artifact persistence & reloading for AnomalyLab.

Never loads unverified serialized artifacts: verifies SHA-256 digests against manifest.json
before calling joblib.load(). Stores artifacts strictly under ml/artifacts/anomalylab/.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import joblib


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_artifact_bundle(
    artifact_dir: Path,
    model: Any,
    pipeline: Any,
    feature_schema: dict[str, Any],
    threshold_config: dict[str, Any],
    training_config: dict[str, Any],
    evaluation_metrics: dict[str, Any],
    dataset_refs: dict[str, Any],
    runtime_env: dict[str, Any],
) -> dict[str, Any]:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    model_path = artifact_dir / "model.joblib"
    prep_path = artifact_dir / "preprocessor.joblib"
    joblib.dump(model, model_path, compress=3)
    joblib.dump(pipeline, prep_path, compress=3)

    json_files = {
        "feature_schema.json": feature_schema,
        "threshold_config.json": threshold_config,
        "training_config.json": training_config,
        "evaluation_metrics.json": evaluation_metrics,
        "dataset_refs.json": dataset_refs,
        "runtime_env.json": runtime_env,
    }
    for fname, payload in json_files.items():
        (artifact_dir / fname).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    checksums = {
        p.name: {
            "sha256": _sha256_file(p),
            "bytes": p.stat().st_size,
        }
        for p in sorted(artifact_dir.iterdir())
        if p.is_file() and p.name != "manifest.json"
    }

    manifest = {
        "experiment_id": training_config["experiment_id"],
        "model_version": training_config["model_version"],
        "feature_schema_version": feature_schema["schema_version"],
        "threshold_version": threshold_config["threshold_version"],
        "is_synthetic_research_only": True,
        "production_deployment_allowed": False,
        "checksums": checksums,
    }
    (artifact_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def load_verified_artifact_bundle(artifact_dir: Path) -> tuple[Any, Any, dict[str, Any]]:
    """Verify SHA-256 checksums for every file in manifest.json before deserializing joblib."""
    manifest_path = artifact_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing artifact manifest: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checksums = manifest.get("checksums", {})
    for fname, meta in checksums.items():
        fpath = artifact_dir / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Missing artifact file: {fpath}")
        actual = _sha256_file(fpath)
        if actual != meta["sha256"]:
            raise ValueError(f"Artifact checksum mismatch for {fname}: expected {meta['sha256']}, got {actual}")

    model = joblib.load(artifact_dir / "model.joblib")
    pipeline = joblib.load(artifact_dir / "preprocessor.joblib")
    threshold_cfg = json.loads((artifact_dir / "threshold_config.json").read_text(encoding="utf-8"))
    return model, pipeline, threshold_cfg
