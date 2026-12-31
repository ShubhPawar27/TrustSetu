"""
Extended P0 Synthetic Dataset Seeder — TrustSetu360 × JANVISHWAS (Phase 14 Step 6).

Adds complete end-to-end synthetic workflow artifacts (PNG + PDF evidence, missing-evidence
scenario, legitimate unusual expenditure, historical correction, CSV import batch,
GrantTrace findings, ReviewCase + Clarification + NGO Response + Resolved outcome,
superseded v1 / published v2 / retracted snapshots) strictly against development or
isolated verification databases. NEVER allowed in APP_ENV=production.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import sys
import uuid
import zlib
import struct
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

_REPO_ROOT = Path(__file__).resolve().parents[1]
_API_SRC = str(_REPO_ROOT / "services" / "api" / "src")
if _API_SRC not in sys.path:
    sys.path.insert(0, _API_SRC)

from sqlalchemy import select, text
from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.object_storage import get_object_storage
from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink, SourceRecord
from trustsetu.models.finance import Expenditure, Grant, ImportBatch, Project
from trustsetu.models.review_publication import (
    Finding,
    FindingRecord,
    PublicSnapshot,
    PublicSnapshotItem,
    ReviewCase,
    ReviewEvent,
    RuleRun,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed_golden_extended")


def _make_minimal_png_bytes() -> bytes:
    """Create a deterministic valid 1x1 RGB PNG image (synthetic receipt fixture)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\x0f\x76\x6e")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


EXT_DOC_PNG_ID = uuid.UUID("d2222222-2222-2222-2222-222222222222")
EXT_EXP_ORIG_ID = uuid.UUID("e2000001-0000-0000-0000-000000000001")
EXT_EXP_CORR_ID = uuid.UUID("e2000002-0000-0000-0000-000000000002")
EXT_EXP_UNUSUAL_ID = uuid.UUID("e2000003-0000-0000-0000-000000000003")
EXT_EXP_NOEVID_ID = uuid.UUID("e2000004-0000-0000-0000-000000000004")
EXT_BATCH_ID = uuid.UUID("b2000001-0000-0000-0000-000000000001")
EXT_RUN_ID = uuid.UUID("a3000001-0000-0000-0000-000000000001")
EXT_FINDING_ID = uuid.UUID("f3000001-0000-0000-0000-000000000001")
EXT_CASE_ID = uuid.UUID("c3000001-0000-0000-0000-000000000001")
EXT_ORG2_SNAP_RET_ID = uuid.UUID("98888888-8888-8888-8888-888888888881")
EXT_ORG2_SNAP_DRAFT_ID = uuid.UUID("98888888-8888-8888-8888-888888888882")


async def seed_extended() -> None:
    settings = get_settings()
    if settings.APP_ENV == "production":
        raise RuntimeError("Seeding extended synthetic fixtures in production is prohibited!")

    org1_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    org2_id = uuid.UUID("22222222-2222-2222-2222-222222222222")
    ngo_admin_id = uuid.UUID("10000000-0000-0000-0000-000000000001")
    ngo_finance_id = uuid.UUID("10000000-0000-0000-0000-000000000002")
    reviewer_id = uuid.UUID("10000000-0000-0000-0000-000000000003")
    moderator_id = uuid.UUID("10000000-0000-0000-0000-000000000004")

    now = datetime.now(tz=timezone.utc)
    png_bytes = _make_minimal_png_bytes()
    png_sha = hashlib.sha256(png_bytes).hexdigest()
    png_path = _REPO_ROOT / "datasets" / "synthetic" / "sample_receipt.png"
    png_path.write_bytes(png_bytes)

    async with AsyncSessionLocal() as db:
        existing = (
            await db.execute(select(Document).where(Document.id == EXT_DOC_PNG_ID))
        ).scalar_one_or_none()
        if existing is not None:
            logger.info("Extended synthetic fixtures already seeded. Skipping.")
            return

        grant_id = (
            await db.execute(select(Grant.id).where(Grant.organization_id == org1_id).limit(1))
        ).scalar_one()
        project_id = (
            await db.execute(select(Project.id).where(Project.organization_id == org1_id).limit(1))
        ).scalar_one()

        # 1. Synthetic PNG receipt document uploaded privately to MinIO
        storage_key_png = f"orgs/{org1_id}/docs/{EXT_DOC_PNG_ID}/v1/sample_receipt.png"
        csv_bytes = (_REPO_ROOT / "datasets" / "synthetic" / "csv_import_sample.csv").read_bytes()
        csv_sha = hashlib.sha256(csv_bytes).hexdigest()
        storage_key_csv = f"orgs/{org1_id}/imports/{EXT_BATCH_ID}/csv_import_sample.csv"

        storage = get_object_storage()
        storage.put_bytes(
            storage_key=storage_key_png,
            data=png_bytes,
            content_type="image/png",
            sha256_checksum=png_sha,
        )
        storage.put_bytes(
            storage_key=storage_key_csv,
            data=csv_bytes,
            content_type="text/csv",
            sha256_checksum=csv_sha,
        )

        doc_png = Document(
            id=EXT_DOC_PNG_ID,
            organization_id=org1_id,
            title="Synthetic Solar Pump Voucher Scan (PNG)",
            document_type="voucher",
            created_by=ngo_finance_id,
            created_at=now,
        )
        db.add(doc_png)
        await db.flush()

        ver_png_id = uuid.UUID("d2222222-2222-2222-2222-222222222223")
        db.add(
            DocumentVersion(
                id=ver_png_id,
                organization_id=org1_id,
                document_id=EXT_DOC_PNG_ID,
                version_number=1,
                original_filename="synthetic_solar_pump_voucher.png",
                mime_type="image/png",
                size_bytes=len(png_bytes),
                storage_key=storage_key_png,
                sha256_checksum=png_sha,
                processing_status="ready",
                scan_status="not_scanned",
                uploaded_by=ngo_finance_id,
                uploaded_at=now,
            )
        )
        await db.flush()

        # 2. CSV Import batch + historical correction + unusual & missing-evidence draft rows
        batch = ImportBatch(
            id=EXT_BATCH_ID,
            organization_id=org1_id,
            uploaded_by=ngo_finance_id,
            original_filename="csv_import_sample.csv",
            storage_key=storage_key_csv,
            file_sha256=csv_sha,
            idempotency_key="ext-seed-csv-batch-001",
            status="committed",
            total_rows=2,
            valid_rows=2,
            invalid_rows=0,
            created_at=now,
            committed_at=now,
        )
        db.add(batch)
        await db.flush()

        exp_orig = Expenditure(
            id=EXT_EXP_ORIG_ID,
            organization_id=org1_id,
            grant_id=grant_id,
            project_id=project_id,
            transaction_reference="TXN-EXT-HIST-01",
            invoice_reference="INV-EXT-HIST-01",
            expense_date=date(2026, 9, 10),
            description="Superseded original CSV row before correction (synthetic)",
            category="Infrastructure",
            amount=Decimal("35000.00"),
            currency="INR",
            status="superseded",
            import_batch_id=EXT_BATCH_ID,
            source_row_number=2,
            created_by=ngo_finance_id,
            created_at=now,
            updated_at=now,
        )
        db.add(exp_orig)
        await db.flush()

        exp_corr = Expenditure(
            id=EXT_EXP_CORR_ID,
            organization_id=org1_id,
            grant_id=grant_id,
            project_id=project_id,
            transaction_reference="TXN-EXT-HIST-01R",
            invoice_reference="INV-EXT-HIST-01",
            expense_date=date(2026, 9, 10),
            description="Corrected CSV replacement entry preserving audit chain (synthetic)",
            category="Infrastructure",
            amount=Decimal("35000.00"),
            currency="INR",
            status="draft",
            import_batch_id=EXT_BATCH_ID,
            source_row_number=3,
            supersedes_expenditure_id=EXT_EXP_ORIG_ID,
            correction_reason="Adjusted invoice description and category allocation in extended seed.",
            created_by=ngo_finance_id,
            created_at=now,
            updated_at=now,
        )
        exp_unusual = Expenditure(
            id=EXT_EXP_UNUSUAL_ID,
            organization_id=org1_id,
            grant_id=grant_id,
            project_id=project_id,
            transaction_reference="TXN-EXT-UNUSUAL-01",
            invoice_reference="INV-EXT-UNUSUAL-01",
            expense_date=date(2026, 9, 15),
            description="Legitimate unusual high-value seasonal monsoon solar pump kit (synthetic)",
            category="Equipment",
            amount=Decimal("185000.00"),
            currency="INR",
            status="draft",
            created_by=ngo_finance_id,
            created_at=now,
            updated_at=now,
        )
        exp_noevid = Expenditure(
            id=EXT_EXP_NOEVID_ID,
            organization_id=org1_id,
            grant_id=grant_id,
            project_id=project_id,
            transaction_reference="TXN-EXT-NOEVID-01",
            invoice_reference="INV-EXT-NOEVID-01",
            expense_date=date(2026, 9, 18),
            description="Missing required evidence candidate for threshold check (synthetic)",
            category="Equipment",
            amount=Decimal("32000.00"),
            currency="INR",
            status="draft",
            created_by=ngo_finance_id,
            created_at=now,
            updated_at=now,
        )
        db.add_all([exp_corr, exp_unusual, exp_noevid])
        await db.flush()

        db.add(
            EvidenceLink(
                organization_id=org1_id,
                document_version_id=ver_png_id,
                expenditure_id=EXT_EXP_UNUSUAL_ID,
                linked_by=ngo_finance_id,
                created_at=now,
            )
        )

        # 3. GrantTrace RuleRun, explainable Finding & resolved ReviewCase history
        run = RuleRun(
            id=EXT_RUN_ID,
            organization_id=org1_id,
            grant_id=grant_id,
            ruleset_version="1.0.0",
            input_fingerprint=hashlib.sha256(b"ext-seed-granttrace-run-v1").hexdigest(),
            status="completed",
            initiated_by=ngo_finance_id,
            started_at=now,
            completed_at=now,
        )
        db.add(run)
        await db.flush()

        finding = Finding(
            id=EXT_FINDING_ID,
            organization_id=org1_id,
            rule_run_id=EXT_RUN_ID,
            finding_fingerprint=hashlib.sha256(b"ext-seed-rule01-inv-pipe").hexdigest(),
            rule_code="RULE-01",
            rule_version="1.0.0",
            summary="Synthetic review candidate: duplicate-looking invoice reference checked for review.",
            observed_amount=Decimal("35000.00"),
            expected_amount=Decimal("35000.00"),
            difference_amount=Decimal("0.00"),
            calculation_details={"rule": "RULE-01", "invoice_reference": "INV-EXT-HIST-01"},
            created_at=now,
        )
        db.add(finding)
        await db.flush()

        db.add(
            FindingRecord(
                organization_id=org1_id,
                finding_id=EXT_FINDING_ID,
                record_role="subject",
                expenditure_id=EXT_EXP_ORIG_ID,
            )
        )

        rc = ReviewCase(
            id=EXT_CASE_ID,
            organization_id=org1_id,
            finding_id=EXT_FINDING_ID,
            assigned_reviewer_user_id=reviewer_id,
            status="resolved",
            version=4,
            created_at=now,
            updated_at=now,
            closed_at=now,
        )
        db.add(rc)
        await db.flush()

        db.add_all([
            ReviewEvent(
                organization_id=org1_id,
                review_case_id=EXT_CASE_ID,
                actor_user_id=reviewer_id,
                event_type="clarification_requested",
                previous_status="under_review",
                new_status="clarification_requested",
                message="Please explain the duplicate-looking CSV voucher reference.",
                created_at=now,
            ),
            ReviewEvent(
                organization_id=org1_id,
                review_case_id=EXT_CASE_ID,
                actor_user_id=ngo_finance_id,
                event_type="ngo_response",
                previous_status="clarification_requested",
                new_status="response_received",
                message="Superseded entry corrected and PNG receipt voucher attached.",
                document_version_id=ver_png_id,
                created_at=now,
            ),
            ReviewEvent(
                organization_id=org1_id,
                review_case_id=EXT_CASE_ID,
                actor_user_id=reviewer_id,
                event_type="resolved",
                previous_status="response_received",
                new_status="resolved",
                message="Correction chain verified against PNG receipt voucher; closed.",
                created_at=now,
            ),
        ])

        # 4. Org2 retracted + draft disclosure fixtures (plus SourceRecord)
        src2_id = uuid.UUID("e2222222-2222-2222-2222-222222222221")
        db.add(
            SourceRecord(
                id=src2_id,
                organization_id=org2_id,
                source_type="NGO_ANNUAL_REPORT",
                source_name="Pratham Shiksha Synthetic Report",
                source_status="NGO_SUBMITTED",
                observed_at=now,
                reporting_period_start=datetime(2026, 4, 1, tzinfo=timezone.utc),
                reporting_period_end=datetime(2027, 3, 31, tzinfo=timezone.utc),
                recorded_by=ngo_admin_id,
                created_at=now,
            )
        )
        await db.flush()

        snap_ret = PublicSnapshot(
            id=EXT_ORG2_SNAP_RET_ID,
            organization_id=org2_id,
            version_number=1,
            version=1,
            status="draft",
            public_name="Pratham Shiksha Foundation",
            public_state="Delhi",
            public_district="North East Delhi",
            public_sector="Education",
            public_description="Foundational literacy centres (synthetic retracted fixture).",
            reporting_period_start=date(2026, 4, 1),
            reporting_period_end=date(2027, 3, 31),
            created_at=now,
            updated_at=now,
        )
        snap_draft = PublicSnapshot(
            id=EXT_ORG2_SNAP_DRAFT_ID,
            organization_id=org2_id,
            version_number=2,
            version=1,
            status="draft",
            public_name="Pratham Shiksha Foundation",
            public_state="Delhi",
            public_district="North East Delhi",
            public_sector="Education",
            public_description="Draft v2 pending moderator review (synthetic).",
            reporting_period_start=date(2026, 4, 1),
            reporting_period_end=date(2027, 3, 31),
            created_at=now,
            updated_at=now,
        )
        db.add_all([snap_ret, snap_draft])
        await db.flush()
        db.add(
            PublicSnapshotItem(
                organization_id=org2_id,
                snapshot_id=EXT_ORG2_SNAP_RET_ID,
                item_type="project_summary",
                label="Delhi Reading Centres",
                text_value="Synthetic primary literacy summary.",
                source_record_id=src2_id,
                public_source_name="Pratham Shiksha Synthetic Report",
                public_source_status="NGO_SUBMITTED",
                public_source_date=now,
                created_at=now,
            )
        )
        await db.flush()
        snap_ret.status = "published"
        snap_ret.submitted_by = ngo_admin_id
        snap_ret.submitted_at = now
        snap_ret.approved_by = moderator_id
        snap_ret.approved_at = now
        snap_ret.published_at = now
        await db.flush()
        snap_ret.status = "retracted"
        snap_ret.retracted_by = moderator_id
        snap_ret.retracted_at = now
        snap_ret.moderation_reason = "Synthetic retracted fixture for isolated clean/restore verification."

        await db.commit()
        logger.info("Extended synthetic fixtures seeded successfully.")


if __name__ == "__main__":
    asyncio.run(seed_extended())
