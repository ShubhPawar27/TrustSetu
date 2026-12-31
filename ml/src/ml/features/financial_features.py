"""
ml/features/financial_features.py — Financial feature engineering

12 candidate features for AnomalyLab research.
Features handle undefined ratios explicitly (return None).
No future-information leakage: only info available at evaluation time.

Feature catalog:
  F01  log_amount           — log1p(amount); None if amount <= 0
  F02  category_deviation   — (amount - cat_median) / cat_mad; None if MAD=0 or insufficient data
  F03  allocation_utilization — spent/allocated; None if denominator=0
  F04  receipt_coverage     — received/award; None if award=0
  F05  days_since_grant_start — calendar days from grant start to expenditure date
  F06  normalized_day_of_period — days_since_start / grant_duration_days; None if duration=0
  F07  transaction_frequency_30d — count of expenditures in prior 30 days (same grant)
  F08  has_invoice          — 1 if invoice reference exists, else 0
  F09  is_round_amount      — 1 if amount % 1000 == 0, else 0
  F10  category_code        — integer-encoded category (from training vocabulary only)
  F11  correction_rate_org  — fraction of org's expenditures that were superseded
  F12  amount_to_grant_ratio — amount / award_amount; None if award=0
"""
from __future__ import annotations

import json
import math
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Optional

FEATURE_VERSION = "15.1.0"
CATEGORY_VOCAB = {
    "salaries": 0, "equipment": 1, "travel": 2,
    "programme": 3, "admin": 4, "other": 5,
}


class FeatureEngineer:
    """
    Compute financial features for expenditure records.
    All computations use Decimal for monetary values and return None
    for undefined ratios (division by zero, insufficient data).
    """

    def __init__(self, training_vocab: Optional[dict[str, int]] = None) -> None:
        # Category vocab fixed at training time; never updated from test data
        self._cat_vocab = training_vocab or dict(CATEGORY_VOCAB)
        self._category_stats: dict[str, dict[str, Optional[Decimal]]] = {}
        self._org_correction_rates: dict[str, float] = {}
        self._allocation_amounts: dict[str, Decimal] = {}

    def fit(
        self,
        expenditures: list[dict],
        grants: list[dict],
        receipts: list[dict],
        allocations: Optional[list[dict]] = None,
    ) -> "FeatureEngineer":
        """Compute statistics from training split ONLY. No test/val data."""
        # Allocation lookup (approved budget amounts known at grant start)
        self._allocation_amounts = {}
        for alloc in (allocations or []):
            aid = alloc.get("allocation_id")
            if aid:
                self._allocation_amounts[aid] = Decimal(str(alloc.get("allocated_amount", "0")))
        # Category median and MAD
        cat_amounts: dict[str, list[Decimal]] = {}
        for e in expenditures:
            if e.get("status") == "posted":
                cat = e.get("category", "other")
                amt = Decimal(str(e.get("amount", "0")))
                cat_amounts.setdefault(cat, []).append(amt)

        for cat, amounts in cat_amounts.items():
            sorted_a = sorted(amounts)
            n = len(sorted_a)
            if n == 0:
                self._category_stats[cat] = {"median": None, "mad": None, "count": 0}
                continue
            mid = n // 2
            median = sorted_a[mid] if n % 2 == 1 else (sorted_a[mid - 1] + sorted_a[mid]) / 2
            mad_vals = sorted([abs(a - median) for a in sorted_a])
            mad = mad_vals[mid] if n % 2 == 1 else (mad_vals[mid - 1] + mad_vals[mid]) / 2
            self._category_stats[cat] = {
                "median": median,
                "mad": mad if mad > Decimal("0") else None,
                "count": n,
            }

        # Org-level correction rates
        org_total: dict[str, int] = {}
        org_superseded: dict[str, int] = {}
        for e in expenditures:
            oid = e.get("org_id", "")
            org_total[oid] = org_total.get(oid, 0) + 1
            if e.get("status") == "superseded":
                org_superseded[oid] = org_superseded.get(oid, 0) + 1
        for oid, total in org_total.items():
            self._org_correction_rates[oid] = org_superseded.get(oid, 0) / total if total > 0 else 0.0

        return self

    def transform_one(
        self,
        exp: dict,
        grant: dict,
        receipt_total: Decimal,
        expenditures_same_grant: list[dict],
        allocation: Optional[dict] = None,
    ) -> dict[str, Optional[float]]:
        """Compute feature vector for one expenditure without future leakage."""
        amt = Decimal(str(exp.get("amount", "0")))
        cat = exp.get("category", "other")
        award = Decimal(str(grant.get("award_amount", "0")))
        org_id = exp.get("org_id", "")
        exp_date_str = str(exp.get("expenditure_date", ""))[:10]

        # F01 log_amount
        f01 = math.log1p(float(amt)) if amt > 0 else None

        # F02 category_deviation
        stats = self._category_stats.get(cat, {})
        median = stats.get("median")
        mad = stats.get("mad")
        f02: Optional[float] = None
        if median is not None and mad is not None and mad > Decimal("0"):
            f02 = float((amt - median) / mad)

        # F03 allocation_utilization (cumulative posted spend on same allocation up to exp_date)
        alloc_id = exp.get("allocation_id")
        alloc_total = Decimal("0")
        if allocation and allocation.get("allocated_amount") is not None:
            alloc_total = Decimal(str(allocation["allocated_amount"]))
        elif alloc_id and alloc_id in self._allocation_amounts:
            alloc_total = self._allocation_amounts[alloc_id]

        f03: Optional[float] = None
        if alloc_id and alloc_total > Decimal("0"):
            alloc_spent = sum(
                Decimal(str(e.get("amount", "0")))
                for e in expenditures_same_grant
                if e.get("allocation_id") == alloc_id
                and e.get("status") == "posted"
                and str(e.get("expenditure_date", ""))[:10] <= exp_date_str
            )
            f03 = float(alloc_spent / alloc_total)

        # F04 receipt_coverage
        f04: Optional[float] = None
        if award > Decimal("0"):
            f04 = float(receipt_total / award)

        # F05 days_since_grant_start
        f05: Optional[float] = None
        try:
            from datetime import date as date_type
            exp_date = date_type.fromisoformat(str(exp.get("expenditure_date", ""))[:10])
            grant_start = date_type.fromisoformat(str(grant.get("start_date", ""))[:10])
            f05 = float((exp_date - grant_start).days)
        except (ValueError, TypeError):
            pass

        # F06 normalized_day_of_period
        f06: Optional[float] = None
        try:
            from datetime import date as date_type
            grant_start = date_type.fromisoformat(str(grant.get("start_date", ""))[:10])
            grant_end = date_type.fromisoformat(str(grant.get("end_date", ""))[:10])
            duration_days = (grant_end - grant_start).days
            if duration_days > 0 and f05 is not None:
                f06 = f05 / duration_days
        except (ValueError, TypeError):
            pass

        # F07 transaction_frequency_30d (prior 30 days, same grant)
        f07: Optional[float] = None
        try:
            from datetime import date as date_type, timedelta
            exp_date = date_type.fromisoformat(str(exp.get("expenditure_date", ""))[:10])
            cutoff = exp_date - timedelta(days=30)
            count_30d = sum(
                1 for e in expenditures_same_grant
                if e.get("expenditure_id") != exp.get("expenditure_id")
                and date_type.fromisoformat(str(e.get("expenditure_date", ""))[:10]) >= cutoff
                and date_type.fromisoformat(str(e.get("expenditure_date", ""))[:10]) < exp_date
            )
            f07 = float(count_30d)
        except (ValueError, TypeError):
            pass

        # F08 has_invoice
        f08 = 1.0 if exp.get("invoice_reference") else 0.0

        # F09 is_round_amount
        f09 = 1.0 if amt % Decimal("1000") == Decimal("0") else 0.0

        # F10 category_code
        f10 = float(self._cat_vocab.get(cat, len(self._cat_vocab)))

        # F11 correction_rate_org
        f11 = self._org_correction_rates.get(org_id)

        # F12 amount_to_grant_ratio
        f12: Optional[float] = None
        if award > Decimal("0"):
            f12 = float(amt / award)

        return {
            "F01_log_amount": f01,
            "F02_category_deviation": f02,
            "F03_allocation_utilization": f03,
            "F04_receipt_coverage": f04,
            "F05_days_since_grant_start": f05,
            "F06_normalized_day_of_period": f06,
            "F07_transaction_frequency_30d": f07,
            "F08_has_invoice": f08,
            "F09_is_round_amount": f09,
            "F10_category_code": f10,
            "F11_correction_rate_org": f11,
            "F12_amount_to_grant_ratio": f12,
            "feature_version": FEATURE_VERSION,
        }

    def save_vocab(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "category_vocab": self._cat_vocab,
            "feature_version": FEATURE_VERSION,
        }, indent=2), encoding="utf-8")
