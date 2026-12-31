"""
ml/mlops/config.py — Configuration and release policy loader for TrustSetu360 MLOps.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG_PATH = REPO_ROOT / "ml" / "configs" / "mlops" / "default.yaml"
DEFAULT_POLICIES_DIR = REPO_ROOT / "ml" / "configs" / "release_policies"

# docs/DECISIONS.md records these as pending. Configuration cannot approve them.
PENDING_GOVERNANCE_DECISIONS = ("D-17", "D-18", "D-19", "D-20", "D-21", "D-22")


@dataclass(frozen=True)
class MlopsConfig:
    mlops_version: str = "15.6.0"
    environment: str = "development"
    allow_real_ngo_data: bool = False
    auto_retrain_enabled: bool = False
    auto_promote_enabled: bool = False
    pending_decisions: tuple[str, ...] = PENDING_GOVERNANCE_DECISIONS
    production_rollout_enabled: bool = False
    require_human_signoff_for_promotion: bool = True
    storage_backend: str = "local_private"
    local_store_root: Path = REPO_ROOT / "ml" / "artifact_store"
    minio_bucket: str = "ml-artifacts-private"
    minio_prefix: str = "models"
    allowed_extensions: tuple[str, ...] = (".onnx", ".json", ".parquet", ".csv", ".txt", ".md", ".joblib")
    forbidden_extensions: tuple[str, ...] = (".pkl", ".pickle", ".pt", ".pth", ".bin", ".ckpt")
    registry_dir: Path = REPO_ROOT / "ml" / "registry"
    experiments_dir: Path = REPO_ROOT / "ml" / "experiments"
    monitoring_dir: Path = REPO_ROOT / "ml" / "monitoring"
    backups_dir: Path = REPO_ROOT / "ml" / "backups"
    ai_provider: str = "disabled"
    max_payload_bytes: int = 1048576
    inference_timeout_ms: int = 2000
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_cooldown_seconds: int = 60
    psi_warning_threshold: float = 0.15
    psi_critical_threshold: float = 0.25
    ks_pvalue_threshold: float = 0.01
    fallback_rate_warning: float = 0.15
    latency_p95_warning_ms: float = 500.0
    experiment_runs_days: int = 365
    monitoring_alerts_days: int = 90
    transient_predictions_days: int = 30
    preserve_active_and_audit: bool = True
    extra: dict[str, Any] = field(default_factory=dict)


def load_mlops_config(config_path: Path | None = None, base_dir: Path | None = None) -> MlopsConfig:
    path = config_path or DEFAULT_CONFIG_PATH
    raw: dict[str, Any] = {}
    if path.exists():
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    root = base_dir or REPO_ROOT
    gov = raw.get("governance", {})
    stor = raw.get("storage", {})
    reg = raw.get("registry", {})
    serv = raw.get("serving", {})
    mon = raw.get("monitoring", {})
    ret = raw.get("retention", {})

    pending = tuple(dict.fromkeys(
        (*PENDING_GOVERNANCE_DECISIONS, *gov.get("pending_decisions", []))
    ))

    def _resolve(rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else root / p

    return MlopsConfig(
        mlops_version=str(raw.get("mlops_version", "15.6.0")),
        environment=os.environ.get("TRUSTSETU_ENV", str(raw.get("environment", "development"))),
        allow_real_ngo_data=bool(raw.get("allow_real_ngo_data", False)) and "D-17" not in pending,
        auto_retrain_enabled=bool(raw.get("auto_retrain_enabled", False)),
        auto_promote_enabled=bool(raw.get("auto_promote_enabled", False)),
        pending_decisions=pending,
        production_rollout_enabled=bool(gov.get("production_rollout_enabled", False)) and len(pending) == 0,
        require_human_signoff_for_promotion=bool(gov.get("require_human_signoff_for_promotion", True)),
        storage_backend=os.environ.get("MLOPS_STORAGE_BACKEND", str(stor.get("backend", "local_private"))),
        local_store_root=_resolve(os.environ.get("MLOPS_STORE_ROOT", str(stor.get("local_root", "ml/artifact_store")))),
        minio_bucket=str(stor.get("minio_bucket", "ml-artifacts-private")),
        minio_prefix=str(stor.get("minio_prefix", "models")),
        allowed_extensions=tuple(stor.get("allowed_extensions", [".onnx", ".json", ".parquet", ".csv", ".txt", ".md", ".joblib"])),
        forbidden_extensions=tuple(stor.get("forbidden_extensions", [".pkl", ".pickle", ".pt", ".pth", ".bin", ".ckpt"])),
        registry_dir=_resolve(str(reg.get("root_dir", "ml/registry"))),
        experiments_dir=_resolve(str(reg.get("experiments_dir", "ml/experiments"))),
        monitoring_dir=_resolve(str(reg.get("monitoring_dir", "ml/monitoring"))),
        backups_dir=_resolve(str(reg.get("backups_dir", "ml/backups"))),
        ai_provider=os.environ.get("AI_PROVIDER", str(serv.get("ai_provider", "disabled"))),
        max_payload_bytes=int(serv.get("max_payload_bytes", 1048576)),
        inference_timeout_ms=int(serv.get("inference_timeout_ms", 2000)),
        circuit_breaker_failure_threshold=int(serv.get("circuit_breaker_failure_threshold", 5)),
        circuit_breaker_cooldown_seconds=int(serv.get("circuit_breaker_cooldown_seconds", 60)),
        psi_warning_threshold=float(mon.get("psi_warning_threshold", 0.15)),
        psi_critical_threshold=float(mon.get("psi_critical_threshold", 0.25)),
        ks_pvalue_threshold=float(mon.get("ks_pvalue_threshold", 0.01)),
        fallback_rate_warning=float(mon.get("fallback_rate_warning", 0.15)),
        latency_p95_warning_ms=float(mon.get("latency_p95_warning_ms", 500.0)),
        experiment_runs_days=int(ret.get("experiment_runs_days", 365)),
        monitoring_alerts_days=int(ret.get("monitoring_alerts_days", 90)),
        transient_predictions_days=int(ret.get("transient_predictions_days", 30)),
        preserve_active_and_audit=bool(ret.get("preserve_active_and_audit", True)),
        extra=raw,
    )


def load_release_policy(capability: str, policies_dir: Path | None = None) -> dict[str, Any]:
    pdir = policies_dir or DEFAULT_POLICIES_DIR
    policy_path = pdir / f"{capability.lower()}.json"
    if not policy_path.exists():
        raise FileNotFoundError(f"Release policy not found for capability '{capability}': {policy_path}")
    return dict(json.loads(policy_path.read_text(encoding="utf-8")))
