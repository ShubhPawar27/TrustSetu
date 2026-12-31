"""
ml/generators/base.py — Seeded RNG, fictional name pools, shared utilities

Security: NO real government IDs, real organization names, or real personal data.
All pools are purely fictional for synthetic dataset generation.
"""
from __future__ import annotations

import hashlib
import random
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


# ---------------------------------------------------------------------------
# Fictional pools (not real organizations, not real persons)
# ---------------------------------------------------------------------------

FICTIONAL_ORG_PREFIXES = [
    "Asha", "Pragati", "Samata", "Jeevan", "Sahyog", "Naya", "Shakti",
    "Disha", "Prabhat", "Uday", "Mitra", "Kalyan", "Swarna", "Sangam",
    "Parivar", "Suvidha", "Sahara", "Prerna", "Vikas", "Ankur",
]
FICTIONAL_ORG_SUFFIXES = [
    "Foundation", "Trust", "Society", "Charitable Trust", "Welfare Society",
    "Development Society", "Sansthan", "Sewa Sansthan", "Jan Sewa",
    "Gram Vikas", "Bal Kalyan", "Mahila Mandal", "Youth Club",
]
FICTIONAL_FUNDER_NAMES = [
    "Synthetica Social Fund", "Hypothetical Aid Network", "Testville Philanthropy",
    "Mockglobal Charity", "Examplecorp Foundation", "Demostate Welfare Board",
    "Fictional Grant Authority", "Synthetic CSR Initiative", "Testbed Aid Trust",
    "Generated Giving Fund",
]
EXPENDITURE_CATEGORIES = [
    "salaries", "equipment", "travel", "programme", "admin", "other",
]
INDIAN_STATES = [
    "Maharashtra", "Karnataka", "Tamil Nadu", "Uttar Pradesh", "Rajasthan",
    "Gujarat", "West Bengal", "Odisha", "Madhya Pradesh", "Bihar",
    "Telangana", "Kerala", "Punjab", "Haryana", "Jharkhand",
]
DISTRICTS = [
    "Pune", "Nashik", "Bengaluru Urban", "Mysuru", "Chennai",
    "Coimbatore", "Lucknow", "Kanpur", "Jaipur", "Jodhpur",
    "Surat", "Vadodara", "Kolkata", "Howrah", "Bhubaneswar",
    "Cuttack", "Bhopal", "Indore", "Patna", "Gaya",
]
SECTORS = [
    "education", "health", "livelihood", "environment",
    "women_empowerment", "child_welfare", "disaster_relief",
    "rural_development", "urban_development", "arts_culture",
]
DOCUMENT_TYPES = ["invoice", "payment_voucher", "grant_agreement", "project_report"]
TEMPLATE_FAMILIES = [
    "template_invoice_a", "template_invoice_b",
    "template_voucher_a", "template_voucher_b",
    "template_agreement_a", "template_report_a",
]


class SeededRNG:
    """Deterministic seeded random number generator wrapper."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self._rng = random.Random(seed)

    def uuid(self) -> str:
        return str(uuid.UUID(int=self._rng.getrandbits(128), version=4))

    def choice(self, population: list[Any] | tuple[Any, ...]) -> Any:
        return self._rng.choice(population)

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def uniform(self, a: float, b: float) -> float:
        return self._rng.uniform(a, b)

    def random(self) -> float:
        return self._rng.random()

    def sample(self, population: list[Any] | tuple[Any, ...], k: int) -> list[Any]:
        return self._rng.sample(list(population), k)

    def decimal_amount(
        self,
        low: float,
        high: float,
        cents: bool = True,
    ) -> Decimal:
        """Generate a Decimal amount in [low, high], optionally with 2 dp."""
        raw = self._rng.uniform(low, high)
        if cents:
            return Decimal(str(raw)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return Decimal(int(raw))

    def date_between(self, start: date, end: date) -> date:
        delta = (end - start).days
        if delta <= 0:
            return start
        offset = self._rng.randint(0, delta)
        return start + timedelta(days=offset)

    def org_name(self) -> str:
        prefix = self._rng.choice(FICTIONAL_ORG_PREFIXES)
        suffix = self._rng.choice(FICTIONAL_ORG_SUFFIXES)
        return f"{prefix} {suffix}"

    def registration_number(self) -> str:
        """Purely fictional registration number pattern — NOT a real gov format."""
        state_code = self._rng.choice(["MH", "KA", "TN", "UP", "RJ", "GJ"])
        year = self._rng.randint(1990, 2020)
        seq = self._rng.randint(1000, 99999)
        return f"SYNTH/{state_code}/{year}/{seq:05d}"

    def sha256_placeholder(self, seed_str: str) -> str:
        """Generate deterministic SHA-256 hex from a seed string."""
        return hashlib.sha256(seed_str.encode()).hexdigest()

    def invoice_reference(self) -> str:
        num = self._rng.randint(1000, 99999)
        year = self._rng.randint(2022, 2026)
        return f"INV-{year}-{num:05d}"

    def storage_key_synthetic(self, org_id: str, doc_id: str) -> str:
        """Synthetic storage key; not a real MinIO path."""
        return f"synthetic/{org_id[:8]}/docs/{doc_id}.pdf"

    def datetime_in_year(self, year: int) -> datetime:
        start = datetime(year, 1, 1)
        end = datetime(year, 12, 31, 23, 59, 59)
        delta_secs = int((end - start).total_seconds())
        offset = self._rng.randint(0, delta_secs)
        return start + timedelta(seconds=offset)
