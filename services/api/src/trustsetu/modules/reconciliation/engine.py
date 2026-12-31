"""
GrantTrace engine — TrustSetu360 × JANVISHWAS.

Executes all registered rules sequentially against a ReconciliationInputSnapshot,
deduplicates findings by fingerprint, and returns the consolidated list.

This is a pure orchestrator: no DB access, no side effects.
"""
from __future__ import annotations

import logging

from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.registry import RULES
from trustsetu.modules.reconciliation.rules.base import FindingData

logger = logging.getLogger(__name__)


class GrantTraceEngine:
    """
    Deterministic reconciliation engine.
    Runs all registered rules against the input snapshot and returns deduplicated findings.
    """

    def run(self, snapshot: ReconciliationInputSnapshot) -> list[FindingData]:
        """
        Execute all registered rules.
        Returns a list of FindingData, deduplicated by finding_fingerprint.
        Rule execution errors are logged and skipped (defensive — not silenced without audit).
        """
        all_findings: list[FindingData] = []
        seen_fingerprints: set[str] = set()

        for rule in RULES:
            try:
                result = rule.evaluate(snapshot)
                for finding in result.findings:
                    if finding.finding_fingerprint in seen_fingerprints:
                        logger.warning(
                            "Duplicate finding fingerprint detected",
                            extra={
                                "rule_code": rule.RULE_CODE,
                                "fingerprint": finding.finding_fingerprint,
                            },
                        )
                        continue
                    seen_fingerprints.add(finding.finding_fingerprint)
                    all_findings.append(finding)
            except Exception as exc:
                logger.error(
                    "Rule evaluation failed",
                    extra={
                        "rule_code": rule.RULE_CODE,
                        "rule_version": rule.RULE_VERSION,
                        "error": str(exc),
                    },
                    exc_info=True,
                )
                # Re-raise so the service marks the run as 'failed'
                raise

        logger.info(
            "GrantTrace engine completed",
            extra={
                "total_findings": len(all_findings),
                "rules_evaluated": len(RULES),
                "org_id": snapshot.organization_id,
                "grant_id": snapshot.grant_id,
            },
        )
        return all_findings
