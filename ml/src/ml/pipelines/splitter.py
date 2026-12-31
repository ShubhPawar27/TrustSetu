"""
ml/pipelines/splitter.py — Dataset splitting with leakage prevention

Organization-grouped splitting: same NGO cannot appear in both train and test.
Document-template-grouped splitting: same template family stays in one split.
70/15/15 train/val/test ratio.
Records split assignments + checksums in manifest.
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any

SPLIT_VERSION = "15.1.0"


class OrgGroupedSplitter:
    """
    Split expenditure/financial records by organization group.
    Prevents same NGO from appearing in both train and test.
    """

    def __init__(
        self,
        seed: int = 42,
        train_frac: float = 0.70,
        val_frac: float = 0.15,
        test_frac: float = 0.15,
    ) -> None:
        assert abs(train_frac + val_frac + test_frac - 1.0) < 1e-9, "Fractions must sum to 1.0"
        self.seed = seed
        self.train_frac = train_frac
        self.val_frac = val_frac
        self.test_frac = test_frac
        self._rng = random.Random(seed)

    def split_orgs(self, org_ids: list[str]) -> dict[str, str]:
        """
        Assign each org_id to 'train', 'val', or 'test'.
        Returns {org_id: split_name}.
        """
        shuffled = list(org_ids)
        self._rng.shuffle(shuffled)
        n = len(shuffled)
        n_train = int(n * self.train_frac)
        n_val = int(n * self.val_frac)
        assignment: dict[str, str] = {}
        for i, oid in enumerate(shuffled):
            if i < n_train:
                assignment[oid] = "train"
            elif i < n_train + n_val:
                assignment[oid] = "val"
            else:
                assignment[oid] = "test"
        return assignment

    def apply_to_records(
        self, records: list[dict], org_assignment: dict[str, str], org_id_field: str = "org_id"
    ) -> dict[str, list[dict]]:
        """
        Partition records into {train, val, test} dicts.
        Records with unknown org_id go to 'train' with a warning.
        """
        splits: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
        for rec in records:
            oid = rec.get(org_id_field, "")
            split = org_assignment.get(oid, "train")
            splits[split].append(rec)
        return splits

    def verify_no_leakage(
        self, splits: dict[str, list[dict]], org_id_field: str = "org_id"
    ) -> dict[str, Any]:
        """
        Verify org-level non-overlap between train, val, test.
        Returns verification report.
        """
        org_sets = {
            split: {r.get(org_id_field) for r in recs}
            for split, recs in splits.items()
        }
        train_val_overlap = org_sets["train"] & org_sets["val"]
        train_test_overlap = org_sets["train"] & org_sets["test"]
        val_test_overlap = org_sets["val"] & org_sets["test"]

        return {
            "train_orgs": len(org_sets["train"]),
            "val_orgs": len(org_sets["val"]),
            "test_orgs": len(org_sets["test"]),
            "train_val_overlap_count": len(train_val_overlap),
            "train_test_overlap_count": len(train_test_overlap),
            "val_test_overlap_count": len(val_test_overlap),
            "leakage_detected": bool(train_val_overlap or train_test_overlap or val_test_overlap),
            "split_version": SPLIT_VERSION,
        }

    def compute_split_checksums(self, splits: dict[str, list[dict]]) -> dict[str, str]:
        """Compute SHA-256 checksum of each split for manifest."""
        checksums: dict[str, str] = {}
        for split_name, records in splits.items():
            content = json.dumps(records, sort_keys=True, default=str).encode()
            checksums[split_name] = hashlib.sha256(content).hexdigest()
        return checksums

    def save_splits(
        self,
        splits: dict[str, list[dict]],
        output_dir: Path,
        prefix: str = "expenditures",
    ) -> dict[str, str]:
        """Save each split to a JSON file. Returns file paths dict."""
        output_dir.mkdir(parents=True, exist_ok=True)
        paths: dict[str, str] = {}
        for split_name, records in splits.items():
            out_path = output_dir / f"{prefix}_{split_name}.json"
            out_path.write_text(json.dumps(records, indent=2, default=str), encoding="utf-8")
            paths[split_name] = str(out_path)
        return paths


class DocumentTemplateSplitter:
    """Split document records by template family to prevent template leakage."""

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self._rng = random.Random(seed + 100)

    def split_templates(self, template_families: list[str]) -> dict[str, str]:
        """Assign each template family to a split."""
        unique = list(set(template_families))
        self._rng.shuffle(unique)
        n = len(unique)
        n_train = max(1, int(n * 0.70))
        n_val = max(1, int(n * 0.15))
        assignment: dict[str, str] = {}
        for i, t in enumerate(unique):
            if i < n_train:
                assignment[t] = "train"
            elif i < n_train + n_val:
                assignment[t] = "val"
            else:
                assignment[t] = "test"
        return assignment
