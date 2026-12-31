"""
Step 07 AnomalyLab Comparative Experiment (`exp_15_7_002`).

Compares 6 leakage-free models on the EXACT same org-separated synthetic split
as `exp_15_5_001` (ZERO real-world claims; auto_retrain_enabled=false;
auto_promote_enabled=false; never modifies `exp_15_5_001`):
  1. MAD_Baseline (unsupervised robust statistical modified Z-score)
  2. IsolationForest_exp15_5_001 (baseline hyperparameters)
  3. LocalOutlierFactor_n35 (novelty=True)
  4. Unsupervised_IF_LOF_Ensemble (equal blend)
  5. Evidence_Aware_IF_Ensemble (IForest modulated softly by F15/F14/F09 context)
  6. Regularized_LogReg_Research (strictly org-separated supervised research upper bound)
"""
from __future__ import annotations

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import LocalOutlierFactor

ML_SRC = Path(__file__).resolve().parents[2]
ML_ROOT = ML_SRC.parent
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from ml.anomaly.baselines import StatisticalBaselineSuite
from ml.anomaly.dataset_profiles import build_research_profile_bundle
from ml.anomaly.features_v2 import FEATURE_NAMES, AnomalyFeaturePipeline
from ml.anomaly.models import evaluate_scores, select_thresholds_on_validation


def _norm_scores(ref: np.ndarray, target: np.ndarray) -> np.ndarray:
    lo, hi = float(np.percentile(ref, 1.0)), float(np.percentile(ref, 99.0))
    if hi - lo < 1e-12:
        return np.zeros_like(target, dtype=np.float64)
    return np.clip((target - lo) / (hi - lo), 0.0, 2.0)


def _eval_model(
    name: str,
    model_kind: str,
    val_labels: list[str],
    val_scores: np.ndarray,
    test_labels: list[str],
    test_scores: np.ndarray,
    train_ms: float,
    test_ms: float,
) -> dict[str, Any]:
    val_thresh = select_thresholds_on_validation(val_labels, val_scores, max_fpr=0.05)
    t_fpr = float(val_thresh["policies"]["fpr_constrained_5pct"]["threshold"])
    t_f1 = float(val_thresh["policies"]["val_f1_max"]["threshold"])

    return {
        "model": name,
        "kind": model_kind,
        "train_ms": round(train_ms, 2),
        "test_score_ms": round(test_ms, 2),
        "selected_threshold_fpr5": round(t_fpr, 6),
        "val_at_fpr5": evaluate_scores(val_labels, val_scores, t_fpr),
        "test_at_fpr5": evaluate_scores(test_labels, test_scores, t_fpr),
        "test_at_val_f1_max": evaluate_scores(test_labels, test_scores, t_f1),
    }


def _evidence_context_multiplier(X_raw: np.ndarray) -> np.ndarray:
    """
    Domain-grounded context multiplier for unsupervised IForest scores:
    - Documented invoice (F15=1), no duplicate (F14=0), within budget (F09<=1.0)
      softly reduces unusualness (0.45x, never zero).
    - Missing invoice (F15=0), duplicate invoice (F14>=1), or category overspend
      (F09>1.0) amplify score for human review prioritization.
    """
    f_list = list(FEATURE_NAMES)
    has_ev = np.nan_to_num(X_raw[:, f_list.index("F15_has_evidence_or_invoice")], nan=0.0)
    dup_cnt = np.nan_to_num(X_raw[:, f_list.index("F14_prev_matching_invoice_count")], nan=0.0)
    cat_util = np.nan_to_num(X_raw[:, f_list.index("F09_budget_category_utilization")], nan=0.0)

    mult = np.ones(len(has_ev), dtype=np.float64)
    documented_ok = (has_ev >= 0.5) & (dup_cnt < 1.0) & (cat_util <= 1.0)
    mult[documented_ok] = 0.45
    mult[has_ev < 0.5] *= 1.35
    mult[dup_cnt >= 1.0] *= 1.50
    mult[cat_util > 1.0] *= 1.25
    return mult


def main() -> dict[str, Any]:
    out_dir = ML_ROOT / "reports" / "anomalylab_step07"
    out_dir.mkdir(parents=True, exist_ok=True)

    bundle = build_research_profile_bundle(ML_ROOT, profile="medium", seed=2026)
    assert not bundle.leakage_check["leakage_detected"], "Split leakage detected!"

    pipe = AnomalyFeaturePipeline()
    pipe.fit(bundle.splits["train"], bundle.grants, bundle.receipts, bundle.allocations)

    X_train_raw, meta_train = pipe.transform_records(bundle.splits["train"], bundle.grants, bundle.receipts, bundle.allocations)
    X_val_raw, meta_val = pipe.transform_records(bundle.splits["val"], bundle.grants, bundle.receipts, bundle.allocations)
    X_test_raw, meta_test = pipe.transform_records(bundle.splits["test"], bundle.grants, bundle.receipts, bundle.allocations)

    X_train = pipe.transform_matrix(X_train_raw)
    X_val = pipe.transform_matrix(X_val_raw)
    X_test = pipe.transform_matrix(X_test_raw)

    y_tr_lbl = [str(m["label"]) for m in meta_train]
    y_va_lbl = [str(m["label"]) for m in meta_val]
    y_te_lbl = [str(m["label"]) for m in meta_test]

    results: list[dict[str, Any]] = []
    idx_f02 = list(FEATURE_NAMES).index("F02_log_amount")

    # 1. MAD robust statistical baseline
    t0 = time.perf_counter()
    mad_suite = StatisticalBaselineSuite().fit(X_train_raw[:, idx_f02], [str(m["category"]) for m in meta_train])
    t_mad = (time.perf_counter() - t0) * 1000.0
    mad_val = mad_suite.score(X_val_raw[:, idx_f02], [str(m["category"]) for m in meta_val])["mad"]
    t1 = time.perf_counter()
    mad_test = mad_suite.score(X_test_raw[:, idx_f02], [str(m["category"]) for m in meta_test])["mad"]
    results.append(_eval_model("MAD_Baseline", "statistical", y_va_lbl, mad_val, y_te_lbl, mad_test, t_mad, (time.perf_counter() - t1) * 1000.0))

    # 2. IsolationForest baseline (exp_15_5_001 config)
    t0 = time.perf_counter()
    iforest = IsolationForest(n_estimators=300, max_samples=512, max_features=0.75, bootstrap=False, random_state=42)
    iforest.fit(X_train)
    t_if = (time.perf_counter() - t0) * 1000.0
    if_val = -iforest.decision_function(X_val)
    t1 = time.perf_counter()
    if_test = -iforest.decision_function(X_test)
    results.append(_eval_model("IsolationForest_exp15_5_001", "unsupervised_ml", y_va_lbl, if_val, y_te_lbl, if_test, t_if, (time.perf_counter() - t1) * 1000.0))

    # 3. LocalOutlierFactor (novelty mode)
    t0 = time.perf_counter()
    lof = LocalOutlierFactor(n_neighbors=35, novelty=True, contamination="auto")
    lof.fit(X_train)
    t_lof = (time.perf_counter() - t0) * 1000.0
    lof_val = -lof.decision_function(X_val)
    t1 = time.perf_counter()
    lof_test = -lof.decision_function(X_test)
    results.append(_eval_model("LocalOutlierFactor_n35", "unsupervised_ml", y_va_lbl, lof_val, y_te_lbl, lof_test, t_lof, (time.perf_counter() - t1) * 1000.0))

    # 4. Unsupervised IF + LOF ensemble
    ens_val = 0.5 * _norm_scores(if_val, if_val) + 0.5 * _norm_scores(lof_val, lof_val)
    ens_test = 0.5 * _norm_scores(if_val, if_test) + 0.5 * _norm_scores(lof_val, lof_test)
    results.append(_eval_model("Unsupervised_IF_LOF_Ensemble", "unsupervised_ensemble", y_va_lbl, ens_val, y_te_lbl, ens_test, t_if + t_lof, 0.0))

    # 5. Evidence-Aware IForest Ensemble (context-modulated, never suppressing alerts to zero)
    ev_val = np.clip(_norm_scores(if_val, if_val), 0.01, 2.5) * _evidence_context_multiplier(X_val_raw)
    ev_test = np.clip(_norm_scores(if_val, if_test), 0.01, 2.5) * _evidence_context_multiplier(X_test_raw)
    results.append(_eval_model("Evidence_Aware_IF_Ensemble", "hybrid_unsupervised_context", y_va_lbl, ev_val, y_te_lbl, ev_test, t_if, 0.0))

    # 6. Supervised Regularized Logistic Regression (strictly org-separated research upper bound)
    y_tr_bin = np.asarray([1 if lbl == "injected_anomaly" else 0 for lbl in y_tr_lbl], dtype=np.int32)
    t0 = time.perf_counter()
    lr = LogisticRegression(C=0.5, class_weight="balanced", max_iter=1000, random_state=42)
    lr.fit(X_train, y_tr_bin)
    t_lr = (time.perf_counter() - t0) * 1000.0
    lr_val = lr.predict_proba(X_val)[:, 1]
    t1 = time.perf_counter()
    lr_test = lr.predict_proba(X_test)[:, 1]
    results.append(_eval_model("Regularized_LogReg_Research", "supervised_synthetic_upper_bound", y_va_lbl, lr_val, y_te_lbl, lr_test, t_lr, (time.perf_counter() - t1) * 1000.0))

    payload = {
        "experiment_id": "exp_15_7_002",
        "executed_at": datetime.now(tz=UTC).isoformat(),
        "dataset_profile": "medium",
        "is_synthetic": True,
        "leakage_check": bundle.leakage_check,
        "split_sizes": {"train": len(y_tr_lbl), "val": len(y_va_lbl), "test": len(y_te_lbl)},
        "feature_count": len(FEATURE_NAMES),
        "auto_retrain_enabled": False,
        "auto_promote_enabled": False,
        "production_deployment_allowed": False,
        "models": results,
    }
    out_file = out_dir / "exp_15_7_002_comparison.json"
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("=== ANOMALYLAB STEP 07 COMPARISON (HELD-OUT TEST @ val fpr<=0.05) ===")
    for m in results:
        te = m["test_at_fpr5"]
        print(
            f"{m['model']:32s} | prec={te['precision']:.3f} rec={te['recall']:.3f} "
            f"f1={te['f1']:.3f} pr_auc={te['pr_auc']:.3f} roc_auc={te['roc_auc']:.3f} "
            f"fpr={te['false_positive_rate']:.3f} legit_fpr={te['legitimate_unusual']['fpr']:.3f} "
            f"unk_flag={te['unknown_transactions']['flagged']}"
        )
    return payload


if __name__ == "__main__":
    main()
