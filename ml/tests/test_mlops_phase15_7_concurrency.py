"""
ml/tests/test_mlops_phase15_7_concurrency.py — Concurrency, hash-chain tamper,
and post-load revocation / artifact tamper tests (Phase 15.7 Step 8 & Step 18).
"""
from __future__ import annotations

import concurrent.futures
import json
from pathlib import Path

import pytest

from ml.mlops.artifact_store import LocalPrivateArtifactStore
from ml.mlops.config import load_mlops_config
from ml.mlops.model_cards import generate_model_card
from ml.mlops.model_registry import ModelLifecycleState, ModelRegistry
from ml.mlops.serving import ControlledModelServer, ServingRejectedError


def test_concurrent_registration_and_hash_chain_tamper_detection(tmp_path: Path) -> None:
    cfg = load_mlops_config(base_dir=tmp_path)
    store = LocalPrivateArtifactStore(cfg.local_store_root, config=cfg)
    reg = ModelRegistry(cfg.registry_dir, artifact_store=store, config=cfg)

    art = tmp_path / "model.onnx"
    art.write_bytes(b"SYNTHETIC_ONNX_PAYLOAD")
    card = generate_model_card(
        model_id="anomalylab_iforest",
        version="1.0.0",
        capability="anomalylab",
        intended_use="Concurrent test.",
        training_data={"dataset_id": "ds1", "is_synthetic": True},
        evaluation_metrics={"pr_auc": 0.8},
        limitations=["Synthetic only."],
        governance_gates=["D-17", "D-21"],
        rollback_target="deterministic",
        out_dir=tmp_path / "cards",
    )

    def _register(ver: str) -> str:
        res = reg.register_model(
            model_id="anomalylab_iforest",
            version=ver,
            capability="anomalylab",
            framework="onnxruntime",
            artifact_files=[art],
            training_run_id=f"run_{ver}",
            dataset_id="ds1",
            dataset_version="1.0.0",
            dataset_checksum="abc",
            feature_schema_version="15.5.0",
            preprocessing_version="15.5.0",
            threshold_version="15.5.0",
            metrics={"pr_auc": 0.8, "recall_at_k": 0.7, "false_positive_rate": 0.03, "is_reproducible": True, "latency_p95_ms": 10.0},
            model_card_path=card,
        )
        return str(res["version"])

    versions = [f"1.0.{i}" for i in range(6)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        done = sorted(list(pool.map(_register, versions)))

    assert done == sorted(versions)
    assert len(reg.list_models()) == 6
    chain = reg.verify_event_chain()
    assert chain["valid"] is True
    assert chain["event_count"] == 6

    # Verify event hash-chain detects mid-file tampering
    lines = reg.events_path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[2])
    tampered["reason"] = "FORGED_REASON"
    lines[2] = json.dumps(tampered)
    reg.events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    broken = reg.verify_event_chain()
    assert broken["valid"] is False
    assert broken["broken_index"] == 2


def test_post_load_revocation_and_artifact_tampering_rejected(tmp_path: Path) -> None:
    cfg = load_mlops_config(base_dir=tmp_path)
    store = LocalPrivateArtifactStore(cfg.local_store_root, config=cfg)
    reg = ModelRegistry(cfg.registry_dir, artifact_store=store, config=cfg)
    server = ControlledModelServer(reg, config=cfg)

    art = tmp_path / "model.onnx"
    art.write_bytes(b"ORIGINAL_MODEL_BYTES")
    card = generate_model_card(
        model_id="m_srv",
        version="1.0.0",
        capability="anomalylab",
        intended_use="Serving check.",
        training_data={"is_synthetic": True},
        evaluation_metrics={"pr_auc": 0.8},
        limitations=["Synthetic only."],
        governance_gates=["D-21"],
        rollback_target="deterministic",
        out_dir=tmp_path / "cards",
    )
    reg.register_model(
        model_id="m_srv",
        version="1.0.0",
        capability="anomalylab",
        framework="onnxruntime",
        artifact_files=[art],
        training_run_id="r1",
        dataset_id="ds1",
        dataset_version="1.0.0",
        dataset_checksum="abc",
        feature_schema_version="15.5.0",
        preprocessing_version="15.5.0",
        threshold_version="15.5.0",
        metrics={"pr_auc": 0.8},
        model_card_path=card,
    )

    # First serve succeeds
    res1 = server.serve(
        model_id="m_srv",
        version="1.0.0",
        payload={"x": 1},
        expected_feature_schema_version="15.5.0",
        predict_fn=lambda p, e: {"ok": True},
        fallback_fn=lambda p: {"fallback": True},
        research_only=True,
    )
    assert res1.status == "ok"

    # Tamper stored artifact after initial serve -> rejected immediately on next serve
    art_entry = reg.get_model("m_srv", "1.0.0")["artifacts"][0]
    stored_path = store.get_verified_path(
        model_id="m_srv", version="1.0.0", filename=art_entry["filename"], expected_sha256=art_entry["sha256"]
    )
    stored_path.write_bytes(b"CORRUPTED_BYTES")
    with pytest.raises(ServingRejectedError):
        server.serve(
            model_id="m_srv",
            version="1.0.0",
            payload={"x": 1},
            expected_feature_schema_version="15.5.0",
            predict_fn=lambda p, e: {"ok": True},
            fallback_fn=lambda p: {"fallback": True},
            research_only=True,
        )

    # Restore valid bytes then revoke model -> revoked state rejected immediately
    stored_path.write_bytes(b"ORIGINAL_MODEL_BYTES")
    reg.transition_state(
        model_id="m_srv",
        version="1.0.0",
        target_state=ModelLifecycleState.REVOKED,
        actor="sec_admin",
        actor_role="RELEASE_APPROVER",
        reason="Post-load security revocation",
    )
    with pytest.raises(ServingRejectedError):
        server.serve(
            model_id="m_srv",
            version="1.0.0",
            payload={"x": 1},
            expected_feature_schema_version="15.5.0",
            predict_fn=lambda p, e: {"ok": True},
            fallback_fn=lambda p: {"fallback": True},
            research_only=True,
        )
