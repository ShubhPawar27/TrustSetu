"""
Pure unit tests for GrantTrace deterministic reconciliation rules (RULE-01 to RULE-06)
and GrantTraceEngine orchestrator.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from trustsetu.modules.reconciliation.engine import GrantTraceEngine
from trustsetu.modules.reconciliation.input_snapshot import (
    AllocationSnapshot,
    EvidenceRefSnapshot,
    ExpenditureSnapshot,
    ProjectPeriodSnapshot,
    ReceiptSnapshot,
    ReconciliationInputSnapshot,
    ReportedBalanceSnapshot,
)
from trustsetu.modules.reconciliation.rules.rule01_duplicate_invoice import Rule01DuplicateInvoice
from trustsetu.modules.reconciliation.rules.rule02_budget_overspend import Rule02BudgetOverspend
from trustsetu.modules.reconciliation.rules.rule03_out_of_period import Rule03OutOfPeriod
from trustsetu.modules.reconciliation.rules.rule04_missing_evidence import Rule04MissingEvidence
from trustsetu.modules.reconciliation.rules.rule05_balance_mismatch import Rule05BalanceMismatch
from trustsetu.modules.reconciliation.rules.rule06_invalid_transactions import (
    Rule06InvalidTransactions,
)

ORG_ID = "11111111-1111-1111-1111-111111111111"
GRANT_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
PROJ_ID = "c1111111-1111-1111-1111-111111111111"


def _make_exp(
    eid: str,
    *,
    amount: str = "10000.00",
    expense_date: date | None = date(2026, 6, 15),
    category: str = "Infrastructure",
    invoice_reference: str | None = None,
    transaction_reference: str | None = None,
    project_id: str | None = PROJ_ID,
    evidence_refs: list[EvidenceRefSnapshot] | None = None,
) -> ExpenditureSnapshot:
    refs = evidence_refs or []
    return ExpenditureSnapshot(
        id=eid,
        amount=Decimal(amount),
        expense_date=expense_date,
        category=category,
        status="posted",
        transaction_reference=transaction_reference or f"TXN-{eid}",
        invoice_reference=invoice_reference,
        project_id=project_id,
        source_row_number=None,
        import_batch_id=None,
        supersedes_expenditure_id=None,
        evidence_link_ids=[r.link_id for r in refs],
        evidence_refs=refs,
    )


def _base_snapshot(**kwargs) -> ReconciliationInputSnapshot:
    defaults = dict(
        organization_id=ORG_ID,
        grant_id=GRANT_ID,
        grant_award_amount=Decimal("1200000.00"),
        grant_start_date=date(2026, 4, 1),
        grant_end_date=date(2027, 3, 31),
        grant_reporting_period_start=None,
        grant_reporting_period_end=None,
        project_start_date=date(2026, 4, 1),
        project_end_date=date(2027, 3, 31),
        ruleset_version="1.0.0",
        evaluation_period_start=date(2026, 4, 1),
        evaluation_period_end=date(2027, 3, 31),
    )
    defaults.update(kwargs)
    return ReconciliationInputSnapshot(**defaults)


# ---------------------------------------------------------------------------
# RULE-01: Duplicate Invoice Reference
# ---------------------------------------------------------------------------

def test_rule01_detects_normalized_duplicates_and_ignores_blanks():
    snap = _base_snapshot(
        posted_expenditures=[
            _make_exp("e1", invoice_reference="  inv-2026  pipe-01 "),
            _make_exp("e2", invoice_reference="INV-2026 PIPE-01"),
            _make_exp("e3", invoice_reference="INV-UNIQUE"),
            _make_exp("e4", invoice_reference="   "),
            _make_exp("e5", invoice_reference=None),
        ]
    )
    res = Rule01DuplicateInvoice().evaluate(snap)
    assert len(res.findings) == 1
    f = res.findings[0]
    assert f.rule_code == "RULE-01"
    assert f.observed_amount is None
    assert f.expected_amount is None
    assert f.difference_amount is None
    assert f.calculation_details["normalized_invoice_reference"] == "INV-2026 PIPE-01"
    assert f.calculation_details["duplicate_count"] == 2
    assert {r.expenditure_id for r in f.supporting_records} == {"e1", "e2"}
    assert all(r.record_role == "subject" for r in f.supporting_records)


# ---------------------------------------------------------------------------
# RULE-02: Budget Category Overspend
# ---------------------------------------------------------------------------

def test_rule02_detects_overspend_sums_multi_project_allocations_and_skips_unallocated():
    snap = _base_snapshot(
        current_allocations=[
            AllocationSnapshot(id="a1", amount=Decimal("100000.00"), category="Infrastructure", project_id="p1", is_current=True),
            AllocationSnapshot(id="a2", amount=Decimal("100000.00"), category="Infrastructure", project_id="p2", is_current=True),
            AllocationSnapshot(id="a3", amount=Decimal("50000.00"), category="Monitoring", project_id="p1", is_current=True),
        ],
        posted_expenditures=[
            _make_exp("e1", category="Infrastructure", amount="120000.00"),
            _make_exp("e2", category="Infrastructure", amount="110000.00"),  # Total 2,30,000 > 2,00,000
            _make_exp("e3", category="Monitoring", amount="50000.00"),        # Exact boundary: <= 50,000 -> OK
            _make_exp("e4", category="UnallocatedCat", amount="20000.00"),   # No allocation -> skipped
        ],
    )
    res = Rule02BudgetOverspend().evaluate(snap)
    assert len(res.findings) == 1
    f = res.findings[0]
    assert f.rule_code == "RULE-02"
    assert f.observed_amount == Decimal("230000.00")
    assert f.expected_amount == Decimal("200000.00")
    assert f.difference_amount == Decimal("30000.00")
    assert {r.budget_allocation_id for r in f.supporting_records if r.record_role == "subject"} == {"a1", "a2"}
    assert {r.expenditure_id for r in f.supporting_records if r.record_role == "supporting"} == {"e1", "e2"}


# ---------------------------------------------------------------------------
# RULE-03: Out-of-Period Expenditure
# ---------------------------------------------------------------------------

def test_rule03_checks_inclusive_grant_and_project_boundaries():
    snap = _base_snapshot(
        project_periods={
            PROJ_ID: ProjectPeriodSnapshot(
                id=PROJ_ID, start_date=date(2026, 5, 1), end_date=date(2027, 2, 28)
            )
        },
        posted_expenditures=[
            _make_exp("on_proj_start", expense_date=date(2026, 5, 1)),     # inclusive OK
            _make_exp("on_proj_end", expense_date=date(2027, 2, 28)),      # inclusive OK
            _make_exp("before_grant", expense_date=date(2026, 3, 31)),     # violation
            _make_exp("after_project", expense_date=date(2027, 3, 15)),    # inside grant, outside project
            _make_exp("missing_date", expense_date=None),                  # skipped
        ],
    )
    res = Rule03OutOfPeriod().evaluate(snap)
    assert len(res.findings) == 2
    flagged_ids = {f.calculation_details["expenditure_id"] for f in res.findings}
    assert flagged_ids == {"before_grant", "after_project"}


# ---------------------------------------------------------------------------
# RULE-04: Missing Required Evidence
# ---------------------------------------------------------------------------

def test_rule04_unconfigured_produces_zero_findings():
    snap = _base_snapshot(
        evidence_required_above_amount=None,
        required_evidence_categories=(),
        posted_expenditures=[_make_exp("e1", amount="500000.00", evidence_refs=[])],
    )
    res = Rule04MissingEvidence().evaluate(snap)
    assert res.findings == []


def test_rule04_distinguishes_absent_present_quarantined_and_storage_outage():
    # 1. Absent vs Present vs Quarantined
    snap = _base_snapshot(
        evidence_required_above_amount=Decimal("50000.00"),
        posted_expenditures=[
            _make_exp("below_thresh", amount="50000.00", evidence_refs=[]),  # strictly above -> OK
            _make_exp(
                "has_ready_doc",
                amount="100000.00",
                evidence_refs=[EvidenceRefSnapshot(link_id="l1", document_version_id="dv1", processing_status="ready")],
            ),
            _make_exp("absent_doc", amount="60000.00", transaction_reference="TXN-ABS", evidence_refs=[]),
            _make_exp(
                "quarantined_doc",
                amount="70000.00",
                transaction_reference="TXN-QUAR",
                evidence_refs=[EvidenceRefSnapshot(link_id="l2", document_version_id="dv2", processing_status="quarantined")],
            ),
        ],
    )
    res = Rule04MissingEvidence().evaluate(snap)
    assert len(res.findings) == 2
    by_exp = {f.calculation_details["expenditure_id"]: f for f in res.findings}
    assert by_exp["absent_doc"].calculation_details["evidence_state"] == "absent"
    assert "not found in the evidence records for transaction TXN-ABS" in by_exp["absent_doc"].summary
    assert by_exp["quarantined_doc"].calculation_details["evidence_state"] == "quarantined"
    assert any(r.document_version_id == "dv2" for r in by_exp["quarantined_doc"].supporting_records)

    # 2. Storage outage skips findings safely
    snap_outage = _base_snapshot(
        evidence_required_above_amount=Decimal("50000.00"),
        storage_unavailable=True,
        posted_expenditures=[_make_exp("absent_doc", amount="60000.00", evidence_refs=[])],
    )
    assert Rule04MissingEvidence().evaluate(snap_outage).findings == []


# ---------------------------------------------------------------------------
# RULE-05: Balance Mismatch
# ---------------------------------------------------------------------------

def test_rule05_golden_match_mismatch_and_absent_data():
    # Golden Community Water fixture: award 12L, receipts 10L, spend 7.6L -> remaining_award = 4.4L
    receipts = [
        ReceiptSnapshot(id="r1", amount=Decimal("600000.00"), receipt_date=date(2026, 4, 15)),
        ReceiptSnapshot(id="r2", amount=Decimal("400000.00"), receipt_date=date(2026, 8, 10)),
    ]
    exps = [
        _make_exp("e1", amount="240000.00"),
        _make_exp("e2", amount="280000.00"),
        _make_exp("e3", amount="240000.00"),
    ]

    # Exact match -> 0 findings; mismatch -> 1 finding
    snap = _base_snapshot(
        receipts=receipts,
        posted_expenditures=exps,
        reported_balances=[
            ReportedBalanceSnapshot(
                id="rb-match",
                balance_type="remaining_award",
                reported_amount=Decimal("440000.00"),
                reporting_period_start=None,
                reporting_period_end=None,
            ),
            ReportedBalanceSnapshot(
                id="rb-mismatch",
                balance_type="remaining_received_funds",
                reported_amount=Decimal("250000.00"),  # calculated is 240000.00
                reporting_period_start=None,
                reporting_period_end=None,
            ),
        ],
    )
    res = Rule05BalanceMismatch().evaluate(snap)
    assert len(res.findings) == 1
    f = res.findings[0]
    assert f.rule_code == "RULE-05"
    assert f.observed_amount == Decimal("250000.00")
    assert f.expected_amount == Decimal("240000.00")
    assert f.difference_amount == Decimal("10000.00")

    # Missing posted expenditures -> recognized_expenditure is None -> does not fabricate 0
    snap_no_exp = _base_snapshot(
        receipts=receipts,
        posted_expenditures=[],
        reported_balances=[
            ReportedBalanceSnapshot(
                id="rb-1",
                balance_type="remaining_award",
                reported_amount=Decimal("1200000.00"),
                reporting_period_start=None,
                reporting_period_end=None,
            )
        ],
    )
    assert Rule05BalanceMismatch().evaluate(snap_no_exp).findings == []


# ---------------------------------------------------------------------------
# RULE-06 & GrantTraceEngine Orchestration
# ---------------------------------------------------------------------------

def test_rule06_and_full_engine_orchestration():
    snap = _base_snapshot(
        current_allocations=[
            AllocationSnapshot(id="a1", amount=Decimal("50000.00"), category="Equipment", project_id=PROJ_ID, is_current=True)
        ],
        posted_expenditures=[
            _make_exp("e1", category="Equipment", amount="60000.00", invoice_reference="DUP-1", expense_date=date(2025, 1, 1)),
            _make_exp("e2", category="Equipment", amount="10000.00", invoice_reference="DUP-1", expense_date=date(2026, 6, 1)),
        ],
    )
    assert Rule06InvalidTransactions().evaluate(snap).findings == []

    findings = GrantTraceEngine().run(snap)
    codes = {f.rule_code for f in findings}
    assert codes == {"RULE-01", "RULE-02", "RULE-03"}
    # Fingerprints must all be unique 64-char SHA-256 hex strings
    fps = [f.finding_fingerprint for f in findings]
    assert len(fps) == len(set(fps))
    assert all(len(fp) == 64 for fp in fps)
