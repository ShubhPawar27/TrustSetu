"""
ml/scripts/mlops_cli.py — CLI for TrustSetu360 Phase 15.6 MLOps Operations.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import os

import click

from ml.mlops.artifact_store import LocalPrivateArtifactStore
from ml.mlops.backup_restore import BackupRestoreManager
from ml.mlops.config import load_mlops_config
from ml.mlops.dataset_registry import DatasetRegistry
from ml.mlops.model_registry import ModelRegistry
from ml.mlops.monitoring import MlopsMetricsCollector
from ml.mlops.promotion import PromotionDeniedError, PromotionManager
from ml.mlops.rollback import RollbackManager
from ml.mlops.tracking import ExperimentTrackerV2


def _build_services(base_dir: Path | None = None):
    cfg = load_mlops_config(base_dir=base_dir)
    store = LocalPrivateArtifactStore(cfg.local_store_root, config=cfg)
    ds_reg = DatasetRegistry(cfg.registry_dir, config=cfg)
    database_url = os.environ.get("MLOPS_DATABASE_URL")
    if database_url:
        from ml.mlops.postgres_registry import PostgresModelRegistry
        m_reg = PostgresModelRegistry(cfg.registry_dir, artifact_store=store, config=cfg, database_url=database_url)
    else:
        m_reg = ModelRegistry(cfg.registry_dir, artifact_store=store, config=cfg)
    tracker = ExperimentTrackerV2(cfg.experiments_dir)
    promo = PromotionManager(m_reg, config=cfg)
    rollback = RollbackManager(m_reg)
    backup = BackupRestoreManager(config=cfg)
    return cfg, ds_reg, m_reg, tracker, promo, rollback, backup


@click.group()
def cli() -> None:
    """TrustSetu360 x JANVISHWAS MLOps CLI."""


@cli.command("status")
def cmd_status() -> None:
    cfg, ds_reg, m_reg, tracker, _, _, _ = _build_services()
    payload = {
        "mlops_version": cfg.mlops_version,
        "environment": cfg.environment,
        "ai_provider": cfg.ai_provider,
        "production_rollout_enabled": cfg.production_rollout_enabled,
        "pending_decisions": list(cfg.pending_decisions),
        "allow_real_ngo_data": cfg.allow_real_ngo_data,
        "auto_retrain_enabled": cfg.auto_retrain_enabled,
        "auto_promote_enabled": cfg.auto_promote_enabled,
        "datasets_count": len(ds_reg.list_datasets()),
        "models_count": len(m_reg.list_models()),
        "experiment_runs_count": len(tracker.list_runs()),
    }
    click.echo(json.dumps(payload, indent=2))


@cli.command("verify-registry")
def cmd_verify_registry() -> None:
    _, ds_reg, m_reg, _, _, _, _ = _build_services()
    ds_results = [ds_reg.verify_dataset(d["dataset_id"], d["version"]) for d in ds_reg.list_datasets()]
    m_results = [m_reg.verify_model_integrity(m["model_id"], m["version"]) for m in m_reg.list_models()]
    all_ok = all(r["valid"] for r in ds_results) and all(r["valid"] for r in m_results)
    click.echo(json.dumps({"all_valid": all_ok, "datasets": ds_results, "models": m_results}, indent=2))
    if not all_ok:
        sys.exit(1)


@cli.command("evaluate-gate")
@click.option("--model-id", required=True)
@click.option("--version", required=True)
def cmd_evaluate_gate(model_id: str, version: str) -> None:
    _, _, _, _, promo, _, _ = _build_services()
    res = promo.evaluate_candidate(model_id, version)
    click.echo(
        json.dumps(
            {
                "capability": res.capability,
                "model_id": res.model_id,
                "version": res.version,
                "passed_technical_gates": res.passed_technical_gates,
                "passed_governance_gates": res.passed_governance_gates,
                "overall_production_allowed": res.overall_production_allowed,
                "checks": res.checks,
                "blockers": res.blockers,
            },
            indent=2,
        )
    )


@cli.command("promote")
@click.option("--model-id", required=True)
@click.option("--version", required=True)
@click.option("--target", type=click.Choice(["staging", "production"]), required=True)
@click.option("--actor", default="cli_operator")
@click.option("--actor-role", default="RELEASE_APPROVER")
@click.option("--reason", required=True)
def cmd_promote(model_id: str, version: str, target: str, actor: str, actor_role: str, reason: str) -> None:
    _, _, _, _, promo, _, _ = _build_services()
    try:
        if target == "staging":
            out = promo.promote_to_staging(
                model_id=model_id, version=version, actor=actor, actor_role=actor_role, reason=reason
            )
        else:
            out = promo.promote_to_production(
                model_id=model_id, version=version, actor=actor, actor_role=actor_role, reason=reason
            )
        click.echo(json.dumps(out, indent=2))
    except PromotionDeniedError as exc:
        click.echo(json.dumps({"error": "PROMOTION_DENIED", "message": str(exc)}, indent=2), err=True)
        sys.exit(2)


@cli.command("rollback")
@click.option("--model-id", required=True)
@click.option("--from-version", required=True)
@click.option("--to-version", required=True)
@click.option("--actor", default="cli_operator")
@click.option("--actor-role", default="RELEASE_APPROVER")
@click.option("--reason", required=True)
def cmd_rollback(model_id: str, from_version: str, to_version: str, actor: str, actor_role: str, reason: str) -> None:
    _, _, _, _, _, rollback, _ = _build_services()
    res = rollback.rollback(
        model_id=model_id,
        current_version=from_version,
        target_version=to_version,
        actor=actor,
        actor_role=actor_role,
        reason=reason,
    )
    click.echo(json.dumps(res, indent=2))


@cli.command("backup")
@click.option("--name", required=True)
def cmd_backup(name: str) -> None:
    _, _, _, _, _, _, backup = _build_services()
    res = backup.create_backup(backup_name=name)
    click.echo(json.dumps(res, indent=2))


@cli.command("restore")
@click.option("--backup-dir", required=True)
@click.option("--restore-root", required=True)
@click.option("--actor-role", default="RELEASE_APPROVER")
def cmd_restore(backup_dir: str, restore_root: str, actor_role: str) -> None:
    _, _, _, _, _, _, backup = _build_services()
    res = backup.restore_backup(
        backup_dir=Path(backup_dir), restore_root=Path(restore_root), actor_role=actor_role
    )
    click.echo(json.dumps(res, indent=2))


@cli.command("metrics")
def cmd_metrics() -> None:
    collector = MlopsMetricsCollector()
    click.echo(collector.export_prometheus_text())


if __name__ == "__main__":
    cli()
