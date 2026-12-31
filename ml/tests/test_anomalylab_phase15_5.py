"""
Phase 15.5 AnomalyLab comprehensive automated tests.
Tests dataset profiles, 16 features, leakage prevention, statistical baselines,
IsolationForest training, thresholding, artifact integrity & reload, explainability,
batch inference, drift checks, and production isolation.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from ml.anomaly.artifacts import load_verified_artifact_bundle, save_artifact_bundle
from ml.anomaly.baselines import StatisticalBaselineSuite
from ml.anomaly.dataset_profiles import build_research_profile_bundle
from ml.anomaly.explainability import explain_record
from ml.anomaly.features_v2 import FEATURE_NAMES, AnomalyFeaturePipeline
from ml.anomaly.inference import run_batch_inference
from ml.anomaly.mlops import compute_drift_report
from ml.anomaly.models import bounded_iforest_search, evaluate_scores, select_thresholds_on_validation

ML_ROOT = Path(__file__).resolve().parents[1]


def test_profile_generation_and_split_isolation() -> None:
    bundle = build_research_profile_bundle(ML_ROOT, profile="small", seed=2026)
    assert not bundle.leakage_check["leakage_detected"]
    assert bundle.leakage_check["train_val_overlap_count"] == 0
    assert bundle.leakage_check["train_test_overlap_count"] == 0
    assert bundle.leakage_check["val_test_overlap_count"] == 0
    total_posted = sum(v["total_posted"] for v in bundle.label_counts.values())
    assert 950 <= total_posted <= 1200
    assert sum(v["injected_anomaly"] for v in bundle.label_counts.values()) >= 10
    assert sum(v["legitimate_unusual"] for v in bundle.label_counts.values()) >= 4
    assert sum(v["unknown"] for v in bundle.label_counts.values()) >= 2


def test_16_features_precision_missing_and_no_temporal_leakage() -> None:
    bundle = build_research_profile_bundle(ML_ROOT, profile="small", seed=2026)
    pipe = AnomalyFeaturePipeline()
    pipe.fit(bundle.splits["train"], bundle.grants, bundle.receipts, bundle.allocations)

    X_raw, meta = pipe.transform_records(
        bundle.splits["test"], bundle.grants, bundle.receipts, bundle.allocations
    )
    assert X_raw.shape[1] == 16
    assert len(FEATURE_NAMES) == 16
    assert all(isinstance(m["amount_paise"], int) and m["amount_paise"] > 0 for m in meta)

    # Zero-award / missing-invoice record returns NaN for award ratio & 0.0 for has_invoice
    zero_grant = [{"grant_id": "g0", "award_amount": "0.00", "start_date": "2025-01-01", "end_date": "2025-12-31"}]
    exps = [
        {
            "expenditure_id": "e1",
            "org_id": "unseen-org",
            "grant_id": "g0",
            "category": "admin",
            "amount": "1000.00",
            "expenditure_date": "2025-02-01",
            "invoice_reference": None,
            "status": "posted",
        },
        {
            "expenditure_id": "e2",
            "org_id": "unseen-org",
            "grant_id": "g0",
            "category": "admin",
            "amount": "2000.00",
            "expenditure_date": "2025-06-01",
            "invoice_reference": "INV-1",
            "status": "posted",
        },
    ]
    X_z, _ = pipe.transform_records(exps, zero_grant, [], [])
    # F07_award_utilization (idx 6) must be NaN when award_amount == 0
    assert np.isnan(X_z[0, 6])
    # F06_rolling_tx_frequency_30d (idx 5) for e1 must not count future e2
    assert X_z[0, 5] == 0.0
    # F15_has_evidence_or_invoice (idx 14) is 0.0 for e1, 1.0 for e2
    assert X_z[0, 14] == 0.0 and X_z[1, 14] == 1.0


def test_statistical_baselines_handle_zero_variance_and_mad() -> None:
    suite = StatisticalBaselineSuite().fit(
        np.asarray([10.0, 10.0, 10.0, 10.0, 10.0], dtype=np.float64),
        ["admin"] * 5,
    )
    scores = suite.score(np.asarray([10.0, 12.0], dtype=np.float64), ["admin", "admin"])
    for key in ("z_score", "iqr", "mad"):
        assert np.all(np.isfinite(scores[key]))
        assert scores[key][0] == 0.0


def test_iforest_training_tuning_artifacts_reload_explain_inference_and_drift(tmp_path: Path) -> None:
    bundle = build_research_profile_bundle(ML_ROOT, profile="small", seed=2026)
    pipe = AnomalyFeaturePipeline().fit(
        bundle.splits["train"], bundle.grants, bundle.receipts, bundle.allocations
    )
    X_tr_raw, _ = pipe.transform_records(bundle.splits["train"], bundle.grants, bundle.receipts, bundle.allocations)
    X_val_raw, m_val = pipe.transform_records(bundle.splits["val"], bundle.grants, bundle.receipts, bundle.allocations)
    X_te_raw, m_te = pipe.transform_records(bundle.splits["test"], bundle.grants, bundle.receipts, bundle.allocations)

    X_tr = pipe.transform_matrix(X_tr_raw)
    X_val = pipe.transform_matrix(X_val_raw)
    X_te = pipe.transform_matrix(X_te_raw)
    val_labels = [m["label"] for m in m_val]
    te_labels = [m["label"] for m in m_te]

    model, cfg, trials = bounded_iforest_search(X_tr, X_val, val_labels, seed=42)
    assert len(trials) == 16
    assert cfg["n_estimators"] in (100, 200, 300, 500)

    val_scores = -model.decision_function(X_val)
    thresh_cfg = select_thresholds_on_validation(val_labels, val_scores)
    te_scores = -model.decision_function(X_te)
    te_eval = evaluate_scores(te_labels, te_scores, thresh_cfg["selected_threshold"])
    assert 0.0 <= te_eval["average_precision"] <= 1.0
    assert te_eval["confusion_matrix"]["tp"] + te_eval["confusion_matrix"]["fp"] + te_eval["confusion_matrix"]["fn"] + te_eval["confusion_matrix"]["tn"] == len(te_labels)

    art_dir = tmp_path / "artifacts"
    save_artifact_bundle(
        artifact_dir=art_dir,
        model=model,
        pipeline=pipe,
        feature_schema={"schema_version": "15.5.0", "features": list(FEATURE_NAMES)},
        threshold_config=thresh_cfg,
        training_config={"experiment_id": "test_exp", "model_version": "15.5.0"},
        evaluation_metrics={"test": te_eval},
        dataset_refs={"source_sha256": bundle.source_sha256},
        runtime_env={"python": "3.13"},
    )
    rel_model, rel_pipe, _ = load_verified_artifact_bundle(art_dir)
    rel_scores = -rel_model.decision_function(rel_pipe.transform_matrix(X_te_raw))
    assert float(np.max(np.abs(te_scores - rel_scores))) < 1e-12

    # Tampered artifact checksum must fail closed
    (art_dir / "threshold_config.json").write_text('{"tampered": true}', encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        load_verified_artifact_bundle(art_dir)


def test_existing_saved_anomalylab_artifacts_and_batch_inference(tmp_path: Path) -> None:
    art_dir = ML_ROOT / "artifacts" / "anomalylab" / "exp_15_5_001"
    assert (art_dir / "manifest.json").exists()
    model, pipe, tcfg = load_verified_artifact_bundle(art_dir)
    bundle = build_research_profile_bundle(ML_ROOT, profile="small", seed=2026)

    out_dir = tmp_path / "batch_out"
    summary = run_batch_inference(
        artifact_dir=art_dir,
        expenditures=bundle.splits["test"],
        grants=bundle.grants,
        receipts=bundle.receipts,
        allocations=bundle.allocations,
        output_dir=out_dir,
        max_explain_top=5,
    )
    assert summary["records_scored"] > 0
    assert (out_dir / "batch_predictions.csv").exists()
    assert (out_dir / "batch_predictions.parquet").exists()

    # Explainability & MLOps drift check
    X_raw, meta = pipe.transform_records(bundle.splits["test"], bundle.grants, bundle.receipts, bundle.allocations)
    X_sc = pipe.transform_matrix(X_raw)
    exp_0 = explain_record(model, pipe, X_raw[0], X_sc[0], meta[0], top_k=3)
    assert len(exp_0["top_contributors"]) == 3
    assert "legitimate_alternative" in exp_0["top_contributors"][0]

    scores = -model.decision_function(X_sc)
    drift = compute_drift_report(X_raw, X_raw, list(FEATURE_NAMES), scores, scores)
    assert drift["auto_retrain_enabled"] is False
    assert drift["auto_promote_enabled"] is False
    assert drift["score_drift"]["psi"] == 0.0
