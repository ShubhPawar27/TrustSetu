"""
ml/anomaly/eda.py — Exploratory Data Analysis & Matplotlib visualizations for AnomalyLab.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.anomaly.dataset_profiles import ProfileBundle


def run_eda(bundle: ProfileBundle, output_dir: Path) -> dict[str, Any]:
    """Run EDA on posted research transactions and save actual PNG plots + JSON summary."""
    output_dir.mkdir(parents=True, exist_ok=True)
    plots_dir = output_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    posted = [e for e in bundle.expenditures if e.get("status") == "posted"]
    df = pd.DataFrame(posted)
    df["amount_float"] = df["amount"].astype(float)
    df["log_amount"] = np.log1p(df["amount_float"])
    df["has_invoice"] = df["invoice_reference"].notna().astype(int)
    df["exp_month"] = df["expenditure_date"].astype(str).str.slice(0, 7)

    grants_df = pd.DataFrame(bundle.grants)
    grants_df["award_float"] = grants_df["award_amount"].astype(float)

    # 1. Amount histogram (log scale)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for lbl, color in [("ordinary", "#2563eb"), ("injected_anomaly", "#dc2626"), ("legitimate_unusual", "#d97706")]:
        sub = df.loc[df["label"] == lbl, "log_amount"]
        if len(sub) > 0:
            ax.hist(sub, bins=30, alpha=0.55, label=f"{lbl} (n={len(sub)})", color=color)
    ax.set_title(f"Transaction Log-Amount Distribution ({bundle.profile_name})")
    ax.set_xlabel("ln(1 + amount INR)")
    ax.set_ylabel("Count")
    ax.legend(fontsize=8)
    fig.tight_layout()
    hist_path = plots_dir / "amount_histogram.png"
    fig.savefig(hist_path, dpi=140)
    plt.close(fig)

    # 2. Box plot by category
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    cats = sorted(df["category"].unique().tolist())
    data_by_cat = [df.loc[df["category"] == c, "log_amount"].values for c in cats]
    ax.boxplot(data_by_cat, tick_labels=cats, showfliers=True)
    ax.set_title(f"Log-Amount Distribution by Category ({bundle.profile_name})")
    ax.set_ylabel("ln(1 + amount INR)")
    fig.tight_layout()
    box_path = plots_dir / "amount_boxplot_by_category.png"
    fig.savefig(box_path, dpi=140)
    plt.close(fig)

    # 3. Scenario distribution
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    scen_counts = df["scenario_code"].value_counts()
    scen_counts.plot(kind="bar", ax=ax, color="#0f766e")
    ax.set_title(f"Scenario & Label Counts ({bundle.profile_name})")
    ax.set_ylabel("Transaction Count")
    plt.xticks(rotation=30, ha="right", fontsize=8)
    fig.tight_layout()
    scen_path = plots_dir / "scenario_distribution.png"
    fig.savefig(scen_path, dpi=140)
    plt.close(fig)

    # 4. Temporal distribution (monthly volume)
    fig, ax = plt.subplots(figsize=(9, 4.0))
    monthly = df.groupby("exp_month").size().sort_index()
    monthly.plot(kind="line", marker="o", ax=ax, color="#1d4ed8")
    ax.set_title(f"Monthly Posted Transaction Volume ({bundle.profile_name})")
    ax.set_ylabel("Transactions")
    ax.set_xlabel("Month")
    plt.xticks(rotation=45, ha="right", fontsize=7)
    fig.tight_layout()
    temp_path = plots_dir / "temporal_distribution.png"
    fig.savefig(temp_path, dpi=140)
    plt.close(fig)

    # Missing value & summary stats
    missing_rates = {col: round(float(df[col].isna().mean()), 6) for col in df.columns}
    cat_dist = {k: int(v) for k, v in df["category"].value_counts().to_dict().items()}
    tx_per_grant = df.groupby("grant_id").size()

    summary: dict[str, Any] = {
        "profile": bundle.profile_name,
        "seed": bundle.seed,
        "source_sha256": bundle.source_sha256,
        "counts": {
            "organizations": len(bundle.organizations),
            "grants": len(bundle.grants),
            "receipts": len(bundle.receipts),
            "allocations": len(bundle.allocations),
            "expenditures_all": len(bundle.expenditures),
            "expenditures_posted": len(posted),
        },
        "label_counts": bundle.label_counts,
        "scenario_counts": {k: int(v) for k, v in df["scenario_code"].value_counts().to_dict().items()},
        "category_distribution": cat_dist,
        "missing_value_rates": missing_rates,
        "amount_inr_summary": {
            "min": round(float(df["amount_float"].min()), 2),
            "p25": round(float(df["amount_float"].quantile(0.25)), 2),
            "median": round(float(df["amount_float"].median()), 2),
            "mean": round(float(df["amount_float"].mean()), 2),
            "p75": round(float(df["amount_float"].quantile(0.75)), 2),
            "p95": round(float(df["amount_float"].quantile(0.95)), 2),
            "max": round(float(df["amount_float"].max()), 2),
        },
        "grant_award_summary": {
            "min": round(float(grants_df["award_float"].min()), 2),
            "median": round(float(grants_df["award_float"].median()), 2),
            "max": round(float(grants_df["award_float"].max()), 2),
        },
        "tx_per_grant_summary": {
            "min": int(tx_per_grant.min()),
            "median": float(tx_per_grant.median()),
            "max": int(tx_per_grant.max()),
        },
        "plots": [str(hist_path), str(box_path), str(scen_path), str(temp_path)],
    }

    (output_dir / "eda_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
