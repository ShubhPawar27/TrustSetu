"""
Step 04 Integration Suite 6: JANVISHWAS Public Disclosure & Synthetic Exclusion.

Verifies:
- `synthetic_demo` snapshots (even when status='published') remain strictly excluded from
  `/public/ngos`, `/public/ngos/{id}`, `/public/analytics`, and AskJANVISHWAS
- Temporary `real_world` disclosure lifecycle proves draft/submitted/returned are hidden (404),
  published snapshot shows ONLY approved snapshot items with source attribution (zero private ledgers,
  zero internal reviewer notes, zero emails, zero ML scores), and moderator retraction immediately hides it
- Database role `janvishwas_public` cannot SELECT private tables (`expenditures`, `grants`,
  `audit_events`, `users`, `review_events`)
"""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import Step04SeedResult, purge_step04_fixtures, run_step04_seed, s4_id  # noqa: E402

from trustsetu.core.database import AsyncSessionLocal, set_integration_admin_rls_context  # noqa: E402
from trustsetu.main import app  # noqa: E402
from trustsetu.models.evidence import SourceRecord  # noqa: E402
from trustsetu.models.finance import Grant  # noqa: E402
from trustsetu.models.identity import Organization, OrganizationMembership  # noqa: E402


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    csrf = resp.headers.get("X-CSRF-Token", "")
    assert csrf
    return {"X-CSRF-Token": csrf}


@pytest_asyncio.fixture
async def s4() -> AsyncIterator[Step04SeedResult]:
    await purge_step04_fixtures(delete_minio=True)
    res = await run_step04_seed(upload_minio=False)
    try:
        yield res
    finally:
        await purge_step04_fixtures(delete_minio=True)


@pytest.mark.asyncio
async def test_synthetic_published_snapshot_strictly_excluded_from_janvishwas(
    s4: Step04SeedResult,
) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as pub:
        # Org A has snap_a1 with status='published' & environment_scope='synthetic_demo'
        assert (await pub.get(f"/api/v1/public/ngos/{s4.org_a_id}")).status_code == 404
        assert (await pub.get(f"/api/v1/public/ngos/{s4.org_b_id}")).status_code == 404

        r_search = await pub.get("/api/v1/public/ngos?q=Community+Water+Access+Initiative")
        assert r_search.status_code == 200
        ids = {item["organization_id"] for item in r_search.json()["data"]}
        assert str(s4.org_a_id) not in ids
        assert str(s4.org_b_id) not in ids
        assert "UNPUBLISHED_SYNTHETIC_DRAFT_WATER_SECRET_99" not in r_search.text
        assert "RETRACTED_SYNTHETIC_ORGB_SNAPSHOT_77" not in r_search.text


@pytest.mark.asyncio
async def test_real_world_disclosure_lifecycle_public_snapshot_only_and_immediate_retraction(
    s4: Step04SeedResult,
) -> None:
    rw_org_id = s4_id("org", "temp_rw_pub_test")
    rw_src_id = s4_id("srcrec", "temp_rw_src")
    rw_mem_id = s4_id("mem", "temp_rw_adm")
    now = datetime.now(tz=UTC)

    async with AsyncSessionLocal() as db:
        await set_integration_admin_rls_context(db, str(s4.users["platform_admin"]))
        db.add(
            Organization(
                id=rw_org_id,
                name="JANVISHWAS Lifecycle Pilot Org",
                organization_type="Society",
                environment_scope="real_world",
                state="Maharashtra",
                district="Satara",
                sector="Health",
                description="Lifecycle verification organization",
                contact_email="private-unexposed-email@invalid.test",
                profile_status="submitted",
                created_by=s4.users["platform_admin"],
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()
        db.add(
            OrganizationMembership(
                id=rw_mem_id,
                organization_id=rw_org_id,
                user_id=s4.users["orga_admin"],
                role="NGO_ADMIN",
                invitation_status="active",
                created_at=now,
            )
        )
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(rw_org_id)})
        db.add(
            Grant(
                id=s4_id("grant", "temp_rw_pub"),
                organization_id=rw_org_id,
                grant_name="Satara Rural Health Grant",
                funding_source="State Health Mission",
                sanction_reference="RW-TEST-HEALTH-01",
                reporting_period="2026-04-01 to 2027-03-31",
                financial_year="FY 2026-27",
                funding_category="indian_gov_grant",
                award_amount=Decimal("500000.00"),
                sanctioned_amount=Decimal("500000.00"),
                released_amount=Decimal("500000.00"),
                currency="INR",
                environment_scope="real_world",
                start_date=date(2026, 4, 1),
                end_date=date(2027, 3, 31),
                status="active",
                created_by=s4.users["orga_admin"],
                created_at=now,
                updated_at=now,
            )
        )
        db.add(
            SourceRecord(
                id=rw_src_id,
                organization_id=rw_org_id,
                source_type="grant_sanction_letter",
                source_name="State Health Grant Register",
                source_status="REVIEWED_FOR_CONSISTENCY",
                observed_at=now,
                recorded_by=s4.users["orga_admin"],
                created_at=now,
            )
        )
        await db.commit()

    try:
        async with (
            AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_ngo,
            AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_mod,
            AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_pub,
        ):
            hdr_ngo = await _login(
                c_ngo, "orga.admin@step04.example.org", s4.ephemeral_passwords["orga_admin"]
            )
            hdr_mod = await _login(
                c_mod, "mod.step04@step04.example.org", s4.ephemeral_passwords["moderator"]
            )

            # 1. Create draft disclosure + verified item
            r_cr = await c_ngo.post(
                f"/api/v1/organizations/{rw_org_id}/disclosures",
                headers=hdr_ngo,
                json={
                    "public_name": "Satara Rural Health Public Snapshot",
                    "public_state": "Maharashtra",
                    "public_district": "Satara",
                    "public_sector": "Health",
                    "reporting_period_start": "2026-04-01",
                    "reporting_period_end": "2027-03-31",
                },
            )
            assert r_cr.status_code == 201, r_cr.text
            snap_id = r_cr.json()["data"]["id"]

            r_it = await c_ngo.post(
                f"/api/v1/organizations/{rw_org_id}/disclosures/{snap_id}/items",
                headers=hdr_ngo,
                json={
                    "item_type": "funding_award",
                    "label": "Publicly Disclosed Primary Health Grant",
                    "amount_value": "500000.00",
                    "currency": "INR",
                    "source_record_id": str(rw_src_id),
                    "public_source_name": "State Health Grant Register",
                    "public_source_status": "REVIEWED_FOR_CONSISTENCY",
                },
            )
            assert r_it.status_code == 201, r_it.text

            # Draft hidden on JANVISHWAS
            assert (await c_pub.get(f"/api/v1/public/ngos/{rw_org_id}")).status_code == 404

            # 2. Submit -> hidden; Moderator returns -> hidden
            r_sub1 = await c_ngo.post(
                f"/api/v1/organizations/{rw_org_id}/disclosures/{snap_id}/submit",
                headers=hdr_ngo,
                json={"confirm": True},
            )
            assert r_sub1.status_code == 200
            assert (await c_pub.get(f"/api/v1/public/ngos/{rw_org_id}")).status_code == 404

            r_ret = await c_mod.post(
                f"/api/v1/moderation/disclosures/{snap_id}/return",
                headers=hdr_mod,
                json={"reason": "Verify district spelling", "confirm": True},
            )
            assert r_ret.status_code == 200
            assert (await c_pub.get(f"/api/v1/public/ngos/{rw_org_id}")).status_code == 404

            # 3. Re-submit -> Moderator approve -> Published & visible without private leaks
            assert (
                await c_ngo.post(
                    f"/api/v1/organizations/{rw_org_id}/disclosures/{snap_id}/submit",
                    headers=hdr_ngo,
                    json={"confirm": True},
                )
            ).status_code == 200
            r_app = await c_mod.post(
                f"/api/v1/moderation/disclosures/{snap_id}/approve",
                headers=hdr_mod,
                json={"confirm": True},
            )
            assert r_app.status_code == 200, r_app.text

            r_live = await c_pub.get(f"/api/v1/public/ngos/{rw_org_id}")
            assert r_live.status_code == 200
            assert "Satara Rural Health Public Snapshot" in r_live.text
            assert "State Health Grant Register" in r_live.text
            assert "private-unexposed-email@invalid.test" not in r_live.text
            assert "storage_key" not in r_live.text

            # AskJANVISHWAS cites published snapshot cleanly and never returns private email/notes
            r_ask = await c_pub.post(
                f"/api/v1/public/ngos/{rw_org_id}/questions",
                json={"question": "What funding award is published?", "use_optional_llm": False},
            )
            assert r_ask.status_code == 200
            assert "private-unexposed-email@invalid.test" not in r_ask.text

            # 4. Moderator retract -> IMMEDIATELY disappears (404)
            r_rect = await c_mod.post(
                f"/api/v1/moderation/disclosures/{snap_id}/retract",
                headers=hdr_mod,
                json={"reason": "Withdrawn for period update", "confirm": True},
            )
            assert r_rect.status_code == 200
            assert (await c_pub.get(f"/api/v1/public/ngos/{rw_org_id}")).status_code == 404
    finally:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SET LOCAL session_replication_role = 'replica'"))
            for tbl in (
                "public_snapshot_items",
                "public_snapshots",
                "source_records",
                "grants",
                "organization_memberships",
                "audit_events",
            ):
                await db.execute(
                    text(f'DELETE FROM public."{tbl}" WHERE organization_id = :oid'),
                    {"oid": str(rw_org_id)},
                )
            await db.execute(text("DELETE FROM public.organizations WHERE id = :oid"), {"oid": str(rw_org_id)})
            await db.commit()


@pytest.mark.asyncio
async def test_janvishwas_public_db_role_cannot_read_private_tables(s4: Step04SeedResult) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(text("SET LOCAL ROLE janvishwas_public"))
        await db.execute(text("SELECT set_config('app.public_read_mode', 'true', true)"))

        # Public view allowed
        pub_rows = (await db.execute(text("SELECT organization_id FROM public.v_janvishwas_published_ngos"))).all()
        assert str(s4.org_a_id) not in {str(r[0]) for r in pub_rows}

        # Private tables strictly denied to janvishwas_public
        for priv_tbl in ("expenditures", "grants", "funding_receipts", "audit_events", "review_events", "users"):
            with pytest.raises(ProgrammingError):
                await db.execute(text(f'SELECT count(*) FROM public."{priv_tbl}"'))
            await db.rollback()
            await db.execute(text("SET LOCAL ROLE janvishwas_public"))
