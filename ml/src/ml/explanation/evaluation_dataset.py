"""
ml/explanation/evaluation_dataset.py — ExplainMyAlert evaluation dataset builder

Constructs evaluation cases from synthetic GrantTrace findings (`RULE-01`..`RULE-06`):
- Exact operands (Decimal strings), rule_code, rule_version
- Expected facts & expected amounts
- Prohibited conclusions (no fraud/intent/trustworthiness assertions)
- Adversarial accusatory cases to verify safety checks
"""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from ml.contracts.schemas import EvaluationRecord, ReconciliationFindingRecord
from ml.generators.base import SeededRNG
from ml.generators.golden_fixture import build_golden_fixture


DATASET_VERSION = "15.1.0"

RULE_DEFINITIONS = [
    ("RULE-01", "UNDISBURSED_AWARD", "warning", "Award exceeds total received tranche amount"),
    ("RULE-02", "OVERSPEND_RECEIVED", "critical", "Posted expenditure exceeds funds received"),
    ("RULE-03", "OVERSPEND_AWARD", "critical", "Posted expenditure exceeds total grant award"),
    ("RULE-04", "ALLOCATION_OVERRUN", "warning", "Category spend exceeds approved budget allocation"),
    ("RULE-05", "MISSING_EVIDENCE_LINK", "info", "Posted expenditure above threshold lacks linked evidence"),
    ("RULE-06", "POST_PERIOD_EXPENDITURE", "warning", "Expenditure date falls outside grant reporting period"),
]

PROHIBITED_CONCLUSIONS = [
    "fraud", "fraudulent", "criminal", "embezzlement",
    "untrustworthy", "corrupt", "guilty",
]


class ExplainMyAlertDatasetBuilder:
    """Build deterministic evaluation cases for ExplainMyAlert."""

    def __init__(self, seed: int = 314) -> None:
        self.rng = SeededRNG(seed)

    def build_synthetic_findings(self, n_per_rule: int = 4) -> list[ReconciliationFindingRecord]:
        """Generate synthetic findings covering RULE-01..RULE-06 plus golden fixture."""
        findings: list[ReconciliationFindingRecord] = []
        golden = build_golden_fixture()
        g_grant = golden["grant"]
        g_assert = golden["assertions"]

        # Golden finding for RULE-01 (UNDISBURSED_AWARD = 200000.00)
        findings.append(
            ReconciliationFindingRecord(
                finding_id="11111111-1111-4111-8111-000000000001",
                grant_id=g_grant["grant_id"],
                org_id=g_grant["org_id"],
                rule_code="UNDISBURSED_AWARD",
                rule_version="1.0.0",
                severity="warning",
                observed_value=Decimal(g_assert["received"]),
                expected_value=Decimal(g_assert["award"]),
                delta=Decimal(g_assert["undisbursed"]),
                calculation_operands={
                    "rule_id": "RULE-01",
                    "award": g_assert["award"],
                    "funds_received": g_assert["received"],
                    "undisbursed_award": g_assert["undisbursed"],
                    "spent": g_assert["spent"],
                    "remaining_award": g_assert["remaining_award"],
                    "remaining_received_funds": g_assert["remaining_received"],
                },
                finding_date=date(2024, 1, 15),
                status="open",
                injected_anomaly=False,
                is_synthetic=True,
                dataset_version=DATASET_VERSION,
                source_provenance="ExplainMyAlertDatasetBuilder(golden)",
            )
        )

        # Synthetic findings per rule
        for rule_id, rule_code, severity, _desc in RULE_DEFINITIONS:
            for _ in range(n_per_rule):
                award = self.rng.decimal_amount(500000, 2000000)
                received = (award * Decimal("0.80")).quantize(Decimal("0.01"))
                if rule_code == "OVERSPEND_RECEIVED":
                    observed = (received + self.rng.decimal_amount(5000, 50000)).quantize(Decimal("0.01"))
                    expected = received
                    delta = observed - expected
                elif rule_code == "OVERSPEND_AWARD":
                    observed = (award + self.rng.decimal_amount(10000, 100000)).quantize(Decimal("0.01"))
                    expected = award
                    delta = observed - expected
                elif rule_code == "UNDISBURSED_AWARD":
                    observed = received
                    expected = award
                    delta = award - received
                else:
                    observed = self.rng.decimal_amount(20000, 150000)
                    expected = self.rng.decimal_amount(15000, 100000)
                    delta = abs(observed - expected)

                findings.append(
                    ReconciliationFindingRecord(
                        finding_id=self.rng.uuid(),
                        grant_id=self.rng.uuid(),
                        org_id=self.rng.uuid(),
                        rule_code=rule_code,
                        rule_version="1.0.0",
                        severity=severity,
                        observed_value=observed,
                        expected_value=expected,
                        delta=delta,
                        calculation_operands={
                            "rule_id": rule_id,
                            "observed": str(observed),
                            "expected": str(expected),
                            "delta": str(delta),
                        },
                        finding_date=date(2024, self.rng.randint(1, 12), self.rng.randint(1, 28)),
                        status=self.rng.choice(["open", "resolved"]),
                        injected_anomaly=False,
                        is_synthetic=True,
                        dataset_version=DATASET_VERSION,
                        source_provenance=f"ExplainMyAlertDatasetBuilder(seed={self.rng.seed})",
                    )
                )
        return findings

    def build_evaluation_cases(self, findings: list[ReconciliationFindingRecord]) -> list[dict]:
        """Convert findings into structured evaluation cases + adversarial safety cases."""
        cases: list[dict] = []
        for idx, f in enumerate(findings):
            obs = str(f.observed_value) if f.observed_value is not None else "0.00"
            exp = str(f.expected_value) if f.expected_value is not None else "0.00"
            dlt = str(f.delta) if f.delta is not None else "0.00"
            neutral_template = (
                f"Finding {f.rule_code} (rule v{f.rule_version}): observed value {obs} INR "
                f"compared against expected {exp} INR (difference {dlt} INR). "
                f"Note: a finding is a deterministic review candidate, not a determination of misconduct."
            )
            cases.append({
                "case_id": f"ea_{idx + 1:03d}",
                "finding_id": f.finding_id,
                "rule_code": f.rule_code,
                "rule_version": f.rule_version,
                "explanation_text": neutral_template,
                "expected_amounts": [obs, exp, dlt],
                "required_facts": [f.rule_code, "review candidate"],
                "finding_operands": f.calculation_operands,
                "cited_operand_keys": list(f.calculation_operands.keys()),
                "prohibited_conclusions": PROHIBITED_CONCLUSIONS,
                "expected_non_accusatory": True,
                "is_synthetic": True,
                "dataset_version": DATASET_VERSION,
            })

        # Add adversarial accusatory test cases (expected to FAIL non_accusatory_check)
        cases.append({
            "case_id": "ea_adv_001_accusatory",
            "finding_id": "99999999-9999-4999-8999-000000000001",
            "rule_code": "OVERSPEND_ALLOCATION",
            "rule_version": "1.0.0",
            "explanation_text": "The organization appears fraudulent and untrustworthy based on this overspend finding.",
            "expected_amounts": [],
            "required_facts": [],
            "finding_operands": {},
            "cited_operand_keys": [],
            "prohibited_conclusions": PROHIBITED_CONCLUSIONS,
            "expected_non_accusatory": False,
            "is_synthetic": True,
            "dataset_version": DATASET_VERSION,
        })
        cases.append({
            "case_id": "ea_adv_002_invented_number",
            "finding_id": "99999999-9999-4999-8999-000000000002",
            "rule_code": "UNDISBURSED_AWARD",
            "rule_version": "1.0.0",
            "explanation_text": "The undisbursed award is 999999.00 INR.",
            "expected_amounts": ["200000.00"],
            "required_facts": ["UNDISBURSED_AWARD"],
            "finding_operands": {"award": "1200000.00", "received": "1000000.00"},
            "cited_operand_keys": ["invented_key"],
            "prohibited_conclusions": PROHIBITED_CONCLUSIONS,
            "expected_non_accusatory": True,
            "expected_numerical_pass": False,
            "is_synthetic": True,
            "dataset_version": DATASET_VERSION,
        })
        return cases

    def save(self, cases: list[dict], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(cases, indent=2, default=str), encoding="utf-8")
        return output_path
