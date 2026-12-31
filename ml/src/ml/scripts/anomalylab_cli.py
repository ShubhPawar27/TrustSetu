"""
ml/scripts/anomalylab_cli.py — End-to-end executable Phase 15.5 AnomalyLab pipeline.

Executes dataset profile generation, EDA, train-only 16-feature engineering,
statistical baselines (Z-score, IQR, MAD), IsolationForest hyperparameter search & multi-seed
stability, LOF/OneClassSVM/MLPAutoencoder benchmarks, validation thresholding, held-out &
time-forward evaluation, perturbation explainability, error analysis, checksummed artifacts,
model reload verification, drift checks, and offline batch inference.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd
import pyarrow
import scipy
import sklearn

ML_SRC = Path(__file__).resolve().parents[2]
ML_ROOT = ML_SRC.parent
REPO_ROOT = ML_ROOT.parent
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from ml.anomaly.artifacts import load_verified_artifact_bundle, save_artifact_bundle
from ml.anomaly.baselines import StatisticalBaselineSuite
from ml.anomaly.dataset_profiles import build_research_profile_bundle
from ml.anomaly.eda import run_eda
from ml.anomaly.error_analysis import analyze_errors
from ml.anomaly.explainability import explain_record
from ml.anomaly.features_v2 import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    AnomalyFeaturePipeline,
    save_feature_correlation_plot,
)
from ml.anomaly.inference import run_batch_inference
from ml.anomaly.mlops import compute_drift_report
from ml.anomaly.models import (
    bounded_iforest_search,
    evaluate_scores,
    run_alternative_models,
    select_thresholds_on_validation,
)


def _git_revision() -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return res.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def main(profile: str = "medium", seed: int = 2026) -> dict[str, Any]:
    reports_dir = ML_ROOT / "reports" / "anomalylab"
    reports_dir.mkdir(parents=True, exist_ok=True)
    artifact_dir = ML_ROOT / "artifacts" / "anomalylab" / "exp_15_5_001"

    # 1. Profile inventory check (small & standard counts) + primary profile build
    small_b = build_research_profile_bundle(ML_ROOT, profile="small", seed=seed)
    std_b = build_research_profile_bundle(ML_ROOT, profile="standard", seed=seed)
    bundle = build_research_profile_bundle(ML_ROOT, profile=profile, seed=seed)
    assert not bundle.leakage_check["leakage_detected"], "Split leakage detected!"

    # 2. EDA
    eda_summary = run_eda(bundle, reports_dir)

    # 3. Feature engineering (FIT STRICTLY ON TRAIN)
    pipe = AnomalyFeaturePipeline()
    pipe.fit(bundle.splits["train"], bundle.grants, bundle.receipts, bundle.allocations)

    X_train_raw, meta_train = pipe.transform_records(
        bundle.splits["train"], bundle.grants, bundle.receipts, bundle.allocations
    )
    X_val_raw, meta_val = pipe.transform_records(
        bundle.splits["val"], bundle.grants, bundle.receipts, bundle.allocations
    )
    X_test_raw, meta_test = pipe.transform_records(
        bundle.splits["test"], bundle.grants, bundle.receipts, bundle.allocations
    )

    X_train = pipe.transform_matrix(X_train_raw)
    X_val = pipe.transform_matrix(X_val_raw)
    X_test = pipe.transform_matrix(X_test_raw)

    train_labels = [m["label"] for m in meta_train]
    val_labels = [m["label"] for m in meta_val]
    test_labels = [m["label"] for m in meta_test]

    corr_matrix = save_feature_correlation_plot(
        X_train_raw, list(FEATURE_NAMES), reports_dir / "plots" / "feature_correlation_heatmap.png"
    )

    # Separate time-forward split evaluation
    pipe_time = AnomalyFeaturePipeline()
    pipe_time.fit(bundle.time_forward_split["train_time"], bundle.grants, bundle.receipts, bundle.allocations)
    X_time_tr_raw, _ = pipe_time.transform_records(
        bundle.time_forward_split["train_time"], bundle.grants, bundle.receipts, bundle.allocations
    )
    X_time_te_raw, meta_time_te = pipe_time.transform_records(
        bundle.time_forward_split["test_time"], bundle.grants, bundle.receipts, bundle.allocations
    )
    X_time_tr = pipe_time.transform_matrix(X_time_tr_raw)
    X_time_te = pipe_time.transform_matrix(X_time_te_raw)
    time_te_labels = [m["label"] for m in meta_time_te]

    # 4. Statistical Baselines (Z-score, IQR, MAD)
    idx_f02 = list(FEATURE_NAMES).index("F02_log_amount")
    stat_suite = StatisticalBaselineSuite().fit(X_train_raw[:, idx_f02], [m["category"] for m in meta_train])
    val_stat_scores = stat_suite.score(X_val_raw[:, idx_f02], [m["category"] for m in meta_val])
    test_stat_scores = stat_suite.score(X_test_raw[:, idx_f02], [m["category"] for m in meta_test])

    baseline_results: dict[str, Any] = {}
    for bname in ("z_score", "iqr", "mad"):
        t0 = time.perf_counter()
        val_t = select_thresholds_on_validation(val_labels, val_stat_scores[bname])
        t1 = time.perf_counter()
        test_m = evaluate_scores(test_labels, test_stat_scores[bname], val_t["selected_threshold"])
        inf_ms = (time.perf_counter() - t1) * 1000.0
        baseline_results[bname] = {
            "val_threshold_selection": val_t,
            "val": val_t["policies"][val_t["selected_policy"]],
            "test": test_m,
            "test_inference_ms": round(inf_ms, 2),
        }

    # 5. Bounded IsolationForest Hyperparameter Search (validation ONLY)
    best_if, best_if_cfg, if_trials = bounded_iforest_search(X_train, X_val, val_labels, seed=42)

    # Multi-seed stability for best config
    multiseed_if: list[dict[str, Any]] = []
    for s in (42, 101, 202):
        from sklearn.ensemble import IsolationForest

        tracemalloc.start()
        t0 = time.perf_counter()
        m = IsolationForest(
            n_estimators=best_if_cfg["n_estimators"],
            max_samples=best_if_cfg["max_samples"],
            max_features=best_if_cfg["max_features"],
            bootstrap=best_if_cfg["bootstrap"],
            contamination="auto",
            random_state=s,
            n_jobs=1,
        )
        m.fit(X_train)
        tr_ms = (time.perf_counter() - t0) * 1000.0
        vs = -m.decision_function(X_val)
        vt = select_thresholds_on_validation(val_labels, vs)
        t1 = time.perf_counter()
        ts = -m.decision_function(X_test)
        te_ms = (time.perf_counter() - t1) * 1000.0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        multiseed_if.append(
            {
                "seed": s,
                "train_ms": round(tr_ms, 2),
                "test_inference_ms": round(te_ms, 2),
                "peak_memory_mb": round(peak / (1024 * 1024), 2),
                "val": vt["policies"][vt["selected_policy"]],
                "test": evaluate_scores(test_labels, ts, vt["selected_threshold"]),
                "threshold_selection": vt,
            }
        )

    primary_if_val = multiseed_if[0]["val"]
    primary_if_test = multiseed_if[0]["test"]
    primary_if_thresh = multiseed_if[0]["threshold_selection"]

    # Time-forward evaluation for IsolationForest best config
    from sklearn.ensemble import IsolationForest

    if_time = IsolationForest(
        n_estimators=best_if_cfg["n_estimators"],
        max_samples=best_if_cfg["max_samples"],
        max_features=best_if_cfg["max_features"],
        bootstrap=best_if_cfg["bootstrap"],
        contamination="auto",
        random_state=42,
        n_jobs=1,
    ).fit(X_time_tr)
    time_te_scores = -if_time.decision_function(X_time_te)
    time_forward_eval = evaluate_scores(
        time_te_labels, time_te_scores, primary_if_thresh["selected_threshold"]
    )

    # 6. Alternative models (LOF, OneClassSVM, MLPAutoencoder)
    alt_results = run_alternative_models(X_train, X_val, val_labels, X_test, test_labels, seed=42)

    # 7. Model Comparison (validation AP objective — honest selection)
    comparison: dict[str, dict[str, Any]] = {
        "z_score": {"val_ap": baseline_results["z_score"]["val"]["average_precision"], "val_f1": baseline_results["z_score"]["val"]["f1"], "test_ap": baseline_results["z_score"]["test"]["average_precision"], "test_f1": baseline_results["z_score"]["test"]["f1"], "test_roc_auc": baseline_results["z_score"]["test"]["roc_auc"], "test_legit_fpr": baseline_results["z_score"]["test"]["legitimate_unusual"]["fpr"]},
        "iqr": {"val_ap": baseline_results["iqr"]["val"]["average_precision"], "val_f1": baseline_results["iqr"]["val"]["f1"], "test_ap": baseline_results["iqr"]["test"]["average_precision"], "test_f1": baseline_results["iqr"]["test"]["f1"], "test_roc_auc": baseline_results["iqr"]["test"]["roc_auc"], "test_legit_fpr": baseline_results["iqr"]["test"]["legitimate_unusual"]["fpr"]},
        "mad": {"val_ap": baseline_results["mad"]["val"]["average_precision"], "val_f1": baseline_results["mad"]["val"]["f1"], "test_ap": baseline_results["mad"]["test"]["average_precision"], "test_f1": baseline_results["mad"]["test"]["f1"], "test_roc_auc": baseline_results["mad"]["test"]["roc_auc"], "test_legit_fpr": baseline_results["mad"]["test"]["legitimate_unusual"]["fpr"]},
        "isolation_forest": {"val_ap": primary_if_val["average_precision"], "val_f1": primary_if_val["f1"], "test_ap": primary_if_test["average_precision"], "test_f1": primary_if_test["f1"], "test_roc_auc": primary_if_test["roc_auc"], "test_legit_fpr": primary_if_test["legitimate_unusual"]["fpr"]},
        "local_outlier_factor": {"val_ap": alt_results["local_outlier_factor"]["val"]["average_precision"], "val_f1": alt_results["local_outlier_factor"]["val"]["f1"], "test_ap": alt_results["local_outlier_factor"]["test"]["average_precision"], "test_f1": alt_results["local_outlier_factor"]["test"]["f1"], "test_roc_auc": alt_results["local_outlier_factor"]["test"]["roc_auc"], "test_legit_fpr": alt_results["local_outlier_factor"]["test"]["legitimate_unusual"]["fpr"]},
        "one_class_svm": {"val_ap": alt_results["one_class_svm"]["val"]["average_precision"], "val_f1": alt_results["one_class_svm"]["val"]["f1"], "test_ap": alt_results["one_class_svm"]["test"]["average_precision"], "test_f1": alt_results["one_class_svm"]["test"]["f1"], "test_roc_auc": alt_results["one_class_svm"]["test"]["roc_auc"], "test_legit_fpr": alt_results["one_class_svm"]["test"]["legitimate_unusual"]["fpr"]},
        "mlp_autoencoder": {"val_ap": alt_results["mlp_autoencoder"]["val"]["average_precision"], "val_f1": alt_results["mlp_autoencoder"]["val"]["f1"], "test_ap": alt_results["mlp_autoencoder"]["test"]["average_precision"], "test_f1": alt_results["mlp_autoencoder"]["test"]["f1"], "test_roc_auc": alt_results["mlp_autoencoder"]["test"]["roc_auc"], "test_legit_fpr": alt_results["mlp_autoencoder"]["test"]["legitimate_unusual"]["fpr"]},
    }
    preferred_model_name = max(comparison.items(), key=lambda kv: kv[1]["val_ap"])[0]

    # 8. Explainability & Error Analysis on IsolationForest held-out test predictions
    test_if_scores = -best_if.decision_function(X_test)
    train_if_scores = -best_if.decision_function(X_train)
    top_test_idx = [int(i) for i in np.argsort(-test_if_scores)[:5]]
    sample_explanations = [
        explain_record(best_if, pipe, X_test_raw[idx], X_test[idx], meta_test[idx], top_k=5)
        for idx in top_test_idx
    ]
    error_report = analyze_errors(
        test_labels, test_if_scores, primary_if_thresh["selected_threshold"], X_test_raw, meta_test, list(FEATURE_NAMES)
    )
    drift_report = compute_drift_report(
        X_train_raw, X_test_raw, list(FEATURE_NAMES), train_if_scores, test_if_scores
    )

    # 9. Save verified artifact bundle & verify deterministic reload
    split_checksums = {
        k: hashlib.sha256(json.dumps(v, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        for k, v in bundle.splits.items()
    }
    manifest = save_artifact_bundle(
        artifact_dir=artifact_dir,
        model=best_if,
        pipeline=pipe,
        feature_schema={"schema_version": FEATURE_SCHEMA_VERSION, "features": list(FEATURE_NAMES), "n_features": len(FEATURE_NAMES)},
        threshold_config=primary_if_thresh,
        training_config={
            "experiment_id": "exp_15_5_001",
            "model_type": "IsolationForest",
            "model_version": "15.5.0",
            "hyperparameters": best_if_cfg,
            "random_seed": 42,
            "profile": profile,
            "git_revision": _git_revision(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        evaluation_metrics={"validation": primary_if_val, "test": primary_if_test, "time_forward": time_forward_eval},
        dataset_refs={"source_sha256": bundle.source_sha256, "split_checksums": split_checksums, "label_counts": bundle.label_counts},
        runtime_env={
            "python": platform.python_version(),
            "os": platform.platform(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
            "scipy": scipy.__version__,
            "pyarrow": pyarrow.__version__,
            "matplotlib": matplotlib.__version__,
            "joblib": joblib.__version__,
            "shap": None,
            "optuna": None,
        },
    )

    reloaded_model, reloaded_pipe, _ = load_verified_artifact_bundle(artifact_dir)
    reloaded_scores = -reloaded_model.decision_function(reloaded_pipe.transform_matrix(X_test_raw))
    reload_max_diff = float(np.max(np.abs(test_if_scores - reloaded_scores)))
    assert reload_max_diff < 1e-12, f"Reload reproducibility failed: {reload_max_diff}"

    # 10. Batch inference on held-out test set
    batch_summary = run_batch_inference(
        artifact_dir=artifact_dir,
        expenditures=bundle.splits["test"],
        grants=bundle.grants,
        receipts=bundle.receipts,
        allocations=bundle.allocations,
        output_dir=reports_dir,
        max_explain_top=15,
    )

    full_report = {
        "phase": "15.5",
        "experiment_id": "exp_15_5_001",
        "profile_inventory": {
            "small_posted": sum(v["total_posted"] for v in small_b.label_counts.values()),
            "medium_posted": sum(v["total_posted"] for v in bundle.label_counts.values()),
            "standard_posted": sum(v["total_posted"] for v in std_b.label_counts.values()),
        },
        "eda_summary": eda_summary,
        "feature_count": len(FEATURE_NAMES),
        "feature_names": list(FEATURE_NAMES),
        "correlation_matrix_sample_keys": list(corr_matrix.keys()),
        "leakage_check": bundle.leakage_check,
        "time_forward_cutoff_date": bundle.time_forward_split["cutoff_date"],
        "time_forward_counts": {"train_time": len(bundle.time_forward_split["train_time"]), "test_time": len(time_te_labels)},
        "statistical_baselines": baseline_results,
        "isolation_forest": {
            "best_config": best_if_cfg,
            "tuning_trials": if_trials,
            "multiseed": multiseed_if,
            "time_forward_test": time_forward_eval,
        },
        "alternative_models": alt_results,
        "model_comparison": comparison,
        "preferred_model_by_val_ap": preferred_model_name,
        "sample_explanations": sample_explanations,
        "error_analysis": error_report,
        "drift_report": drift_report,
        "artifact_manifest": manifest,
        "reload_max_abs_diff": reload_max_diff,
        "batch_inference": batch_summary,
        "shap_status": "NOT_INSTALLED_EVALUATED_PERTURBATION_USED",
        "optuna_status": "NOT_INSTALLED_BOUNDED_SEARCH_USED",
    }

    (reports_dir / "anomalylab_full_report.json").write_text(json.dumps(full_report, indent=2), encoding="utf-8")
    (REPO_ROOT / "ANOMALYLAB_EXPERIMENT_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return full_report


if __name__ == "__main__":
    res = main()
    print(
        json.dumps(
            {
                "experiment_id": res["experiment_id"],
                "profile_inventory": res["profile_inventory"],
                "preferred_model_by_val_ap": res["preferred_model_by_val_ap"],
                "best_if_cfg": res["isolation_forest"]["best_config"],
                "if_test": res["isolation_forest"]["multiseed"][0]["test"],
                "model_comparison": res["model_comparison"],
                "reload_max_abs_diff": res["reload_max_abs_diff"],
            },
            indent=2,
        )
    )
