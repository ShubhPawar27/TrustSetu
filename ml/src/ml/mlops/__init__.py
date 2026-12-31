"""
ml/mlops — TrustSetu360 × JANVISHWAS Phase 15.6/15.7 MLOps Infrastructure Package.
Uses lazy module attribute resolution so lightweight consumers (e.g. artifact_store)
do not eagerly pull scientific/monitoring dependencies unless requested.
"""
from __future__ import annotations

import importlib
from typing import Any

_EXPORT_MAP: dict[str, tuple[str, str]] = {
    "AlertManager": ("ml.mlops.alerts", "AlertManager"),
    "ArtifactIntegrityError": ("ml.mlops.artifact_store", "ArtifactIntegrityError"),
    "ArtifactStorageUnavailableError": ("ml.mlops.artifact_store", "ArtifactStorageUnavailableError"),
    "BackupRestoreManager": ("ml.mlops.backup_restore", "BackupRestoreManager"),
    "CircuitBreaker": ("ml.mlops.serving", "CircuitBreaker"),
    "ControlledModelServer": ("ml.mlops.serving", "ControlledModelServer"),
    "DatasetRegistry": ("ml.mlops.dataset_registry", "DatasetRegistry"),
    "DriftDetector": ("ml.mlops.drift", "DriftDetector"),
    "ExperimentTrackerV2": ("ml.mlops.tracking", "ExperimentTrackerV2"),
    "GateEvaluationResult": ("ml.mlops.evaluation_gates", "GateEvaluationResult"),
    "InvalidLifecycleTransitionError": ("ml.mlops.model_registry", "InvalidLifecycleTransitionError"),
    "LocalPrivateArtifactStore": ("ml.mlops.artifact_store", "LocalPrivateArtifactStore"),
    "MinIOArtifactStore": ("ml.mlops.artifact_store", "MinIOArtifactStore"),
    "MlopsConfig": ("ml.mlops.config", "MlopsConfig"),
    "MlopsMetricsCollector": ("ml.mlops.monitoring", "MlopsMetricsCollector"),
    "MlopsSecurityError": ("ml.mlops.security", "MlopsSecurityError"),
    "ModelLifecycleState": ("ml.mlops.model_registry", "ModelLifecycleState"),
    "ModelRegistry": ("ml.mlops.model_registry", "ModelRegistry"),
    "PromotionDeniedError": ("ml.mlops.promotion", "PromotionDeniedError"),
    "PromotionManager": ("ml.mlops.promotion", "PromotionManager"),
    "RetrainingPipeline": ("ml.mlops.retraining", "RetrainingPipeline"),
    "RetentionManager": ("ml.mlops.retention", "RetentionManager"),
    "RollbackError": ("ml.mlops.rollback", "RollbackError"),
    "RollbackManager": ("ml.mlops.rollback", "RollbackManager"),
    "ServingRejectedError": ("ml.mlops.serving", "ServingRejectedError"),
    "ServingResult": ("ml.mlops.serving", "ServingResult"),
    "authorize_mlops_action": ("ml.mlops.security", "authorize_mlops_action"),
    "check_performance_degradation": ("ml.mlops.degradation", "check_performance_degradation"),
    "compute_js_divergence": ("ml.mlops.drift", "compute_js_divergence"),
    "compute_psi": ("ml.mlops.drift", "compute_psi"),
    "evaluate_release_gates": ("ml.mlops.evaluation_gates", "evaluate_release_gates"),
    "generate_model_card": ("ml.mlops.model_cards", "generate_model_card"),
    "get_artifact_store": ("ml.mlops.artifact_store", "get_artifact_store"),
    "load_mlops_config": ("ml.mlops.config", "load_mlops_config"),
    "load_release_policy": ("ml.mlops.config", "load_release_policy"),
    "redact_sensitive_fields": ("ml.mlops.security", "redact_sensitive_fields"),
    "validate_model_card": ("ml.mlops.model_cards", "validate_model_card"),
    "validate_safe_artifact_format": ("ml.mlops.security", "validate_safe_artifact_format"),
    "validate_synthetic_only_dataset": ("ml.mlops.security", "validate_synthetic_only_dataset"),
}

__all__ = list(_EXPORT_MAP.keys())


def __getattr__(name: str) -> Any:
    if name in _EXPORT_MAP:
        mod_name, attr_name = _EXPORT_MAP[name]
        mod = importlib.import_module(mod_name)
        return getattr(mod, attr_name)
    raise AttributeError(f"module 'ml.mlops' has no attribute {name!r}")
