"""
ml/anomaly/dataset_profiles.py — Configurable synthetic AnomalyLab research profiles & leakage-free splits.

Supports:
  - small:    ~1,000 transactions (sample from validated large corpus)
  - medium:   ~10,000 transactions (default training/tuning research benchmark)
  - standard: ~100,000 transactions (full-scale corpus)

Distinguishes 4 synthetic labels:
  - ordinary
  - injected_anomaly
  - legitimate_unusual
  - unknown

Never derives labels from GrantTrace findings or reviewer outcomes, and never accesses real NGO data.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from ml.generators.base import SeededRNG
from ml.pipelines.splitter import OrgGroupedSplitter

PROFILE_TARGET_SIZES = {
    "small": 1000,
    "medium": 10000,
    "standard": 100000,
}

ANOMALY_SCENARIOS = (
    ("duplicate_amount", 1.0, False, False),
    ("off_category_spike", 7.5, False, False),
    ("end_of_period_cluster", 1.8, False, False),
    ("round_number_unusual", 1.0, False, False),
    ("missing_invoice_large", 3.2, False, True),
    ("admin_overspend", 4.0, True, False),
)


@dataclass(frozen=True)
class ProfileBundle:
    profile_name: str
    seed: int
    organizations: list[dict[str, Any]]
    grants: list[dict[str, Any]]
    receipts: list[dict[str, Any]]
    allocations: list[dict[str, Any]]
    expenditures: list[dict[str, Any]]
    splits: dict[str, list[dict[str, Any]]]
    time_forward_split: dict[str, list[dict[str, Any]]]
    leakage_check: dict[str, Any]
    label_counts: dict[str, dict[str, int]]
    source_sha256: str


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_validated_large_corpus(ml_root: Path) -> tuple[dict[str, list[dict[str, Any]]], str]:
    fin_dir = ml_root / "datasets" / "processed" / "financial" / "large"
    data: dict[str, list[dict[str, Any]]] = {}
    hashes: dict[str, str] = {}
    for name in ("organizations", "grants", "receipts", "allocations", "expenditures"):
        p = fin_dir / f"{name}.json"
        if not p.exists():
            raise FileNotFoundError(f"Required validated dataset missing: {p}")
        raw = p.read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        data[name] = json.loads(raw.decode("utf-8"))
    return data, _canonical_sha256(hashes)


def build_research_profile_bundle(
    ml_root: Path,
    profile: str = "medium",
    seed: int = 2026,
    anomaly_rate: float = 0.045,
    legitimate_unusual_rate: float = 0.015,
    unknown_rate: float = 0.005,
) -> ProfileBundle:
    """
    Build a deterministic, org-grouped + time-forward research dataset from the validated
    synthetic Phase 15.1 `large` financial corpus.
    """
    if profile not in PROFILE_TARGET_SIZES:
        raise ValueError(f"Unknown profile '{profile}'. Expected one of {sorted(PROFILE_TARGET_SIZES)}")

    corpus, src_hash = load_validated_large_corpus(ml_root)
    rng = SeededRNG(seed)
    target_n = PROFILE_TARGET_SIZES[profile]

    all_orgs = list(corpus["organizations"])
    # Group expenditures by org_id so whole orgs + their grants/correction chains stay intact
    exps_by_org: dict[str, list[dict[str, Any]]] = {}
    for e in corpus["expenditures"]:
        exps_by_org.setdefault(e["org_id"], []).append(e)

    shuffled_orgs = list(all_orgs)
    rng._rng.shuffle(shuffled_orgs)

    selected_org_ids: list[str] = []
    selected_exps: list[dict[str, Any]] = []
    for org in shuffled_orgs:
        oid = org["org_id"]
        org_exps = exps_by_org.get(oid, [])
        if not org_exps:
            continue
        selected_org_ids.append(oid)
        selected_exps.extend(org_exps)
        if len(selected_exps) >= target_n:
            break

    selected_org_set = set(selected_org_ids)
    orgs = [o for o in all_orgs if o["org_id"] in selected_org_set]
    grants = [g for g in corpus["grants"] if g["org_id"] in selected_org_set]
    receipts = [r for r in corpus["receipts"] if r["org_id"] in selected_org_set]
    allocations = [a for a in corpus["allocations"] if a["org_id"] in selected_org_set]

    grant_by_id = {g["grant_id"]: g for g in grants}

    # Work only on posted records for anomaly evaluation (superseded rows kept in org history for F16)
    posted_indices = [i for i, e in enumerate(selected_exps) if e.get("status") == "posted"]
    rng._rng.shuffle(posted_indices)

    n_posted = len(posted_indices)
    n_anom = max(10, int(round(n_posted * anomaly_rate)))
    n_legit = max(4, int(round(n_posted * legitimate_unusual_rate)))
    n_unk = max(2, int(round(n_posted * unknown_rate)))

    anom_idx = set(posted_indices[:n_anom])
    legit_idx = set(posted_indices[n_anom : n_anom + n_legit])
    unk_idx = set(posted_indices[n_anom + n_legit : n_anom + n_legit + n_unk])

    labeled_exps: list[dict[str, Any]] = []
    for idx, orig in enumerate(selected_exps):
        rec = dict(orig)
        rec["is_synthetic"] = True
        amt = Decimal(str(rec["amount"]))

        if idx in anom_idx and rec.get("status") == "posted":
            code, mult, cat_shift, drop_inv = rng.choice(list(ANOMALY_SCENARIOS))
            if code == "round_number_unusual":
                new_amt = Decimal(str(max(10000, int((float(amt) * 3.5) // 10000 * 10000)))).quantize(Decimal("0.01"))
            else:
                new_amt = (amt * Decimal(str(mult))).quantize(Decimal("0.01"))
            rec["amount"] = str(new_amt)
            if cat_shift:
                rec["category"] = "admin"
            if drop_inv:
                rec["invoice_reference"] = None
            if code == "end_of_period_cluster":
                g = grant_by_id.get(rec["grant_id"])
                if g and g.get("end_date"):
                    end_d = date.fromisoformat(str(g["end_date"])[:10])
                    rec["expenditure_date"] = (end_d - timedelta(days=rng.randint(0, 3))).isoformat()
            rec["label"] = "injected_anomaly"
            rec["scenario_code"] = code
        elif idx in legit_idx and rec.get("status") == "posted":
            # Legitimate unusual: authorized large programme/equipment procurement with valid invoice & evidence
            new_amt = (amt * Decimal("3.2")).quantize(Decimal("0.01"))
            rec["amount"] = str(new_amt)
            rec["category"] = "equipment" if rec.get("category") != "equipment" else "programme"
            rec["invoice_reference"] = rec.get("invoice_reference") or f"INV-AUTH-{idx:06d}"
            rec["label"] = "legitimate_unusual"
            rec["scenario_code"] = "authorized_emergency_procurement"
        elif idx in unk_idx and rec.get("status") == "posted":
            rec["invoice_reference"] = None
            rec["label"] = "unknown"
            rec["scenario_code"] = "unassessed_incomplete_context"
        else:
            rec["label"] = "ordinary"
            rec["scenario_code"] = "ordinary"

        labeled_exps.append(rec)

    # Org-grouped 70/15/15 split BEFORE any feature statistics are fit
    splitter = OrgGroupedSplitter(seed=seed)
    org_assignment = splitter.split_orgs(sorted(selected_org_set))
    splits = splitter.apply_to_records(labeled_exps, org_assignment)
    leakage = splitter.verify_no_leakage(splits)

    # Separate time-forward split (chronological 80% early -> train_time, 20% later -> test_time)
    posted_sorted = sorted(
        [e for e in labeled_exps if e.get("status") == "posted"],
        key=lambda x: str(x.get("expenditure_date", "")),
    )
    cutoff_idx = int(len(posted_sorted) * 0.80)
    time_forward_split = {
        "train_time": posted_sorted[:cutoff_idx],
        "test_time": posted_sorted[cutoff_idx:],
        "cutoff_date": str(posted_sorted[cutoff_idx].get("expenditure_date", ""))[:10] if cutoff_idx < len(posted_sorted) else "",
    }

    label_counts: dict[str, dict[str, int]] = {}
    for sname, srows in splits.items():
        cnts = {"ordinary": 0, "injected_anomaly": 0, "legitimate_unusual": 0, "unknown": 0, "total_posted": 0, "total_all": len(srows)}
        for r in srows:
            if r.get("status") == "posted":
                cnts["total_posted"] += 1
                lbl = r["label"]
                cnts[lbl] = cnts.get(lbl, 0) + 1
        label_counts[sname] = cnts

    return ProfileBundle(
        profile_name=profile,
        seed=seed,
        organizations=orgs,
        grants=grants,
        receipts=receipts,
        allocations=allocations,
        expenditures=labeled_exps,
        splits=splits,
        time_forward_split=time_forward_split,
        leakage_check=leakage,
        label_counts=label_counts,
        source_sha256=src_hash,
    )
