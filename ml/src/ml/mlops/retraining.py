"""
ml/mlops/retraining.py — Controlled, Reproducible Retraining Pipeline (Phase 15.6).

Never auto-promotes models; registers candidate in EXPERIMENTAL state for human/gate review.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from ml.mlops.config import MlopsConfig
from ml.mlops.dataset_registry import DatasetRegistry
from ml.mlops.model_registry import ModelLifecycleState, ModelRegistry
from ml.mlops.security import MlopsSecurityError
from ml.mlops.tracking import ExperimentTrackerV2


class RetrainingPipeline:
    """Executes verified, seeded retraining and registers an EXPERIMENTAL candidate."""

    def __init__(
        self,
        *,
        dataset_registry: DatasetRegistry,
        tracker: ExperimentTrackerV2,
        model_registry: ModelRegistry,
        config: MlopsConfig | None = None,
    ) -> None:
        self.dataset_registry = dataset_registry
        self.tracker = tracker
        self.model_registry = model_registry
        self.config = config or MlopsConfig()

    def run_retraining(
        self,
        *,
        experiment_id: str,
        model_id: str,
        new_version: str,
        capability: str,
        dataset_id: str,
        dataset_version: str,
        feature_schema_version: str,
        preprocessing_version: str,
        threshold_version: str,
        hyperparameters: dict[str, Any],
        seed: int,
        train_fn: Callable[[dict[str, Any], int], tuple[dict[str, Any], list[Path]]],
        rollback_target: str,
        model_card_path: Path | None = None,
        actor: str = "retraining_pipeline",
        actor_role: str = "ML_ENGINEER",
    ) -> dict[str, Any]:
        verification = self.dataset_registry.verify_dataset(dataset_id, dataset_version)
        if not verification["valid"]:
            raise MlopsSecurityError(
                f"Dataset '{dataset_id}' v{dataset_version} failed verification: {verification}"
            )
        ds_entry = self.dataset_registry.get_dataset(dataset_id, dataset_version)

        run = self.tracker.start_run(
            experiment_id=experiment_id,
            capability=capability,
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            dataset_checksum=ds_entry["bundle_checksum"],
            feature_schema_version=feature_schema_version,
            hyperparameters=hyperparameters,
            seed=seed,
            actor_role=actor_role,
            is_synthetic_research_only=bool(ds_entry["is_synthetic"]),
        )
        t0 = time.perf_counter()
        metrics, artifact_files = train_fn(hyperparameters, seed)
        dur_ms = (time.perf_counter() - t0) * 1000.0

        finished = self.tracker.finish_run(
            run["run_id"],
            metrics=metrics,
            artifact_refs={f.name: str(f) for f in artifact_files},
            status="COMPLETED",
            duration_ms=dur_ms,
        )

        reg_entry = self.model_registry.register_model(
            model_id=model_id,
            version=new_version,
            capability=capability,
            framework=str(hyperparameters.get("framework", "scikit-learn")),
            artifact_files=artifact_files,
            training_run_id=finished["run_id"],
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            dataset_checksum=ds_entry["bundle_checksum"],
            feature_schema_version=feature_schema_version,
            preprocessing_version=preprocessing_version,
            threshold_version=threshold_version,
            metrics=metrics,
            rollback_target=rollback_target,
            model_card_path=model_card_path,
            is_synthetic_research_only=bool(ds_entry["is_synthetic"]),
            created_by=actor,
            actor_role=actor_role,
            initial_state=ModelLifecycleState.EXPERIMENTAL,
        )
        return {
            "run": finished,
            "model": reg_entry,
            "auto_promoted": False,
        }
