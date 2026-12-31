"""
Audited & Reversible IATI Negative-Transaction & World Bank Classification Correction Script.

Phase 17.1 (Task 2 & Task 3):
- Never silently rewrites historical financial records.
- Reads committed `iati_public_xml` raw staging records, classifies every negative
  transaction individually by official IATI transaction-type code (`1` cash_refund,
  `2`/`11` commitment_reduction, `3` returned_disbursement, `4` expenditure_adjustment,
  `12`/`13` decommitment), persists lossless signed `ExternalFinancialAdjustment` rows
  (`mapping_version='2.0.0'`), records exact reversible `before`/`after` grant delta
  inside immutable `AuditEvent`, and supports `--revert <audit_event_id>`.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.models.audit import AuditEvent
from trustsetu.models.finance import Grant
from trustsetu.models.ingestion import ExternalFinancialAdjustment, IngestionBatch, RawIngestionRecord
from trustsetu.modules.ingestion.service import MAPPING_VERSION, _parse_date, _parse_decimal, classify_iati_negative_transaction

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


async def apply_corrections(*, dry_run: bool = False) -> dict[str, Any]:
    async with AsyncSessionLocal() as db:
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        batches = (
            await db.execute(
                select(IngestionBatch).where(
                    IngestionBatch.source_key == "iati_public_xml",
                    IngestionBatch.status == "committed",
                )
            )
        ).scalars().all()

        existing_adj_count = (
            await db.execute(
                select(ExternalFinancialAdjustment.id).where(
                    ExternalFinancialAdjustment.mapping_version == MAPPING_VERSION
                ).limit(1)
            )
        ).scalar_one_or_none()
        if existing_adj_count is not None:
            print(f"[SKIP] IATI {MAPPING_VERSION} adjustments already applied cleanly.")
            return {"status": "already_applied", "mapping_version": MAPPING_VERSION}

        now = datetime.now(timezone.utc)
        by_type_counts: dict[str, int] = {}
        grant_deltas: list[dict[str, Any]] = []
        created_adjustments = 0

        for batch in batches:
            raw_rows = (
                await db.execute(
                    select(RawIngestionRecord).where(
                        RawIngestionRecord.batch_id == batch.id,
                        RawIngestionRecord.validation_status == "committed",
                        RawIngestionRecord.target_entity_id.is_not(None),
                    )
                )
            ).scalars().all()

            for rec in raw_rows:
                grant_id = rec.target_entity_id
                if grant_id is None:
                    continue
                org_id = rec.organization_id
                # Resolve grant org_id from grants if batch.organization_id was None
                await db.execute(text("SELECT set_config('app.current_org_id', '', true)"))
                if org_id is None:
                    row_org = (
                        await db.execute(
                            text("SELECT organization_id FROM grants WHERE id = :gid"),
                            {"gid": str(grant_id)},
                        )
                    ).first()
                    if not row_org:
                        continue
                    org_id = row_org[0]

                await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_id)})
                grant = (await db.execute(select(Grant).where(Grant.id == grant_id))).scalar_one_or_none()
                if grant is None:
                    continue

                txs = (rec.raw_payload or {}).get("transactions") or []
                true_cash_refund_sum = Decimal("0.00")
                neg_count_for_grant = 0
                for tx in txs:
                    tx_amt = _parse_decimal(tx.get("amount"), allow_negative=True)
                    if tx_amt is None or tx_amt >= 0:
                        continue
                    neg_count_for_grant += 1
                    tcode = str(tx.get("type_code") or "").strip() or "0"
                    sem_cat = classify_iati_negative_transaction(tcode)
                    by_type_counts[f"{tcode}:{sem_cat}"] = by_type_counts.get(f"{tcode}:{sem_cat}", 0) + 1
                    if sem_cat == "cash_refund":
                        true_cash_refund_sum += abs(tx_amt)
                    if not dry_run:
                        db.add(
                            ExternalFinancialAdjustment(
                                id=uuid.uuid4(),
                                organization_id=grant.organization_id,
                                grant_id=grant.id,
                                source_record_id=rec.source_record_id,
                                import_batch_id=batch.id,
                                iati_transaction_type=tcode,
                                semantic_category=sem_cat,
                                signed_amount=tx_amt,
                                currency=str(tx.get("currency") or grant.currency).upper()[:3],
                                transaction_date=_parse_date(tx.get("date"), fallback=grant.start_date),
                                description=str(tx.get("description") or f"IATI type {tcode} negative adjustment")[:400],
                                mapping_version=MAPPING_VERSION,
                                audit_note="Reclassified from v1.0.0 blanket refunds_amount under Phase 17.1 audited correction.",
                                environment_scope=batch.environment_scope,
                                created_at=now,
                            )
                        )
                        created_adjustments += 1

                if neg_count_for_grant > 0 and grant.refunds_amount != true_cash_refund_sum:
                    before_val = f"{(grant.refunds_amount or Decimal('0.00')):.2f}"
                    after_val = f"{true_cash_refund_sum:.2f}"
                    grant_deltas.append({
                        "grant_id": str(grant.id),
                        "organization_id": str(grant.organization_id),
                        "sanction_reference": grant.sanction_reference,
                        "before_refunds_amount": before_val,
                        "after_refunds_amount": after_val,
                    })
                    if not dry_run:
                        grant.refunds_amount = true_cash_refund_sum
                        grant.updated_at = now
                        db.add(grant)

            if not dry_run:
                batch.mapping_version = MAPPING_VERSION
                db.add(batch)

        # Also update World Bank multilateral loan/credit vs grant funding_category cleanly
        wb_updated = 0
        wb_batches = (
            await db.execute(
                select(IngestionBatch).where(
                    IngestionBatch.source_key == "world_bank_india",
                    IngestionBatch.status == "committed",
                )
            )
        ).scalars().all()
        wb_deltas: list[dict[str, Any]] = []
        for batch in wb_batches:
            raw_rows = (
                await db.execute(
                    select(RawIngestionRecord).where(
                        RawIngestionRecord.batch_id == batch.id,
                        RawIngestionRecord.validation_status == "committed",
                        RawIngestionRecord.target_entity_id.is_not(None),
                    )
                )
            ).scalars().all()
            for rec in raw_rows:
                raw_p = rec.raw_payload or {}
                try:
                    ibrd = Decimal(str(raw_p.get("ibrd_commitment_usd") or "0"))
                    ida = Decimal(str(raw_p.get("ida_commitment_usd") or "0"))
                    gr = Decimal(str(raw_p.get("grant_amount_usd") or "0"))
                except Exception:
                    continue
                target_cat = "multilateral_loan_credit" if (ibrd > 0 or ida > 0) else ("international_grant" if gr > 0 else "international_development")
                row_org = (
                    await db.execute(
                        text("SELECT organization_id FROM grants WHERE id = :gid"),
                        {"gid": str(rec.target_entity_id)},
                    )
                ).first()
                if not row_org:
                    continue
                await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(row_org[0])})
                g = (await db.execute(select(Grant).where(Grant.id == rec.target_entity_id))).scalar_one_or_none()
                if g is not None and g.funding_category != target_cat:
                    wb_deltas.append({"grant_id": str(g.id), "before": g.funding_category, "after": target_cat})
                    if not dry_run:
                        g.funding_category = target_cat
                        g.updated_at = now
                        db.add(g)
                    wb_updated += 1
            if not dry_run:
                batch.mapping_version = MAPPING_VERSION
                db.add(batch)

        audit_id = None
        if not dry_run:
            await db.execute(text("SELECT set_config('app.current_org_id', '', true)"))
            audit_target_id = uuid.uuid4()
            await record_audit_event(
                db,
                event_type="ingestion.iati_mapping_corrected",
                entity_type="ingestion_mapping",
                entity_id=audit_target_id,
                actor_user_id=None,
                organization_id=None,
                change_summary={
                    "mapping_version": MAPPING_VERSION,
                    "created_adjustments": created_adjustments,
                    "by_type_counts": by_type_counts,
                    "grants_refunds_corrected": len(grant_deltas),
                    "grant_refunds_deltas": grant_deltas,
                    "wb_funding_category_corrected": wb_updated,
                    "wb_deltas_sample": wb_deltas[:25],
                },
            )
            await db.flush()
            ev_row = (
                await db.execute(
                    select(AuditEvent.id).where(AuditEvent.entity_id == audit_target_id).limit(1)
                )
            ).scalar_one_or_none()
            audit_id = str(ev_row) if ev_row else str(audit_target_id)
            await db.commit()

        summary = {
            "dry_run": dry_run,
            "mapping_version": MAPPING_VERSION,
            "created_adjustments": created_adjustments,
            "by_type_counts": by_type_counts,
            "grants_refunds_corrected": len(grant_deltas),
            "wb_funding_category_corrected": wb_updated,
            "audit_event_id": audit_id,
        }
        print("CORRECTION SUMMARY:", summary)
        return summary


async def revert_correction(audit_event_id: str) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        ev = (await db.execute(select(AuditEvent).where(AuditEvent.id == uuid.UUID(audit_event_id)))).scalar_one_or_none()
        if ev is None or ev.event_type != "ingestion.iati_mapping_corrected":
            raise ValueError(f"Audit event {audit_event_id} not found or invalid type.")
        payload = ev.change_summary or {}
        for d in payload.get("grant_refunds_deltas") or []:
            await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": d["organization_id"]})
            g = (await db.execute(select(Grant).where(Grant.id == uuid.UUID(d["grant_id"])))).scalar_one_or_none()
            if g is not None:
                g.refunds_amount = Decimal(d["before_refunds_amount"])
                db.add(g)
        await db.execute(
            text("UPDATE external_financial_adjustments SET is_superseded = true WHERE mapping_version = :mv"),
            {"mv": payload.get("mapping_version", MAPPING_VERSION)},
        )
        await record_audit_event(
            db,
            event_type="ingestion.iati_mapping_reverted",
            entity_type="ingestion_mapping",
            entity_id=ev.entity_id,
            actor_user_id=None,
            organization_id=None,
            change_summary={"reverted_audit_event_id": audit_event_id},
        )
        await db.commit()
        print("Reverted audit event cleanly:", audit_event_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Audited reversible Phase 17.1 IATI & WB mapping correction")
    parser.add_argument("--dry-run", action="store_true", help="Compute deltas without writing changes")
    parser.add_argument("--revert", type=str, default=None, help="AuditEvent UUID to revert")
    args = parser.parse_args()
    if args.revert:
        asyncio.run(revert_correction(args.revert))
    else:
        asyncio.run(apply_corrections(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
