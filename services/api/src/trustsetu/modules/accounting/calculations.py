"""
Centralized deterministic financial calculation service — TrustSetu360 × JANVISHWAS.

Financial contract (DATABASE.md §4, API.md §4, PRD.md §8.7):
- Exact Decimal arithmetic throughout; NEVER use floating-point math.
- All monetary values quantized to 2 decimal places (INR).
- Clear distinction between:
  1. award_amount (grant ceiling)
  2. funds_received (actual cash tranches recorded in funding_receipts)
  3. total_allocated (sum of current is_current=True budget_allocations)
  4. undisbursed_award = award_amount - funds_received
  5. unallocated_award = award_amount - total_allocated
  6. recognized_expenditure = sum of eligible posted expenditures (None when no records exist)
  7. remaining_award = award_amount - recognized_expenditure (None if expenditure unavailable)
  8. remaining_received_funds = funds_received - recognized_expenditure (None if expenditure unavailable)
- Zero vs missing/unavailable values are explicitly distinguished.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    Project,
)

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal_money(value: Decimal | int | str) -> Decimal:
    """Convert an exact numeric representation to 2-decimal-place Decimal."""
    if isinstance(value, float):
        raise TypeError("Floating-point values are prohibited for monetary calculations.")
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def parse_api_money(value: object, *, allow_zero: bool = True) -> Decimal:
    """
    Validate external API monetary input.
    Rejects floating-point numbers, non-finite values, >2 decimal places,
    and negative (or zero when allow_zero=False) amounts.
    """
    if isinstance(value, float):
        raise ValueError("Monetary values must be provided as decimal strings, not floats.")
    if isinstance(value, bool):
        raise ValueError("Monetary value cannot be boolean.")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, (int, str)):
        raw = str(value).strip()
        if not raw:
            raise ValueError("Monetary value must not be blank.")
        try:
            dec = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError("Invalid monetary amount format.") from exc
    else:
        raise ValueError("Invalid monetary amount type.")

    if not dec.is_finite():
        raise ValueError("Monetary amount must be finite.")

    exp = dec.as_tuple().exponent
    if isinstance(exp, int) and exp < -2:
        raise ValueError("Monetary amount must have at most 2 decimal places.")

    if allow_zero:
        if dec < ZERO:
            raise ValueError("Monetary amount must be greater than or equal to 0.00.")
    else:
        if dec <= ZERO:
            raise ValueError("Monetary amount must be greater than 0.00.")

    return dec.quantize(TWO_PLACES)


def format_money_str(value: Decimal | None) -> str | None:
    """Serialize Decimal money to exact string (e.g. '1200000.00'), preserving None."""
    if value is None:
        return None
    return f"{value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP):.2f}"


def _compute_utilization_pct(numerator: Decimal | None, denominator: Decimal) -> str | None:
    """
    Compute percentage utilization (numerator / denominator * 100) rounded to 2 decimal places.
    Returns None when expenditure is unavailable or denominator is zero.
    """
    if numerator is None or denominator <= ZERO:
        return None
    pct = ((numerator * Decimal("100")) / denominator).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return f"{pct:.2f}"


@dataclass(frozen=True)
class GrantFinancialMetrics:
    award_amount: Decimal
    funds_received: Decimal
    total_allocated: Decimal
    undisbursed_award: Decimal
    unallocated_award: Decimal
    recognized_expenditure: Decimal | None
    remaining_award: Decimal | None
    remaining_received_funds: Decimal | None
    receipt_count: int
    allocation_count: int
    expenditure_status: str  # 'posted_records_available' | 'not_recorded'
    posted_expenditure_count: int = 0
    sanctioned_amount: Decimal | None = None
    released_amount: Decimal | None = None
    disbursement_gap: Decimal | None = None
    budget_variance: Decimal | None = None
    unspent_balance: Decimal | None = None
    evidence_coverage_pct: str | None = None

    def to_dict(self, currency: str = "INR") -> dict[str, Any]:
        return {
            "currency": currency,
            "award_amount": format_money_str(self.award_amount),
            "commitment_status": "commitment_unavailable" if self.award_amount <= ZERO else "available",
            "sanctioned_amount": format_money_str(self.sanctioned_amount),
            "released_amount": format_money_str(self.released_amount),
            "disbursement_gap": format_money_str(self.disbursement_gap),
            "funds_received": format_money_str(self.funds_received),
            "total_allocated": format_money_str(self.total_allocated),
            "undisbursed_award": format_money_str(self.undisbursed_award),
            "unallocated_award": format_money_str(self.unallocated_award),
            "recognized_expenditure": format_money_str(self.recognized_expenditure),
            "remaining_award": format_money_str(self.remaining_award),
            "remaining_received_funds": format_money_str(self.remaining_received_funds),
            "budget_variance": format_money_str(self.budget_variance),
            "unspent_balance": format_money_str(self.unspent_balance),
            "evidence_coverage_pct": self.evidence_coverage_pct,
            "award_utilization_pct": _compute_utilization_pct(
                self.recognized_expenditure, self.award_amount
            ),
            "received_utilization_pct": _compute_utilization_pct(
                self.recognized_expenditure, self.funds_received
            ),
            "receipt_count": self.receipt_count,
            "allocation_count": self.allocation_count,
            "posted_expenditure_count": self.posted_expenditure_count,
            "expenditure_status": self.expenditure_status,
        }


def calculate_grant_financial_metrics(
    *,
    award_amount: Decimal,
    receipts: Sequence[Decimal],
    current_allocations: Sequence[Decimal],
    posted_expenditures: Sequence[Decimal] | None = None,
) -> GrantFinancialMetrics:
    """
    Pure deterministic calculation of grant balances.
    Does not fabricate expenditure when posted_expenditures is None or empty.
    Never clamps negative balances to zero so anomalies remain visible for review.
    """
    award = to_decimal_money(award_amount)
    received = sum((to_decimal_money(r) for r in receipts), ZERO).quantize(TWO_PLACES)
    allocated = sum((to_decimal_money(a) for a in current_allocations), ZERO).quantize(TWO_PLACES)

    undisbursed = (award - received).quantize(TWO_PLACES)
    unallocated = (award - allocated).quantize(TWO_PLACES)

    if posted_expenditures is not None and len(posted_expenditures) > 0:
        spent = sum((to_decimal_money(e) for e in posted_expenditures), ZERO).quantize(TWO_PLACES)
        rem_award: Decimal | None = (award - spent).quantize(TWO_PLACES)
        rem_received: Decimal | None = (received - spent).quantize(TWO_PLACES)
        exp_status = "posted_records_available"
        exp_count = len(posted_expenditures)
    else:
        spent = None
        rem_award = None
        rem_received = None
        exp_status = "not_recorded"
        exp_count = 0

    return GrantFinancialMetrics(
        award_amount=award,
        funds_received=received,
        total_allocated=allocated,
        undisbursed_award=undisbursed,
        unallocated_award=unallocated,
        recognized_expenditure=spent,
        remaining_award=rem_award,
        remaining_received_funds=rem_received,
        receipt_count=len(receipts),
        allocation_count=len(current_allocations),
        expenditure_status=exp_status,
        posted_expenditure_count=exp_count,
    )


async def get_grant_financial_summary(
    db: AsyncSession,
    organization_id: UUID,
    grant: Grant,
) -> GrantFinancialMetrics:
    """Compute live deterministic financial metrics for a single grant from PostgreSQL."""
    rec_row = (
        await db.execute(
            select(
                func.coalesce(func.sum(FundingReceipt.amount), ZERO),
                func.count(FundingReceipt.id),
            ).where(
                FundingReceipt.organization_id == organization_id,
                FundingReceipt.grant_id == grant.id,
            )
        )
    ).one()
    funds_received = to_decimal_money(rec_row[0])
    receipt_count = int(rec_row[1])

    alloc_row = (
        await db.execute(
            select(
                func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
                func.count(BudgetAllocation.id),
            ).where(
                BudgetAllocation.organization_id == organization_id,
                BudgetAllocation.grant_id == grant.id,
                BudgetAllocation.is_current.is_(True),
            )
        )
    ).one()
    total_allocated = to_decimal_money(alloc_row[0])
    allocation_count = int(alloc_row[1])

    exp_row = (
        await db.execute(
            select(
                func.coalesce(func.sum(Expenditure.amount), ZERO),
                func.count(Expenditure.id),
            ).where(
                Expenditure.organization_id == organization_id,
                Expenditure.grant_id == grant.id,
                Expenditure.status == "posted",
            )
        )
    ).one()
    exp_sum = to_decimal_money(exp_row[0])
    exp_count = int(exp_row[1])

    award = to_decimal_money(grant.award_amount)
    undisbursed = (award - funds_received).quantize(TWO_PLACES)
    unallocated = (award - total_allocated).quantize(TWO_PLACES)

    if exp_count > 0:
        recognized: Decimal | None = exp_sum
        rem_award: Decimal | None = (award - exp_sum).quantize(TWO_PLACES)
        rem_received: Decimal | None = (funds_received - exp_sum).quantize(TWO_PLACES)
        exp_status = "posted_records_available"
    else:
        recognized = None
        rem_award = None
        rem_received = None
        exp_status = "not_recorded"

    from trustsetu.models.evidence import EvidenceLink

    ev_pct: str | None = None
    if exp_count > 0:
        ev_cnt = int(
            (
                await db.execute(
                    select(func.count(func.distinct(EvidenceLink.expenditure_id))).where(
                        EvidenceLink.organization_id == organization_id,
                        EvidenceLink.expenditure_id.in_(
                            select(Expenditure.id).where(
                                Expenditure.organization_id == organization_id,
                                Expenditure.grant_id == grant.id,
                                Expenditure.status == "posted",
                            )
                        ),
                    )
                )
            ).scalar_one()
        )
        ev_pct = f"{((Decimal(ev_cnt) * Decimal('100')) / Decimal(exp_count)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP):.2f}"

    raw_sanctioned = getattr(grant, "sanctioned_amount", None)
    raw_released = getattr(grant, "released_amount", None)
    sanctioned = to_decimal_money(raw_sanctioned) if raw_sanctioned is not None else award
    released = to_decimal_money(raw_released) if raw_released is not None else None
    disb_gap = (sanctioned - released).quantize(TWO_PLACES) if released is not None else None
    budget_var = (total_allocated - exp_sum).quantize(TWO_PLACES) if (total_allocated > ZERO and exp_count > 0) else None
    opening_bal = to_decimal_money(getattr(grant, "opening_balance", ZERO) or ZERO)
    other_in = to_decimal_money(getattr(grant, "other_inflows", ZERO) or ZERO)
    refunds = to_decimal_money(getattr(grant, "refunds_amount", ZERO) or ZERO)
    other_out = to_decimal_money(getattr(grant, "other_outflows", ZERO) or ZERO)
    unspent = (
        (opening_bal + funds_received + other_in - exp_sum - refunds - other_out).quantize(TWO_PLACES)
        if exp_count > 0
        else None
    )

    return GrantFinancialMetrics(
        award_amount=award,
        funds_received=funds_received,
        total_allocated=total_allocated,
        undisbursed_award=undisbursed,
        unallocated_award=unallocated,
        recognized_expenditure=recognized,
        remaining_award=rem_award,
        remaining_received_funds=rem_received,
        receipt_count=receipt_count,
        allocation_count=allocation_count,
        expenditure_status=exp_status,
        posted_expenditure_count=exp_count,
        sanctioned_amount=sanctioned,
        released_amount=released,
        disbursement_gap=disb_gap,
        budget_variance=budget_var,
        unspent_balance=unspent,
        evidence_coverage_pct=ev_pct,
    )


async def get_organization_financial_summary(
    db: AsyncSession,
    organization_id: UUID,
    *,
    reporting_period: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """
    Compute organization-wide financial overview across projects, grants,
    funding receipts, current budget allocations, and current posted expenditures.
    Excludes draft, superseded, and void records from recognized expenditure.
    """
    # Projects
    proj_list = (
        await db.execute(
            select(Project).where(Project.organization_id == organization_id).order_by(Project.name)
        )
    ).scalars().all()
    total_projects = len(proj_list)
    active_projects = sum(1 for p in proj_list if p.status == "active")
    project_name_map = {p.id: p.name for p in proj_list}

    # Grants matching optional reporting_period filter
    grant_stmt = select(Grant).where(Grant.organization_id == organization_id)
    if reporting_period:
        grant_stmt = grant_stmt.where(Grant.reporting_period == reporting_period)
    grants = (await db.execute(grant_stmt.order_by(Grant.start_date.desc(), Grant.id))).scalars().all()
    grant_ids = [g.id for g in grants]

    if not grant_ids:
        return {
            "currency": "INR",
            "total_projects": total_projects,
            "active_projects": active_projects,
            "total_grants": 0,
            "active_grants": 0,
            "total_awarded": "0.00",
            "total_received": "0.00",
            "total_allocated": "0.00",
            "undisbursed_award": "0.00",
            "unallocated_award": "0.00",
            "recognized_expenditure": None,
            "remaining_award": None,
            "remaining_received_funds": None,
            "award_utilization_pct": None,
            "received_utilization_pct": None,
            "expenditure_status": "not_recorded",
            "posted_expenditure_count": 0,
            "grant_breakdown": [],
            "project_breakdown": [],
            "category_allocations": [],
        }

    # Aggregated receipts per grant
    receipt_sums_rows = (
        await db.execute(
            select(
                FundingReceipt.grant_id,
                func.coalesce(func.sum(FundingReceipt.amount), ZERO),
                func.count(FundingReceipt.id),
            )
            .where(
                FundingReceipt.organization_id == organization_id,
                FundingReceipt.grant_id.in_(grant_ids),
            )
            .group_by(FundingReceipt.grant_id)
        )
    ).all()
    receipt_by_grant = {r[0]: (to_decimal_money(r[1]), int(r[2])) for r in receipt_sums_rows}

    # Aggregated current allocations per grant
    alloc_sums_rows = (
        await db.execute(
            select(
                BudgetAllocation.grant_id,
                func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
            )
            .where(
                BudgetAllocation.organization_id == organization_id,
                BudgetAllocation.grant_id.in_(grant_ids),
                BudgetAllocation.is_current.is_(True),
            )
            .group_by(BudgetAllocation.grant_id)
        )
    ).all()
    alloc_by_grant = {r[0]: to_decimal_money(r[1]) for r in alloc_sums_rows}

    # Current allocations per project (is_current=True)
    proj_alloc_rows = (
        await db.execute(
            select(
                BudgetAllocation.project_id,
                func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
            )
            .where(
                BudgetAllocation.organization_id == organization_id,
                BudgetAllocation.grant_id.in_(grant_ids),
                BudgetAllocation.is_current.is_(True),
            )
            .group_by(BudgetAllocation.project_id)
        )
    ).all()
    alloc_by_project = {r[0]: to_decimal_money(r[1]) for r in proj_alloc_rows}

    # Posted expenditures per grant (strictly status == 'posted'; optional expense_date bounds)
    exp_grant_stmt = select(
        Expenditure.grant_id,
        func.coalesce(func.sum(Expenditure.amount), ZERO),
        func.count(Expenditure.id),
    ).where(
        Expenditure.organization_id == organization_id,
        Expenditure.grant_id.in_(grant_ids),
        Expenditure.status == "posted",
    )
    if start_date:
        exp_grant_stmt = exp_grant_stmt.where(Expenditure.expense_date >= start_date)
    if end_date:
        exp_grant_stmt = exp_grant_stmt.where(Expenditure.expense_date <= end_date)
    exp_grant_rows = (await db.execute(exp_grant_stmt.group_by(Expenditure.grant_id))).all()
    exp_by_grant = {r[0]: (to_decimal_money(r[1]), int(r[2])) for r in exp_grant_rows}

    # Posted expenditures per project
    exp_proj_stmt = select(
        Expenditure.project_id,
        func.coalesce(func.sum(Expenditure.amount), ZERO),
        func.count(Expenditure.id),
    ).where(
        Expenditure.organization_id == organization_id,
        Expenditure.grant_id.in_(grant_ids),
        Expenditure.status == "posted",
    )
    if start_date:
        exp_proj_stmt = exp_proj_stmt.where(Expenditure.expense_date >= start_date)
    if end_date:
        exp_proj_stmt = exp_proj_stmt.where(Expenditure.expense_date <= end_date)
    exp_proj_rows = (await db.execute(exp_proj_stmt.group_by(Expenditure.project_id))).all()
    exp_by_project = {r[0]: (to_decimal_money(r[1]), int(r[2])) for r in exp_proj_rows}

    # Category-wise allocations and category-wise posted spend
    cat_alloc_rows = (
        await db.execute(
            select(
                BudgetAllocation.category,
                func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
                func.count(BudgetAllocation.id),
            )
            .where(
                BudgetAllocation.organization_id == organization_id,
                BudgetAllocation.grant_id.in_(grant_ids),
                BudgetAllocation.is_current.is_(True),
            )
            .group_by(BudgetAllocation.category)
        )
    ).all()
    cat_alloc_map = {row[0]: (to_decimal_money(row[1]), int(row[2])) for row in cat_alloc_rows}

    cat_exp_stmt = select(
        Expenditure.category,
        func.coalesce(func.sum(Expenditure.amount), ZERO),
        func.count(Expenditure.id),
    ).where(
        Expenditure.organization_id == organization_id,
        Expenditure.grant_id.in_(grant_ids),
        Expenditure.status == "posted",
    )
    if start_date:
        cat_exp_stmt = cat_exp_stmt.where(Expenditure.expense_date >= start_date)
    if end_date:
        cat_exp_stmt = cat_exp_stmt.where(Expenditure.expense_date <= end_date)
    cat_exp_rows = (await db.execute(cat_exp_stmt.group_by(Expenditure.category))).all()
    cat_exp_map = {row[0]: (to_decimal_money(row[1]), int(row[2])) for row in cat_exp_rows}

    all_categories = sorted(set(cat_alloc_map.keys()) | set(cat_exp_map.keys()))
    category_allocations = []
    for cat in all_categories:
        alloc_amt, alloc_cnt = cat_alloc_map.get(cat, (ZERO, 0))
        spent_amt, spent_cnt = cat_exp_map.get(cat, (ZERO, 0))
        category_allocations.append(
            {
                "category": cat,
                "allocated_amount": format_money_str(alloc_amt),
                "allocation_count": alloc_cnt,
                "recognized_expenditure": format_money_str(spent_amt) if spent_cnt > 0 else None,
                "posted_expenditure_count": spent_cnt,
            }
        )
    category_allocations.sort(
        key=lambda c: Decimal(c["recognized_expenditure"] or c["allocated_amount"] or "0.00"),
        reverse=True,
    )

    project_breakdown = []
    for proj_id in sorted(set(alloc_by_project.keys()) | set(exp_by_project.keys()), key=lambda pid: project_name_map.get(pid, "")):
        p_alloc = alloc_by_project.get(proj_id, ZERO)
        p_spent, p_cnt = exp_by_project.get(proj_id, (ZERO, 0))
        project_breakdown.append(
            {
                "project_id": str(proj_id),
                "project_name": project_name_map.get(proj_id, "Unknown Project"),
                "total_allocated": format_money_str(p_alloc),
                "recognized_expenditure": format_money_str(p_spent) if p_cnt > 0 else None,
                "posted_expenditure_count": p_cnt,
            }
        )

    total_awarded = ZERO
    total_received = ZERO
    total_allocated = ZERO
    total_spent = ZERO
    total_posted_count = 0
    active_grants = 0
    grant_breakdown = []
    currencies_seen: set[str] = set()
    totals_by_currency: dict[str, dict[str, Any]] = {}
    all_converted_inr_available = True

    for g in grants:
        if g.status == "active":
            active_grants += 1
        g_curr = (getattr(g, "currency", None) or "INR").upper()
        currencies_seen.add(g_curr)
        award = to_decimal_money(g.award_amount)
        received, rec_count = receipt_by_grant.get(g.id, (ZERO, 0))
        allocated = alloc_by_grant.get(g.id, ZERO)
        g_spent, g_exp_count = exp_by_grant.get(g.id, (ZERO, 0))
        undisbursed = (award - received).quantize(TWO_PLACES)

        bucket = totals_by_currency.setdefault(
            g_curr,
            {
                "currency": g_curr,
                "grant_count": 0,
                "total_awarded": ZERO,
                "total_received": ZERO,
                "total_allocated": ZERO,
                "recognized_expenditure": ZERO,
                "posted_expenditure_count": 0,
            },
        )
        bucket["grant_count"] += 1
        bucket["total_awarded"] = (bucket["total_awarded"] + award).quantize(TWO_PLACES)
        bucket["total_received"] = (bucket["total_received"] + received).quantize(TWO_PLACES)
        bucket["total_allocated"] = (bucket["total_allocated"] + allocated).quantize(TWO_PLACES)
        bucket["recognized_expenditure"] = (bucket["recognized_expenditure"] + g_spent).quantize(TWO_PLACES)
        bucket["posted_expenditure_count"] += g_exp_count

        if g_curr != "INR" and getattr(g, "inr_conversion_rate", None) is None:
            all_converted_inr_available = False

        total_awarded = (total_awarded + award).quantize(TWO_PLACES)
        total_received = (total_received + received).quantize(TWO_PLACES)
        total_allocated = (total_allocated + allocated).quantize(TWO_PLACES)
        total_spent = (total_spent + g_spent).quantize(TWO_PLACES)
        total_posted_count += g_exp_count

        g_recognized = g_spent if g_exp_count > 0 else None
        conv_inr = g.converted_inr_award_amount
        grant_breakdown.append(
            {
                "grant_id": str(g.id),
                "grant_name": g.grant_name,
                "funding_source": g.funding_source,
                "reporting_period": g.reporting_period,
                "currency": g_curr,
                "status": g.status,
                "award_amount": format_money_str(award),
                "converted_inr_award_amount": (
                    format_money_str(to_decimal_money(conv_inr))
                    if conv_inr is not None
                    else None
                ),
                "funds_received": format_money_str(received),
                "total_allocated": format_money_str(allocated),
                "undisbursed_award": format_money_str(undisbursed),
                "recognized_expenditure": format_money_str(g_recognized),
                "remaining_award": format_money_str((award - g_spent).quantize(TWO_PLACES))
                if g_recognized is not None
                else None,
                "remaining_received_funds": format_money_str((received - g_spent).quantize(TWO_PLACES))
                if g_recognized is not None
                else None,
                "award_utilization_pct": _compute_utilization_pct(g_recognized, award),
                "receipt_count": rec_count,
                "posted_expenditure_count": g_exp_count,
            }
        )

    mixed_currencies = len(currencies_seen) > 1
    summary_currency = next(iter(currencies_seen)) if len(currencies_seen) == 1 else "MIXED"
    formatted_by_currency = {
        c: {
            "currency": c,
            "grant_count": v["grant_count"],
            "total_awarded": format_money_str(v["total_awarded"]),
            "total_received": format_money_str(v["total_received"]),
            "total_allocated": format_money_str(v["total_allocated"]),
            "undisbursed_award": format_money_str((v["total_awarded"] - v["total_received"]).quantize(TWO_PLACES)),
            "recognized_expenditure": (
                format_money_str(v["recognized_expenditure"])
                if v["posted_expenditure_count"] > 0
                else None
            ),
            "posted_expenditure_count": v["posted_expenditure_count"],
        }
        for c, v in sorted(totals_by_currency.items())
    }

    org_recognized: Decimal | None = total_spent if total_posted_count > 0 else None
    if mixed_currencies:
        # Never directly sum heterogeneous currencies (e.g. USD + INR) into a single flat total
        return {
            "currency": summary_currency,
            "mixed_currencies": True,
            "inr_equivalent_available": all_converted_inr_available,
            "totals_by_currency": formatted_by_currency,
            "total_projects": total_projects,
            "active_projects": active_projects,
            "total_grants": len(grants),
            "active_grants": active_grants,
            "total_awarded": None,
            "total_received": None,
            "total_allocated": None,
            "undisbursed_award": None,
            "unallocated_award": None,
            "recognized_expenditure": None,
            "remaining_award": None,
            "remaining_received_funds": None,
            "award_utilization_pct": None,
            "received_utilization_pct": None,
            "expenditure_status": "mixed_currency_breakdown_only" if org_recognized is not None else "not_recorded",
            "posted_expenditure_count": total_posted_count,
            "grant_breakdown": grant_breakdown,
            "project_breakdown": project_breakdown,
            "category_allocations": category_allocations,
        }

    return {
        "currency": summary_currency,
        "mixed_currencies": False,
        "inr_equivalent_available": all_converted_inr_available,
        "totals_by_currency": formatted_by_currency,
        "total_projects": total_projects,
        "active_projects": active_projects,
        "total_grants": len(grants),
        "active_grants": active_grants,
        "total_awarded": format_money_str(total_awarded),
        "total_received": format_money_str(total_received),
        "total_allocated": format_money_str(total_allocated),
        "undisbursed_award": format_money_str((total_awarded - total_received).quantize(TWO_PLACES)),
        "unallocated_award": format_money_str((total_awarded - total_allocated).quantize(TWO_PLACES)),
        "recognized_expenditure": format_money_str(org_recognized),
        "remaining_award": format_money_str((total_awarded - total_spent).quantize(TWO_PLACES))
        if org_recognized is not None
        else None,
        "remaining_received_funds": format_money_str((total_received - total_spent).quantize(TWO_PLACES))
        if org_recognized is not None
        else None,
        "award_utilization_pct": _compute_utilization_pct(org_recognized, total_awarded),
        "received_utilization_pct": _compute_utilization_pct(org_recognized, total_received),
        "expenditure_status": "posted_records_available" if org_recognized is not None else "not_recorded",
        "posted_expenditure_count": total_posted_count,
        "grant_breakdown": grant_breakdown,
        "project_breakdown": project_breakdown,
        "category_allocations": category_allocations,
    }
