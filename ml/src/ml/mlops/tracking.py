"""
ml/mlops/tracking.py — Reproducible Experiment Tracking & Run Comparison (Phase 15.6).

Stores immutable-per-run JSON records and an append-only JSONL index.
Includes a local fallback spool if primary index writes fail temporarily.
"""
from __future__ import annotations

import functools
import json
import os
import platform
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ml.mlops.io_utils import atomic_write_text, lock_for
from ml.mlops.security import (
    MlopsSecurityError,
    authorize_mlops_action,
    redact_sensitive_fields,
    safe_join,
    sanitize_identifier,
)


@functools.lru_cache(maxsize=1)
def capture_runtime_environment() -> dict[str, Any]:
    git_commit = "unknown"
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            git_commit = res.stdout.strip()
    except Exception:
        pass

    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "git_commit": git_commit,
        "cpu_count": os.cpu_count() or 1,
    }


class ExperimentTrackerV2:
    """Reproducible experiment tracker with JSON runs, append-only index, and spool recovery."""

    def __init__(self, experiments_dir: Path) -> None:
        self.experiments_dir = experiments_dir
        self.runs_dir = self.experiments_dir / "runs"
        self.spool_dir = self.experiments_dir / "spool"
        self.index_path = self.experiments_dir / "index.jsonl"
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self.spool_dir.mkdir(parents=True, exist_ok=True)

    def start_run(
        self,
        *,
        experiment_id: str,
        capability: str,
        dataset_id: str,
        dataset_version: str,
        dataset_checksum: str,
        feature_schema_version: str,
        hyperparameters: dict[str, Any],
        seed: int,
        actor_role: str = "ML_ENGINEER",
        is_synthetic_research_only: bool = True,
        tags: dict[str, str] | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        authorize_mlops_action(actor_role, "log_experiment")
        exp_id = sanitize_identifier(experiment_id, "experiment_id")
        cap = sanitize_identifier(capability, "capability")
        rid = sanitize_identifier(run_id or f"{exp_id}_{uuid.uuid4().hex[:8]}", "run_id")

        run_file = safe_join(self.runs_dir, f"{rid}.json")
        if run_file.exists():
            raise MlopsSecurityError(f"Run '{rid}' already exists and cannot be overwritten.")

        record: dict[str, Any] = {
            "run_id": rid,
            "experiment_id": exp_id,
            "capability": cap,
            "dataset_id": dataset_id,
            "dataset_version": dataset_version,
            "dataset_checksum": dataset_checksum,
            "feature_schema_version": feature_schema_version,
            "hyperparameters": redact_sensitive_fields(hyperparameters),
            "seed": int(seed),
            "runtime_env": capture_runtime_environment(),
            "metrics": {},
            "artifact_refs": {},
            "tags": redact_sensitive_fields(tags or {}),
            "status": "RUNNING",
            "is_synthetic_research_only": bool(is_synthetic_research_only),
            "production_deployment_allowed": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "duration_ms": None,
        }
        atomic_write_text(run_file, json.dumps(record, indent=2, default=str))
        return record

    def finish_run(
        self,
        run_id: str,
        *,
        metrics: dict[str, Any],
        artifact_refs: dict[str, str] | None = None,
        status: str = "COMPLETED",
        duration_ms: float | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        rid = sanitize_identifier(run_id, "run_id")
        run_file = safe_join(self.runs_dir, f"{rid}.json")
        if not run_file.exists():
            raise FileNotFoundError(f"Experiment run not found: {rid}")

        record = json.loads(run_file.read_text(encoding="utf-8"))
        record["metrics"] = redact_sensitive_fields(metrics)
        record["artifact_refs"] = redact_sensitive_fields(artifact_refs or {})
        record["status"] = status
        record["completed_at"] = datetime.now(timezone.utc).isoformat()
        record["duration_ms"] = round(float(duration_ms), 3) if duration_ms is not None else None
        if notes:
            record["notes"] = notes

        atomic_write_text(run_file, json.dumps(record, indent=2, default=str))
        self._append_index_safe(record)
        return record

    def _append_index_safe(self, record: dict[str, Any]) -> None:
        summary = {
            "run_id": record["run_id"],
            "experiment_id": record["experiment_id"],
            "capability": record["capability"],
            "dataset_id": record["dataset_id"],
            "dataset_version": record["dataset_version"],
            "status": record["status"],
            "metrics": record["metrics"],
            "completed_at": record["completed_at"],
        }
        line = json.dumps(summary, default=str) + "\n"
        try:
            with lock_for(self.index_path):
                with self.index_path.open("a", encoding="utf-8") as fh:
                    fh.write(line)
                    fh.flush()
                    os.fsync(fh.fileno())
        except OSError:
            spool_file = self.spool_dir / f"{record['run_id']}.jsonl"
            atomic_write_text(spool_file, line)

    def flush_spool(self) -> int:
        flushed = 0
        for sp in sorted(self.spool_dir.glob("*.jsonl")):
            content = sp.read_text(encoding="utf-8")
            with self.index_path.open("a", encoding="utf-8") as fh:
                fh.write(content)
            sp.unlink()
            flushed += 1
        return flushed

    def get_run(self, run_id: str) -> dict[str, Any]:
        rid = sanitize_identifier(run_id, "run_id")
        run_file = safe_join(self.runs_dir, f"{rid}.json")
        if not run_file.exists():
            raise FileNotFoundError(f"Experiment run not found: {rid}")
        return dict(json.loads(run_file.read_text(encoding="utf-8")))

    def list_runs(
        self,
        *,
        capability: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for p in sorted(self.runs_dir.glob("*.json")):
            rec = json.loads(p.read_text(encoding="utf-8"))
            if capability and rec.get("capability") != capability:
                continue
            if status and rec.get("status") != status:
                continue
            results.append(rec)
        return results

    def compare_runs(self, run_id_a: str, run_id_b: str) -> dict[str, Any]:
        a = self.get_run(run_id_a)
        b = self.get_run(run_id_b)
        metrics_a = a.get("metrics", {})
        metrics_b = b.get("metrics", {})
        all_keys = sorted(set(metrics_a.keys()) | set(metrics_b.keys()))
        diffs: dict[str, Any] = {}
        for k in all_keys:
            va = metrics_a.get(k)
            vb = metrics_b.get(k)
            delta = None
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                delta = round(float(vb) - float(va), 6)
            diffs[k] = {"run_a": va, "run_b": vb, "delta_b_minus_a": delta}
        return {
            "run_a": run_id_a,
            "run_b": run_id_b,
            "same_dataset_checksum": a.get("dataset_checksum") == b.get("dataset_checksum"),
            "same_feature_schema": a.get("feature_schema_version") == b.get("feature_schema_version"),
            "metric_comparison": diffs,
        }
