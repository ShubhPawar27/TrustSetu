"""
Base rule interface for GrantTrace deterministic reconciliation.
TrustSetu360 × JANVISHWAS.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot


@dataclass
class FindingRecordData:
    """Links a finding to the specific record that triggered it."""
    record_role: str  # 'subject' | 'comparison' | 'supporting'
    expenditure_id: str | None = None
    funding_receipt_id: str | None = None
    budget_allocation_id: str | None = None
    document_version_id: str | None = None


@dataclass
class FindingData:
    """A single finding produced by a rule evaluation."""
    rule_code: str
    rule_version: str
    finding_fingerprint: str
    summary: str
    observed_amount: Decimal | None = None
    expected_amount: Decimal | None = None
    difference_amount: Decimal | None = None
    calculation_details: dict[str, Any] = field(default_factory=dict)
    supporting_records: list[FindingRecordData] = field(default_factory=list)
    severity: str = "medium"
    data_completeness: str = "complete"


@dataclass
class RuleResult:
    findings: list[FindingData] = field(default_factory=list)


class BaseRule(ABC):
    RULE_CODE: ClassVar[str]
    RULE_VERSION: ClassVar[str]
    RULE_NAME: ClassVar[str]
    RULE_DESCRIPTION: ClassVar[str]

    @abstractmethod
    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        """Evaluate the rule against the input snapshot. Pure function — no DB access."""
        ...
