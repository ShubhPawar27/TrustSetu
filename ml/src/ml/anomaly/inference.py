"""
ml/anomaly/inference.py — Offline research batch inference pipeline for AnomalyLab.

Produces CSV, Parquet, and JSON research candidate outputs strictly in ml/reports/anomalylab/.
Never writes into authoritative financial tables or creates reviewer cases.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd

from ml.anomaly.artifacts import load_verified_artifact_bundle
from ml.anomaly.explainability import explain_record


def run_batch_inference(
    artifact_dir: Path,
    expenditures: list[dict[str, Any]],
    grants: list[dict[str, Any]],
    receipts: list[dict[str, Any]],
    allocations: list[dict[str, Any]],
    output_dir: Path,
    max_explain_top: int = 20,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    model, pipeline, threshold_cfg = load_verified_artifact_bundle(artifact_dir)
    threshold = float(threshold_cfg["selected_threshold"])

    X_raw, meta_rows = pipeline.transform_records(
        expenditures, grants=grants, receipts=receipts, allocations=allocations, fit_scaler=False
    )
    X_scaled = pipeline.transform_matrix(X_raw)
    scores = -model.decision_function(X_scaled)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    rows: list[dict[str, Any]] = []
    for i, (sc, meta) in enumerate(zip(scores, meta_rows)):
        rows.append(
            {
                "expenditure_id": meta["expenditure_id"],
                "org_id": meta["org_id"],
                "grant_id": meta["grant_id"],
                "category": meta["category"],
                "amount_inr": meta["amount_inr"],
                "amount_paise": meta["amount_paise"],
                "expenditure_date": meta["expenditure_date"],
                "label": meta["label"],
                "anomaly_score": round(float(sc), 6),
                "candidate_flagged": bool(sc >= threshold),
                "threshold_used": threshold,
                "is_synthetic_research_only": True,
            }
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    csv_path = output_dir / "batch_predictions.csv"
    pq_path = output_dir / "batch_predictions.parquet"
    json_path = output_dir / "batch_predictions_summary.json"

    df.to_csv(csv_path, index=False)
    df.to_parquet(pq_path, index=False)

    # Explain top-N flagged candidates
    flagged_idx = [i for i, r in enumerate(rows) if r["candidate_flagged"]]
    flagged_idx.sort(key=lambda idx: rows[idx]["anomaly_score"], reverse=True)
    explanations = [
        explain_record(model, pipeline, X_raw[idx], X_scaled[idx], meta_rows[idx], top_k=5)
        for idx in flagged_idx[:max_explain_top]
    ]

    summary = {
        "records_scored": len(rows),
        "candidates_flagged": len(flagged_idx),
        "threshold_used": threshold,
        "latency_ms": round(latency_ms, 2),
        "csv_path": str(csv_path),
        "parquet_path": str(pq_path),
        "top_candidate_explanations": explanations,
        "disclaimer": "Offline synthetic research batch output only; never mutates financial ledger or creates review cases.",
    }
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
