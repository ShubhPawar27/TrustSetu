"""
ml/anomaly/research_dataset.py — AnomalyLab P2 offline research dataset builder

Combines clean expenditures, controlled anomaly injection, train-only feature engineering,
and org-grouped splitting into a reproducible offline benchmark dataset.

Labels: ordinary | injected_anomaly | legitimate_unusual | unknown
NEVER produces fraud/not-fraud or NGO trustworthiness targets.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Optional

from ml.contracts.schemas import AnomalyFeatureRecord, ExpenditureRecord
from ml.features.financial_features import FeatureEngineer
from ml.generators.anomaly_injector import AnomalyInjector
from ml.pipelines.splitter import OrgGroupedSplitter


DATASET_VERSION = "15.1.0"


class AnomalyResearchDatasetBuilder:
    """Prepare offline AnomalyLab research dataset with strict leakage prevention."""

    def __init__(self, seed: int = 999, dataset_version: str = DATASET_VERSION) -> None:
        self.seed = seed
        self.dataset_version = dataset_version

    def build(
        self,
        expenditures: list[ExpenditureRecord],
        grants: list[dict],
        receipts: list[dict],
        allocations: Optional[list[dict]] = None,
        n_inject: int = 50,
    ) -> dict:
        """
        Build split, leakage-checked research dataset:
        1. Inject controlled anomalies
        2. Split by org_id (70/15/15) BEFORE fitting feature statistics
        3. Fit FeatureEngineer strictly on train split
        4. Transform train/val/test independently
        """
        injector = AnomalyInjector(seed=self.seed)
        modified_exps, injected_ids_list = injector.inject(expenditures, n_inject=n_inject)
        injected_ids = set(injected_ids_list)

        exp_dicts = [e.model_dump(mode="json") for e in modified_exps if e.status == "posted"]
        org_ids = sorted({e["org_id"] for e in exp_dicts})

        splitter = OrgGroupedSplitter(seed=self.seed)
        org_assignment = splitter.split_orgs(org_ids)
        splits = splitter.apply_to_records(exp_dicts, org_assignment)
        leakage = splitter.verify_no_leakage(splits)

        # Fit feature engineer ONLY on training split
        engineer = FeatureEngineer()
        engineer.fit(splits["train"], grants, receipts, allocations=allocations)

        grant_by_id = {g["grant_id"]: g for g in grants}
        receipt_totals: dict[str, Decimal] = {}
        for r in receipts:
            gid = r.get("grant_id", "")
            receipt_totals[gid] = receipt_totals.get(gid, Decimal("0")) + Decimal(str(r.get("received_amount", "0")))

        alloc_by_id = {a["allocation_id"]: a for a in (allocations or [])}

        # Group same-grant records within each split only (no cross-split lookup!)
        output_splits: dict[str, list[dict]] = {}
        label_counts: dict[str, dict[str, int]] = {}

        for split_name, split_records in splits.items():
            exp_by_grant: dict[str, list[dict]] = {}
            for e in split_records:
                exp_by_grant.setdefault(e["grant_id"], []).append(e)

            rows: list[dict] = []
            counts: dict[str, int] = {"ordinary": 0, "injected_anomaly": 0, "legitimate_unusual": 0, "unknown": 0}
            for e in split_records:
                gid = e["grant_id"]
                grant = grant_by_id.get(gid, {})
                alloc = alloc_by_id.get(e.get("allocation_id") or "")
                feats = engineer.transform_one(
                    e, grant, receipt_totals.get(gid, Decimal("0")),
                    exp_by_grant.get(gid, []), allocation=alloc,
                )
                is_inj = e["expenditure_id"] in injected_ids
                dev = feats.get("F02_category_deviation")
                if is_inj:
                    label = "injected_anomaly"
                elif dev is not None and abs(dev) > 5.0:
                    label = "legitimate_unusual"
                else:
                    label = "ordinary"

                counts[label] += 1
                rows.append({
                    "expenditure_id": e["expenditure_id"],
                    "org_id": e["org_id"],
                    "grant_id": gid,
                    "category": e["category"],
                    "amount": e["amount"],
                    "label": label,
                    "is_injected": is_inj,
                    "is_synthetic": True,
                    "dataset_version": self.dataset_version,
                    **feats,
                })
            output_splits[split_name] = rows
            label_counts[split_name] = counts

        return {
            "dataset_version": self.dataset_version,
            "seed": self.seed,
            "is_synthetic": True,
            "leakage_check": leakage,
            "label_counts": label_counts,
            "splits": output_splits,
        }

    def save(self, research_bundle: dict, output_dir: Path) -> dict[str, str]:
        output_dir.mkdir(parents=True, exist_ok=True)
        paths: dict[str, str] = {}
        for split_name, rows in research_bundle["splits"].items():
            p = output_dir / f"anomaly_research_{split_name}.json"
            p.write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
            paths[split_name] = str(p)
        meta = {k: v for k, v in research_bundle.items() if k != "splits"}
        meta_path = output_dir / "anomaly_research_metadata.json"
        meta_path.write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
        paths["metadata"] = str(meta_path)
        return paths
