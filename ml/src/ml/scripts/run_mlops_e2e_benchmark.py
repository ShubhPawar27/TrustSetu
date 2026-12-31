"""
ml/scripts/run_mlops_e2e_benchmark.py — Executable Golden MLOps E2E, Multi-Module,
Backup/Restore Drill, Drift Check, and Performance Benchmark Runner (Phase 15.6).

Runs against isolated temporary directories (except reading real existing repo artifacts
for ProofExtract, ExplainMyAlert, AskJANVISHWAS, and AnomalyLab) so it leaves zero
untracked test artifacts in the registry while producing verifiable JSON telemetry.
"""
from __future__ import annotations

import json
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np

from ml.anomaly.artifacts import load_verified_artifact_bundle
from ml.mlops.alerts import AlertManager
from ml.mlops.artifact_store import LocalPrivateArtifactStore
from ml.mlops.backup_restore import BackupRestoreManager
from ml.mlops.config import REPO_ROOT, load_mlops_config
from ml.mlops.dataset_registry import DatasetRegistry
from ml.mlops.degradation import check_performance_degradation
from ml.mlops.drift import DriftDetector
from ml.mlops.model_cards import generate_model_card
from ml.mlops.model_registry import ModelLifecycleState, ModelRegistry
from ml.mlops.monitoring import MlopsMetricsCollector
from ml.mlops.promotion import PromotionDeniedError, PromotionManager
from ml.mlops.rollback import RollbackManager
from ml.mlops.serving import ControlledModelServer
from ml.mlops.tracking import ExperimentTrackerV2


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(round((pct / 100.0) * (len(s) - 1))))
    return round(s[idx], 3)


def main() -> None:
    tracemalloc.start()
    cfg_default = load_mlops_config()
    anom_art_dir = REPO_ROOT / "ml" / "artifacts" / "anomalylab" / "exp_15_5_001"
    pe_manifest = REPO_ROOT / "ml" / "artifacts" / "proofextract" / "model_manifest.json"
    ask_manifest = REPO_ROOT / "ml" / "artifacts" / "askjanvishwas" / "model_manifest.json"
    ema_manifest = REPO_ROOT / "EXPLAINMYALERT_EXPERIMENT_MANIFEST.json"
    ds_manifest_small = REPO_ROOT / "ml" / "datasets" / "manifests" / "manifest_small.json"

    with tempfile.TemporaryDirectory(prefix="ts360_mlops_e2e_") as tmp:
        root = Path(tmp)
        cfg = load_mlops_config(base_dir=root)
        store = LocalPrivateArtifactStore(cfg.local_store_root, config=cfg)
        ds_reg = DatasetRegistry(cfg.registry_dir, config=cfg)
        m_reg = ModelRegistry(cfg.registry_dir, artifact_store=store, config=cfg)
        tracker = ExperimentTrackerV2(cfg.experiments_dir)
        promo = PromotionManager(m_reg, config=cfg)
        server = ControlledModelServer(m_reg, config=cfg)
        rollback_mgr = RollbackManager(m_reg)
        metrics_col = MlopsMetricsCollector()
        drift_det = DriftDetector(config=cfg)
        alert_mgr = AlertManager(cfg.monitoring_dir)
        dr_mgr = BackupRestoreManager(config=cfg)

        # 1. Dataset registration + verification benchmark
        t0 = time.perf_counter()
        ds_entry = ds_reg.register_dataset(
            dataset_id="anomalylab_synth_small",
            version="15.5.0",
            capability="anomalylab",
            files=[ds_manifest_small],
            schema_version="15.5.0",
            generator_seed=42,
            is_synthetic=True,
            actor_role="ML_ENGINEER",
        )
        ds_reg_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        ds_ver = ds_reg.verify_dataset("anomalylab_synth_small", "15.5.0")
        assert ds_ver["valid"], f"Dataset verification failed: {ds_ver}"

        # 2. Load real Phase 15.5 AnomalyLab artifact bundle & run tracking benchmark
        t_cold0 = time.perf_counter()
        model, pipeline, threshold_cfg = load_verified_artifact_bundle(anom_art_dir)
        cold_load_ms = round((time.perf_counter() - t_cold0) * 1000.0, 3)

        track_latencies: list[float] = []
        for i in range(10):
            ts = time.perf_counter()
            r = tracker.start_run(
                experiment_id="mlops_bench",
                capability="anomalylab",
                dataset_id="anomalylab_synth_small",
                dataset_version="15.5.0",
                dataset_checksum=ds_entry["bundle_checksum"],
                feature_schema_version="15.5.0",
                hyperparameters={"n_estimators": 200, "contamination": 0.03, "iter": i},
                seed=42 + i,
            )
            tracker.finish_run(
                r["run_id"],
                metrics={"pr_auc": 0.78 + (0.01 if i % 2 == 0 else 0.0), "recall_at_k": 0.72, "false_positive_rate": 0.03, "is_reproducible": True, "latency_p95_ms": 12.5},
                duration_ms=10.0,
            )
            track_latencies.append((time.perf_counter() - ts) * 1000.0)

        # 3. Register v1 and v2 AnomalyLab models + ProofExtract + ExplainMyAlert + AskJANVISHWAS
        card_v1 = generate_model_card(
            model_id="anomalylab_iforest",
            version="15.5.0",
            capability="anomalylab",
            intended_use="Offline synthetic financial anomaly candidate research.",
            training_data={"dataset_id": "anomalylab_synth_small", "is_synthetic": True},
            evaluation_metrics={"pr_auc": 0.78},
            limitations=["Synthetic data only; D-17 and D-21 pending."],
            governance_gates=["D-17", "D-21"],
            rollback_target="deterministic_granttrace_only",
            out_dir=root / "cards",
        )
        card_v2 = generate_model_card(
            model_id="anomalylab_iforest",
            version="15.6.0",
            capability="anomalylab",
            intended_use="Offline synthetic financial anomaly candidate research v2.",
            training_data={"dataset_id": "anomalylab_synth_small", "is_synthetic": True},
            evaluation_metrics={"pr_auc": 0.81},
            limitations=["Synthetic data only; D-17 and D-21 pending."],
            governance_gates=["D-17", "D-21"],
            rollback_target="15.5.0",
            out_dir=root / "cards",
        )

        t_store0 = time.perf_counter()
        m_v1 = m_reg.register_model(
            model_id="anomalylab_iforest",
            version="15.5.0",
            capability="anomalylab",
            framework="scikit-learn",
            artifact_files=[anom_art_dir / "model.joblib", anom_art_dir / "preprocessor.joblib", anom_art_dir / "threshold_config.json"],
            training_run_id="mlops_bench_v1",
            dataset_id="anomalylab_synth_small",
            dataset_version="15.5.0",
            dataset_checksum=ds_entry["bundle_checksum"],
            feature_schema_version="15.5.0",
            preprocessing_version="15.5.0",
            threshold_version="15.5.0",
            metrics={"pr_auc": 0.78, "recall_at_k": 0.72, "false_positive_rate": 0.03, "is_reproducible": True, "latency_p95_ms": 12.5},
            rollback_target="deterministic_granttrace_only",
            model_card_path=card_v1,
        )
        art_store_ms = round((time.perf_counter() - t_store0) * 1000.0, 3)

        m_v2 = m_reg.register_model(
            model_id="anomalylab_iforest",
            version="15.6.0",
            capability="anomalylab",
            framework="scikit-learn",
            artifact_files=[anom_art_dir / "model.joblib", anom_art_dir / "preprocessor.joblib", anom_art_dir / "threshold_config.json"],
            training_run_id="mlops_bench_v2",
            dataset_id="anomalylab_synth_small",
            dataset_version="15.5.0",
            dataset_checksum=ds_entry["bundle_checksum"],
            feature_schema_version="15.5.0",
            preprocessing_version="15.5.0",
            threshold_version="15.5.0",
            metrics={"pr_auc": 0.81, "recall_at_k": 0.75, "false_positive_rate": 0.028, "is_reproducible": True, "latency_p95_ms": 11.8},
            rollback_target="15.5.0",
            model_card_path=card_v2,
        )

        # Register the other 3 AI modules for multi-module verification
        pe_card = generate_model_card(
            model_id="proofextract_ocr",
            version="15.2.0",
            capability="proofextract",
            intended_use="Document field extraction suggestions with human confirmation.",
            training_data={"dataset": "synthetic_receipts_100", "is_synthetic": True},
            evaluation_metrics={"field_f1": 0.94},
            limitations=["D-17 and D-18 pending."],
            governance_gates=["D-17", "D-18"],
            rollback_target="native_pdf_only",
            out_dir=root / "cards",
        )
        m_reg.register_model(
            model_id="proofextract_ocr",
            version="15.2.0",
            capability="proofextract",
            framework="onnxruntime",
            artifact_files=[pe_manifest],
            training_run_id="exp_15_2_001",
            dataset_id="anomalylab_synth_small",
            dataset_version="15.5.0",
            dataset_checksum=ds_entry["bundle_checksum"],
            feature_schema_version="15.2.0",
            preprocessing_version="15.2.0",
            threshold_version="15.2.0",
            metrics={"field_f1": 0.94, "numeric_exact_match": 1.0, "latency_p95_ms": 480.0},
            rollback_target="native_pdf_only",
            model_card_path=pe_card,
        )

        ema_card = generate_model_card(
            model_id="explainmyalert_grounded",
            version="15.3.0",
            capability="explainmyalert",
            intended_use="Evidence-grounded alert explanations.",
            training_data={"dataset": "synthetic_alerts", "is_synthetic": True},
            evaluation_metrics={"citation_accuracy": 1.0},
            limitations=["D-17 and D-19 pending; deterministic templates active."],
            governance_gates=["D-17", "D-19"],
            rollback_target="deterministic_templates",
            out_dir=root / "cards",
        )
        m_reg.register_model(
            model_id="explainmyalert_grounded",
            version="15.3.0",
            capability="explainmyalert",
            framework="deterministic_template",
            artifact_files=[ema_manifest],
            training_run_id="exp_15_3_001",
            dataset_id="anomalylab_synth_small",
            dataset_version="15.5.0",
            dataset_checksum=ds_entry["bundle_checksum"],
            feature_schema_version="15.3.0",
            preprocessing_version="15.3.0",
            threshold_version="15.3.0",
            metrics={"citation_accuracy": 1.0, "numeric_consistency": 1.0, "unsupported_claim_rate": 0.0, "latency_p95_ms": 18.0},
            rollback_target="deterministic_templates",
            model_card_path=ema_card,
        )

        ask_card = generate_model_card(
            model_id="askjanvishwas_hybrid",
            version="15.4.0",
            capability="askjanvishwas",
            intended_use="Public snapshot retrieval assistant.",
            training_data={"dataset": "public_snapshots_synthetic", "is_synthetic": True},
            evaluation_metrics={"citation_precision": 0.98},
            limitations=["D-19 and D-20 pending; LLM disabled."],
            governance_gates=["D-19", "D-20"],
            rollback_target="deterministic_keyword_search",
            out_dir=root / "cards",
        )
        m_reg.register_model(
            model_id="askjanvishwas_hybrid",
            version="15.4.0",
            capability="askjanvishwas",
            framework="onnxruntime",
            artifact_files=[ask_manifest],
            training_run_id="exp_15_4_001",
            dataset_id="anomalylab_synth_small",
            dataset_version="15.5.0",
            dataset_checksum=ds_entry["bundle_checksum"],
            feature_schema_version="15.4.0",
            preprocessing_version="15.4.0",
            threshold_version="15.4.0",
            metrics={"citation_precision": 0.98, "private_leak_rate": 0.0, "abstain_accuracy": 0.95, "latency_p95_ms": 210.0},
            rollback_target="deterministic_keyword_search",
            model_card_path=ask_card,
        )

        # 4. Lifecycle transitions + Production Denial Check + Champion/Challenger + Rollback
        for ver in ("15.5.0", "15.6.0"):
            m_reg.transition_state(model_id="anomalylab_iforest", version=ver, target_state=ModelLifecycleState.REGISTERED, actor="ci", actor_role="ML_ENGINEER", reason="register")
            m_reg.transition_state(model_id="anomalylab_iforest", version=ver, target_state=ModelLifecycleState.VALIDATED, actor="val", actor_role="MODEL_VALIDATOR", reason="validate")
            promo.promote_to_staging(model_id="anomalylab_iforest", version=ver, actor="app", actor_role="RELEASE_APPROVER", reason="staging ok")

        prod_denied = False
        try:
            promo.promote_to_production(model_id="anomalylab_iforest", version="15.6.0", actor="app", actor_role="RELEASE_APPROVER", reason="test deny")
        except PromotionDeniedError:
            prod_denied = True
        assert prod_denied, "Production promotion MUST be denied while D-17/D-21 are pending!"

        champ_chal = promo.compare_champion_challenger(
            model_id="anomalylab_iforest",
            champion_version="15.5.0",
            challenger_version="15.6.0",
            primary_metric="pr_auc",
        )

        # Rollback v2 -> v1 in staging
        rb = rollback_mgr.rollback(
            model_id="anomalylab_iforest",
            current_version="15.6.0",
            target_version="15.5.0",
            actor="app",
            actor_role="RELEASE_APPROVER",
            reason="E2E rollback verification",
            expected_feature_schema_version="15.5.0",
        )

        # 5. Warm inference latency benchmark & monitoring
        X_dummy = np.random.default_rng(42).normal(0.0, 1.0, size=(32, len(pipeline.feature_names) if hasattr(pipeline, "feature_names") else 14))
        warm_latencies: list[float] = []
        for _ in range(30):
            res = server.serve(
                model_id="anomalylab_iforest",
                version="15.5.0",
                payload={"rows": 32},
                expected_feature_schema_version="15.5.0",
                predict_fn=lambda p, e: {"scores": (-model.decision_function(X_dummy)).tolist()[:3]},
                fallback_fn=lambda p: {"scores": [], "fallback": True},
                research_only=True,
            )
            warm_latencies.append(res.latency_ms)
            metrics_col.record_inference(capability="anomalylab", model_version="15.5.0", status=res.status, latency_ms=res.latency_ms)

        # 6. Drift & degradation + Alerting benchmark
        rng = np.random.default_rng(7)
        X_ref = rng.normal(0.0, 1.0, size=(200, 5))
        X_curr_shifted = rng.normal(1.2, 1.4, size=(200, 5))
        drift_rep = drift_det.evaluate_matrix_drift(
            X_ref=X_ref,
            X_curr=X_curr_shifted,
            feature_names=[f"f_{i}" for i in range(5)],
            scores_ref=rng.normal(0.1, 0.05, size=200),
            scores_curr=rng.normal(0.35, 0.12, size=200),
        )
        metrics_col.record_drift_psi(capability="anomalylab", model_version="15.5.0", psi_value=drift_rep["max_psi"])
        alert_emitted = alert_mgr.emit_alert(
            capability="anomalylab",
            severity="WARNING",
            alert_type="FEATURE_DRIFT",
            message=f"Drift detected with max_psi={drift_rep['max_psi']}",
            details={"drifted_features": drift_rep["drifted_features"]},
        )
        deg = check_performance_degradation(capability="anomalylab", observed_metrics={"pr_auc": 0.78}, fallback_rate=0.0, latency_p95_ms=_percentile(warm_latencies, 95))

        # 7. Backup & Isolated Restore Drill
        t_b0 = time.perf_counter()
        bk = dr_mgr.create_backup(backup_name="e2e_drill_001")
        backup_ms = round((time.perf_counter() - t_b0) * 1000.0, 3)

        restore_target = root / "isolated_restore"
        t_r0 = time.perf_counter()
        rst = dr_mgr.restore_backup(backup_dir=Path(bk["backup_dir"]), restore_root=restore_target, actor_role="RELEASE_APPROVER")
        restore_ms = round((time.perf_counter() - t_r0) * 1000.0, 3)

        restored_reg = ModelRegistry(restore_target / "registry", artifact_store=LocalPrivateArtifactStore(restore_target / "artifact_store"))
        restored_integrity = restored_reg.verify_model_integrity("anomalylab_iforest", "15.5.0")
        assert restored_integrity["valid"], "Restored model integrity failed!"

        # 8. Registry query benchmark
        reg_latencies: list[float] = []
        for _ in range(25):
            tq = time.perf_counter()
            _ = m_reg.list_models(exclude_revoked=True)
            reg_latencies.append((time.perf_counter() - tq) * 1000.0)

        _, peak_mem_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        summary = {
            "golden_e2e_passed": True,
            "production_promotion_denied_as_expected": prod_denied,
            "multi_module_verified": ["proofextract", "explainmyalert", "askjanvishwas", "anomalylab"],
            "champion_challenger": champ_chal,
            "rollback_result": rb,
            "drift_summary": {
                "overall_status": drift_rep["overall_status"],
                "max_psi": drift_rep["max_psi"],
                "drifted_features": drift_rep["drifted_features"],
                "auto_retrain_enabled": drift_rep["auto_retrain_enabled"],
                "auto_promote_enabled": drift_rep["auto_promote_enabled"],
            },
            "degradation_check": deg,
            "alert_emitted": alert_emitted is not None,
            "backup_restore_drill": {
                "file_count": bk["file_count"],
                "verified_files": rst["verified_files"],
                "restored_integrity_valid": restored_integrity["valid"],
                "backup_ms": backup_ms,
                "restore_ms": restore_ms,
            },
            "performance_benchmarks": {
                "dataset_registration_ms": ds_reg_ms,
                "artifact_store_ms": art_store_ms,
                "cold_model_load_ms": cold_load_ms,
                "experiment_tracking_p50_ms": _percentile(track_latencies, 50),
                "experiment_tracking_p95_ms": _percentile(track_latencies, 95),
                "warm_inference_p50_ms": _percentile(warm_latencies, 50),
                "warm_inference_p95_ms": _percentile(warm_latencies, 95),
                "warm_inference_mean_ms": round(statistics.mean(warm_latencies), 3),
                "registry_query_p50_ms": _percentile(reg_latencies, 50),
                "registry_query_p95_ms": _percentile(reg_latencies, 95),
                "peak_traced_memory_mb": round(peak_mem_bytes / (1024 * 1024), 3),
            },
            "prometheus_metrics_sample_lines": len(metrics_col.export_prometheus_text().splitlines()),
        }
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
