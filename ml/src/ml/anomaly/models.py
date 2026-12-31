"""
ml/anomaly/models.py — Isolation Forest, alternative anomaly models, tuning, thresholding & evaluation.

Score convention: higher score = more anomalous (for IsolationForest/LOF/OCSVM: -decision_function(X)).
Scores are experimental research rankings only — NEVER fraud probabilities or NGO risk ratings.
"""
from __future__ import annotations

import time
import tracemalloc
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import auc, average_precision_score, precision_recall_curve, roc_auc_score
from sklearn.neighbors import LocalOutlierFactor
from sklearn.neural_network import MLPRegressor
from sklearn.svm import OneClassSVM


def evaluate_scores(
    labels: list[str],
    scores: np.ndarray,
    threshold: float,
    positive_label: str = "injected_anomaly",
    k_values: tuple[int, ...] = (25, 50),
) -> dict[str, Any]:
    """Compute exact held-out / validation metrics including confusion matrix, AP, PR-AUC, ROC-AUC, and legit_unusual FPR."""
    y_true = np.asarray([1 if lbl == positive_label else 0 for lbl in labels], dtype=np.int32)
    y_pred = (scores >= threshold).astype(np.int32)

    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    has_both = len(np.unique(y_true)) == 2
    ap = float(average_precision_score(y_true, scores)) if has_both else 0.0
    roc_auc = float(roc_auc_score(y_true, scores)) if has_both else 0.0
    if has_both:
        prec_curve, rec_curve, _ = precision_recall_curve(y_true, scores)
        pr_auc = float(auc(rec_curve, prec_curve))
    else:
        pr_auc = 0.0

    order = np.argsort(-scores)
    top_k: dict[str, dict[str, float]] = {}
    total_pos = max(1, int(np.sum(y_true)))
    for k in k_values:
        k_eff = min(k, len(y_true))
        if k_eff > 0:
            hits = int(np.sum(y_true[order[:k_eff]]))
            top_k[f"k_{k}"] = {
                "precision_at_k": round(hits / k_eff, 4),
                "recall_at_k": round(hits / total_pos, 4),
            }

    legit_mask = np.asarray([lbl == "legitimate_unusual" for lbl in labels], dtype=bool)
    n_legit = int(np.sum(legit_mask))
    legit_flagged = int(np.sum(y_pred[legit_mask] == 1)) if n_legit > 0 else 0
    legit_fpr = (legit_flagged / n_legit) if n_legit > 0 else 0.0

    unk_mask = np.asarray([lbl == "unknown" for lbl in labels], dtype=bool)
    n_unk = int(np.sum(unk_mask))
    unk_flagged = int(np.sum(y_pred[unk_mask] == 1)) if n_unk > 0 else 0

    return {
        "n_records": len(labels),
        "n_positives": int(np.sum(y_true)),
        "threshold": round(float(threshold), 6),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "average_precision": round(ap, 4),
        "pr_auc": round(pr_auc, 4),
        "roc_auc": round(roc_auc, 4),
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
        "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "top_k": top_k,
        "legitimate_unusual": {
            "count": n_legit,
            "flagged": legit_flagged,
            "fpr": round(legit_fpr, 4),
        },
        "unknown_transactions": {
            "count": n_unk,
            "flagged": unk_flagged,
        },
    }


def select_thresholds_on_validation(
    val_labels: list[str],
    val_scores: np.ndarray,
    max_fpr: float = 0.05,
    review_capacity_frac: float = 0.05,
) -> dict[str, Any]:
    """
    Evaluate 4 threshold policies strictly on validation data:
      1. percentile_95
      2. review_capacity_5pct
      3. fpr_constrained_5pct (maximizes recall while non-anomaly FPR <= max_fpr)
      4. val_f1_max (maximizes validation F1)
    """
    candidates: dict[str, float] = {}
    candidates["percentile_95"] = float(np.percentile(val_scores, 95.0))
    k_cap = max(1, int(round(len(val_scores) * review_capacity_frac)))
    candidates["review_capacity_5pct"] = float(np.sort(val_scores)[::-1][min(k_cap - 1, len(val_scores) - 1)])

    y_true = np.asarray([1 if lbl == "injected_anomaly" else 0 for lbl in val_labels], dtype=np.int32)
    quantiles = np.unique(np.percentile(val_scores, np.linspace(50.0, 99.5, 80)))

    best_f1 = -1.0
    best_f1_t = candidates["percentile_95"]
    best_fpr_rec = -1.0
    best_fpr_t = candidates["percentile_95"]

    for t in quantiles:
        pred = (val_scores >= t).astype(np.int32)
        tp = int(np.sum((y_true == 1) & (pred == 1)))
        fp = int(np.sum((y_true == 0) & (pred == 1)))
        fn = int(np.sum((y_true == 1) & (pred == 0)))
        tn = int(np.sum((y_true == 0) & (pred == 0)))
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_f1_t = float(t)
        if fpr <= max_fpr and rec > best_fpr_rec:
            best_fpr_rec = rec
            best_fpr_t = float(t)

    candidates["fpr_constrained_5pct"] = best_fpr_t
    candidates["val_f1_max"] = best_f1_t

    policy_evals = {
        name: evaluate_scores(val_labels, val_scores, thresh)
        for name, thresh in candidates.items()
    }
    # Select val_f1_max if FPR <= 0.08, else fpr_constrained_5pct
    chosen = "val_f1_max" if policy_evals["val_f1_max"]["false_positive_rate"] <= 0.08 else "fpr_constrained_5pct"
    return {
        "threshold_version": "15.5.0",
        "selected_policy": chosen,
        "selected_threshold": round(candidates[chosen], 6),
        "policies": policy_evals,
        "disclaimer": "Experimental research threshold derived from synthetic validation data only; not a regulatory or government compliance threshold.",
    }


def bounded_iforest_search(
    X_train: np.ndarray,
    X_val: np.ndarray,
    val_labels: list[str],
    seed: int = 42,
) -> tuple[IsolationForest, dict[str, Any], list[dict[str, Any]]]:
    """
    Bounded hyperparameter search over IsolationForest on validation Average Precision.
    Covers n_estimators (100,200,300,500), max_samples (128,256,512,auto),
    max_features (0.5,0.75,1.0), and bootstrap (False,True).
    """
    configs: list[dict[str, Any]] = [
        {"n_estimators": 100, "max_samples": 128, "max_features": 0.5, "bootstrap": False},
        {"n_estimators": 100, "max_samples": 256, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 100, "max_samples": "auto", "max_features": 1.0, "bootstrap": False},
        {"n_estimators": 200, "max_samples": 128, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 200, "max_samples": 256, "max_features": 0.5, "bootstrap": False},
        {"n_estimators": 200, "max_samples": 256, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 200, "max_samples": 256, "max_features": 1.0, "bootstrap": False},
        {"n_estimators": 200, "max_samples": 512, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 200, "max_samples": 512, "max_features": 1.0, "bootstrap": True},
        {"n_estimators": 300, "max_samples": 256, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 300, "max_samples": 512, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 300, "max_samples": 512, "max_features": 1.0, "bootstrap": False},
        {"n_estimators": 300, "max_samples": "auto", "max_features": 0.75, "bootstrap": True},
        {"n_estimators": 500, "max_samples": 256, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 500, "max_samples": 512, "max_features": 0.75, "bootstrap": False},
        {"n_estimators": 500, "max_samples": 512, "max_features": 1.0, "bootstrap": True},
    ]

    trials: list[dict[str, Any]] = []
    best_ap = -1.0
    best_model: IsolationForest | None = None
    best_cfg: dict[str, Any] = {}

    for idx, cfg in enumerate(configs):
        t0 = time.perf_counter()
        model = IsolationForest(
            n_estimators=cfg["n_estimators"],
            max_samples=cfg["max_samples"],
            max_features=cfg["max_features"],
            bootstrap=cfg["bootstrap"],
            contamination="auto",
            random_state=seed,
            n_jobs=1,
        )
        model.fit(X_train)
        train_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        val_scores = -model.decision_function(X_val)
        inf_ms = (time.perf_counter() - t1) * 1000.0

        tinfo = select_thresholds_on_validation(val_labels, val_scores)
        val_metrics = tinfo["policies"][tinfo["selected_policy"]]
        trial_rec = {
            "trial_id": idx + 1,
            "config": cfg,
            "seed": seed,
            "train_ms": round(train_ms, 2),
            "val_inference_ms": round(inf_ms, 2),
            "val_average_precision": val_metrics["average_precision"],
            "val_pr_auc": val_metrics["pr_auc"],
            "val_roc_auc": val_metrics["roc_auc"],
            "val_f1": val_metrics["f1"],
            "val_fpr": val_metrics["false_positive_rate"],
            "val_legit_unusual_fpr": val_metrics["legitimate_unusual"]["fpr"],
        }
        trials.append(trial_rec)

        if val_metrics["average_precision"] > best_ap:
            best_ap = val_metrics["average_precision"]
            best_model = model
            best_cfg = cfg

    assert best_model is not None
    return best_model, best_cfg, trials


def run_alternative_models(
    X_train: np.ndarray,
    X_val: np.ndarray,
    val_labels: list[str],
    X_test: np.ndarray,
    test_labels: list[str],
    seed: int = 42,
) -> dict[str, Any]:
    """Train & evaluate LocalOutlierFactor (novelty=True), OneClassSVM, and MLP Autoencoder on CPU."""
    results: dict[str, Any] = {}

    # 1. LOF (novelty=True)
    tracemalloc.start()
    t0 = time.perf_counter()
    lof = LocalOutlierFactor(n_neighbors=20, novelty=True, n_jobs=1)
    lof.fit(X_train)
    train_ms = (time.perf_counter() - t0) * 1000.0
    t1 = time.perf_counter()
    val_scores = -lof.decision_function(X_val)
    val_t = select_thresholds_on_validation(val_labels, val_scores)
    t2 = time.perf_counter()
    test_scores = -lof.decision_function(X_test)
    inf_ms = (time.perf_counter() - t2) * 1000.0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    results["local_outlier_factor"] = {
        "config": {"n_neighbors": 20, "novelty": True},
        "train_ms": round(train_ms, 2),
        "test_inference_ms": round(inf_ms, 2),
        "peak_memory_mb": round(peak / (1024 * 1024), 2),
        "val": val_t["policies"][val_t["selected_policy"]],
        "test": evaluate_scores(test_labels, test_scores, val_t["selected_threshold"]),
    }

    # 2. One-Class SVM (rbf, bounded subsample <= 4000 train rows for O(N^2) CPU budget)
    rng = np.random.default_rng(seed)
    sub_idx = rng.choice(len(X_train), size=min(4000, len(X_train)), replace=False)
    tracemalloc.start()
    t0 = time.perf_counter()
    ocsvm = OneClassSVM(kernel="rbf", nu=0.05, gamma="scale")
    ocsvm.fit(X_train[sub_idx])
    train_ms = (time.perf_counter() - t0) * 1000.0
    val_scores = -ocsvm.decision_function(X_val)
    val_t = select_thresholds_on_validation(val_labels, val_scores)
    t2 = time.perf_counter()
    test_scores = -ocsvm.decision_function(X_test)
    inf_ms = (time.perf_counter() - t2) * 1000.0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    results["one_class_svm"] = {
        "config": {"kernel": "rbf", "nu": 0.05, "train_subsample": int(len(sub_idx))},
        "train_ms": round(train_ms, 2),
        "test_inference_ms": round(inf_ms, 2),
        "peak_memory_mb": round(peak / (1024 * 1024), 2),
        "val": val_t["policies"][val_t["selected_policy"]],
        "test": evaluate_scores(test_labels, test_scores, val_t["selected_threshold"]),
    }

    # 3. CPU MLP Autoencoder (reconstruction MSE)
    tracemalloc.start()
    t0 = time.perf_counter()
    ae = MLPRegressor(
        hidden_layer_sizes=(8, 4, 8),
        activation="relu",
        max_iter=150,
        random_state=seed,
        early_stopping=True,
    )
    ae.fit(X_train, X_train)
    train_ms = (time.perf_counter() - t0) * 1000.0
    val_recon = ae.predict(X_val)
    val_scores = np.mean((X_val - val_recon) ** 2, axis=1)
    val_t = select_thresholds_on_validation(val_labels, val_scores)
    t2 = time.perf_counter()
    test_recon = ae.predict(X_test)
    test_scores = np.mean((X_test - test_recon) ** 2, axis=1)
    inf_ms = (time.perf_counter() - t2) * 1000.0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    results["mlp_autoencoder"] = {
        "config": {"hidden_layer_sizes": [8, 4, 8], "max_iter": 60, "random_state": seed},
        "train_ms": round(train_ms, 2),
        "test_inference_ms": round(inf_ms, 2),
        "peak_memory_mb": round(peak / (1024 * 1024), 2),
        "val": val_t["policies"][val_t["selected_policy"]],
        "test": evaluate_scores(test_labels, test_scores, val_t["selected_threshold"]),
    }

    return results
