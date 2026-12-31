"""
ml/tests/test_mlops_phase15_6.py — Comprehensive Phase 15.6 MLOps Test Suite.

Covers:
- Experiment tracking, run comparison, secret redaction, spool recovery
- Dataset registry, SHA-256 verification, tamper rejection, D-17 real-data/PII guard
- Artifact store (LocalPrivate + mocked MinIO), unsafe serialization & path-traversal rejection
- Model registry 9-state lifecycle, RBAC enforcement, immutable versions, audit log
- Release gates & Promotion denial while D-17..D-22 pending, Champion/Challenger
- Controlled serving, schema mismatch, payload bounds, circuit breaker, fallback, rollback
- Prometheus bounded-cardinality monitoring, PSI/KS/JS/Wasserstein drift, degradation, alerts
- Retraining (no auto-promote), retention, backup/restore & tamper rejection
- CLI status smoke check
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
from click.testing import CliRunner

from ml.mlops.alerts import AlertManager
from ml.mlops.artifact_store import (
    ArtifactIntegrityError,
    LocalPrivateArtifactStore,
    MinIOArtifactStore,
)
from ml.mlops.backup_restore import BackupRestoreManager
from ml.mlops.config import load_mlops_config
from ml.mlops.dataset_registry import DatasetRegistry
from ml.mlops.degradation import check_performance_degradation
from ml.mlops.drift import DriftDetector
from ml.mlops.model_cards import generate_model_card, validate_model_card
from ml.mlops.model_registry import (
    InvalidLifecycleTransitionError,
    ModelLifecycleState,
    ModelRegistry,
)
from ml.mlops.monitoring import MlopsMetricsCollector
from ml.mlops.promotion import PromotionDeniedError, PromotionManager
from ml.mlops.retraining import RetrainingPipeline
from ml.mlops.retention import RetentionManager
from ml.mlops.rollback import RollbackError, RollbackManager
from ml.mlops.security import (
    MlopsSecurityError,
    authorize_mlops_action,
    redact_sensitive_fields,
    validate_safe_artifact_format,
)
from ml.mlops.serving import ControlledModelServer, ServingRejectedError
from ml.mlops.tracking import ExperimentTrackerV2
from ml.scripts.mlops_cli import cli


def _setup_env(tmp_path: Path):
    cfg = load_mlops_config(base_dir=tmp_path)
    store = LocalPrivateArtifactStore(cfg.local_store_root, config=cfg)
    ds_reg = DatasetRegistry(cfg.registry_dir, config=cfg)
    m_reg = ModelRegistry(cfg.registry_dir, artifact_store=store, config=cfg)
    tracker = ExperimentTrackerV2(cfg.experiments_dir)
    promo = PromotionManager(m_reg, config=cfg)
    server = ControlledModelServer(m_reg, config=cfg)
    rollback = RollbackManager(m_reg)
    return cfg, store, ds_reg, m_reg, tracker, promo, server, rollback


def _make_sample_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    ds_file = tmp_path / "sample_dataset.json"
    ds_file.write_text(json.dumps({"rows": [1, 2, 3]}), encoding="utf-8")
    art_file = tmp_path / "model.onnx"
    art_file.write_bytes(b"ONNX_SYNTHETIC_BYTES_V1")
    card = generate_model_card(
        model_id="anomalylab_iforest",
        version="1.0.0",
        capability="anomalylab",
        intended_use="Synthetic research anomaly scoring.",
        training_data={"dataset_id": "ds1", "is_synthetic": True},
        evaluation_metrics={"pr_auc": 0.80},
        limitations=["Synthetic only."],
        governance_gates=["D-17", "D-21"],
        rollback_target="deterministic_granttrace",
        out_dir=tmp_path / "cards",
    )
    return ds_file, art_file, card


def test_experiment_tracking_compare_and_spool_recovery(tmp_path: Path) -> None:
    _, _, _, _, tracker, _, _, _ = _setup_env(tmp_path)
    r1 = tracker.start_run(
        experiment_id="exp_a",
        capability="anomalylab",
        dataset_id="ds1",
        dataset_version="1.0.0",
        dataset_checksum="abc123",
        feature_schema_version="15.5.0",
        hyperparameters={"n_estimators": 100, "api_key": "super_secret_value"},
        seed=42,
        run_id="run_1",
    )
    assert r1["hyperparameters"]["api_key"] == "[REDACTED]"
    tracker.finish_run("run_1", metrics={"pr_auc": 0.75}, duration_ms=12.3)

    r2 = tracker.start_run(
        experiment_id="exp_b",
        capability="anomalylab",
        dataset_id="ds1",
        dataset_version="1.0.0",
        dataset_checksum="abc123",
        feature_schema_version="15.5.0",
        hyperparameters={"n_estimators": 200},
        seed=42,
        run_id="run_2",
    )
    tracker.finish_run("run_2", metrics={"pr_auc": 0.82}, duration_ms=14.1)

    cmp = tracker.compare_runs("run_1", "run_2")
    assert cmp["same_dataset_checksum"] is True
    assert cmp["metric_comparison"]["pr_auc"]["delta_b_minus_a"] == 0.07

    # Duplicate run_id is blocked
    with pytest.raises(MlopsSecurityError):
        tracker.start_run(
            experiment_id="exp_a",
            capability="anomalylab",
            dataset_id="ds1",
            dataset_version="1.0.0",
            dataset_checksum="abc123",
            feature_schema_version="15.5.0",
            hyperparameters={},
            seed=42,
            run_id="run_1",
        )

    # Spool flush recovery
    spool_file = tracker.spool_dir / "orphan_run.jsonl"
    spool_file.write_text('{"run_id": "orphan"}\n', encoding="utf-8")
    assert tracker.flush_spool() == 1
    assert not spool_file.exists()


def test_dataset_registry_verification_tamper_and_real_data_rejection(tmp_path: Path) -> None:
    _, _, ds_reg, _, _, _, _, _ = _setup_env(tmp_path)
    ds_file, _, _ = _make_sample_files(tmp_path)

    entry = ds_reg.register_dataset(
        dataset_id="synth_ds",
        version="1.0.0",
        capability="anomalylab",
        files=[ds_file],
        schema_version="15.5.0",
        generator_seed=42,
        is_synthetic=True,
    )
    assert entry["is_synthetic"] is True
    assert ds_reg.verify_dataset("synth_ds", "1.0.0")["valid"] is True

    # Real NGO data & PII are blocked while D-17 is pending
    with pytest.raises(MlopsSecurityError):
        ds_reg.register_dataset(
            dataset_id="real_ds",
            version="1.0.0",
            capability="anomalylab",
            files=[ds_file],
            schema_version="15.5.0",
            is_synthetic=False,
            contains_real_ngo_data=True,
        )
    with pytest.raises(MlopsSecurityError):
        ds_reg.register_dataset(
            dataset_id="pii_ds",
            version="1.0.0",
            capability="anomalylab",
            files=[ds_file],
            schema_version="15.5.0",
            is_synthetic=True,
            contains_pii=True,
        )

    # Immutable version check
    with pytest.raises(MlopsSecurityError):
        ds_reg.register_dataset(
            dataset_id="synth_ds",
            version="1.0.0",
            capability="anomalylab",
            files=[ds_file],
            schema_version="15.5.0",
            is_synthetic=True,
        )

    # Tampering fails checksum verification
    ds_file.write_text(json.dumps({"rows": [999]}), encoding="utf-8")
    assert ds_reg.verify_dataset("synth_ds", "1.0.0")["valid"] is False


def test_artifact_store_security_tamper_and_minio_adapter(tmp_path: Path) -> None:
    cfg, store, _, _, _, _, _, _ = _setup_env(tmp_path)
    _, art_file, _ = _make_sample_files(tmp_path)

    # Forbidden raw pickle extensions rejected
    bad_pkl = tmp_path / "unsafe.pkl"
    bad_pkl.write_bytes(b"pickle")
    with pytest.raises(MlopsSecurityError):
        validate_safe_artifact_format(bad_pkl, cfg)

    # Path traversal rejected
    with pytest.raises(MlopsSecurityError):
        store.put_file(model_id="../escape", version="1.0.0", source_path=art_file)

    ref = store.put_file(model_id="m1", version="1.0.0", source_path=art_file)
    assert store.verify_artifact(model_id="m1", version="1.0.0", filename=ref.filename, expected_sha256=ref.sha256)

    # Tamper stored artifact
    stored_path = store.get_verified_path(model_id="m1", version="1.0.0", filename=ref.filename, expected_sha256=ref.sha256)
    stored_path.write_bytes(b"TAMPERED")
    with pytest.raises(ArtifactIntegrityError):
        store.get_verified_path(model_id="m1", version="1.0.0", filename=ref.filename, expected_sha256=ref.sha256)

    # Mocked MinIO S3 adapter
    mock_s3 = MagicMock()
    mock_body = MagicMock()
    mock_body.read.return_value = b"ONNX_SYNTHETIC_BYTES_V1"
    mock_s3.get_object.return_value = {"Body": mock_body}
    minio_store = MinIOArtifactStore(
        endpoint_url="http://localhost:9000",
        access_key="minio",
        secret_key="minio123",
        client=mock_s3,
        config=cfg,
    )
    m_ref = minio_store.put_file(model_id="m1", version="1.0.0", source_path=art_file)
    assert m_ref.storage_backend == "minio_private"
    got = minio_store.get_verified_bytes(model_id="m1", version="1.0.0", filename=art_file.name, expected_sha256=m_ref.sha256)
    assert got == b"ONNX_SYNTHETIC_BYTES_V1"


def test_model_registry_lifecycle_rbac_and_immutability(tmp_path: Path) -> None:
    _, _, _, m_reg, _, _, _, _ = _setup_env(tmp_path)
    _, art_file, card = _make_sample_files(tmp_path)
    assert validate_model_card(card) is True

    # Unauthorized roles denied
    with pytest.raises(MlopsSecurityError):
        authorize_mlops_action("NGO_ADMIN", "register_model")
    with pytest.raises(MlopsSecurityError):
        authorize_mlops_action("PUBLIC_USER", "approve_production")

    m_reg.register_model(
        model_id="anomalylab_iforest",
        version="1.0.0",
        capability="anomalylab",
        framework="onnxruntime",
        artifact_files=[art_file],
        training_run_id="run_1",
        dataset_id="ds1",
        dataset_version="1.0.0",
        dataset_checksum="abc",
        feature_schema_version="15.5.0",
        preprocessing_version="15.5.0",
        threshold_version="15.5.0",
        metrics={"pr_auc": 0.80, "recall_at_k": 0.72, "false_positive_rate": 0.03, "is_reproducible": True, "latency_p95_ms": 15.0},
        model_card_path=card,
    )

    # Cannot jump directly EXPERIMENTAL -> ACTIVE
    with pytest.raises(InvalidLifecycleTransitionError):
        m_reg.transition_state(
            model_id="anomalylab_iforest",
            version="1.0.0",
            target_state=ModelLifecycleState.ACTIVE,
            actor="approver",
            actor_role="RELEASE_APPROVER",
            reason="invalid jump",
        )

    m_reg.transition_state(
        model_id="anomalylab_iforest",
        version="1.0.0",
        target_state=ModelLifecycleState.REGISTERED,
        actor="eng",
        actor_role="ML_ENGINEER",
        reason="registered",
    )
    m_reg.transition_state(
        model_id="anomalylab_iforest",
        version="1.0.0",
        target_state=ModelLifecycleState.VALIDATED,
        actor="val",
        actor_role="MODEL_VALIDATOR",
        reason="validated",
    )
    events = m_reg.list_events("anomalylab_iforest")
    assert len(events) == 3


def test_promotion_gates_serving_circuit_breaker_and_rollback(tmp_path: Path) -> None:
    _, _, _, m_reg, _, promo, server, rollback = _setup_env(tmp_path)
    _, art_file, card = _make_sample_files(tmp_path)

    for ver, pr in (("1.0.0", 0.78), ("2.0.0", 0.83)):
        m_reg.register_model(
            model_id="anomalylab_iforest",
            version=ver,
            capability="anomalylab",
            framework="onnxruntime",
            artifact_files=[art_file],
            training_run_id=f"run_{ver}",
            dataset_id="ds1",
            dataset_version="1.0.0",
            dataset_checksum="abc",
            feature_schema_version="15.5.0",
            preprocessing_version="15.5.0",
            threshold_version="15.5.0",
            metrics={"pr_auc": pr, "recall_at_k": 0.72, "false_positive_rate": 0.03, "is_reproducible": True, "latency_p95_ms": 15.0},
            model_card_path=card,
        )
        m_reg.transition_state(model_id="anomalylab_iforest", version=ver, target_state=ModelLifecycleState.REGISTERED, actor="e", actor_role="ML_ENGINEER", reason="reg")
        m_reg.transition_state(model_id="anomalylab_iforest", version=ver, target_state=ModelLifecycleState.VALIDATED, actor="v", actor_role="MODEL_VALIDATOR", reason="val")
        promo.promote_to_staging(model_id="anomalylab_iforest", version=ver, actor="a", actor_role="RELEASE_APPROVER", reason="stg")

    # Production promotion strictly denied while D-17/D-21 pending
    with pytest.raises(PromotionDeniedError):
        promo.promote_to_production(model_id="anomalylab_iforest", version="2.0.0", actor="a", actor_role="RELEASE_APPROVER", reason="prod")

    # Schema mismatch rejected
    with pytest.raises(ServingRejectedError):
        server.serve(
            model_id="anomalylab_iforest",
            version="2.0.0",
            payload={"x": 1},
            expected_feature_schema_version="99.0.0",
            predict_fn=lambda p, e: {"ok": True},
            fallback_fn=lambda p: {"fallback": True},
            research_only=True,
        )

    # AI_PROVIDER=disabled forces deterministic fallback in non-research serving
    fb_res = server.serve(
        model_id="anomalylab_iforest",
        version="2.0.0",
        payload={"x": 1},
        expected_feature_schema_version="15.5.0",
        predict_fn=lambda p, e: {"ok": True},
        fallback_fn=lambda p: {"deterministic": True},
        research_only=False,
    )
    assert fb_res.status == "fallback"
    assert fb_res.fallback_reason == "AI_PROVIDER=disabled"

    # Circuit breaker opens after consecutive failures
    def _boom(p, e):
        raise RuntimeError("inference crash")

    for _ in range(5):
        r = server.serve(
            model_id="anomalylab_iforest",
            version="2.0.0",
            payload={"x": 1},
            expected_feature_schema_version="15.5.0",
            predict_fn=_boom,
            fallback_fn=lambda p: {"deterministic": True},
            research_only=True,
        )
        assert r.status == "fallback"

    open_res = server.serve(
        model_id="anomalylab_iforest",
        version="2.0.0",
        payload={"x": 1},
        expected_feature_schema_version="15.5.0",
        predict_fn=lambda p, e: {"ok": True},
        fallback_fn=lambda p: {"deterministic": True},
        research_only=True,
    )
    assert open_res.fallback_reason == "circuit_breaker_open"

    # Incompatible schema rollback rejected
    with pytest.raises(RollbackError):
        rollback.rollback(
            model_id="anomalylab_iforest",
            current_version="2.0.0",
            target_version="1.0.0",
            actor="a",
            actor_role="RELEASE_APPROVER",
            reason="bad schema",
            expected_feature_schema_version="99.0.0",
        )

    # Valid rollback + revoke v2 -> v2 cannot be served
    rb = rollback.rollback(
        model_id="anomalylab_iforest",
        current_version="2.0.0",
        target_version="1.0.0",
        actor="a",
        actor_role="RELEASE_APPROVER",
        reason="revert",
        revoke_current=True,
    )
    assert rb["current_version_state"] == "REVOKED"
    with pytest.raises(ServingRejectedError):
        server.load_verified_model_metadata(
            model_id="anomalylab_iforest",
            version="2.0.0",
            expected_feature_schema_version="15.5.0",
        )


def test_monitoring_drift_degradation_alerts_and_backup_restore(tmp_path: Path) -> None:
    cfg, store, ds_reg, m_reg, tracker, _, _, _ = _setup_env(tmp_path)
    ds_file, art_file, card = _make_sample_files(tmp_path)
    ds_entry = ds_reg.register_dataset(
        dataset_id="ds1", version="1.0.0", capability="anomalylab", files=[ds_file], schema_version="15.5.0"
    )

    # Retraining pipeline creates EXPERIMENTAL without auto-promoting
    retrainer = RetrainingPipeline(dataset_registry=ds_reg, tracker=tracker, model_registry=m_reg, config=cfg)
    ret = retrainer.run_retraining(
        experiment_id="retrain_1",
        model_id="anomalylab_iforest",
        new_version="1.1.0",
        capability="anomalylab",
        dataset_id="ds1",
        dataset_version="1.0.0",
        feature_schema_version="15.5.0",
        preprocessing_version="15.5.0",
        threshold_version="15.5.0",
        hyperparameters={"n_estimators": 100},
        seed=42,
        train_fn=lambda hp, s: ({"pr_auc": 0.79, "recall_at_k": 0.71, "false_positive_rate": 0.03, "is_reproducible": True, "latency_p95_ms": 14.0}, [art_file]),
        rollback_target="1.0.0",
        model_card_path=card,
    )
    assert ret["auto_promoted"] is False
    assert ret["model"]["lifecycle_state"] == "EXPERIMENTAL"

    # Prometheus bounded-cardinality metrics
    col = MlopsMetricsCollector()
    col.record_inference(capability="anomalylab", model_version="1.1.0", status="ok", latency_ms=12.4)
    col.record_drift_psi(capability="anomalylab", model_version="1.1.0", psi_value=0.32)
    prom_text = col.export_prometheus_text()
    assert "trustsetu_ai_requests_total" in prom_text
    assert "org_id" not in prom_text

    # Drift + degradation + alerts
    rng = np.random.default_rng(1)
    drift = DriftDetector(cfg).evaluate_matrix_drift(
        X_ref=rng.normal(0, 1, (100, 3)),
        X_curr=rng.normal(1.5, 1.5, (100, 3)),
        feature_names=["a", "b", "c"],
    )
    assert drift["overall_status"] == "CRITICAL"
    assert drift["auto_retrain_enabled"] is False

    deg = check_performance_degradation(capability="anomalylab", observed_metrics={"pr_auc": 0.50}, config=cfg)
    assert deg["degraded"] is True

    alerts = AlertManager(cfg.monitoring_dir)
    emitted = alerts.emit_alert(
        capability="anomalylab",
        severity="WARNING",
        alert_type="DRIFT",
        message="PSI exceeded",
        details={"database_url": "postgresql://secret", "psi": 0.32},
    )
    assert emitted is not None
    assert emitted["details"]["database_url"] == "[REDACTED]"

    # Retention protects registry/audit files
    ret_res = RetentionManager(cfg).prune_transient_dir(cfg.registry_dir, max_age_days=0, dry_run=False)
    assert (cfg.registry_dir / "models" / "registry.json").exists()
    assert ret_res["scanned"] >= 1

    # Backup & isolated restore
    dr = BackupRestoreManager(cfg)
    bk = dr.create_backup(backup_name="bk_001")
    rst = dr.restore_backup(backup_dir=Path(bk["backup_dir"]), restore_root=tmp_path / "restored", actor_role="RELEASE_APPROVER")
    assert rst["integrity_ok"] is True
    assert rst["verified_files"] == bk["file_count"]

    # Redaction helper
    assert redact_sensitive_fields({"token": "xyz"})["token"] == "[REDACTED]"


def test_mlops_cli_status_smoke() -> None:
    runner = CliRunner()
    res = runner.invoke(cli, ["status"])
    assert res.exit_code == 0
    payload = json.loads(res.output)
    assert payload["mlops_version"] == "15.6.0"
    assert payload["production_rollout_enabled"] is False
    assert payload["auto_retrain_enabled"] is False
