"""
ml/anomaly/features_v2.py — Phase 15.5 16-feature financial engineering & leakage-free preprocessing.

Implements all 16 candidate transaction-level features without future-information leakage,
without org_id/personal identifiers, and without synthetic anomaly labels.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler

FEATURE_SCHEMA_VERSION = "15.5.0"

FEATURE_NAMES: tuple[str, ...] = (
    "F01_transaction_amount",
    "F02_log_amount",
    "F03_hist_comparable_median",
    "F04_amount_to_hist_median_ratio",
    "F05_hist_amount_deviation",
    "F06_rolling_tx_frequency_30d",
    "F07_award_utilization",
    "F08_received_fund_utilization",
    "F09_budget_category_utilization",
    "F10_hist_category_deviation",
    "F11_days_since_grant_start",
    "F12_days_until_grant_end",
    "F13_days_since_prev_comparable_tx",
    "F14_prev_matching_invoice_count",
    "F15_has_evidence_or_invoice",
    "F16_hist_correction_frequency",
)


def _median_and_mad(vals: list[Decimal]) -> tuple[Decimal | None, Decimal | None]:
    if not vals:
        return None, None
    s = sorted(vals)
    n = len(s)
    mid = n // 2
    med = s[mid] if n % 2 == 1 else (s[mid - 1] + s[mid]) / 2
    devs = sorted(abs(v - med) for v in s)
    mad = devs[mid] if n % 2 == 1 else (devs[mid - 1] + devs[mid]) / 2
    return med, (mad if mad > Decimal("0") else None)


class AnomalyFeaturePipeline:
    """
    Train-only statistical feature extractor + scikit-learn imputation/scaling pipeline.
    Preserves Decimal/paise precision for monetary ratios and returns None for undefined values.
    """

    def __init__(self) -> None:
        self.feature_names = list(FEATURE_NAMES)
        self.cat_stats: dict[str, dict[str, Decimal | None]] = {}
        self.org_correction_rates: dict[str, float] = {}
        self.global_median: Decimal | None = None
        self.global_mad: Decimal | None = None
        self.sklearn_pipeline = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", RobustScaler()),
            ]
        )
        self.train_medians: dict[str, float] = {}
        self.train_iqrs: dict[str, float] = {}
        self.train_mads: dict[str, float] = {}
        self._is_fit = False

    def fit(
        self,
        train_expenditures: list[dict[str, Any]],
        grants: list[dict[str, Any]],
        receipts: list[dict[str, Any]],
        allocations: list[dict[str, Any]],
    ) -> "AnomalyFeaturePipeline":
        """Fit category statistics, org correction rates, and imputer/scaler STRICTLY on train."""
        cat_amounts: dict[str, list[Decimal]] = {}
        all_amounts: list[Decimal] = []
        org_tot: dict[str, int] = {}
        org_sup: dict[str, int] = {}

        for e in train_expenditures:
            oid = str(e.get("org_id", ""))
            org_tot[oid] = org_tot.get(oid, 0) + 1
            if e.get("status") == "superseded":
                org_sup[oid] = org_sup.get(oid, 0) + 1
                continue
            if e.get("status") != "posted":
                continue
            amt = Decimal(str(e.get("amount", "0")))
            if amt > 0:
                cat = str(e.get("category", "other"))
                cat_amounts.setdefault(cat, []).append(amt)
                all_amounts.append(amt)

        self.global_median, self.global_mad = _median_and_mad(all_amounts)
        self.cat_stats = {}
        for cat, amts in cat_amounts.items():
            med, mad = _median_and_mad(amts)
            self.cat_stats[cat] = {"median": med, "mad": mad}

        self.org_correction_rates = {
            oid: (org_sup.get(oid, 0) / cnt if cnt > 0 else 0.0)
            for oid, cnt in org_tot.items()
        }

        X_raw, _ = self.transform_records(
            train_expenditures,
            grants=grants,
            receipts=receipts,
            allocations=allocations,
            fit_scaler=True,
        )
        self._is_fit = True
        # Store per-feature train summary stats for explainability & drift checks
        for j, fname in enumerate(self.feature_names):
            col = X_raw[:, j]
            valid = col[~np.isnan(col)]
            if len(valid) > 0:
                med = float(np.median(valid))
                q25, q75 = np.percentile(valid, [25.0, 75.0])
                mad = float(np.median(np.abs(valid - med)))
                self.train_medians[fname] = med
                self.train_iqrs[fname] = float(q75 - q25)
                self.train_mads[fname] = mad
            else:
                self.train_medians[fname] = 0.0
                self.train_iqrs[fname] = 0.0
                self.train_mads[fname] = 0.0
        return self

    def transform_records(
        self,
        expenditures: list[dict[str, Any]],
        grants: list[dict[str, Any]],
        receipts: list[dict[str, Any]],
        allocations: list[dict[str, Any]],
        fit_scaler: bool = False,
    ) -> tuple[np.ndarray, list[dict[str, Any]]]:
        """
        Transform posted expenditures within a single split independently (no cross-split lookup).
        Returns (raw_float_matrix_with_nans, metadata_rows).
        """
        grant_by_id = {g["grant_id"]: g for g in grants}
        alloc_by_id = {a["allocation_id"]: a for a in allocations}

        # Receipt totals up to expenditure date per grant (causal)
        receipts_by_grant: dict[str, list[tuple[date, Decimal]]] = {}
        for r in receipts:
            gid = r.get("grant_id", "")
            raw_rdate = r.get("receipt_date") or r.get("received_date") or "2026-01-01"
            rdate = date.fromisoformat(str(raw_rdate)[:10])
            ramt = Decimal(str(r.get("received_amount", "0")))
            receipts_by_grant.setdefault(gid, []).append((rdate, ramt))

        # Group posted rows inside this split by grant and sort chronologically for O(N log N) causal scan
        posted_rows = [e for e in expenditures if e.get("status") == "posted"]
        # Track superseded corrections within same grant causally
        superseded_by_grant: dict[str, list[date]] = {}
        for e in expenditures:
            if e.get("status") == "superseded":
                d_str = str(e.get("expenditure_date", ""))[:10]
                if d_str:
                    superseded_by_grant.setdefault(e["grant_id"], []).append(date.fromisoformat(d_str))

        by_grant: dict[str, list[dict[str, Any]]] = {}
        for e in posted_rows:
            by_grant.setdefault(e["grant_id"], []).append(e)

        # Precompute causal history per expenditure_id inside each grant
        causal_stats: dict[str, dict[str, Any]] = {}
        for gid, grecs in by_grant.items():
            grecs_sorted = sorted(
                grecs,
                key=lambda x: (str(x.get("expenditure_date", ""))[:10], str(x.get("expenditure_id", ""))),
            )
            cum_grant_spend = Decimal("0")
            cum_alloc_spend: dict[str, Decimal] = {}
            cat_hist_amounts: dict[str, list[Decimal]] = {}
            last_cat_date: dict[str, date] = {}
            prior_dates: list[date] = []
            prior_inv_counts: dict[str, int] = {}
            sup_dates = sorted(superseded_by_grant.get(gid, []))

            for rec in grecs_sorted:
                eid = rec["expenditure_id"]
                amt = Decimal(str(rec.get("amount", "0")))
                cat = str(rec.get("category", "other"))
                aid = rec.get("allocation_id")
                exp_d = date.fromisoformat(str(rec.get("expenditure_date", "2026-01-01"))[:10])
                inv_ref = (rec.get("invoice_reference") or "").strip().upper()

                # Cumulative spend including current point-in-time record (<= d)
                cum_grant_spend += amt
                if aid:
                    cum_alloc_spend[aid] = cum_alloc_spend.get(aid, Decimal("0")) + amt
                    alloc_cum_now = cum_alloc_spend[aid]
                else:
                    alloc_cum_now = None

                # Strictly prior 30d window [d - 30d, d)
                win_start = exp_d - timedelta(days=30)
                freq_30d = sum(1 for pd_ in prior_dates if win_start <= pd_ < exp_d)

                # Prior matching invoice count
                prev_inv = prior_inv_counts.get(inv_ref, 0) if inv_ref else 0

                # Prior same-grant category median/MAD if >= 2 prior points
                prior_cat_vals = cat_hist_amounts.get(cat, [])
                if len(prior_cat_vals) >= 2:
                    g_cat_med, g_cat_mad = _median_and_mad(prior_cat_vals)
                else:
                    g_cat_med, g_cat_mad = None, None

                prev_cat_d = last_cat_date.get(cat)
                days_since_prev = (exp_d - prev_cat_d).days if prev_cat_d is not None else None

                # Causal received funds <= exp_d
                rec_total = sum(
                    (ramt for rdate, ramt in receipts_by_grant.get(gid, []) if rdate <= exp_d),
                    Decimal("0"),
                )
                # Causal prior superseded count in grant
                prior_sup = sum(1 for sd in sup_dates if sd <= exp_d)

                causal_stats[eid] = {
                    "cum_grant_spend": cum_grant_spend,
                    "cum_alloc_spend": alloc_cum_now,
                    "rec_total": rec_total,
                    "freq_30d": freq_30d,
                    "prev_inv": prev_inv,
                    "g_cat_med": g_cat_med,
                    "g_cat_mad": g_cat_mad,
                    "days_since_prev": days_since_prev,
                    "prior_total_grant_tx": len(prior_dates) + 1,
                    "prior_sup": prior_sup,
                }

                # Update history AFTER computing features for rec
                prior_dates.append(exp_d)
                cat_hist_amounts.setdefault(cat, []).append(amt)
                last_cat_date[cat] = exp_d
                if inv_ref:
                    prior_inv_counts[inv_ref] = prior_inv_counts.get(inv_ref, 0) + 1

        X_rows: list[list[float]] = []
        meta_rows: list[dict[str, Any]] = []

        for rec in posted_rows:
            eid = rec["expenditure_id"]
            gid = rec["grant_id"]
            oid = rec["org_id"]
            cat = str(rec.get("category", "other"))
            amt = Decimal(str(rec.get("amount", "0")))
            exp_d = date.fromisoformat(str(rec.get("expenditure_date", "2026-01-01"))[:10])

            grant = grant_by_id.get(gid, {})
            award = Decimal(str(grant.get("award_amount", "0")))
            g_start = date.fromisoformat(str(grant.get("start_date", exp_d.isoformat()))[:10])
            g_end = date.fromisoformat(str(grant.get("end_date", exp_d.isoformat()))[:10])
            alloc = alloc_by_id.get(rec.get("allocation_id") or "", {})
            alloc_amt = Decimal(str(alloc.get("allocated_amount", "0"))) if alloc else Decimal("0")

            cs = causal_stats[eid]
            train_cat = self.cat_stats.get(cat, {})
            med = train_cat.get("median") if train_cat else self.global_median
            mad = train_cat.get("mad") if train_cat else self.global_mad

            f01 = float(amt) if amt > 0 else math.nan
            f02 = math.log1p(float(amt)) if amt > 0 else math.nan
            f03 = float(med) if med is not None else math.nan
            f04 = float(amt / med) if (med is not None and med > 0) else math.nan
            f05 = float((amt - med) / mad) if (med is not None and mad is not None and mad > 0) else math.nan
            f06 = float(cs["freq_30d"])
            f07 = float(cs["cum_grant_spend"] / award) if award > 0 else math.nan
            f08 = float(cs["cum_grant_spend"] / cs["rec_total"]) if cs["rec_total"] > 0 else math.nan
            f09 = (
                float(cs["cum_alloc_spend"] / alloc_amt)
                if (cs["cum_alloc_spend"] is not None and alloc_amt > 0)
                else math.nan
            )
            if cs["g_cat_med"] is not None and cs["g_cat_mad"] is not None and cs["g_cat_mad"] > 0:
                f10 = float((amt - cs["g_cat_med"]) / cs["g_cat_mad"])
            else:
                f10 = f05
            f11 = float((exp_d - g_start).days)
            f12 = float((g_end - exp_d).days)
            f13 = float(cs["days_since_prev"]) if cs["days_since_prev"] is not None else math.nan
            f14 = float(cs["prev_inv"])
            f15 = 1.0 if (rec.get("invoice_reference") or "").strip() else 0.0
            # Org-level train rate when seen in train, else causal grant correction rate
            if oid in self.org_correction_rates:
                f16 = float(self.org_correction_rates[oid])
            else:
                f16 = float(cs["prior_sup"] / max(1, cs["prior_total_grant_tx"]))

            X_rows.append([f01, f02, f03, f04, f05, f06, f07, f08, f09, f10, f11, f12, f13, f14, f15, f16])
            meta_rows.append(
                {
                    "expenditure_id": eid,
                    "org_id": oid,
                    "grant_id": gid,
                    "category": cat,
                    "amount_inr": str(amt),
                    "amount_paise": int((amt * 100).to_integral_value()),
                    "expenditure_date": exp_d.isoformat(),
                    "has_invoice": bool(f15 > 0.5),
                    "label": rec.get("label", "unknown"),
                    "scenario_code": rec.get("scenario_code", "unknown"),
                }
            )

        X_raw = np.asarray(X_rows, dtype=np.float64)
        if fit_scaler:
            self.sklearn_pipeline.fit(X_raw)
        return X_raw, meta_rows

    def transform_matrix(self, X_raw: np.ndarray) -> np.ndarray:
        if not self._is_fit:
            raise RuntimeError("AnomalyFeaturePipeline must be fit() before transform_matrix()")
        return np.asarray(self.sklearn_pipeline.transform(X_raw), dtype=np.float64)


def save_feature_correlation_plot(X_raw: np.ndarray, feature_names: list[str], out_path: Path) -> dict[str, Any]:
    df = pd.DataFrame(X_raw, columns=feature_names)
    corr = df.corr(numeric_only=True).fillna(0.0)
    fig, ax = plt.subplots(figsize=(9.5, 8.0))
    cax = ax.imshow(corr.values, cmap="coolwarm", vmin=-1.0, vmax=1.0)
    fig.colorbar(cax, ax=ax, fraction=0.046, pad=0.04)
    ax.set_xticks(range(len(feature_names)))
    ax.set_yticks(range(len(feature_names)))
    ax.set_xticklabels(feature_names, rotation=45, ha="right", fontsize=7)
    ax.set_yticklabels(feature_names, fontsize=7)
    ax.set_title("AnomalyLab 16-Feature Pearson Correlation Matrix (Train)")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    return {col: {r: round(float(corr.loc[col, r]), 4) for r in feature_names} for col in feature_names}
