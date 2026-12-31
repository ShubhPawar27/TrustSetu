"""
Demo seed script for TrustSetu360 × JANVISHWAS.

CRITICAL NOTICE:
- All data created here is FICTIONAL and SYNTHETIC.
- For DEVELOPMENT and TESTING environments only.
- Auto-seeding in production is strictly forbidden.
- Matches golden fixture from DATABASE.md §7 and PRD.md:
    Award: ₹12,00,000 | Received: ₹10,00,000 | Spent: ₹7,60,000
    Remaining Award: ₹4,40,000 | Remaining Received: ₹2,40,000 | Undisbursed: ₹2,00,000
"""

import asyncio
import hashlib
import logging
import sys
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import hash_password
from trustsetu.models.evidence import Document, DocumentVersion, SourceRecord
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    Project,
)
from trustsetu.models.identity import (
    Organization,
    OrganizationMembership,
    PlatformRole,
    ReviewerAssignment,
    User,
)
from trustsetu.models.review_publication import (
    PublicSnapshot,
    PublicSnapshotItem,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed_demo")
settings = get_settings()

if settings.APP_ENV == "production":
    raise RuntimeError("Seeding demo data in production is strictly prohibited!")


async def seed() -> None:
    async with AsyncSessionLocal() as session:
        # Check if already seeded
        result = await session.execute(
            select(User).where(User.email == "admin@communitywater.org")
        )
        if result.scalar_one_or_none():
            logger.info("Demo data already seeded. Skipping.")
            return

        now = datetime.now(tz=timezone.utc)

        # -------------------------------------------------------------------
        # 1. Users
        # -------------------------------------------------------------------
        logger.info("Creating demo users...")
        pwd_hash = hash_password("DemoPassword123!")

        ngo_admin = User(
            id=uuid.UUID("10000000-0000-0000-0000-000000000001"),
            email="admin@communitywater.org",
            display_name="Ananya Sharma (NGO Admin)",
            password_hash=pwd_hash,
            status="active",
            created_at=now,
            updated_at=now,
        )
        ngo_finance = User(
            id=uuid.UUID("10000000-0000-0000-0000-000000000002"),
            email="finance@communitywater.org",
            display_name="Rajesh Patel (NGO Finance)",
            password_hash=pwd_hash,
            status="active",
            created_at=now,
            updated_at=now,
        )
        reviewer = User(
            id=uuid.UUID("10000000-0000-0000-0000-000000000003"),
            email="reviewer@audit.gov.in",
            display_name="Sanjay Kumar (Authorized Reviewer)",
            password_hash=pwd_hash,
            status="active",
            created_at=now,
            updated_at=now,
        )
        moderator = User(
            id=uuid.UUID("10000000-0000-0000-0000-000000000004"),
            email="moderator@janvishwas.org",
            display_name="Pooja Verma (Publication Moderator)",
            password_hash=pwd_hash,
            status="active",
            created_at=now,
            updated_at=now,
        )
        platform_admin = User(
            id=uuid.UUID("10000000-0000-0000-0000-000000000005"),
            email="platform@trustsetu.org",
            display_name="Devendra Singh (Platform Admin)",
            password_hash=pwd_hash,
            status="active",
            created_at=now,
            updated_at=now,
        )

        session.add_all([ngo_admin, ngo_finance, reviewer, moderator, platform_admin])
        await session.flush()

        # -------------------------------------------------------------------
        # 2. Platform Roles
        # -------------------------------------------------------------------
        logger.info("Assigning platform roles...")
        mod_role = PlatformRole(
            user_id=moderator.id,
            role="PUBLICATION_MODERATOR",
            assigned_by=platform_admin.id,
            assigned_at=now,
        )
        admin_role = PlatformRole(
            user_id=platform_admin.id,
            role="PLATFORM_ADMIN",
            assigned_by=platform_admin.id,
            assigned_at=now,
        )
        session.add_all([mod_role, admin_role])

        # -------------------------------------------------------------------
        # 3. Organizations
        # -------------------------------------------------------------------
        logger.info("Creating canonical organizations...")
        org1 = Organization(
            id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
            name="Community Water Access Initiative",
            organization_type="Society",
            registration_reference="MHA/2018/0012345",
            state="Maharashtra",
            district="Amravati",
            sector="Rural Water & Sanitation",
            description="Community-led piped drinking water access and recharge in drought-prone villages.",
            contact_email="contact@communitywater.org",
            profile_status="submitted",
            created_by=ngo_admin.id,
            created_at=now,
            updated_at=now,
        )
        org2 = Organization(
            id=uuid.UUID("22222222-2222-2222-2222-222222222222"),
            name="Pratham Shiksha Foundation",
            organization_type="Trust",
            registration_reference="DEL/2020/0098765",
            state="Delhi",
            district="North East Delhi",
            sector="Education",
            description="Foundational literacy and digital learning centers for underserved children.",
            contact_email="info@prathamshiksha.org",
            profile_status="submitted",
            created_by=platform_admin.id,
            created_at=now,
            updated_at=now,
        )
        session.add_all([org1, org2])
        await session.flush()

        # -------------------------------------------------------------------
        # 4. Organization Memberships
        # -------------------------------------------------------------------
        logger.info("Creating organization memberships...")
        mem1 = OrganizationMembership(
            organization_id=org1.id,
            user_id=ngo_admin.id,
            role="NGO_ADMIN",
            assigned_by=platform_admin.id,
            created_at=now,
        )
        mem2 = OrganizationMembership(
            organization_id=org1.id,
            user_id=ngo_finance.id,
            role="NGO_FINANCE",
            assigned_by=ngo_admin.id,
            created_at=now,
        )
        session.add_all([mem1, mem2])

        # -------------------------------------------------------------------
        # 5. Reviewer Assignment
        # -------------------------------------------------------------------
        logger.info("Creating reviewer assignment...")
        rev_assign = ReviewerAssignment(
            reviewer_user_id=reviewer.id,
            organization_id=org1.id,
            scope_type="organization",
            assigned_by=platform_admin.id,
            created_at=now,
        )
        session.add(rev_assign)

        # -------------------------------------------------------------------
        # 6. Project & Grant
        # -------------------------------------------------------------------
        logger.info("Creating project and grant...")
        project = Project(
            id=uuid.UUID("c1111111-1111-1111-1111-111111111111"),
            organization_id=org1.id,
            name="Drinking Water Supply & Groundwater Recharge 2026-27",
            sector="Rural Water & Sanitation",
            operational_area="Amravati District (12 Gram Panchayats)",
            objectives="Deliver piped safe drinking water to 1,200 rural households and restore 6 village check-dams.",
            description="Piped water connections, solar pump installations, and water quality testing.",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            status="active",
            created_by=ngo_admin.id,
            created_at=now,
            updated_at=now,
        )
        session.add(project)

        grant = Grant(
            id=uuid.UUID("aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"),
            organization_id=org1.id,
            grant_name="Rural Drinking Water & Sanitation Grant 2026",
            funding_source="Jal Jeevan Support Consortium",
            sanction_reference="JJSC-MH-2026-019",
            reporting_period="FY2026-27",
            description="Grant for village drinking water infrastructure.",
            award_amount=Decimal("1200000.00"),  # ₹12,00,000
            currency="INR",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            status="active",
            created_by=ngo_finance.id,
            created_at=now,
            updated_at=now,
        )
        session.add(grant)
        await session.flush()

        # -------------------------------------------------------------------
        # 7. Receipts (Total received = ₹10,00,000)
        # -------------------------------------------------------------------
        logger.info("Creating funding receipts...")
        r1 = FundingReceipt(
            organization_id=org1.id,
            grant_id=grant.id,
            amount=Decimal("600000.00"),  # Tranche 1
            received_date=date(2026, 4, 15),
            reference_number="NEFT-JJSC-2026-001",
            description="Tranche 1 initial mobilization and pipeline procurement",
            created_by=ngo_finance.id,
            created_at=now,
        )
        r2 = FundingReceipt(
            organization_id=org1.id,
            grant_id=grant.id,
            amount=Decimal("400000.00"),  # Tranche 2
            received_date=date(2026, 8, 10),
            reference_number="NEFT-JJSC-2026-042",
            description="Tranche 2 filtration unit installation and training",
            created_by=ngo_finance.id,
            created_at=now,
        )
        session.add_all([r1, r2])

        # -------------------------------------------------------------------
        # 8. Budget Allocations (Total = ₹12,00,000)
        # -------------------------------------------------------------------
        logger.info("Creating budget allocations...")
        allocations = [
            BudgetAllocation(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                category="Infrastructure",
                allocated_amount=Decimal("600000.00"),
                revision_number=1,
                is_current=True,
                created_by=ngo_finance.id,
                created_at=now,
            ),
            BudgetAllocation(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                category="Equipment",
                allocated_amount=Decimal("350000.00"),
                revision_number=1,
                is_current=True,
                created_by=ngo_finance.id,
                created_at=now,
            ),
            BudgetAllocation(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                category="Monitoring",
                allocated_amount=Decimal("150000.00"),
                revision_number=1,
                is_current=True,
                created_by=ngo_finance.id,
                created_at=now,
            ),
            BudgetAllocation(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                category="Training",
                allocated_amount=Decimal("100000.00"),
                revision_number=1,
                is_current=True,
                created_by=ngo_finance.id,
                created_at=now,
            ),
        ]
        session.add_all(allocations)

        # -------------------------------------------------------------------
        # 9. Posted Expenditures (Total = ₹7,60,000.00)
        # -------------------------------------------------------------------
        logger.info("Creating posted expenditures (₹7,60,000 total)...")
        expenses = [
            Expenditure(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                transaction_reference="TXN-2026-001",
                invoice_reference="INV-2026-PIPE-01",
                expense_date=date(2026, 4, 20),
                description="High-density polyethylene pipes 1000m and compression fittings",
                category="Infrastructure",
                amount=Decimal("240000.00"),
                currency="INR",
                status="posted",
                created_by=ngo_finance.id,
                created_at=now,
                updated_at=now,
            ),
            Expenditure(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                transaction_reference="TXN-2026-002",
                invoice_reference="INV-2026-PUMP-08",
                expense_date=date(2026, 5, 15),
                description="Submersible solar water pump 3HP with dual axis mounting",
                category="Equipment",
                amount=Decimal("280000.00"),
                currency="INR",
                status="posted",
                created_by=ngo_finance.id,
                created_at=now,
                updated_at=now,
            ),
            Expenditure(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                transaction_reference="TXN-2026-003",
                invoice_reference="INV-2026-CIVIL-12",
                expense_date=date(2026, 6, 10),
                description="Reinforced concrete foundation for 10000L community storage tank",
                category="Infrastructure",
                amount=Decimal("140000.00"),
                currency="INR",
                status="posted",
                created_by=ngo_finance.id,
                created_at=now,
                updated_at=now,
            ),
            Expenditure(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                transaction_reference="TXN-2026-004",
                invoice_reference="INV-2026-LAB-03",
                expense_date=date(2026, 7, 5),
                description="Field water testing kits (arsenic, fluoride, bacterial test packs)",
                category="Monitoring",
                amount=Decimal("60000.00"),
                currency="INR",
                status="posted",
                created_by=ngo_finance.id,
                created_at=now,
                updated_at=now,
            ),
            Expenditure(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                transaction_reference="TXN-2026-005",
                invoice_reference="INV-2026-TRN-01",
                expense_date=date(2026, 8, 20),
                description="Village water user committee maintenance training and manual printing",
                category="Training",
                amount=Decimal("40000.00"),
                currency="INR",
                status="posted",
                created_by=ngo_finance.id,
                created_at=now,
                updated_at=now,
            ),
            # Seeded draft test items for reconciliation rules
            Expenditure(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                transaction_reference="TXN-2026-006",
                invoice_reference="INV-2026-PIPE-01",  # Duplicate candidate for RULE-01
                expense_date=date(2026, 9, 2),
                description="Seeded duplicate invoice reference for testing RULE-01",
                category="Infrastructure",
                amount=Decimal("15000.00"),
                currency="INR",
                status="draft",
                created_by=ngo_finance.id,
                created_at=now,
                updated_at=now,
            ),
            Expenditure(
                organization_id=org1.id,
                grant_id=grant.id,
                project_id=project.id,
                transaction_reference="TXN-2026-007",
                invoice_reference="INV-2025-PRIOR-99",
                expense_date=date(2025, 12, 10),  # Out-of-period candidate for RULE-03
                description="Seeded out-of-period expense for testing RULE-03",
                category="Infrastructure",
                amount=Decimal("25000.00"),
                currency="INR",
                status="draft",
                created_by=ngo_finance.id,
                created_at=now,
                updated_at=now,
            ),
        ]
        session.add_all(expenses)

        # -------------------------------------------------------------------
        # 10. Documents and Versions (Private Evidence)
        # -------------------------------------------------------------------
        logger.info("Creating document metadata...")
        doc = Document(
            id=uuid.UUID("d1111111-1111-1111-1111-111111111111"),
            organization_id=org1.id,
            title="NGO Registration Certificate",
            document_type="registration",
            created_by=ngo_admin.id,
            created_at=now,
        )
        session.add(doc)
        await session.flush()

        # Deterministic synthetic PDF binary stored privately in MinIO/S3 if reachable
        demo_pdf_obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        demo_pdf_obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        demo_pdf_obj3 = b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>\n% Demo NGO Registration Certificate (Synthetic)\nendobj\n"
        demo_hdr = b"%PDF-1.4\n"
        o1, o2, o3 = len(demo_hdr), len(demo_hdr) + len(demo_pdf_obj1), len(demo_hdr) + len(demo_pdf_obj1) + len(demo_pdf_obj2)
        xref_off = o3 + len(demo_pdf_obj3)
        demo_xref = (
            f"xref\n0 4\n0000000000 65535 f \n{o1:010d} 00000 n \n{o2:010d} 00000 n \n{o3:010d} 00000 n \n"
        ).encode("ascii")
        demo_pdf_bytes = (
            demo_hdr + demo_pdf_obj1 + demo_pdf_obj2 + demo_pdf_obj3 + demo_xref
            + f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref_off}\n%%EOF\n".encode("ascii")
        )
        demo_pdf_sha = hashlib.sha256(demo_pdf_bytes).hexdigest()
        demo_storage_key = "orgs/11111111-1111-1111-1111-111111111111/docs/reg_cert_v1.pdf"

        try:
            from trustsetu.core.object_storage import get_object_storage
            get_object_storage().put_bytes(
                storage_key=demo_storage_key,
                data=demo_pdf_bytes,
                content_type="application/pdf",
                sha256_checksum=demo_pdf_sha,
            )
        except Exception as exc:
            logger.warning("Skipped uploading demo PDF to object storage: %s", type(exc).__name__)

        doc_ver = DocumentVersion(
            organization_id=org1.id,
            document_id=doc.id,
            version_number=1,
            original_filename="registration_certificate_2018.pdf",
            mime_type="application/pdf",
            size_bytes=len(demo_pdf_bytes),
            storage_key=demo_storage_key,  # private
            sha256_checksum=demo_pdf_sha,
            processing_status="ready",
            scan_status="not_scanned",
            uploaded_by=ngo_admin.id,
            uploaded_at=now,
        )
        session.add(doc_ver)

        source_rec = SourceRecord(
            id=uuid.UUID("e1111111-1111-1111-1111-111111111111"),
            organization_id=org1.id,
            source_type="NGO_ANNUAL_REPORT",
            source_name="Annual Transparency Report FY 2025-26",
            source_url="https://communitywater.org/reports/annual-2025-26",
            document_version_id=doc_ver.id,
            source_status="NGO_SUBMITTED",
            observed_at=now,
            reporting_period_start=now,
            reporting_period_end=now,
            recorded_by=ngo_admin.id,
            created_at=now,
        )
        session.add(source_rec)
        await session.flush()

        # -------------------------------------------------------------------
        # 11. Public JANVISHWAS Snapshot
        # -------------------------------------------------------------------
        logger.info("Creating published JANVISHWAS snapshot...")
        snapshot = PublicSnapshot(
            id=uuid.UUID("99999999-9999-9999-9999-999999999999"),
            organization_id=org1.id,
            version_number=1,
            status="draft",
            public_name="Community Water Access Initiative",
            public_state="Maharashtra",
            public_district="Amravati",
            public_sector="Rural Water & Sanitation",
            public_description="Community-led drinking water access and groundwater recharge in drought-prone villages.",
            reporting_period_start=date(2026, 4, 1),
            reporting_period_end=date(2027, 3, 31),
            created_at=now,
            updated_at=now,
        )
        session.add(snapshot)
        await session.flush()

        items = [
            PublicSnapshotItem(
                organization_id=org1.id,
                snapshot_id=snapshot.id,
                item_type="funding_award",
                label="Total Grant Award (FY 2026-27)",
                amount_value=Decimal("1200000.00"),
                currency="INR",
                source_record_id=source_rec.id,
                public_source_name="Jal Jeevan Consortium Grant Agreement",
                public_source_status="REVIEWED_FOR_CONSISTENCY",
                public_source_date=now,
                created_at=now,
            ),
            PublicSnapshotItem(
                organization_id=org1.id,
                snapshot_id=snapshot.id,
                item_type="funding_receipt",
                label="Funds Received to Date",
                amount_value=Decimal("1000000.00"),
                currency="INR",
                source_record_id=source_rec.id,
                public_source_name="Bank Confirmation Advice",
                public_source_status="REVIEWED_FOR_CONSISTENCY",
                public_source_date=now,
                created_at=now,
            ),
            PublicSnapshotItem(
                organization_id=org1.id,
                snapshot_id=snapshot.id,
                item_type="expenditure_total",
                label="Recognized Expenditure",
                amount_value=Decimal("760000.00"),
                currency="INR",
                source_record_id=source_rec.id,
                public_source_name="Audited Quarterly Utilization Report",
                public_source_status="REVIEWED_FOR_CONSISTENCY",
                public_source_date=now,
                created_at=now,
            ),
            PublicSnapshotItem(
                organization_id=org1.id,
                snapshot_id=snapshot.id,
                item_type="project_summary",
                label="Active Projects",
                text_value="Drinking Water Supply & Groundwater Recharge across 12 villages in Amravati district.",
                source_record_id=source_rec.id,
                public_source_name="Annual Progress Report",
                public_source_status="NGO_SUBMITTED",
                public_source_date=now,
                created_at=now,
            ),
            PublicSnapshotItem(
                organization_id=org1.id,
                snapshot_id=snapshot.id,
                item_type="transparency_indicator",
                label="Financial Disclosure Completeness",
                text_value="Quarterly utilization reports and verified bank receipt confirmations provided.",
                source_record_id=source_rec.id,
                public_source_name="Platform Disclosure Assessment",
                public_source_status="REVIEWED_FOR_CONSISTENCY",
                public_source_date=now,
                created_at=now,
            ),
            PublicSnapshotItem(
                organization_id=org1.id,
                snapshot_id=snapshot.id,
                item_type="transparency_indicator",
                label="FCRA Status",
                text_value="Not applicable (domestic funding only).",
                source_record_id=source_rec.id,
                public_source_name="NGO Declaration",
                public_source_status="NOT_APPLICABLE",
                public_source_date=now,
                created_at=now,
            ),
        ]
        session.add_all(items)
        await session.flush()

        # Publish after immutable child items exist (honors 0009 DB immutability triggers)
        snapshot.status = "published"
        snapshot.submitted_by = ngo_admin.id
        snapshot.submitted_at = now
        snapshot.approved_by = moderator.id
        snapshot.approved_at = now
        snapshot.published_at = now

        await session.commit()
        logger.info("Successfully seeded demo data for TrustSetu360 × JANVISHWAS!")


if __name__ == "__main__":
    asyncio.run(seed())
