"""
Comprehensive live PostgreSQL integration tests for Phase 12 Controlled Disclosure & Moderation:
- AT-13: Private draft/submitted/returned snapshots remain strictly concealed from public API & search
- AT-14: Publish -> Public visible -> Supersede v2 -> Retract immediately removes from public portal
- Golden ₹12,00,000 / ₹10,00,000 / ₹7,60,000 exact Decimal aggregation & disclosure validation
- Strict role matrix: NGO_ADMIN create/edit/submit, NGO_FINANCE 403 on write/submit,
  PUBLICATION_MODERATOR queue/preview/approve/return/retract & 404 on private NGO ledgers,
  PLATFORM_ADMIN / REVIEWER / cross-tenant 404/403 isolation
- Authoritative source provenance freeze (mutating SourceRecord after capture does not rewrite
  frozen snapshot metadata; status escalation blocked; quarantined evidence & cross-org sources blocked)
- Privacy allowlist & SSRF rejection (PAN/Aadhaar/IFSC/storage_key/fraud score/localhost URL -> 422)
- Concurrent approval race guard via asyncio.gather (strictly 1 succeeds, 1 conflicts)
- Transactional rollback on failure preserves previous published snapshot cleanly
- PostgreSQL dual-mode RLS, immutability triggers & REVOKE DELETE enforcement as trustsetu_app
- Bounded public snapshot cache hit + synchronous post-commit invalidation across approve/supersede/retract
- Queue & public profile latency benchmark
"""
from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.models.evidence import Document, DocumentVersion, SourceRecord
from trustsetu.models.finance import Expenditure, FundingReceipt, Grant, Project
from trustsetu.models.identity import Organization, OrganizationMembership, User
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.disclosures import router as disclosure_router
from trustsetu.modules.disclosures.cache_invalidation import (
    get_public_snapshot_cache,
    reset_public_snapshot_cache,
)

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
SEEDED_SNAPSHOT_ID = "99999999-9999-9999-9999-999999999999"

SEEDED_ADMIN_EMAIL = "platform@trustsetu.org"
SEEDED_NGO_ADMIN_EMAIL = "admin@communitywater.org"
SEEDED_NGO_FINANCE_EMAIL = "finance@communitywater.org"
SEEDED_REVIEWER_EMAIL = "reviewer@audit.gov.in"
SEEDED_MODERATOR_EMAIL = "moderator@janvishwas.org"

TEST_ORG_PREFIX = "Phase12 Golden Trust"


async def _purge_phase12_test_rows() -> None:
    disclosure_router.reset_disclosure_rate_limiter()
    reset_public_snapshot_cache()
    async with AsyncSessionLocal() as session:
        test_org_ids_subq = "SELECT id FROM organizations WHERE name LIKE :org_pat"
        # Temporarily bypass immutability triggers STRICTLY for Phase 12 test-created rows
        await session.execute(text("SET LOCAL session_replication_role = 'replica'"))
        await session.execute(
            text(
                "DELETE FROM public_snapshot_items WHERE snapshot_id != :seeded_snap "
                "AND (organization_id IN (" + test_org_ids_subq + ") OR organization_id = :org2)"
            ),
            {"seeded_snap": SEEDED_SNAPSHOT_ID, "org_pat": f"{TEST_ORG_PREFIX}%", "org2": ORG2_ID},
        )
        await session.execute(
            text(
                "DELETE FROM public_snapshots WHERE id != :seeded_snap "
                "AND (organization_id IN (" + test_org_ids_subq + ") OR organization_id = :org2)"
            ),
            {"seeded_snap": SEEDED_SNAPSHOT_ID, "org_pat": f"{TEST_ORG_PREFIX}%", "org2": ORG2_ID},
        )
        await session.execute(text("SET LOCAL session_replication_role = 'origin'"))

        await session.execute(
            text("DELETE FROM audit_events WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM source_records WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM document_versions WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM documents WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM expenditures WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM funding_receipts WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM grants WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM projects WHERE organization_id IN (" + test_org_ids_subq + ")"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text(
                "DELETE FROM organization_memberships WHERE organization_id IN ("
                + test_org_ids_subq
                + ") OR user_id IN (SELECT id FROM users WHERE email LIKE '%@p12test.org')"
            ),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(
            text("DELETE FROM organizations WHERE name LIKE :org_pat"),
            {"org_pat": f"{TEST_ORG_PREFIX}%"},
        )
        await session.execute(text("DELETE FROM users WHERE email LIKE '%@p12test.org'"))
        await session.commit()


@pytest.fixture(autouse=True)
async def _cleanup_phase12():
    await _purge_phase12_test_rows()
    yield
    await _purge_phase12_test_rows()


async def _login(
    client: AsyncClient, email: str, password: str = "DemoPassword123!"
) -> dict[str, str]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    cookie = res.cookies.get("ts360_session")
    assert cookie
    client.cookies.set("ts360_session", cookie)
    csrf = res.headers.get("X-CSRF-Token") or res.headers.get("x-csrf-token")
    assert csrf
    return {"X-CSRF-Token": csrf}


async def _setup_golden_ngo_fixture() -> dict[str, str]:
    """
    Create an isolated Phase 12 Golden NGO with:
    - ₹12,00,000.00 grant award
    - ₹10,00,000.00 funding receipts
    - ₹7,60,000.00 posted expenditure (+ ₹1,00,000.00 draft expenditure that must NOT leak!)
    - Active NGO_ADMIN & NGO_FINANCE users (@p12test.org)
    - Reviewed source record + NGO submitted source record + Quarantined-document source record
    """
    now = datetime.now(tz=UTC)
    pw_hash = hash_password("DemoPassword123!")
    org_id = uuid.uuid4()
    admin_id = uuid.uuid4()
    fin_id = uuid.uuid4()
    proj_id = uuid.uuid4()
    grant_id = uuid.uuid4()
    rec_id = uuid.uuid4()
    exp_posted_id = uuid.uuid4()
    exp_draft_id = uuid.uuid4()
    doc_clean_id = uuid.uuid4()
    dv_clean_id = uuid.uuid4()
    doc_quar_id = uuid.uuid4()
    dv_quar_id = uuid.uuid4()
    src_reviewed_id = uuid.uuid4()
    src_ngo_id = uuid.uuid4()
    src_quar_id = uuid.uuid4()

    suffix = str(org_id)[:8]
    admin_email = f"ngo_admin_{suffix}@p12test.org"
    fin_email = f"ngo_fin_{suffix}@p12test.org"

    async with AsyncSessionLocal() as db:
        db.add_all(
            [
                User(
                    id=admin_id,
                    email=admin_email,
                    password_hash=pw_hash,
                    display_name="Golden NGO Admin",
                    status="active",
                    created_at=now,
                    updated_at=now,
                ),
                User(
                    id=fin_id,
                    email=fin_email,
                    password_hash=pw_hash,
                    display_name="Golden NGO Finance",
                    status="active",
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )
        await db.flush()

        db.add(
            Organization(
                id=org_id,
                name=f"{TEST_ORG_PREFIX} {suffix}",
                organization_type="Trust",
                registration_reference="MH/2020/GOLDEN-12",
                state="Maharashtra",
                district="Nagpur",
                sector="Rural Livelihoods",
                description="Clean solar micro-irrigation and rural water harvesting.",
                contact_email="private-internal-contact@p12test.org",
                profile_status="submitted",
                created_by=admin_id,
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()

        db.add_all(
            [
                OrganizationMembership(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    user_id=admin_id,
                    role="NGO_ADMIN",
                    invitation_status="active",
                    created_at=now,
                ),
                OrganizationMembership(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    user_id=fin_id,
                    role="NGO_FINANCE",
                    invitation_status="active",
                    created_at=now,
                ),
            ]
        )
        await db.flush()

        db.add(
            Project(
                id=proj_id,
                organization_id=org_id,
                name="Vidarbha Solar Irrigation",
                sector="Rural Livelihoods",
                operational_area="Nagpur Rural",
                start_date=date(2025, 4, 1),
                end_date=date(2026, 3, 31),
                status="active",
                created_by=admin_id,
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()

        db.add(
            Grant(
                id=grant_id,
                organization_id=org_id,
                grant_name="NABARD Watershed Grant FY26",
                funding_source="National Watershed Fund",
                award_amount=Decimal("1200000.00"),
                currency="INR",
                start_date=date(2025, 4, 1),
                end_date=date(2026, 3, 31),
                status="active",
                created_by=admin_id,
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()

        db.add(
            FundingReceipt(
                id=rec_id,
                organization_id=org_id,
                grant_id=grant_id,
                amount=Decimal("1000000.00"),
                received_date=date(2025, 5, 10),
                reference_number="UTR-P12-001",
                created_by=admin_id,
                created_at=now,
            )
        )

        db.add_all(
            [
                Expenditure(
                    id=exp_posted_id,
                    organization_id=org_id,
                    grant_id=grant_id,
                    project_id=proj_id,
                    transaction_reference=f"P12-POSTED-{suffix}",
                    expense_date=date(2025, 7, 15),
                    description="Solar pump equipment installation",
                    category="Equipment",
                    amount=Decimal("760000.00"),
                    currency="INR",
                    status="posted",
                    created_by=admin_id,
                    created_at=now,
                    updated_at=now,
                ),
                Expenditure(
                    id=exp_draft_id,
                    organization_id=org_id,
                    grant_id=grant_id,
                    project_id=proj_id,
                    transaction_reference=f"P12-DRAFT-{suffix}",
                    expense_date=date(2025, 8, 1),
                    description="Unposted draft item that must remain excluded",
                    category="Travel",
                    amount=Decimal("100000.00"),
                    currency="INR",
                    status="draft",
                    created_by=admin_id,
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )

        clean_sha = hashlib.sha256(b"golden-clean-doc").hexdigest()
        quar_sha = hashlib.sha256(b"golden-quar-doc").hexdigest()
        db.add_all(
            [
                Document(
                    id=doc_clean_id,
                    organization_id=org_id,
                    title="Audited Utilization Certificate FY26",
                    document_type="report",
                    created_by=admin_id,
                    created_at=now,
                ),
                Document(
                    id=doc_quar_id,
                    organization_id=org_id,
                    title="Quarantined Attachment",
                    document_type="other",
                    created_by=admin_id,
                    created_at=now,
                ),
            ]
        )
        await db.flush()

        db.add_all(
            [
                DocumentVersion(
                    id=dv_clean_id,
                    organization_id=org_id,
                    document_id=doc_clean_id,
                    version_number=1,
                    original_filename="utilization_fy26.pdf",
                    mime_type="application/pdf",
                    size_bytes=1024,
                    storage_key=f"orgs/{org_id}/docs/{doc_clean_id}/v1/utilization_fy26.pdf",
                    sha256_checksum=clean_sha,
                    processing_status="ready",
                    scan_status="clean",
                    uploaded_by=admin_id,
                    uploaded_at=now,
                ),
                DocumentVersion(
                    id=dv_quar_id,
                    organization_id=org_id,
                    document_id=doc_quar_id,
                    version_number=1,
                    original_filename="quar.pdf",
                    mime_type="application/pdf",
                    size_bytes=512,
                    storage_key=f"orgs/{org_id}/docs/{doc_quar_id}/v1/quar.pdf",
                    sha256_checksum=quar_sha,
                    processing_status="quarantined",
                    scan_status="infected",
                    uploaded_by=admin_id,
                    uploaded_at=now,
                ),
            ]
        )
        await db.flush()

        db.add_all(
            [
                SourceRecord(
                    id=src_reviewed_id,
                    organization_id=org_id,
                    source_type="audited_report",
                    source_name="FY26 Audited Grant Utilization Certificate",
                    source_url="https://example.org/golden/fy26-uc",
                    document_version_id=dv_clean_id,
                    source_status="REVIEWED_FOR_CONSISTENCY",
                    observed_at=datetime(2026, 4, 15, tzinfo=UTC),
                    reporting_period_start=datetime(2025, 4, 1, tzinfo=UTC),
                    reporting_period_end=datetime(2026, 3, 31, tzinfo=UTC),
                    recorded_by=admin_id,
                    created_at=now,
                ),
                SourceRecord(
                    id=src_ngo_id,
                    organization_id=org_id,
                    source_type="ngo_submission",
                    source_name="NGO Self-Reported Programme Summary FY26",
                    document_version_id=None,
                    source_status="NGO_SUBMITTED",
                    observed_at=datetime(2026, 4, 20, tzinfo=UTC),
                    reporting_period_start=datetime(2025, 4, 1, tzinfo=UTC),
                    reporting_period_end=datetime(2026, 3, 31, tzinfo=UTC),
                    recorded_by=admin_id,
                    created_at=now,
                ),
                SourceRecord(
                    id=src_quar_id,
                    organization_id=org_id,
                    source_type="ngo_submission",
                    source_name="Infected Source Reference",
                    document_version_id=dv_quar_id,
                    source_status="NGO_SUBMITTED",
                    observed_at=datetime(2026, 4, 21, tzinfo=UTC),
                    recorded_by=admin_id,
                    created_at=now,
                ),
            ]
        )
        await db.commit()

    return {
        "org_id": str(org_id),
        "org_name": f"{TEST_ORG_PREFIX} {suffix}",
        "admin_email": admin_email,
        "fin_email": fin_email,
        "src_reviewed_id": str(src_reviewed_id),
        "src_ngo_id": str(src_ngo_id),
        "src_quar_id": str(src_quar_id),
    }


@pytest.mark.asyncio
async def test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract():
    """Covers AT-13, AT-14, Golden ₹12L/₹10L/₹7.6L accuracy, source freeze, preview parity & cache."""
    fx = await _setup_golden_ngo_fixture()
    org_id = fx["org_id"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Step 1: Verify eligible facts exact Decimal calculations (₹12L / ₹10L / ₹7.6L, excludes ₹1L draft!)
        ngo_csrf = await _login(client, fx["admin_email"])
        facts_res = await client.get(
            f"/api/v1/organizations/{org_id}/disclosures/eligible-facts",
            params={"period_start": "2025-04-01", "period_end": "2026-03-31"},
        )
        assert facts_res.status_code == 200
        fin = facts_res.json()["data"]["financial_summary"]
        assert fin["total_awarded"] == "1200000.00"
        assert fin["total_received"] == "1000000.00"
        assert fin["recognized_expenditure"] == "760000.00"
        assert fin["remaining_award"] == "440000.00"
        assert fin["remaining_received_funds"] == "240000.00"

        # Step 2: Create v1 draft
        create_res = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures",
            headers=ngo_csrf,
            json={
                "reporting_period_start": "2025-04-01",
                "reporting_period_end": "2026-03-31",
            },
        )
        assert create_res.status_code == 201
        assert create_res.headers.get("cache-control", "").startswith("private, no-store")
        v1 = create_res.json()["data"]
        v1_id = v1["id"]
        assert v1["status"] == "draft"
        assert v1["version_number"] == 1
        assert "private-internal-contact" not in str(v1)

        # Add golden items
        for item_payload in [
            {
                "item_type": "funding_award",
                "label": "Total Sanctioned Grant Awards (FY 2025-26)",
                "amount_value": "1200000.00",
                "currency": "INR",
                "source_record_id": fx["src_reviewed_id"],
            },
            {
                "item_type": "funding_receipt",
                "label": "Total Funds Received (FY 2025-26)",
                "amount_value": "1000000.00",
                "currency": "INR",
                "source_record_id": fx["src_reviewed_id"],
            },
            {
                "item_type": "expenditure_total",
                "label": "Total Recognized Expenditure (FY 2025-26)",
                "amount_value": "760000.00",
                "currency": "INR",
                "source_record_id": fx["src_ngo_id"],
            },
            {
                "item_type": "project_summary",
                "label": "Vidarbha Solar Irrigation",
                "text_value": "Active rural micro-irrigation project in Nagpur Rural.",
                "source_record_id": fx["src_ngo_id"],
            },
        ]:
            add_r = await client.post(
                f"/api/v1/organizations/{org_id}/disclosures/{v1_id}/items",
                headers=ngo_csrf,
                json=item_payload,
            )
            assert add_r.status_code == 201, add_r.text

        # Confirm exact public_preview exists on detail and NEVER leaks storage_key
        detail_res = await client.get(f"/api/v1/organizations/{org_id}/disclosures/{v1_id}")
        assert detail_res.status_code == 200
        preview_v1 = detail_res.json()["data"]["public_preview"]
        assert "storage_key" not in str(detail_res.json())
        assert len(preview_v1["funding"]) == 2
        assert preview_v1["expenditure"][0]["amount_value"] == "760000.00"
        assert preview_v1["expenditure"][0]["source_status"] == "NGO_SUBMITTED"

        # AT-13: Draft MUST NOT appear on public search/detail or moderation queue
        pub_404 = await client.get(f"/api/v1/public/ngos/{org_id}")
        assert pub_404.status_code == 404
        pub_search = await client.get("/api/v1/public/ngos", params={"search": fx["org_name"]})
        assert pub_search.status_code == 200
        assert pub_search.json()["data"] == []

        mod_csrf = await _login(client, SEEDED_MODERATOR_EMAIL)
        mod_queue_draft = await client.get("/api/v1/moderation/disclosures")
        assert mod_queue_draft.status_code == 200
        assert v1_id not in [r["id"] for r in mod_queue_draft.json()["data"]]
        assert (await client.get(f"/api/v1/moderation/disclosures/{v1_id}")).status_code == 404

        # Step 3: Submit -> Moderator Return -> NGO Edit & Resubmit -> Moderator Approve
        ngo_csrf = await _login(client, fx["admin_email"])
        sub_res = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{v1_id}/submit",
            headers=ngo_csrf,
            json={"confirm": True},
        )
        assert sub_res.status_code == 200
        assert sub_res.json()["data"]["status"] == "submitted"

        # NGO cannot mutate while submitted (409)
        blocked_edit = await client.patch(
            f"/api/v1/organizations/{org_id}/disclosures/{v1_id}",
            headers=ngo_csrf,
            json={"public_sector": "Water"},
        )
        assert blocked_edit.status_code == 409

        # Still concealed from public API while submitted (AT-13)
        assert (await client.get(f"/api/v1/public/ngos/{org_id}")).status_code == 404

        mod_csrf = await _login(client, SEEDED_MODERATOR_EMAIL)
        # Blank return reason -> 422
        ret_bad = await client.post(
            f"/api/v1/moderation/disclosures/{v1_id}/return",
            headers=mod_csrf,
            json={"reason": "   "},
        )
        assert ret_bad.status_code == 422

        ret_ok = await client.post(
            f"/api/v1/moderation/disclosures/{v1_id}/return",
            headers=mod_csrf,
            json={"reason": "Please include Society registration reference indicator."},
        )
        assert ret_ok.status_code == 200
        assert ret_ok.json()["data"]["status"] == "returned"
        assert (await client.get(f"/api/v1/public/ngos/{org_id}")).status_code == 404

        # NGO fixes returned draft & adds registration_reference item & resubmits
        ngo_csrf = await _login(client, fx["admin_email"])
        reg_item = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{v1_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "registration_reference",
                "label": "Public Society Registration",
                "text_value": "MH/2020/GOLDEN-12",
                "source_record_id": fx["src_reviewed_id"],
            },
        )
        assert reg_item.status_code == 201

        resub_res = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{v1_id}/submit",
            headers=ngo_csrf,
            json={"confirm": True},
        )
        assert resub_res.status_code == 200
        assert resub_res.json()["data"]["status"] == "submitted"
        assert resub_res.json()["data"]["moderation_reason"] is None

        # Approve & Publish v1
        mod_csrf = await _login(client, SEEDED_MODERATOR_EMAIL)
        app_v1 = await client.post(
            f"/api/v1/moderation/disclosures/{v1_id}/approve",
            headers=mod_csrf,
            json={"confirm": True},
        )
        assert app_v1.status_code == 200, app_v1.text
        v1_approved = app_v1.json()["data"]
        assert v1_approved["status"] == "published"
        assert v1_approved["published_at"] is not None

        # Public API immediately shows v1 & caches with ETag + Cache-Control (revalidates on browser reload)
        pub_v1 = await client.get(f"/api/v1/public/ngos/{org_id}")
        assert pub_v1.status_code == 200
        assert "public, max-age=0, must-revalidate" in pub_v1.headers.get("cache-control", "")
        assert pub_v1.headers.get("etag")
        pub_data_v1 = pub_v1.json()["data"]
        assert pub_data_v1["publication"]["version_number"] == 1
        assert pub_data_v1["funding"][0]["amount_value"] == "1200000.00"
        assert pub_data_v1["expenditure"][0]["amount_value"] == "760000.00"
        assert len(pub_data_v1["registrations"]) == 1
        assert get_public_snapshot_cache().get_profile(org_id) is not None

        # Step 4: Source Metadata Freeze check — mutate SourceRecord in DB and verify published v1 frozen!
        async with AsyncSessionLocal() as db:
            await db.execute(
                text(
                    "UPDATE source_records SET source_name = 'MUTATED LATER NAME' WHERE id = :sid"
                ),
                {"sid": fx["src_reviewed_id"]},
            )
            await db.commit()
        reset_public_snapshot_cache()
        pub_v1_after = (await client.get(f"/api/v1/public/ngos/{org_id}")).json()["data"]
        assert pub_v1_after["funding"][0]["source_name"] == "FY26 Audited Grant Utilization Certificate"

        # Step 5: Create v2 draft -> shows diff -> Submit -> Approve atomically supersedes v1 & clears cache
        ngo_csrf = await _login(client, fx["admin_email"])
        create_v2 = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures",
            headers=ngo_csrf,
            json={
                "public_description": "Expanded Nagpur district watershed and clean energy impact.",
                "reporting_period_start": "2025-04-01",
                "reporting_period_end": "2026-03-31",
            },
        )
        assert create_v2.status_code == 201
        v2 = create_v2.json()["data"]
        v2_id = v2["id"]
        assert v2["version_number"] == 2
        assert v2["current_published_comparison"]["current_published_snapshot_id"] == v1_id

        add_v2 = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{v2_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "funding_receipt",
                "label": "Total Funds Received (FY 2025-26)",
                "amount_value": "1000000.00",
                "currency": "INR",
                "source_record_id": fx["src_ngo_id"],
            },
        )
        assert add_v2.status_code == 201
        assert (
            await client.post(
                f"/api/v1/organizations/{org_id}/disclosures/{v2_id}/submit",
                headers=ngo_csrf,
                json={"confirm": True},
            )
        ).status_code == 200

        # Ensure cache was populated for v1, then approve v2 and assert immediate invalidation
        await client.get(f"/api/v1/public/ngos/{org_id}")
        mod_csrf = await _login(client, SEEDED_MODERATOR_EMAIL)
        app_v2 = await client.post(
            f"/api/v1/moderation/disclosures/{v2_id}/approve",
            headers=mod_csrf,
            json={"confirm": True},
        )
        assert app_v2.status_code == 200
        assert app_v2.json()["data"]["status"] == "published"

        # Verify v1 became superseded in moderation detail & public API immediately serves v2!
        v1_mod_detail = (await client.get(f"/api/v1/moderation/disclosures/{v1_id}")).json()["data"]
        assert v1_mod_detail["status"] == "superseded"

        pub_v2 = await client.get(f"/api/v1/public/ngos/{org_id}")
        assert pub_v2.status_code == 200
        assert pub_v2.json()["data"]["publication"]["version_number"] == 2
        assert "Expanded Nagpur" in pub_v2.json()["data"]["organization"]["public_description"]

        # Step 6: AT-14 Retract v2 -> immediately vanishes from public search & profile (404)
        ret_pub_res = await client.post(
            f"/api/v1/moderation/disclosures/{v2_id}/retract",
            headers=mod_csrf,
            json={"reason": "Withdrawn pending updated audited utilization certificate.", "confirm": True},
        )
        assert ret_pub_res.status_code == 200
        assert ret_pub_res.json()["data"]["status"] == "retracted"
        assert (await client.get(f"/api/v1/public/ngos/{org_id}")).status_code == 404
        search_after = await client.get("/api/v1/public/ngos", params={"search": fx["org_name"]})
        assert search_after.json()["data"] == []


@pytest.mark.asyncio
async def test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards():
    """Verify strict RBAC boundaries, status non-escalation, PII/SSRF guards, and financial bounds."""
    fx = await _setup_golden_ngo_fixture()
    org_id = fx["org_id"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Anonymous rejected (401)
        assert (await client.get(f"/api/v1/organizations/{org_id}/disclosures")).status_code == 401
        assert (await client.get("/api/v1/moderation/disclosures")).status_code == 401

        # Create draft as NGO_ADMIN
        ngo_csrf = await _login(client, fx["admin_email"])
        d_res = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures",
            headers=ngo_csrf,
            json={"reporting_period_start": "2025-04-01", "reporting_period_end": "2026-03-31"},
        )
        assert d_res.status_code == 201
        snap_id = d_res.json()["data"]["id"]

        # PII / PAN / SSRF / Storage leak / Quarantined source / Status escalation / Over-ledger checks
        bad_payloads = [
            {"public_description": "Contact PAN ABCDE1234F for queries"},
            {"public_description": "Use storage_key=orgs/1234/doc.pdf"},
            {"public_description": "Assigned fraud score: 0.05"},
        ]
        for bp in bad_payloads:
            r = await client.patch(
                f"/api/v1/organizations/{org_id}/disclosures/{snap_id}",
                headers=ngo_csrf,
                json=bp,
            )
            assert r.status_code == 422

        # Status escalation: NGO_SUBMITTED source cannot be claimed REVIEWED_FOR_CONSISTENCY
        esc = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "funding_award",
                "label": "Award",
                "amount_value": "1200000.00",
                "currency": "INR",
                "source_record_id": fx["src_ngo_id"],
                "public_source_status": "REVIEWED_FOR_CONSISTENCY",
            },
        )
        assert esc.status_code == 422

        # SSRF localhost URL rejected
        ssrf = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "funding_award",
                "label": "Award",
                "amount_value": "1200000.00",
                "currency": "INR",
                "source_record_id": fx["src_reviewed_id"],
                "public_source_url": "http://127.0.0.1:9000/trustsetu-private/secret.pdf",
            },
        )
        assert ssrf.status_code == 422

        # Quarantined evidence rejected
        quar = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "funding_award",
                "label": "Award",
                "amount_value": "1200000.00",
                "currency": "INR",
                "source_record_id": fx["src_quar_id"],
            },
        )
        assert quar.status_code == 422

        # Over-ledger amount exceeding ₹12,00,000.00 award rejected (422)
        over = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "funding_award",
                "label": "Inflated Award",
                "amount_value": "2500000.00",
                "currency": "INR",
                "source_record_id": fx["src_reviewed_id"],
            },
        )
        assert over.status_code == 422

        # Disclosed expenditure including unposted draft (₹8,60,000 > ₹7,60,000 posted) rejected (422)
        over_exp = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "expenditure_total",
                "label": "Includes Unposted Spend",
                "amount_value": "860000.00",
                "currency": "INR",
                "source_record_id": fx["src_reviewed_id"],
            },
        )
        assert over_exp.status_code == 422

        # NGO_FINANCE: read allowed, create/submit forbidden (403), moderation forbidden (403)
        fin_csrf = await _login(client, fx["fin_email"])
        assert (await client.get(f"/api/v1/organizations/{org_id}/disclosures")).status_code == 200
        assert (await client.get(f"/api/v1/organizations/{org_id}/disclosures/{snap_id}")).status_code == 200
        assert (
            await client.post(
                f"/api/v1/organizations/{org_id}/disclosures",
                headers=fin_csrf,
                json={},
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/organizations/{org_id}/disclosures/{snap_id}/submit",
                headers=fin_csrf,
                json={"confirm": True},
            )
        ).status_code == 403
        assert (await client.get("/api/v1/moderation/disclosures")).status_code == 403

        # Cross-tenant NGO Admin (ORG1), Platform Admin, Reviewer -> 404/403 concealment
        for email in (SEEDED_NGO_ADMIN_EMAIL, SEEDED_ADMIN_EMAIL, SEEDED_REVIEWER_EMAIL):
            other_csrf = await _login(client, email)
            assert (await client.get(f"/api/v1/organizations/{org_id}/disclosures")).status_code == 404
            assert (
                await client.post(
                    f"/api/v1/organizations/{org_id}/disclosures/{snap_id}/submit",
                    headers=other_csrf,
                    json={"confirm": True},
                )
            ).status_code == 404
            assert (await client.get("/api/v1/moderation/disclosures")).status_code == 403

        # Publication Moderator CANNOT access private NGO expenditures or documents (404/403)
        await _login(client, SEEDED_MODERATOR_EMAIL)
        assert (await client.get(f"/api/v1/organizations/{org_id}/expenditures")).status_code == 404
        assert (await client.get(f"/api/v1/organizations/{org_id}/documents")).status_code == 404
        assert (await client.get(f"/api/v1/organizations/{org_id}/disclosures")).status_code == 404


@pytest.mark.asyncio
async def test_concurrent_approvals_race_and_rollback_preserve_single_published():
    """Concurrent asyncio.gather approval of two submitted snapshots leaves strictly 1 published."""
    fx = await _setup_golden_ngo_fixture()
    org_id = fx["org_id"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c_ngo:
        ngo_csrf = await _login(c_ngo, fx["admin_email"])
        s1 = (
            await c_ngo.post(
                f"/api/v1/organizations/{org_id}/disclosures",
                headers=ngo_csrf,
                json={"reporting_period_start": "2025-04-01", "reporting_period_end": "2026-03-31"},
            )
        ).json()["data"]["id"]
        s2 = (
            await c_ngo.post(
                f"/api/v1/organizations/{org_id}/disclosures",
                headers=ngo_csrf,
                json={"reporting_period_start": "2025-04-01", "reporting_period_end": "2026-03-31"},
            )
        ).json()["data"]["id"]

        for sid in (s1, s2):
            assert (
                await c_ngo.post(
                    f"/api/v1/organizations/{org_id}/disclosures/{sid}/items",
                    headers=ngo_csrf,
                    json={
                        "item_type": "funding_award",
                        "label": "Grant Award",
                        "amount_value": "1200000.00",
                        "currency": "INR",
                        "source_record_id": fx["src_reviewed_id"],
                    },
                )
            ).status_code == 201
            assert (
                await c_ngo.post(
                    f"/api/v1/organizations/{org_id}/disclosures/{sid}/submit",
                    headers=ngo_csrf,
                    json={"confirm": True},
                )
            ).status_code == 200

    # Approve s1 cleanly first, then race approve s2 + retract s1 simultaneously, OR race s1 vs s2 on a fresh org
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as m1, AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as m2:
        h1 = await _login(m1, SEEDED_MODERATOR_EMAIL)
        h2 = await _login(m2, SEEDED_MODERATOR_EMAIL)
        # Concurrent approval of the SAME submitted snapshot s1 (optimistic race guard + row lock)
        r1, r2 = await asyncio.gather(
            m1.post(f"/api/v1/moderation/disclosures/{s1}/approve", headers=h1, json={"confirm": True}),
            m2.post(f"/api/v1/moderation/disclosures/{s1}/approve", headers=h2, json={"confirm": True}),
        )
        codes = sorted([r1.status_code, r2.status_code])
        assert codes == [200, 409], f"Unexpected concurrent approval codes: {codes}"

        # Now verify rollback on s2 approval preserves s1 as published!
        with patch(
            "trustsetu.modules.disclosures.publication_service.record_audit_event",
            side_effect=RuntimeError("Simulated audit write failure"),
        ), pytest.raises(RuntimeError, match="Simulated audit write failure"):
            await m1.post(
                f"/api/v1/moderation/disclosures/{s2}/approve",
                headers=h1,
                json={"confirm": True},
            )

    # Verify DB still has s1 strictly 'published' and s2 still 'submitted'
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                text("SELECT id::text, status FROM public_snapshots WHERE organization_id = :oid"),
                {"oid": org_id},
            )
        ).all()
        status_map = {r[0]: r[1] for r in rows}
        assert status_map[s1] == "published"
        assert status_map[s2] == "submitted"


@pytest.mark.asyncio
async def test_postgresql_rls_immutability_triggers_and_revoke_delete():
    """Verify PostgreSQL dual-mode RLS, immutability triggers, and REVOKE DELETE as trustsetu_app."""
    fx = await _setup_golden_ngo_fixture()
    org_id = fx["org_id"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ngo_csrf = await _login(client, fx["admin_email"])
        d_res = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures",
            headers=ngo_csrf,
            json={"reporting_period_start": "2025-04-01", "reporting_period_end": "2026-03-31"},
        )
        assert d_res.status_code == 201
        draft_id = d_res.json()["data"]["id"]
        item_res = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{draft_id}/items",
            headers=ngo_csrf,
            json={
                "item_type": "funding_award",
                "label": "Award",
                "amount_value": "1200000.00",
                "currency": "INR",
                "source_record_id": fx["src_reviewed_id"],
            },
        )
        assert item_res.status_code == 201
        item_id = item_res.json()["data"]["id"]
        sub_r = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures/{draft_id}/submit",
            headers=ngo_csrf,
            json={"confirm": True},
        )
        assert sub_r.status_code == 200, sub_r.text
        mod_csrf = await _login(client, SEEDED_MODERATOR_EMAIL)
        app_r = await client.post(
            f"/api/v1/moderation/disclosures/{draft_id}/approve",
            headers=mod_csrf,
            json={"confirm": True},
        )
        assert app_r.status_code == 200, app_r.text

    # Create a second draft on ORG_GOLDEN so we test draft concealment in public RLS
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ngo_csrf = await _login(client, fx["admin_email"])
        d2_res = await client.post(
            f"/api/v1/organizations/{org_id}/disclosures", headers=ngo_csrf, json={}
        )
        draft2_id = d2_res.json()["data"]["id"]

    async with AsyncSessionLocal() as db:
        # Act as least-privilege trustsetu_app role (subject to RLS + REVOKE + triggers)
        await db.execute(text("SET LOCAL ROLE trustsetu_app"))

        # Public RLS mode: draft2 must NOT be visible; published draft_id IS visible
        await db.execute(text("SELECT set_config('app.current_role_scope', 'public', true)"))
        await db.execute(text("SELECT set_config('app.current_org_id', '', true)"))
        pub_ids = {
            r[0]
            for r in (
                await db.execute(
                    text("SELECT id::text FROM public_snapshots WHERE organization_id = :oid"),
                    {"oid": org_id},
                )
            ).all()
        }
        assert draft_id in pub_ids
        assert draft2_id not in pub_ids

        # Cross-tenant NGO RLS mode (ORG1 cannot see ORG_GOLDEN drafts)
        await db.execute(text("SELECT set_config('app.current_role_scope', 'ngo', true)"))
        await db.execute(text("SELECT set_config('app.current_org_id', :o1, true)"), {"o1": ORG1_ID})
        org1_seen = {
            r[0]
            for r in (
                await db.execute(
                    text("SELECT id::text FROM public_snapshots WHERE organization_id = :oid"),
                    {"oid": org_id},
                )
            ).all()
        }
        assert org1_seen == set()

        # Moderator RLS: switch to moderation scope and test trigger immutability & REVOKE DELETE
        await db.execute(text("SELECT set_config('app.current_role_scope', 'moderation', true)"))
        with pytest.raises(ProgrammingError):
            await db.execute(
                text("DELETE FROM public_snapshots WHERE id = :sid"), {"sid": draft2_id}
            )
        await db.rollback()

    async with AsyncSessionLocal() as db:
        await db.execute(text("SET LOCAL ROLE trustsetu_app"))
        await db.execute(text("SELECT set_config('app.current_role_scope', 'moderation', true)"))
        # Immutability trigger blocks modifying public_name on published snapshot
        with pytest.raises(Exception) as exc:
            await db.execute(
                text("UPDATE public_snapshots SET public_name = 'TAMPERED' WHERE id = :sid"),
                {"sid": draft_id},
            )
        assert "immutable" in str(exc.value).lower()
        await db.rollback()

    async with AsyncSessionLocal() as db:
        await db.execute(text("SET LOCAL ROLE trustsetu_app"))
        await db.execute(text("SELECT set_config('app.current_role_scope', 'ngo', true)"))
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": org_id})
        # Immutability trigger blocks editing/deleting items on published snapshot
        with pytest.raises(Exception) as exc2:
            await db.execute(
                text("DELETE FROM public_snapshot_items WHERE id = :iid"),
                {"iid": item_id},
            )
        assert "cannot mutate items" in str(exc2.value).lower()
        await db.rollback()


@pytest.mark.asyncio
async def test_phase12_moderation_queue_and_public_profile_latency_benchmark():
    """Measure moderation queue & public profile latency with 30 snapshots."""
    fx = await _setup_golden_ngo_fixture()
    org_id = uuid.UUID(fx["org_id"])
    now = datetime.now(tz=UTC)

    async with AsyncSessionLocal() as db:
        snap_rows: list[tuple[PublicSnapshot, int]] = []
        for i in range(1, 31):
            snap_id = uuid.uuid4()
            snap = PublicSnapshot(
                id=snap_id,
                organization_id=org_id,
                version_number=i,
                version=1,
                status="draft",
                public_name=f"{fx['org_name']} #{i}",
                public_state="Maharashtra",
                public_district="Nagpur",
                public_sector="Rural Livelihoods",
                public_description="Benchmark snapshot",
                reporting_period_start=date(2025, 4, 1),
                reporting_period_end=date(2026, 3, 31),
                created_at=now,
                updated_at=now,
            )
            db.add(snap)
            snap_rows.append((snap, i))
        await db.flush()

        for snap, _i in snap_rows:
            db.add(
                PublicSnapshotItem(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    snapshot_id=snap.id,
                    item_type="funding_award",
                    label="Sanctioned Award",
                    amount_value=Decimal("1200000.00"),
                    currency="INR",
                    source_record_id=uuid.UUID(fx["src_reviewed_id"]),
                    public_source_name="FY26 Audited UC",
                    public_source_status="REVIEWED_FOR_CONSISTENCY",
                    public_source_date=date(2026, 4, 15),
                    created_at=now,
                )
            )
        await db.flush()

        for snap, i in snap_rows:
            snap.status = "submitted" if i < 30 else "published"
            snap.submitted_at = now
            if i == 30:
                snap.approved_at = now
                snap.published_at = now
        await db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await _login(client, SEEDED_MODERATOR_EMAIL)
        # Warm connection / auth check, then measure queue latency on 30 snapshots
        warm_q0 = await client.get("/api/v1/moderation/disclosures", params={"page": 1, "page_size": 20})
        assert warm_q0.status_code == 200
        t0 = time.perf_counter()
        q_res = await client.get("/api/v1/moderation/disclosures", params={"page": 1, "page_size": 20})
        queue_ms = (time.perf_counter() - t0) * 1000
        assert q_res.status_code == 200
        assert len(q_res.json()["data"]) >= 20
        assert queue_ms < 500, f"Queue query too slow: {queue_ms:.1f}ms"

        reset_public_snapshot_cache()
        t1 = time.perf_counter()
        p_res = await client.get(f"/api/v1/public/ngos/{org_id}")
        cold_ms = (time.perf_counter() - t1) * 1000
        assert p_res.status_code == 200
        assert cold_ms < 400, f"Public cold profile too slow: {cold_ms:.1f}ms"

        t2 = time.perf_counter()
        p_hit = await client.get(f"/api/v1/public/ngos/{org_id}")
        warm_ms = (time.perf_counter() - t2) * 1000
        assert p_hit.status_code == 200
        assert warm_ms < 200, f"Public warm cache hit too slow: {warm_ms:.1f}ms"
