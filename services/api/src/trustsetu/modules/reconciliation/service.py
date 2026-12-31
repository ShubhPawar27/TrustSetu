"""
GrantTrace reconciliation service — TrustSetu360 × JANVISHWAS.

Orchestrates snapshot building, engine execution, persistence and audit logging.
Handles run deduplication (reuse of equivalent completed runs) and failure recovery.
Never mutates financial ledger tables.
"""
from __future__ import annotations

import logging
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import AsyncSessionLocal, set_rls_context
from trustsetu.core.errors import AppError, state_conflict
from trustsetu.models.finance import Grant
from trustsetu.models.review_publication import RuleRun
from trustsetu.modules.accounting.calculations import get_grant_financial_summary
from trustsetu.modules.reconciliation.engine import GrantTraceEngine
from trustsetu.modules.reconciliation.fingerprints import compute_input_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import build_input_snapshot
from trustsetu.modules.reconciliation.registry import RULESET_VERSION
from trustsetu.modules.reconciliation.repository import (
    _run_to_dto,
    get_run_finding_stats,
    persist_findings,
)
from trustsetu.modules.reconciliation.schemas import ReconciliationRunDto

logger = logging.getLogger(__name__)

_engine = GrantTraceEngine()


async def initiate_or_reuse(
    db: AsyncSession,
    organization_id: uuid.UUID,
    grant_id: uuid.UUID,
    actor_id: uuid.UUID,
    request_id: str,
    *,
    reporting_period_start: date | None = None,
    reporting_period_end: date | None = None,
    evidence_required_above_amount: Decimal | None = None,
    required_evidence_categories: list[str] | None = None,
) -> tuple[ReconciliationRunDto, bool]:
    """
    Initiate a reconciliation run or reuse an equivalent completed one.

    Returns:
        (ReconciliationRunDto, is_new) — is_new=False means equivalent completed run reused (200).
    """
    # 1. Build input snapshot under REPEATABLE READ (when starting a fresh tx)
    snapshot = await build_input_snapshot(
        db,
        organization_id=organization_id,
        grant_id=grant_id,
        ruleset_version=RULESET_VERSION,
        reporting_period_start=reporting_period_start,
        reporting_period_end=reporting_period_end,
        evidence_required_above_amount=evidence_required_above_amount,
        required_evidence_categories=required_evidence_categories,
        use_repeatable_read=True,
    )

    # Ensure RLS context is set on this transaction after potential isolation reset
    await set_rls_context(db, str(actor_id), str(organization_id))

    # 2. Compute input fingerprint
    fingerprint = compute_input_fingerprint(snapshot.to_fingerprint_dict())

    # 3. Check for existing completed run with identical fingerprint & ruleset_version
    existing_completed = (
        await db.execute(
            select(RuleRun)
            .where(
                RuleRun.organization_id == organization_id,
                RuleRun.grant_id == grant_id,
                RuleRun.input_fingerprint == fingerprint,
                RuleRun.ruleset_version == RULESET_VERSION,
                RuleRun.status == "completed",
            )
            .order_by(RuleRun.completed_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    grant = (
        await db.execute(
            select(Grant).where(Grant.id == grant_id, Grant.organization_id == organization_id)
        )
    ).scalar_one()
    fin_metrics = (await get_grant_financial_summary(db, organization_id, grant)).to_dict(
        currency=grant.currency
    )

    if existing_completed is not None:
        logger.info(
            "Reusing equivalent completed reconciliation run",
            extra={"run_id": str(existing_completed.id), "fingerprint": fingerprint},
        )
        cnt_map, by_rule_map = await get_run_finding_stats(db, [existing_completed.id])
        return (
            _run_to_dto(
                existing_completed,
                cnt_map.get(existing_completed.id, 0),
                by_rule_map.get(existing_completed.id, {}),
                is_stale=False,
                reused=True,
                financial_summary=fin_metrics,
            ),
            False,
        )

    # 4. Check for in-progress run (prevent concurrent duplicate runs)
    running = (
        await db.execute(
            select(RuleRun)
            .where(
                RuleRun.organization_id == organization_id,
                RuleRun.grant_id == grant_id,
                RuleRun.status == "running",
            )
            .limit(1)
        )
    ).scalar_one_or_none()

    if running is not None:
        raise state_conflict(
            f"A reconciliation run is already in progress (run_id={running.id}). "
            f"Wait for it to complete before starting a new one."
        )

    # 5. Create new run & commit running record safely OR execute inside transaction?
    # Note: If we create the 'running' row in an autonomous recovery pattern:
    # We insert 'running' in a committed row first so if the execution fails or crashes,
    # we can cleanly transition its status to 'failed' without losing the run record!
    # Wait: if we insert 'running' and commit immediately, concurrent requests will also see 'running' (202/409)!
    now = datetime.now(UTC)
    run_id = uuid.uuid4()
    run = RuleRun(
        id=run_id,
        organization_id=organization_id,
        grant_id=grant_id,
        ruleset_version=RULESET_VERSION,
        input_fingerprint=fingerprint,
        status="running",
        initiated_by=actor_id,
        started_at=now,
        completed_at=None,
    )
    db.add(run)
    await db.commit()

    # Re-bind transaction + RLS context for completion
    await set_rls_context(db, str(actor_id), str(organization_id))
    run_row = (
        await db.execute(
            select(RuleRun).where(RuleRun.id == run_id, RuleRun.organization_id == organization_id)
        )
    ).scalar_one()

    try:
        # 6. Execute engine (pure — no DB)
        findings = _engine.run(snapshot)

        # 7. Persist findings + records atomically
        await persist_findings(db, findings, rule_run_id=run_id, organization_id=organization_id)

        # 8. Mark run as completed
        run_row.status = "completed"
        run_row.completed_at = datetime.now(UTC)

        # 9. Audit event
        await record_audit_event(
            db,
            event_type="reconciliation.run_completed",
            entity_type="rule_run",
            entity_id=run_id,
            actor_user_id=actor_id,
            organization_id=organization_id,
            change_summary={
                "grant_id": str(grant_id),
                "ruleset_version": RULESET_VERSION,
                "finding_count": len(findings),
                "input_fingerprint": fingerprint,
            },
            request_id=request_id,
        )

        await db.commit()

    except Exception as exc:
        logger.error(
            "Reconciliation run failed",
            extra={"run_id": str(run_id), "error": str(exc)},
            exc_info=True,
        )
        await db.rollback()

        # Recover cleanly in a fresh session: mark run 'failed' and audit failure
        try:
            async with AsyncSessionLocal() as rec_db:
                await set_rls_context(rec_db, str(actor_id), str(organization_id))
                failed_run = (
                    await rec_db.execute(
                        select(RuleRun).where(
                            RuleRun.id == run_id,
                            RuleRun.organization_id == organization_id,
                        )
                    )
                ).scalar_one_or_none()
                if failed_run is not None:
                    failed_run.status = "failed"
                    failed_run.completed_at = datetime.now(UTC)
                    await record_audit_event(
                        rec_db,
                        event_type="reconciliation.run_failed",
                        entity_type="rule_run",
                        entity_id=run_id,
                        actor_user_id=actor_id,
                        organization_id=organization_id,
                        change_summary={
                            "grant_id": str(grant_id),
                            "ruleset_version": RULESET_VERSION,
                            "error_type": type(exc).__name__,
                        },
                        request_id=request_id,
                    )
                    await rec_db.commit()
        except Exception as recovery_exc:
            logger.error("Failed to mark run as failed", extra={"error": str(recovery_exc)})

        if isinstance(exc, AppError):
            raise
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("reconciliation_failures")
        raise state_conflict("Reconciliation run failed safely; no partial findings were persisted.") from exc

    _, by_rule_map = await get_run_finding_stats(db, [run_id])
    return (
        _run_to_dto(
            run_row,
            len(findings),
            by_rule_map.get(run_id, {}),
            is_stale=False,
            reused=False,
            financial_summary=fin_metrics,
        ),
        True,
    )
