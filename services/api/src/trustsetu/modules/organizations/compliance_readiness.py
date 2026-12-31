"""Deterministic PostgreSQL-backed NGO Compliance & Evidence Readiness Checklist.

Computes factual documentation, reconciliation, milestone, review, and public
disclosure readiness signals strictly from persisted database records without
fabricating statutory, FCRA, or regulatory rulings.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import Settings
from trustsetu.models.evidence import Document, DocumentVersion
from trustsetu.models.finance import Grant, ProjectMilestone
from trustsetu.models.identity import Organization
from trustsetu.models.ingestion import OrganizationRegistration
from trustsetu.models.review_publication import (
    Finding,
    PublicSnapshot,
    ReviewCase,
    RuleRun,
)


async def build_org_compliance_readiness(
    db: AsyncSession,
    *,
    org: Organization,
    settings: Settings,
) -> dict[str, Any]:
    """Compute factual compliance and evidence readiness checks for one NGO."""
    org_id: UUID = org.id
    now = datetime.now(tz=UTC)
    today = now.date()

    reg_count = int(
        (
            await db.execute(
                select(func.count(OrganizationRegistration.id)).where(
                    OrganizationRegistration.organization_id == org_id
                )
            )
        ).scalar_one()
    )
    has_reg_id = bool(
        (org.darpan_id and org.darpan_id.strip())
        or (org.registration_number and org.registration_number.strip())
        or (org.registration_reference and org.registration_reference.strip())
        or reg_count > 0
    )

    doc_total = int(
        (
            await db.execute(
                select(func.count(Document.id)).where(Document.organization_id == org_id)
            )
        ).scalar_one()
    )
    quarantined_versions = int(
        (
            await db.execute(
                select(func.count(DocumentVersion.id)).where(
                    DocumentVersion.organization_id == org_id,
                    (DocumentVersion.processing_status == "quarantined")
                    | (DocumentVersion.scan_status == "infected"),
                )
            )
        ).scalar_one()
    )
    unscanned_versions = int(
        (
            await db.execute(
                select(func.count(DocumentVersion.id)).where(
                    DocumentVersion.organization_id == org_id,
                    DocumentVersion.scan_status == "not_scanned",
                )
            )
        ).scalar_one()
    )

    active_grants = int(
        (
            await db.execute(
                select(func.count(Grant.id)).where(
                    Grant.organization_id == org_id, Grant.status == "active"
                )
            )
        ).scalar_one()
    )
    completed_runs = int(
        (
            await db.execute(
                select(func.count(RuleRun.id)).where(
                    RuleRun.organization_id == org_id, RuleRun.status == "completed"
                )
            )
        ).scalar_one()
    )
    open_findings = int(
        (
            await db.execute(
                select(func.count(Finding.id)).where(Finding.organization_id == org_id)
            )
        ).scalar_one()
    )
    missing_uc_findings = int(
        (
            await db.execute(
                select(func.count(Finding.id)).where(
                    Finding.organization_id == org_id, Finding.rule_code == "RULE-09"
                )
            )
        ).scalar_one()
    )

    milestone_total = int(
        (
            await db.execute(
                select(func.count(ProjectMilestone.id)).where(
                    ProjectMilestone.organization_id == org_id
                )
            )
        ).scalar_one()
    )
    overdue_milestones = int(
        (
            await db.execute(
                select(func.count(ProjectMilestone.id)).where(
                    ProjectMilestone.organization_id == org_id,
                    ProjectMilestone.planned_date < today,
                    ProjectMilestone.status.in_(("planned", "in_progress", "delayed")),
                )
            )
        ).scalar_one()
    )

    active_cases = int(
        (
            await db.execute(
                select(func.count(ReviewCase.id)).where(
                    ReviewCase.organization_id == org_id,
                    ReviewCase.status.in_(
                        ("new", "under_review", "clarification_requested", "escalated")
                    ),
                )
            )
        ).scalar_one()
    )
    clarifications_pending = int(
        (
            await db.execute(
                select(func.count(ReviewCase.id)).where(
                    ReviewCase.organization_id == org_id,
                    ReviewCase.status == "clarification_requested",
                )
            )
        ).scalar_one()
    )

    published_snapshots = int(
        (
            await db.execute(
                select(func.count(PublicSnapshot.id)).where(
                    PublicSnapshot.organization_id == org_id,
                    PublicSnapshot.status == "published",
                )
            )
        ).scalar_one()
    )
    returned_snapshots = int(
        (
            await db.execute(
                select(func.count(PublicSnapshot.id)).where(
                    PublicSnapshot.organization_id == org_id,
                    PublicSnapshot.status == "returned",
                )
            )
        ).scalar_one()
    )

    if quarantined_versions > 0:
        doc_status = "attention_required"
        doc_detail = (
            f"{quarantined_versions} quarantined/infected version(s) require replacement "
            f"across {doc_total} document(s)."
        )
    elif doc_total == 0:
        doc_status = "incomplete"
        doc_detail = "No supporting evidence documents uploaded yet."
    elif unscanned_versions > 0 and settings.MALWARE_SCAN_POLICY == "disabled":
        doc_status = "ready"
        doc_detail = (
            f"{doc_total} document(s) uploaded; {unscanned_versions} version(s) marked "
            "not_scanned (local malware scan policy disabled)."
        )
    else:
        doc_status = "ready"
        doc_detail = f"{doc_total} document(s) uploaded and integrity-checked (SHA-256)."

    if active_grants == 0:
        recon_status = "not_assessed"
        recon_detail = "No active grants recorded for reconciliation yet."
    elif completed_runs == 0:
        recon_status = "incomplete"
        recon_detail = (
            f"{active_grants} active grant(s) have not completed a GrantTrace run yet."
        )
    elif missing_uc_findings > 0 or open_findings > 0:
        recon_status = "attention_required"
        recon_detail = (
            f"{completed_runs} completed GrantTrace run(s); {open_findings} candidate "
            f"finding(s) recorded ({missing_uc_findings} RULE-09 UC check(s))."
        )
    else:
        recon_status = "ready"
        recon_detail = (
            f"{completed_runs} GrantTrace run(s) completed with 0 unresolved candidate findings."
        )

    if milestone_total == 0:
        ms_status = "not_assessed"
        ms_detail = "No project milestones configured yet."
    elif overdue_milestones > 0:
        ms_status = "attention_required"
        ms_detail = (
            f"{overdue_milestones} of {milestone_total} project milestone(s) are past "
            "planned date without completion."
        )
    else:
        ms_status = "ready"
        ms_detail = f"All {milestone_total} tracked project milestone(s) are on schedule or closed."

    if clarifications_pending > 0:
        rev_status = "attention_required"
        rev_detail = (
            f"{clarifications_pending} review case(s) awaiting NGO clarification "
            f"({active_cases} open total)."
        )
    elif active_cases > 0:
        rev_status = "attention_required"
        rev_detail = f"{active_cases} institutional review case(s) currently active."
    else:
        rev_status = "ready"
        rev_detail = "No pending institutional clarification requests."

    if returned_snapshots > 0:
        pub_status = "attention_required"
        pub_detail = f"{returned_snapshots} disclosure draft(s) returned by moderator for edits."
    elif published_snapshots > 0:
        pub_status = "ready"
        pub_detail = "Current approved JANVISHWAS public disclosure snapshot is published."
    else:
        pub_status = "incomplete"
        pub_detail = "No approved JANVISHWAS public disclosure published yet."

    checks: list[dict[str, Any]] = [
        {
            "key": "registration_identity",
            "label": "Registration & Identity Metadata",
            "category": "organization",
            "status": "ready" if has_reg_id else "incomplete",
            "count": reg_count
            + (
                1
                if (org.darpan_id or org.registration_number or org.registration_reference)
                else 0
            ),
            "detail": (
                "Registration or DARPAN metadata is recorded; FCRA verification remains "
                "not assessed unless verified through authorized government channels."
                if has_reg_id
                else "Add organization registration number or DARPAN identifier on Organization Profile."
            ),
            "action_path": f"/dashboard/{org_id}/profile",
        },
        {
            "key": "evidence_hygiene",
            "label": "Evidence Repository & File Screening",
            "category": "documents",
            "status": doc_status,
            "count": doc_total,
            "detail": doc_detail,
            "action_path": f"/dashboard/{org_id}/documents",
        },
        {
            "key": "granttrace_reconciliation",
            "label": "GrantTrace Reconciliation & UC Checks",
            "category": "finance",
            "status": recon_status,
            "count": open_findings,
            "detail": recon_detail,
            "action_path": f"/dashboard/{org_id}/reconciliations",
        },
        {
            "key": "milestone_timeliness",
            "label": "Project Milestones & Delivery Deadlines",
            "category": "projects",
            "status": ms_status,
            "count": overdue_milestones,
            "detail": ms_detail,
            "action_path": f"/dashboard/{org_id}/projects",
        },
        {
            "key": "review_clarifications",
            "label": "Institutional Review & Clarifications",
            "category": "reviews",
            "status": rev_status,
            "count": active_cases,
            "detail": rev_detail,
            "action_path": f"/dashboard/{org_id}/clarifications",
        },
        {
            "key": "public_disclosure",
            "label": "JANVISHWAS Public Disclosure Currency",
            "category": "disclosure",
            "status": pub_status,
            "count": published_snapshots,
            "detail": pub_detail,
            "action_path": f"/dashboard/{org_id}/disclosures",
        },
    ]

    summary_counts = {
        "ready": sum(1 for c in checks if c["status"] == "ready"),
        "attention_required": sum(1 for c in checks if c["status"] == "attention_required"),
        "incomplete": sum(1 for c in checks if c["status"] == "incomplete"),
        "not_assessed": sum(1 for c in checks if c["status"] == "not_assessed"),
    }

    return {
        "organization_id": str(org_id),
        "organization_name": org.name,
        "environment_scope": org.environment_scope,
        "evaluated_at": now.isoformat(),
        "summary_counts": summary_counts,
        "checks": checks,
        "disclaimer": (
            "System evidence and data-readiness summary derived strictly from PostgreSQL records. "
            "Not a legal, tax, FCRA, or statutory compliance ruling."
        ),
    }
