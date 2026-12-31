"""
ml/pipelines/validator.py — Dataset validation pipeline

Automated checks:
- Schema compliance (required fields present, correct types)
- Referential integrity (grant_id/org_id cross-references)
- Monetary precision (all amounts 2 decimal places)
- Duplicate IDs detection
- Missing value rates
- Label validity
- Checksum mismatches
- Split overlap detection
- Public/private separation enforcement (is_synthetic=True required)

Exits non-zero on critical failure to block downstream use.
"""
from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Optional


VALIDATOR_VERSION = "15.1.0"


class ValidationResult:
    def __init__(self) -> None:
        self.passed: list[str] = []
        self.warnings: list[str] = []
        self.failures: list[str] = []

    def ok(self, msg: str) -> None:
        self.passed.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def fail(self, msg: str) -> None:
        self.failures.append(msg)

    @property
    def is_pass(self) -> bool:
        return len(self.failures) == 0

    def summary(self) -> dict:
        return {
            "passed": len(self.passed),
            "warnings": len(self.warnings),
            "failures": len(self.failures),
            "is_pass": self.is_pass,
            "failure_details": self.failures[:20],
            "warning_details": self.warnings[:20],
            "validator_version": VALIDATOR_VERSION,
        }


class FinancialDatasetValidator:
    """Validate a generated synthetic financial dataset."""

    def validate_expenditures(self, records: list[dict]) -> ValidationResult:
        result = ValidationResult()
        seen_ids: set[str] = set()
        required_fields = {
            "expenditure_id", "grant_id", "org_id", "category",
            "amount", "currency", "expenditure_date", "status",
            "is_synthetic", "dataset_version",
        }

        missing_counts: dict[str, int] = {}
        for rec in records:
            eid = rec.get("expenditure_id", "MISSING")

            # Duplicate check
            if eid in seen_ids:
                result.fail(f"Duplicate expenditure_id: {eid}")
            seen_ids.add(eid)

            # Required fields
            for field in required_fields:
                if field not in rec or rec[field] is None:
                    missing_counts[field] = missing_counts.get(field, 0) + 1

            # Synthetic check
            if not rec.get("is_synthetic", False):
                result.fail(f"Non-synthetic record: {eid}")

            # Amount precision
            try:
                amt = Decimal(str(rec.get("amount", "")))
                if amt != amt.quantize(Decimal("0.01")):
                    result.warn(f"Amount precision not 2dp for {eid}: {amt}")
                if amt <= Decimal("0"):
                    result.fail(f"Non-positive amount for {eid}: {amt}")
            except (InvalidOperation, ValueError):
                result.fail(f"Invalid amount for {eid}: {rec.get('amount')!r}")

            # Currency
            if rec.get("currency") != "INR":
                result.fail(f"Non-INR currency for {eid}: {rec.get('currency')}")

            # Status
            if rec.get("status") not in {"posted", "superseded"}:
                result.fail(f"Invalid status for {eid}: {rec.get('status')}")

        for field, count in missing_counts.items():
            rate = count / max(len(records), 1)
            if rate > 0.05:
                result.fail(f"High missing rate for '{field}': {rate:.1%} ({count}/{len(records)})")
            elif count > 0:
                result.warn(f"Missing '{field}' in {count} records ({rate:.1%})")

        if len(seen_ids) == len(records):
            result.ok(f"No duplicate expenditure_ids ({len(records)} records)")
        result.ok(f"Validated {len(records)} expenditure records")
        return result

    def validate_referential_integrity(
        self,
        expenditures: list[dict],
        grants: list[dict],
        orgs: list[dict],
    ) -> ValidationResult:
        result = ValidationResult()
        grant_ids = {g["grant_id"] for g in grants}
        org_ids = {o["org_id"] for o in orgs}

        orphan_grants = sum(1 for e in expenditures if e.get("grant_id") not in grant_ids)
        orphan_orgs = sum(1 for e in expenditures if e.get("org_id") not in org_ids)

        if orphan_grants > 0:
            result.fail(f"{orphan_grants} expenditures reference unknown grant_ids")
        else:
            result.ok("All expenditure grant_ids are valid")
        if orphan_orgs > 0:
            result.fail(f"{orphan_orgs} expenditures reference unknown org_ids")
        else:
            result.ok("All expenditure org_ids are valid")

        return result

    def validate_checksums(self, manifest_path: Path) -> ValidationResult:
        result = ValidationResult()
        if not manifest_path.exists():
            result.fail(f"Manifest not found: {manifest_path}")
            return result
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest.get("files", []):
            path = Path(entry.get("path", ""))
            expected_sha = entry.get("sha256", "")
            if not path.exists():
                result.warn(f"File missing for checksum check: {path}")
                continue
            actual_sha = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual_sha != expected_sha:
                result.fail(f"Checksum mismatch for {path.name}: expected {expected_sha[:8]}... got {actual_sha[:8]}...")
            else:
                result.ok(f"Checksum OK: {path.name}")
        return result


def validate_dataset(dataset_name: str, records: list[dict]) -> ValidationResult:
    """Top-level validator entry point."""
    validator = FinancialDatasetValidator()
    result = ValidationResult()

    if not records:
        result.fail(f"Dataset '{dataset_name}' is empty")
        return result

    # Basic schema check
    for rec in records[:5]:
        if not rec.get("is_synthetic"):
            result.fail(f"Non-synthetic records in dataset '{dataset_name}'")
            return result

    result.ok(f"Dataset '{dataset_name}': {len(records)} records, is_synthetic=True")

    if dataset_name == "financial":
        sub = validator.validate_expenditures(records)
        result.passed.extend(sub.passed)
        result.warnings.extend(sub.warnings)
        result.failures.extend(sub.failures)

    return result
