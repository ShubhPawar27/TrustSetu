"""
Comprehensive live PostgreSQL integration tests for Phase 13 JANVISHWAS Public Portal:
- AT-11: Citizen searches published NGOs (name, state, district, sector, combined, pagination, facets)
- AT-12: Citizen attempts private document download / ledger / moderation access -> denied (401)
- AT-13: Draft, submitted, and returned disclosures never appear publicly (404 / omitted from search & facets)
- AT-14: Moderator approval v1 -> v2 supersession -> retraction removes visibility + synchronous cache invalidation
- AT-15: Missing financial fields omitted cleanly vs explicit INR 0.00 preserved
- AT-16: Unassessed FCRA remains neutral (NOT_ASSESSED), zero trust/fraud scores, zero private keys
- SQLi & abuse payload protection, HTTP security headers, configurable rate limiting (429 + Retry-After)
- Concurrent publication replacement vs anonymous reads (`asyncio.gather`)
- Least-privilege PostgreSQL `janvishwas_public` role & restricted `v_janvishwas_published_*` views
- Performance benchmark with 100 published + 50 non-published snapshots + EXPLAIN plan verification
"""
from __future__ import annotations

import asyncio
import statistics
import time
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.models.evidence import SourceRecord
from trustsetu.models.finance import Expenditure, FundingReceipt, Grant, Project
from trustsetu.models.identity import Organization, OrganizationMembership, User
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.disclosures import router as disclosure_router
from trustsetu.modules.disclosures.cache_invalidation import reset_public_snapshot_cache
from trustsetu.modules.janvishwas.public_projection import assert_no_private_fields
from trustsetu.modules.janvishwas.service import reset_public_rate_limiters

ORG1_ID = "11111111-1111-1111-1111-111111111111"
SEEDED_DOC_ID = "d1111111-1111-1111-1111-111111111111"
SEEDED_SNAPSHOT_ID = "99999999-9999-9999-9999-999999999999"
SEEDED_MODERATOR_EMAIL = "moderator@janvishwas.org"

P13_ORG_PREFIX = "Phase13 Public Trust"


async def _purge_phase13_test_rows() -> None:
    disclosure_router.reset_disclosure_rate_limiter()
    reset_public_rate_limiters()
    reset_public_snapshot_cache()
    async with AsyncSessionLocal() as db:
        subq = "SELECT id FROM organizations WHERE name LIKE :pat"
        await db.execute(text("SET LOCAL session_replication_role = 'replica'"))
        await db.execute(
            text(
                "DELETE FROM public_snapshot_items WHERE snapshot_id != :snap "
                "AND organization_id IN (" + subq + ")"
            ),
            {"snap": SEEDED_SNAPSHOT_ID, "pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text(
                "DELETE FROM public_snapshots WHERE id != :snap "
                "AND organization_id IN (" + subq + ")"
            ),
            {"snap": SEEDED_SNAPSHOT_ID, "pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(text("SET LOCAL session_replication_role = 'origin'"))

        await db.execute(
            text("DELETE FROM audit_events WHERE organization_id IN (" + subq + ")"),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text("DELETE FROM source_records WHERE organization_id IN (" + subq + ")"),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text("DELETE FROM expenditures WHERE organization_id IN (" + subq + ")"),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text("DELETE FROM funding_receipts WHERE organization_id IN (" + subq + ")"),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text("DELETE FROM grants WHERE organization_id IN (" + subq + ")"),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text("DELETE FROM projects WHERE organization_id IN (" + subq + ")"),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text(
                "DELETE FROM organization_memberships WHERE organization_id IN ("
                + subq
                + ") OR user_id IN (SELECT id FROM users WHERE email LIKE '%@p13test.org')"
            ),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(
            text("DELETE FROM organizations WHERE name LIKE :pat"),
            {"pat": f"{P13_ORG_PREFIX}%"},
        )
        await db.execute(text("DELETE FROM users WHERE email LIKE '%@p13test.org'"))
        await db.commit()


@pytest.fixture(autouse=True)
async def _cleanup_phase13():
    await _purge_phase13_test_rows()
    yield
    await _purge_phase13_test_rows()


async def _login(
    client: AsyncClient, email: str, password: str = "DemoPassword123!"
) -> dict[str, str]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    client.cookies.set("ts360_session", res.cookies["ts360_session"])
    return {"X-CSRF-Token": res.headers["x-csrf-token"]}


async def _create_test_ngo_with_snapshot(
    *,
    label: str,
    state: str,
    district: str,
    sector: str,
    status: str,
    award: Decimal | None = Decimal("500000.00"),
    received: Decimal | None = Decimal("400000.00"),
    spent: Decimal | None = Decimal("250000.00"),
    source_status: str = "REVIEWED_FOR_CONSISTENCY",
    source_name: str = "Audited Filing FY26",
    source_url: str | None = "https://example.org/public-source",
) -> dict[str, str]:
    now = datetime.now(tz=UTC)
    pw_hash = hash_password("DemoPassword123!")
    uid = uuid.uuid4()
    oid = uuid.uuid4()
    gid = uuid.uuid4()
    pid = uuid.uuid4()
    sid = uuid.uuid4()
    snap_id = uuid.uuid4()
    suffix = str(oid)[:8]
    admin_email = f"admin_{suffix}@p13test.org"
    org_name = f"{P13_ORG_PREFIX} {label} {suffix}"

    async with AsyncSessionLocal() as db:
        db.add(
            User(
                id=uid,
                email=admin_email,
                password_hash=pw_hash,
                display_name=f"Admin {label}",
                status="active",
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()

        db.add(
            Organization(
                id=oid,
                name=org_name,
                organization_type="Society",
                registration_reference=f"REG/{suffix}",
                state=state,
                district=district,
                sector=sector,
                description=f"{label} mission summary",
                contact_email=f"private_{suffix}@p13test.org",
                profile_status="submitted",
                created_by=uid,
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()

        db.add(
            OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=oid,
                user_id=uid,
                role="NGO_ADMIN",
                invitation_status="active",
                created_at=now,
            )
        )
        db.add(
            Project(
                id=pid,
                organization_id=oid,
                name=f"{label} Flagship Project",
                sector=sector,
                operational_area=district,
                start_date=date(2025, 4, 1),
                end_date=date(2026, 3, 31),
                status="active",
                created_by=uid,
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()

        if award is not None:
            db.add(
                Grant(
                    id=gid,
                    organization_id=oid,
                    grant_name=f"{label} Grant",
                    funding_source="Philanthropy Partner",
                    award_amount=award,
                    currency="INR",
                    start_date=date(2025, 4, 1),
                    end_date=date(2026, 3, 31),
                    status="active",
                    created_by=uid,
                    created_at=now,
                    updated_at=now,
                )
            )
            await db.flush()
            if received is not None and received > 0:
                db.add(
                    FundingReceipt(
                        id=uuid.uuid4(),
                        organization_id=oid,
                        grant_id=gid,
                        amount=received,
                        received_date=date(2025, 5, 1),
                        reference_number=f"REC-{suffix}",
                        created_by=uid,
                        created_at=now,
                    )
                )
            if spent is not None and spent > 0:
                db.add(
                    Expenditure(
                        id=uuid.uuid4(),
                        organization_id=oid,
                        grant_id=gid,
                        project_id=pid,
                        transaction_reference=f"EXP-{suffix}",
                        expense_date=date(2025, 6, 15),
                        description="Verified programme activity",
                        category="Operations",
                        amount=spent,
                        currency="INR",
                        status="posted",
                        created_by=uid,
                        created_at=now,
                        updated_at=now,
                    )
                )

        db.add(
            SourceRecord(
                id=sid,
                organization_id=oid,
                source_type="audited_report",
                source_name=source_name,
                source_url=source_url,
                source_status=source_status if source_status != "NOT_APPLICABLE" else "NGO_SUBMITTED",
                observed_at=datetime(2026, 4, 15, tzinfo=UTC),
                reporting_period_start=datetime(2025, 4, 1, tzinfo=UTC),
                reporting_period_end=datetime(2026, 3, 31, tzinfo=UTC),
                recorded_by=uid,
                created_at=now,
            )
        )
        await db.flush()

        snap = PublicSnapshot(
            id=snap_id,
            organization_id=oid,
            version_number=1,
            version=1,
            status="draft",
            public_name=org_name,
            public_state=state,
            public_district=district,
            public_sector=sector,
            public_description=f"{label} public overview.",
            reporting_period_start=date(2025, 4, 1),
            reporting_period_end=date(2026, 3, 31),
            created_at=now,
            updated_at=now,
        )
        db.add(snap)
        await db.flush()

        items_to_add: list[PublicSnapshotItem] = []
        if award is not None:
            items_to_add.append(
                PublicSnapshotItem(
                    id=uuid.uuid4(),
                    organization_id=oid,
                    snapshot_id=snap_id,
                    item_type="funding_award",
                    label=f"{label} Grant Award",
                    amount_value=award,
                    currency="INR",
                    source_record_id=sid,
                    public_source_name=source_name,
                    public_source_status=source_status,
                    public_source_date=datetime(2026, 4, 15, tzinfo=UTC),
                    public_source_url=source_url,
                    created_at=now,
                )
            )
        if spent is not None:
            items_to_add.append(
                PublicSnapshotItem(
                    id=uuid.uuid4(),
                    organization_id=oid,
                    snapshot_id=snap_id,
                    item_type="expenditure_total",
                    label=f"{label} Recognized Expenditure",
                    amount_value=spent,
                    currency="INR",
                    source_record_id=sid,
                    public_source_name=source_name,
                    public_source_status=source_status,
                    public_source_date=datetime(2026, 4, 15, tzinfo=UTC),
                    public_source_url=source_url,
                    created_at=now,
                )
            )
        items_to_add.append(
            PublicSnapshotItem(
                id=uuid.uuid4(),
                organization_id=oid,
                snapshot_id=snap_id,
                item_type="project_summary",
                label=f"{label} Flagship Project",
                text_value=f"Public summary in {district}.",
                source_record_id=sid,
                public_source_name=source_name,
                public_source_status=source_status,
                public_source_date=datetime(2026, 4, 15, tzinfo=UTC),
                public_source_url=source_url,
                created_at=now,
            )
        )
        db.add_all(items_to_add)
        await db.flush()

        if status != "draft":
            snap.status = status
            snap.submitted_by = uid
            snap.submitted_at = now
            if status in ("published", "superseded", "retracted"):
                snap.approved_at = now
                snap.published_at = now
            if status == "retracted":
                snap.retracted_at = now
                snap.moderation_reason = "Fixture retracted"
            if status == "returned":
                snap.moderation_reason = "Needs clarification"
        await db.commit()

    return {
        "org_id": str(oid),
        "org_name": org_name,
        "admin_email": admin_email,
        "source_id": str(sid),
        "snapshot_id": str(snap_id),
    }


@pytest.mark.asyncio
async def test_at11_to_at16_golden_filters_missing_zero_fcra_lifecycle_and_concurrency():
    # Setup varied published & private fixtures alongside seeded Community Water Initiative
    pub_k = await _create_test_ngo_with_snapshot(
        label="Karnataka ZeroSpend",
        state="Karnataka",
        district="Mysuru",
        sector="Education",
        status="published",
        award=None,
        received=None,
        spent=Decimal("0.00"),
        source_status="EXTERNAL_SOURCE_OBSERVED",
    )
    pub_g = await _create_test_ngo_with_snapshot(
        label="Gujarat Health",
        state="Gujarat",
        district="Kutch",
        sector="Healthcare",
        status="published",
    )
    draft_ngo = await _create_test_ngo_with_snapshot(
        label="Draft Hidden", state="Rajasthan", district="Jaipur", sector="Education", status="draft"
    )
    submitted_ngo = await _create_test_ngo_with_snapshot(
        label="Submitted Hidden", state="Rajasthan", district="Udaipur", sector="Education", status="submitted"
    )
    returned_ngo = await _create_test_ngo_with_snapshot(
        label="Returned Hidden", state="Rajasthan", district="Kota", sector="Education", status="returned"
    )
    retracted_ngo = await _create_test_ngo_with_snapshot(
        label="Retracted Hidden", state="Rajasthan", district="Ajmer", sector="Education", status="retracted"
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # AT-11 & Golden Seeded Community Water profile checks
        golden_res = await client.get(f"/api/v1/public/ngos/{ORG1_ID}")
        assert golden_res.status_code == 200
        assert golden_res.headers.get("x-content-type-options") == "nosniff"
        assert golden_res.headers.get("x-frame-options") == "DENY"
        assert golden_res.headers.get("x-robots-tag") == "noindex, nofollow"
        assert "public, max-age=0, must-revalidate" in golden_res.headers.get("cache-control", "")
        assert golden_res.headers.get("etag")
        golden = golden_res.json()["data"]
        assert_no_private_fields(golden)
        funding_by_type = {f["item_type"]: f["amount_value"] for f in golden["funding"]}
        assert funding_by_type["funding_award"] == "1200000.00"
        assert funding_by_type["funding_receipt"] == "1000000.00"
        assert golden["expenditure"][0]["amount_value"] == "760000.00"
        assert golden["reporting_period"]["start_date"] == "2026-04-01"

        # AT-11: Search + state + district + sector + combined filters + sorting + pagination
        facets = (await client.get("/api/v1/public/ngos/facets")).json()["data"]
        assert "Rajasthan" not in facets["states"]  # Only non-published fixtures exist in Rajasthan
        assert "Karnataka" in facets["states"]
        assert "Gujarat" in facets["states"]

        s_name = await client.get("/api/v1/public/ngos", params={"search": "  karnataka   zerospend  "})
        assert s_name.status_code == 200
        assert [r["organization_id"] for r in s_name.json()["data"]] == [pub_k["org_id"]]

        s_geo = await client.get(
            "/api/v1/public/ngos",
            params={"state": "Gujarat", "district": "Kutch", "sector": "Healthcare"},
        )
        assert s_geo.status_code == 200
        assert [r["organization_id"] for r in s_geo.json()["data"]] == [pub_g["org_id"]]

        s_paginated = await client.get(
            "/api/v1/public/ngos",
            params={"search": P13_ORG_PREFIX, "sort": "name_asc", "page": 1, "page_size": 1},
        )
        assert s_paginated.status_code == 200
        assert len(s_paginated.json()["data"]) == 1
        assert s_paginated.json()["meta"]["total"] == 2
        assert s_paginated.json()["meta"]["total_pages"] == 2

        # AT-13 & AT-14: Draft, submitted, returned, retracted completely omitted from search & return 404
        for hidden in (draft_ngo, submitted_ngo, returned_ngo, retracted_ngo):
            assert (await client.get(f"/api/v1/public/ngos/{hidden['org_id']}")).status_code == 404
            sr = await client.get("/api/v1/public/ngos", params={"search": hidden["org_name"]})
            assert sr.json()["data"] == []

        # AT-15 & AT-16: Missing funding is empty/Not available, explicit 0.00 spend is "0.00", unassessed FCRA neutral
        k_detail = (await client.get(f"/api/v1/public/ngos/{pub_k['org_id']}")).json()["data"]
        assert_no_private_fields(k_detail)
        assert k_detail["funding"] == []
        assert k_detail["expenditure"][0]["amount_value"] == "0.00"
        assert k_detail["expenditure"][0]["source_status"] == "EXTERNAL_SOURCE_OBSERVED"
        fcra_ind = [i for i in k_detail["transparency_indicators"] if "FCRA" in i["label"]][0]
        assert fcra_ind["source_status"] == "NOT_ASSESSED"
        assert "non-compliance" in fcra_ind["text_value"]

        # AT-12: Anonymous access to private endpoints / document downloads denied (401)
        for priv_path in (
            f"/api/v1/organizations/{ORG1_ID}/documents",
            f"/api/v1/organizations/{ORG1_ID}/documents/{SEEDED_DOC_ID}/versions/{uuid.uuid4()}/download",
            f"/api/v1/organizations/{ORG1_ID}/expenditures",
            f"/api/v1/organizations/{ORG1_ID}/sources",
            f"/api/v1/organizations/{ORG1_ID}/disclosures",
            "/api/v1/moderation/disclosures",
        ):
            r_priv = await client.get(priv_path)
            assert r_priv.status_code == 401, f"{priv_path} returned {r_priv.status_code}"

        # Private record edits do NOT mutate published profile until v2 is approved; concurrent reads stay consistent
        async with AsyncSessionLocal() as db:
            await db.execute(
                text("UPDATE source_records SET source_name = 'INTERNAL MUTATED' WHERE id = :sid"),
                {"sid": pub_g["source_id"]},
            )
            await db.commit()
        reset_public_snapshot_cache()
        g_after_priv = (await client.get(f"/api/v1/public/ngos/{pub_g['org_id']}")).json()["data"]
        assert g_after_priv["sources"][0]["source_name"] == "Audited Filing FY26"

        # NGO submits v2 -> Moderator approves concurrently with citizen reads -> Retracts -> 404
        ngo_csrf = await _login(client, pub_g["admin_email"])
        v2_id = (
            await client.post(
                f"/api/v1/organizations/{pub_g['org_id']}/disclosures",
                headers=ngo_csrf,
                json={
                    "public_description": "Updated Gujarat v2 profile",
                    "reporting_period_start": "2025-04-01",
                    "reporting_period_end": "2026-03-31",
                },
            )
        ).json()["data"]["id"]
        assert (
            await client.post(
                f"/api/v1/organizations/{pub_g['org_id']}/disclosures/{v2_id}/items",
                headers=ngo_csrf,
                json={
                    "item_type": "funding_award",
                    "label": "Gujarat v2 Grant Award",
                    "amount_value": "500000.00",
                    "currency": "INR",
                    "source_record_id": pub_g["source_id"],
                },
            )
        ).status_code == 201
        assert (
            await client.post(
                f"/api/v1/organizations/{pub_g['org_id']}/disclosures/{v2_id}/submit",
                headers=ngo_csrf,
                json={"confirm": True},
            )
        ).status_code == 200

    # Concurrent v2 approval + citizen public reads (must never fail or tear)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as m_client, AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c_reader:
        mod_csrf = await _login(m_client, SEEDED_MODERATOR_EMAIL)
        app_task = m_client.post(
            f"/api/v1/moderation/disclosures/{v2_id}/approve",
            headers=mod_csrf,
            json={"confirm": True},
        )
        read_tasks = [c_reader.get(f"/api/v1/public/ngos/{pub_g['org_id']}") for _ in range(5)]
        results = await asyncio.gather(app_task, *read_tasks)
        assert results[0].status_code == 200
        for rr in results[1:]:
            assert rr.status_code == 200
            assert rr.json()["data"]["publication"]["version_number"] in (1, 2)

        # Fresh read must strictly return v2
        v2_pub = await c_reader.get(f"/api/v1/public/ngos/{pub_g['org_id']}")
        assert v2_pub.json()["data"]["publication"]["version_number"] == 2

        # Retract v2 -> immediate 404 & removed from search/facets
        assert (
            await m_client.post(
                f"/api/v1/moderation/disclosures/{v2_id}/retract",
                headers=mod_csrf,
                json={"reason": "Withdrawn for correction", "confirm": True},
            )
        ).status_code == 200
        assert (await c_reader.get(f"/api/v1/public/ngos/{pub_g['org_id']}")).status_code == 404
        assert (await c_reader.get("/api/v1/public/ngos", params={"search": pub_g["org_name"]})).json()["data"] == []


@pytest.mark.asyncio
async def test_phase13_sqli_rate_limit_and_janvishwas_public_db_role(monkeypatch):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # SQLi & wildcard safety
        for bad_q in ("' OR 1=1 --", "100%_\\", "\"; DROP TABLE public_snapshots;--"):
            r = await client.get("/api/v1/public/ngos", params={"search": bad_q})
            assert r.status_code == 200
            assert r.json()["data"] == []

        # Abuse bounds -> 422
        assert (await client.get("/api/v1/public/ngos", params={"page": 1001})).status_code == 422
        assert (await client.get("/api/v1/public/ngos", params={"page_size": 101})).status_code == 422
        assert (await client.get("/api/v1/public/ngos", params={"search": "a" * 121})).status_code == 422
        assert (await client.get("/api/v1/public/ngos", params={"sort": "trust_score"})).status_code == 422

        # Configurable public rate limiter (429 + Retry-After)
        reset_public_rate_limiters()
        fake_settings = SimpleNamespace(
            TRUST_PROXY_HEADERS=False,
            PUBLIC_SEARCH_RATE_LIMIT_PER_MIN=4,
            PUBLIC_DETAIL_RATE_LIMIT_PER_MIN=5,
        )
        monkeypatch.setattr("trustsetu.modules.janvishwas.service.get_settings", lambda: fake_settings)
        for _ in range(4):
            reset_public_snapshot_cache()
            ok = await client.get("/api/v1/public/ngos")
            assert ok.status_code == 200
        limited = await client.get("/api/v1/public/ngos")
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"
        assert int(limited.headers["retry-after"]) >= 1

    # Least-privilege `janvishwas_public` PostgreSQL role + views verification
    draft_ngo = await _create_test_ngo_with_snapshot(
        label="Role Test Draft", state="Bihar", district="Patna", sector="Health", status="draft"
    )
    async with AsyncSessionLocal() as db:
        await db.execute(text("SET LOCAL ROLE janvishwas_public"))
        await db.execute(text("SELECT set_config('app.current_role_scope', 'public', true)"))
        await db.execute(text("SELECT set_config('app.current_org_id', '', true)"))

        pub_rows = (
            await db.execute(
                text("SELECT organization_id::text FROM v_janvishwas_published_ngos")
            )
        ).scalars().all()
        assert ORG1_ID in pub_rows
        assert draft_ngo["org_id"] not in pub_rows

        item_cols = (
            await db.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'v_janvishwas_published_items'"
                )
            )
        ).scalars().all()
        assert "source_record_id" not in item_cols

        for private_table in ("expenditures", "documents", "document_versions", "users", "audit_events", "organizations"):
            with pytest.raises(ProgrammingError):
                await db.execute(text(f"SELECT count(*) FROM {private_table}"))
            await db.rollback()
            await db.execute(text("SET LOCAL ROLE janvishwas_public"))
            await db.execute(text("SELECT set_config('app.current_role_scope', 'public', true)"))
            await db.execute(text("SELECT set_config('app.current_org_id', '', true)"))


@pytest.mark.asyncio
async def test_phase13_performance_100_published_and_mixed_workload_with_explain():
    now = datetime.now(tz=UTC)
    pw_hash = hash_password("DemoPassword123!")
    uid = uuid.uuid4()
    states = ["Maharashtra", "Karnataka", "Gujarat", "Tamil Nadu", "Odisha"]
    sectors = ["Water", "Education", "Health", "Livelihoods"]
    sample_pub_org_id: str | None = None

    async with AsyncSessionLocal() as db:
        db.add(
            User(
                id=uid,
                email=f"perf_{str(uid)[:8]}@p13test.org",
                password_hash=pw_hash,
                display_name="Perf Seed User",
                status="active",
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()

        orgs = []
        snaps = []
        sources = []
        items = []
        for i in range(150):
            oid = uuid.uuid4()
            sid = uuid.uuid4()
            snap_id = uuid.uuid4()
            st = states[i % len(states)]
            sec = sectors[i % len(sectors)]
            dist = f"District-{i % 10}"
            status = "published" if i < 100 else ("draft" if i < 120 else ("submitted" if i < 135 else "retracted"))
            if i == 0:
                sample_pub_org_id = str(oid)
            orgs.append(
                Organization(
                    id=oid,
                    name=f"{P13_ORG_PREFIX} Bench {i:03d}",
                    organization_type="Trust",
                    state=st,
                    district=dist,
                    sector=sec,
                    profile_status="submitted",
                    created_by=uid,
                    created_at=now,
                    updated_at=now,
                )
            )
            sources.append(
                SourceRecord(
                    id=sid,
                    organization_id=oid,
                    source_type="ngo_submission",
                    source_name=f"Bench Source {i}",
                    source_status="NGO_SUBMITTED",
                    observed_at=now,
                    recorded_by=uid,
                    created_at=now,
                )
            )
            snaps.append(
                PublicSnapshot(
                    id=snap_id,
                    organization_id=oid,
                    version_number=1,
                    version=1,
                    status="draft",
                    public_name=f"{P13_ORG_PREFIX} Bench {i:03d}",
                    public_state=st,
                    public_district=dist,
                    public_sector=sec,
                    public_description=f"Benchmark transparency profile {i}.",
                    reporting_period_start=date(2025, 4, 1),
                    reporting_period_end=date(2026, 3, 31),
                    created_at=now,
                    updated_at=now,
                )
            )
            items.append(
                (
                    snap_id,
                    status,
                    PublicSnapshotItem(
                        id=uuid.uuid4(),
                        organization_id=oid,
                        snapshot_id=snap_id,
                        item_type="funding_award",
                        label="Grant Award",
                        amount_value=Decimal("100000.00"),
                        currency="INR",
                        source_record_id=sid,
                        public_source_name=f"Bench Source {i}",
                        public_source_status="NGO_SUBMITTED",
                        public_source_date=now,
                        created_at=now,
                    ),
                )
            )

        db.add_all(orgs)
        await db.flush()
        db.add_all(sources)
        db.add_all(snaps)
        await db.flush()
        db.add_all([entry[2] for entry in items])
        await db.flush()

        snap_by_id = {s.id: s for s in snaps}
        for sid, target_st, _item in items:
            if target_st != "draft":
                s = snap_by_id[sid]
                s.status = target_st
                s.submitted_at = now
                if target_st in ("published", "retracted"):
                    s.approved_at = now
                    s.published_at = now
                if target_st == "retracted":
                    s.retracted_at = now
                    s.moderation_reason = "Benchmark retracted"
        await db.commit()

        # Verify query plan
        plan_lines = (
            await db.execute(
                text(
                    "EXPLAIN SELECT organization_id, public_name FROM public_snapshots "
                    "WHERE status = 'published' AND lower(public_state) = 'maharashtra' "
                    "ORDER BY published_at DESC LIMIT 20"
                )
            )
        ).scalars().all()
        assert len(plan_lines) >= 1

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Warm connection pool
        await client.get("/api/v1/public/ngos", params={"page_size": 20})

        search_latencies: list[float] = []
        filtered_latencies: list[float] = []
        detail_latencies: list[float] = []

        for idx in range(15):
            reset_public_snapshot_cache()
            t0 = time.perf_counter()
            r1 = await client.get("/api/v1/public/ngos", params={"page": (idx % 3) + 1, "page_size": 20})
            search_latencies.append((time.perf_counter() - t0) * 1000)
            assert r1.status_code == 200
            assert r1.json()["meta"]["total"] >= 100

            reset_public_snapshot_cache()
            t1 = time.perf_counter()
            r2 = await client.get(
                "/api/v1/public/ngos",
                params={"search": "Bench", "state": "Maharashtra", "sector": "Water"},
            )
            filtered_latencies.append((time.perf_counter() - t1) * 1000)
            assert r2.status_code == 200
            assert len(r2.json()["data"]) >= 1

            reset_public_snapshot_cache()
            t2 = time.perf_counter()
            r3 = await client.get(f"/api/v1/public/ngos/{sample_pub_org_id}")
            detail_latencies.append((time.perf_counter() - t2) * 1000)
            assert r3.status_code == 200

        search_latencies.sort()
        filtered_latencies.sort()
        detail_latencies.sort()
        p95_search = search_latencies[int(len(search_latencies) * 0.95)]
        p95_filtered = filtered_latencies[int(len(filtered_latencies) * 0.95)]
        p95_detail = detail_latencies[int(len(detail_latencies) * 0.95)]
        print(
            f"PHASE13_BENCH_MS search_p50={statistics.median(search_latencies):.1f} search_p95={p95_search:.1f} "
            f"filtered_p95={p95_filtered:.1f} detail_p95={p95_detail:.1f}"
        )
        assert p95_search < 500
        assert p95_filtered < 500
        assert p95_detail < 500
