"""
ml/preprocessing/financial_preprocessor.py — Financial data preprocessing

Cleans, validates, and normalizes synthetic financial records.
Outputs processed DataFrames to datasets/processed/financial/.

Key responsibilities:
- Schema validation (dtype, range, required fields)
- Missing value detection and reporting
- Reference normalization (category codes, date formats)
- Decimal precision enforcement (NUMERIC(18,2) semantics)
- Correction-chain handling (posted vs superseded)
- Status-aware filtering
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Optional

PREPROCESSING_VERSION = "15.1.0"
ALLOWED_CATEGORIES = {"salaries", "equipment", "travel", "programme", "admin", "other"}
ALLOWED_CURRENCIES = {"INR"}
ALLOWED_EXP_STATUSES = {"posted", "superseded"}


class ValidationError(Exception):
    """Raised when a record fails validation."""


class FinancialPreprocessor:
    """Preprocess financial records into clean analysis-ready format."""

    def __init__(self, dataset_version: str = "15.1.0") -> None:
        self.dataset_version = dataset_version
        self.warnings: list[str] = []
        self.errors: list[str] = []

    def _require_str(self, record: dict, field: str) -> str:
        v = record.get(field)
        if not v or not isinstance(v, str):
            raise ValidationError(f"Missing or invalid string field '{field}'")
        return v.strip()

    def _require_decimal(self, record: dict, field: str) -> Decimal:
        v = record.get(field)
        try:
            d = Decimal(str(v)).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError):
            raise ValidationError(f"Invalid decimal in field '{field}': {v!r}")
        return d

    def _parse_date(self, v: Any) -> date:
        if isinstance(v, date):
            return v
        try:
            from datetime import datetime
            return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
        except ValueError:
            raise ValidationError(f"Invalid date value: {v!r}")

    def preprocess_expenditure(self, record: dict) -> Optional[dict]:
        """
        Validate and normalize a single expenditure record.
        Returns normalized dict or None with error logged.
        """
        try:
            eid = self._require_str(record, "expenditure_id")
            grant_id = self._require_str(record, "grant_id")
            org_id = self._require_str(record, "org_id")
            category = self._require_str(record, "category")
            if category not in ALLOWED_CATEGORIES:
                self.warnings.append(f"[{eid}] Unknown category '{category}'; mapping to 'other'")
                category = "other"
            currency = record.get("currency", "INR")
            if currency not in ALLOWED_CURRENCIES:
                raise ValidationError(f"Unsupported currency '{currency}' in expenditure {eid}")
            amount = self._require_decimal(record, "amount")
            if amount <= Decimal("0"):
                raise ValidationError(f"Expenditure amount must be > 0 for {eid}; got {amount}")
            exp_date = self._parse_date(record.get("expenditure_date"))
            status = record.get("status", "posted")
            if status not in ALLOWED_EXP_STATUSES:
                raise ValidationError(f"Invalid status '{status}' for expenditure {eid}")
            is_synthetic = record.get("is_synthetic", True)
            if not is_synthetic:
                raise ValidationError(f"Non-synthetic record detected: {eid}")

            return {
                "expenditure_id": eid,
                "grant_id": grant_id,
                "project_id": record.get("project_id", ""),
                "org_id": org_id,
                "allocation_id": record.get("allocation_id"),
                "category": category,
                "amount": str(amount),
                "currency": currency,
                "expenditure_date": exp_date.isoformat(),
                "description": str(record.get("description", ""))[:500],
                "invoice_reference": record.get("invoice_reference"),
                "status": status,
                "superseded_by": record.get("superseded_by"),
                "has_invoice_reference": bool(record.get("invoice_reference")),
                "is_superseded": status == "superseded",
                "preprocessing_version": PREPROCESSING_VERSION,
            }
        except ValidationError as e:
            self.errors.append(str(e))
            return None

    def preprocess_expenditures_batch(self, records: list[dict]) -> list[dict]:
        """Process a batch, return valid records only."""
        return [r for r in (self.preprocess_expenditure(rec) for rec in records) if r is not None]

    def compute_grant_totals(self, expenditures: list[dict], receipts: list[dict], grants: list[dict]) -> list[dict]:
        """
        Compute per-grant financial totals from processed records.
        Uses only 'posted' expenditures (not superseded).
        Financial arithmetic uses Decimal throughout.
        """
        # Build grant award lookup
        award_by_grant: dict[str, Decimal] = {
            g["grant_id"]: Decimal(str(g["award_amount"]))
            for g in grants
        }
        # Sum receipts
        received_by_grant: dict[str, Decimal] = {}
        for r in receipts:
            gid = r.get("grant_id", "")
            received_by_grant[gid] = received_by_grant.get(gid, Decimal("0")) + Decimal(str(r.get("received_amount", "0")))
        # Sum posted expenditures
        spent_by_grant: dict[str, Decimal] = {}
        for e in expenditures:
            if e.get("status") == "posted":
                gid = e.get("grant_id", "")
                spent_by_grant[gid] = spent_by_grant.get(gid, Decimal("0")) + Decimal(str(e.get("amount", "0")))

        totals = []
        for grant_id, award in award_by_grant.items():
            received = received_by_grant.get(grant_id, Decimal("0"))
            spent = spent_by_grant.get(grant_id, Decimal("0"))
            remaining_award = award - spent
            remaining_received = received - spent
            undisbursed = award - received
            totals.append({
                "grant_id": grant_id,
                "award_amount": str(award),
                "total_received": str(received),
                "total_spent": str(spent),
                "remaining_award": str(remaining_award),
                "remaining_received": str(remaining_received),
                "undisbursed": str(undisbursed),
                "preprocessing_version": PREPROCESSING_VERSION,
            })
        return totals

    def save_processed(self, records: list[dict], output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(records, indent=2, default=str), encoding="utf-8")

    def report(self) -> dict:
        return {
            "warnings": len(self.warnings),
            "errors": len(self.errors),
            "warning_samples": self.warnings[:10],
            "error_samples": self.errors[:10],
        }
