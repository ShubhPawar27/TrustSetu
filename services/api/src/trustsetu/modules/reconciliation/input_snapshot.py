"""
Reconciliation input snapshot — TrustSetu360 × JANVISHWAS.

Collects all financial data needed for deterministic rule evaluation in batched queries
(zero N+1 queries, suitable for 10,000+ row grants).
Optionally uses REPEATABLE READ isolation when invoked at transaction start.
The resulting dict is deterministically fingerprinted via compute_input_fingerprint().
"""
from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import get_settings
from trustsetu.core.object_storage import StorageUnavailableError
from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    Project,
    ReportedBalance,
)

logger = logging.getLogger(__name__)


@dataclass
class EvidenceRefSnapshot:
    link_id: str
    document_version_id: str
    processing_status: str  # 'uploaded' | 'scanning' | 'ready' | 'quarantined' | 'failed'


@dataclass
class ExpenditureSnapshot:
    id: str
    amount: Decimal
    expense_date: date | None
    category: str
    status: str
    transaction_reference: str | None
    invoice_reference: str | None
    project_id: str | None
    source_row_number: int | None
    import_batch_id: str | None
    supersedes_expenditure_id: str | None
    evidence_link_ids: list[str] = field(default_factory=list)
    evidence_refs: list[EvidenceRefSnapshot] = field(default_factory=list)


@dataclass
class AllocationSnapshot:
    id: str
    amount: Decimal
    category: str
    project_id: str | None
    is_current: bool


@dataclass
class ReceiptSnapshot:
    id: str
    amount: Decimal
    receipt_date: date | None
    reference_number: str | None = None


@dataclass
class ReportedBalanceSnapshot:
    id: str
    balance_type: str
    reported_amount: Decimal
    reporting_period_start: date | None
    reporting_period_end: date | None


@dataclass
class ProjectPeriodSnapshot:
    id: str
    start_date: date
    end_date: date | None


@dataclass
class ReconciliationInputSnapshot:
    organization_id: str
    grant_id: str
    grant_award_amount: Decimal
    grant_start_date: date | None
    grant_end_date: date | None
    grant_reporting_period_start: date | None
    grant_reporting_period_end: date | None
    project_start_date: date | None
    project_end_date: date | None
    ruleset_version: str
    evaluation_period_start: date | None
    evaluation_period_end: date | None

    evidence_required_above_amount: Decimal | None = None
    required_evidence_categories: tuple[str, ...] = ()
    storage_unavailable: bool = False
    grant_sanctioned_amount: Decimal | None = None
    grant_status: str = "active"
    has_utilization_certificate: bool = False
    require_utilization_certificate: bool = False

    project_periods: dict[str, ProjectPeriodSnapshot] = field(default_factory=dict)
    receipts: list[ReceiptSnapshot] = field(default_factory=list)
    current_allocations: list[AllocationSnapshot] = field(default_factory=list)
    posted_expenditures: list[ExpenditureSnapshot] = field(default_factory=list)
    reported_balances: list[ReportedBalanceSnapshot] = field(default_factory=list)

    def to_fingerprint_dict(self) -> dict[str, Any]:
        """
        Canonical dict for deterministic fingerprinting.
        Only includes data and rule configuration that affect rule evaluation.
        """
        return {
            "organization_id": self.organization_id,
            "grant_id": self.grant_id,
            "ruleset_version": self.ruleset_version,
            "grant_award_amount": str(self.grant_award_amount),
            "grant_start_date": self.grant_start_date.isoformat() if self.grant_start_date else None,
            "grant_end_date": self.grant_end_date.isoformat() if self.grant_end_date else None,
            "evaluation_period_start": (
                self.evaluation_period_start.isoformat() if self.evaluation_period_start else None
            ),
            "evaluation_period_end": (
                self.evaluation_period_end.isoformat() if self.evaluation_period_end else None
            ),
            "evidence_required_above_amount": (
                str(self.evidence_required_above_amount)
                if self.evidence_required_above_amount is not None
                else None
            ),
            "required_evidence_categories": sorted(self.required_evidence_categories),
            "project_periods": sorted(
                [
                    {
                        "id": p.id,
                        "start_date": p.start_date.isoformat(),
                        "end_date": p.end_date.isoformat() if p.end_date else None,
                    }
                    for p in self.project_periods.values()
                ],
                key=lambda x: x["id"],
            ),
            "receipts": sorted(
                [
                    {
                        "id": r.id,
                        "amount": str(r.amount),
                        "receipt_date": r.receipt_date.isoformat() if r.receipt_date else None,
                    }
                    for r in self.receipts
                ],
                key=lambda x: x["id"],
            ),
            "current_allocations": sorted(
                [
                    {
                        "id": a.id,
                        "amount": str(a.amount),
                        "category": a.category,
                        "project_id": a.project_id,
                    }
                    for a in self.current_allocations
                ],
                key=lambda x: x["id"],
            ),
            "posted_expenditures": sorted(
                [
                    {
                        "id": e.id,
                        "amount": str(e.amount),
                        "expense_date": e.expense_date.isoformat() if e.expense_date else None,
                        "category": e.category,
                        "project_id": e.project_id,
                        "invoice_reference": e.invoice_reference,
                        "transaction_reference": e.transaction_reference,
                        "evidence_refs": sorted(
                            [
                                {
                                    "link_id": er.link_id,
                                    "document_version_id": er.document_version_id,
                                    "processing_status": er.processing_status,
                                }
                                for er in e.evidence_refs
                            ],
                            key=lambda x: x["link_id"],
                        ),
                    }
                    for e in self.posted_expenditures
                ],
                key=lambda x: x["id"],
            ),
            "reported_balances": sorted(
                [
                    {
                        "id": rb.id,
                        "balance_type": rb.balance_type,
                        "reported_amount": str(rb.reported_amount),
                        "reporting_period_start": (
                            rb.reporting_period_start.isoformat()
                            if rb.reporting_period_start
                            else None
                        ),
                        "reporting_period_end": (
                            rb.reporting_period_end.isoformat()
                            if rb.reporting_period_end
                            else None
                        ),
                    }
                    for rb in self.reported_balances
                ],
                key=lambda x: x["id"],
            ),
        }


async def build_input_snapshot(
    db: AsyncSession,
    organization_id: UUID,
    grant_id: UUID,
    ruleset_version: str,
    *,
    reporting_period_start: date | None = None,
    reporting_period_end: date | None = None,
    evidence_required_above_amount: Decimal | None = None,
    required_evidence_categories: list[str] | None = None,
    use_repeatable_read: bool = False,
) -> ReconciliationInputSnapshot:
    """
    Collect all financial data for a grant and org into a snapshot using batched queries.
    If use_repeatable_read=True and no transaction is active, sets REPEATABLE READ.
    """
    if use_repeatable_read and not db.in_transaction():
        await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))

    org_id_str = str(organization_id)
    grant_id_str = str(grant_id)

    # -- Grant --
    grant: Grant | None = (
        await db.execute(
            select(Grant).where(
                Grant.id == grant_id,
                Grant.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()

    if grant is None:
        from trustsetu.core.errors import not_found
        raise not_found("Grant")

    # -- Effective evaluation period --
    eff_start = reporting_period_start or grant.start_date
    eff_end = reporting_period_end or grant.end_date

    # -- Funding receipts --
    receipt_rows = (
        await db.execute(
            select(FundingReceipt).where(
                FundingReceipt.organization_id == organization_id,
                FundingReceipt.grant_id == grant_id,
            )
        )
    ).scalars().all()
    receipts = [
        ReceiptSnapshot(
            id=str(r.id),
            amount=r.amount,
            receipt_date=r.received_date,
            reference_number=r.reference_number,
        )
        for r in receipt_rows
    ]

    # -- Current budget allocations --
    alloc_rows = (
        await db.execute(
            select(BudgetAllocation).where(
                BudgetAllocation.organization_id == organization_id,
                BudgetAllocation.grant_id == grant_id,
                BudgetAllocation.is_current.is_(True),
            )
        )
    ).scalars().all()
    allocations = [
        AllocationSnapshot(
            id=str(a.id),
            amount=a.allocated_amount,
            category=a.category,
            project_id=str(a.project_id) if a.project_id else None,
            is_current=True,
        )
        for a in alloc_rows
    ]

    # -- Posted expenditures (explicitly excludes draft, superseded, void) --
    # Fetch only columns needed for rules & fingerprinting (avoids 10k+ ORM identity-map overhead)
    exp_rows = (
        await db.execute(
            select(
                Expenditure.id,
                Expenditure.amount,
                Expenditure.expense_date,
                Expenditure.category,
                Expenditure.status,
                Expenditure.transaction_reference,
                Expenditure.invoice_reference,
                Expenditure.project_id,
                Expenditure.source_row_number,
                Expenditure.import_batch_id,
                Expenditure.supersedes_expenditure_id,
            ).where(
                Expenditure.organization_id == organization_id,
                Expenditure.grant_id == grant_id,
                Expenditure.status == "posted",
            )
        )
    ).all()

    # -- Batch-load referenced projects --
    proj_ids = {row.project_id for row in exp_rows if row.project_id} | {
        a.project_id for a in alloc_rows if a.project_id
    }
    project_periods: dict[str, ProjectPeriodSnapshot] = {}
    first_proj_start: date | None = None
    first_proj_end: date | None = None
    if proj_ids:
        proj_rows = (
            await db.execute(
                select(Project).where(
                    Project.organization_id == organization_id,
                    Project.id.in_(proj_ids),
                )
            )
        ).scalars().all()
        for p in proj_rows:
            pid = str(p.id)
            project_periods[pid] = ProjectPeriodSnapshot(
                id=pid,
                start_date=p.start_date,
                end_date=p.end_date,
            )
        if proj_rows:
            first_proj_start = proj_rows[0].start_date
            first_proj_end = proj_rows[0].end_date

    # -- Batch-load evidence links via direct SQL JOIN (ZERO N+1, avoids 10k-bind IN clause) --
    ev_by_exp: dict[UUID, list[EvidenceRefSnapshot]] = defaultdict(list)
    storage_unavailable = False
    if exp_rows:
        try:
            ev_joined = (
                await db.execute(
                    select(
                        EvidenceLink.expenditure_id,
                        EvidenceLink.id,
                        EvidenceLink.document_version_id,
                        DocumentVersion.processing_status,
                    )
                    .join(
                        Expenditure,
                        EvidenceLink.expenditure_id == Expenditure.id,
                    )
                    .join(
                        DocumentVersion,
                        EvidenceLink.document_version_id == DocumentVersion.id,
                    )
                    .where(
                        EvidenceLink.organization_id == organization_id,
                        Expenditure.organization_id == organization_id,
                        Expenditure.grant_id == grant_id,
                        Expenditure.status == "posted",
                    )
                )
            ).all()
            for eid, link_id, dv_id, proc_status in ev_joined:
                if eid is not None:
                    ev_by_exp[eid].append(
                        EvidenceRefSnapshot(
                            link_id=str(link_id),
                            document_version_id=str(dv_id),
                            processing_status=proc_status,
                        )
                    )
        except StorageUnavailableError:
            storage_unavailable = True

    exp_snapshots: list[ExpenditureSnapshot] = []
    for exp in exp_rows:
        refs = ev_by_exp.get(exp.id, [])
        exp_snapshots.append(
            ExpenditureSnapshot(
                id=str(exp.id),
                amount=exp.amount,
                expense_date=exp.expense_date,
                category=exp.category,
                status=exp.status,
                transaction_reference=exp.transaction_reference,
                invoice_reference=exp.invoice_reference,
                project_id=str(exp.project_id) if exp.project_id else None,
                source_row_number=exp.source_row_number,
                import_batch_id=str(exp.import_batch_id) if exp.import_batch_id else None,
                supersedes_expenditure_id=(
                    str(exp.supersedes_expenditure_id) if exp.supersedes_expenditure_id else None
                ),
                evidence_link_ids=[r.link_id for r in refs],
                evidence_refs=refs,
            )
        )

    # -- Reported balances (for RULE-05) --
    rb_rows = (
        await db.execute(
            select(ReportedBalance).where(
                ReportedBalance.organization_id == organization_id,
                ReportedBalance.grant_id == grant_id,
            )
        )
    ).scalars().all()
    reported_balances = [
        ReportedBalanceSnapshot(
            id=str(rb.id),
            balance_type=rb.balance_type,
            reported_amount=rb.reported_amount,
            reporting_period_start=rb.reporting_period_start,
            reporting_period_end=rb.reporting_period_end,
        )
        for rb in rb_rows
    ]

    # Resolve explicit evidence rule config (default None unless configured)
    resolved_threshold = evidence_required_above_amount
    if resolved_threshold is None:
        settings_thresh = getattr(get_settings(), "GRANTTRACE_EVIDENCE_THRESHOLD", None)
        if settings_thresh is not None and str(settings_thresh).strip() != "":
            resolved_threshold = Decimal(str(settings_thresh))

    resolved_cats = tuple(
        sorted({c.strip() for c in (required_evidence_categories or []) if c.strip()})
    )

    uc_count = int(
        (
            await db.execute(
                select(EvidenceLink.id)
                .join(DocumentVersion, EvidenceLink.document_version_id == DocumentVersion.id)
                .join(Document, DocumentVersion.document_id == Document.id)
                .where(
                    EvidenceLink.organization_id == organization_id,
                    EvidenceLink.grant_id == grant_id,
                    Document.document_type == "utilization_certificate",
                )
            )
        ).first()
        is not None
    )

    return ReconciliationInputSnapshot(
        organization_id=org_id_str,
        grant_id=grant_id_str,
        grant_award_amount=grant.award_amount,
        grant_sanctioned_amount=grant.sanctioned_amount,
        grant_status=grant.status,
        has_utilization_certificate=bool(uc_count),
        grant_start_date=grant.start_date,
        grant_end_date=grant.end_date,
        grant_reporting_period_start=getattr(grant, "reporting_period_start", None),
        grant_reporting_period_end=getattr(grant, "reporting_period_end", None),
        project_start_date=first_proj_start,
        project_end_date=first_proj_end,
        ruleset_version=ruleset_version,
        evaluation_period_start=eff_start,
        evaluation_period_end=eff_end,
        evidence_required_above_amount=resolved_threshold,
        required_evidence_categories=resolved_cats,
        storage_unavailable=storage_unavailable,
        project_periods=project_periods,
        receipts=receipts,
        current_allocations=allocations,
        posted_expenditures=exp_snapshots,
        reported_balances=reported_balances,
    )
