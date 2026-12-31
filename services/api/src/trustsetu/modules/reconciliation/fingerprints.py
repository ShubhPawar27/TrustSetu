"""
GrantTrace deterministic fingerprinting — TrustSetu360 × JANVISHWAS.

Fingerprints are SHA-256 hex strings (64 chars) computed from canonicalized
JSON representations of financial snapshot data or finding scope data.

Rules:
- Lists are sorted before hashing.
- Monetary values are str(Decimal) for exact representation.
- Dates are ISO format: YYYY-MM-DD.
- None values are encoded as JSON null.
- Dict keys are sorted.
- UUIDs are lowercased strings.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID


def _canonical_value(v: Any) -> Any:
    """Convert a Python value to a canonical JSON-safe form."""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, UUID):
        return str(v).lower()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _canonical_value(val) for k, val in sorted(v.items())}
    if isinstance(v, (list, tuple)):
        return sorted(
            (_canonical_value(item) for item in v),
            key=lambda x: json.dumps(x, sort_keys=True, default=str),
        )
    return v


def _canonical_json(data: Any) -> str:
    """Produce deterministic canonical JSON string."""
    return json.dumps(_canonical_value(data), sort_keys=True, separators=(",", ":"), default=str)


def compute_input_fingerprint(snapshot: dict[str, Any]) -> str:
    """
    Compute SHA-256 hex fingerprint of a reconciliation input snapshot dict.

    The snapshot must include all financial data that affects rule evaluation:
    grant config, receipts, allocations, expenditures, evidence, reported balances.
    Identical financial states always produce the same fingerprint.
    """
    canonical = _canonical_json(snapshot)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_finding_fingerprint(
    rule_code: str,
    rule_version: str,
    organization_id: str,
    grant_id: str,
    scope_data: dict[str, Any],
) -> str:
    """
    Compute SHA-256 hex fingerprint for a specific finding.

    Prevents duplicate findings across runs for identical financial conditions.
    scope_data should contain the minimal identifying information for this finding
    (e.g., normalized invoice_reference for RULE-01, category for RULE-02, etc.)
    """
    payload = {
        "rule_code": rule_code,
        "rule_version": rule_version,
        "organization_id": organization_id.lower(),
        "grant_id": grant_id.lower(),
        "scope": scope_data,
    }
    canonical = _canonical_json(payload)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
