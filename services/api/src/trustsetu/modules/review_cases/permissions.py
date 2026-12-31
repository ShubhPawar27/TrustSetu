"""
Server-side authorization and scope verification for Review Cases — TrustSetu360 × JANVISHWAS.

Security contract:
- Every protected request re-checks active User status and active ReviewerAssignment scope.
- Revoking a ReviewerAssignment immediately blocks case queue, detail, evidence, and action access.
- Grant-wide findings (e.g. RULE-05 or receipt-linked) cannot be assigned to project-scoped reviewers
  if the finding encompasses out-of-scope records.
- Unrelated users/orgs receive 404 concealment; out-of-scope/unassigned reviewers in the org receive 403.
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.errors import access_denied, not_found
from trustsetu.models.finance import BudgetAllocation, Expenditure
from trustsetu.models.identity import ReviewerAssignment
from trustsetu.models.review_publication import Finding, FindingRecord, ReviewCase, RuleRun


@dataclass(frozen=True)
class FindingScopeInfo:
    organization_id: UUID
    grant_id: UUID
    project_ids: frozenset[UUID]
    requires_grant_or_org_scope: bool


async def get_finding_scope_requirements(
    db: AsyncSession,
    finding_id: UUID,
    *,
    expected_org_id: UUID | None = None,
) -> tuple[Finding, RuleRun, FindingScopeInfo]:
    """
    Determine exact organization, grant, and project scope required to review a finding.
    """
    stmt = (
        select(Finding, RuleRun)
        .join(RuleRun, Finding.rule_run_id == RuleRun.id)
        .where(Finding.id == finding_id)
    )
    if expected_org_id is not None:
        stmt = stmt.where(Finding.organization_id == expected_org_id)

    row = (await db.execute(stmt)).first()
    if row is None:
        raise not_found("Finding")

    finding, rule_run = row
    org_id = finding.organization_id
    grant_id = rule_run.grant_id

    records = (
        await db.execute(
            select(FindingRecord).where(
                FindingRecord.organization_id == org_id,
                FindingRecord.finding_id == finding_id,
            )
        )
    ).scalars().all()

    exp_ids = [r.expenditure_id for r in records if r.expenditure_id]
    alloc_ids = [r.budget_allocation_id for r in records if r.budget_allocation_id]
    has_receipt = any(r.funding_receipt_id is not None for r in records)

    project_ids: set[UUID] = set()
    if exp_ids:
        p_rows = (
            await db.execute(
                select(Expenditure.project_id).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.id.in_(exp_ids),
                )
            )
        ).scalars().all()
        project_ids.update(pid for pid in p_rows if pid is not None)

    if alloc_ids:
        a_rows = (
            await db.execute(
                select(BudgetAllocation.project_id).where(
                    BudgetAllocation.organization_id == org_id,
                    BudgetAllocation.id.in_(alloc_ids),
                )
            )
        ).scalars().all()
        project_ids.update(pid for pid in a_rows if pid is not None)

    # Grant-wide findings (e.g. RULE-05 without sub-records, or receipt-linked)
    # require grant-level or organization-level assignment.
    requires_grant_or_org = has_receipt or len(project_ids) == 0

    return (
        finding,
        rule_run,
        FindingScopeInfo(
            organization_id=org_id,
            grant_id=grant_id,
            project_ids=frozenset(project_ids),
            requires_grant_or_org_scope=requires_grant_or_org,
        ),
    )


def assignment_covers_scope(
    assignments: list[ReviewerAssignment],
    scope_info: FindingScopeInfo,
) -> bool:
    """
    Check if a reviewer's active assignments in the organization cover all records
    in the finding's scope.
    """
    active = [
        a
        for a in assignments
        if a.revoked_at is None and a.organization_id == scope_info.organization_id
    ]
    if not active:
        return False

    if any(a.scope_type == "organization" for a in active):
        return True

    if any(a.scope_type == "grant" and a.grant_id == scope_info.grant_id for a in active):
        return True

    if scope_info.requires_grant_or_org_scope:
        return False

    assigned_projects = {
        a.project_id for a in active if a.scope_type == "project" and a.project_id is not None
    }
    return bool(scope_info.project_ids) and scope_info.project_ids.issubset(assigned_projects)


async def get_reviewer_active_assignments(
    db: AsyncSession,
    reviewer_user_id: UUID,
    organization_id: UUID | None = None,
) -> list[ReviewerAssignment]:
    stmt = select(ReviewerAssignment).where(
        ReviewerAssignment.reviewer_user_id == reviewer_user_id,
        ReviewerAssignment.revoked_at.is_(None),
    )
    if organization_id is not None:
        stmt = stmt.where(ReviewerAssignment.organization_id == organization_id)
    return list((await db.execute(stmt)).scalars().all())


async def authorize_reviewer_case_access(
    db: AsyncSession,
    reviewer_user_id: UUID,
    case_id: UUID,
    *,
    for_update: bool = False,
) -> tuple[ReviewCase, Finding, RuleRun, FindingScopeInfo]:
    """
    Verify that the authenticated reviewer is currently assigned to this case AND
    still holds an active ReviewerAssignment covering the finding's org/grant/project scope.

    Returns 404 if case doesn't exist or user has no relationship to its organization.
    Returns 403 if user is unassigned, assignment was revoked, or scope no longer covers the finding.
    """
    case_stmt = select(ReviewCase).where(ReviewCase.id == case_id)
    if for_update:
        case_stmt = case_stmt.with_for_update()

    review_case = (await db.execute(case_stmt)).scalar_one_or_none()
    if review_case is None:
        raise not_found("Review case")

    assignments = await get_reviewer_active_assignments(
        db, reviewer_user_id, organization_id=review_case.organization_id
    )

    # Check if user was previously assigned (e.g. assignment was just revoked)
    if not assignments and review_case.assigned_reviewer_user_id != reviewer_user_id:
        # Conceal existence from completely unrelated users/tenants
        raise not_found("Review case")

    if not assignments:
        raise access_denied(
            "Your reviewer assignment for this organization is inactive or has been revoked."
        )

    if review_case.assigned_reviewer_user_id != reviewer_user_id:
        raise access_denied("This review case is not assigned to you.")

    finding, rule_run, scope_info = await get_finding_scope_requirements(
        db, review_case.finding_id, expected_org_id=review_case.organization_id
    )
    if not assignment_covers_scope(assignments, scope_info):
        raise access_denied(
            "Your active reviewer assignment does not cover the scope of this finding."
        )

    return review_case, finding, rule_run, scope_info
