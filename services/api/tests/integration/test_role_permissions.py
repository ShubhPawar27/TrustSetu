"""
Step 04 Integration Suite 2: Role-Based Access Control, Governance Separation & DB Pool Isolation.

Verifies:
- Disabled user login blocked (401)
- Revoked and expired membership tokens/sessions denied (403/404, BUG-04-01)
- Finance cannot manage org memberships, self-approve disclosures, or access admin/AI-ops
- Platform Admin vs Publication Moderator separation of duties (neither accesses private finance)
- AI/ML data & capability isolation (ProofExtract, ExplainMyAlert, AskJANVISHWAS, /admin/ai-ops)
- PostgreSQL RLS under restricted `trustsetu_app` role across pooled connection reuse and error rollback
"""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import Step04SeedResult, purge_step04_fixtures, run_step04_seed  # noqa: E402

from trustsetu.core.config import get_settings  # noqa: E402
from trustsetu.core.database import AsyncSessionLocal  # noqa: E402
from trustsetu.main import app  # noqa: E402


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.status_code} {resp.text}"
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
async def test_disabled_revoked_and_expired_users_blocked(s4: Step04SeedResult) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
        r_dis = await c.post(
            "/api/v1/auth/login",
            json={
                "email": "disabled.step04@step04.example.org",
                "password": s4.ephemeral_passwords["disabled_user"],
            },
        )
        assert r_dis.status_code == 401
        assert r_dis.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # Revoked member logs in with active user account but has zero org rights
    for user_key, email in (
        ("revoked_member", "revoked.step04@step04.example.org"),
        ("expired_member", "expired.step04@step04.example.org"),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            hdr = await _login(client, email, s4.ephemeral_passwords[user_key])
            me = await client.get("/api/v1/auth/me")
            assert me.status_code == 200
            assert me.json()["data"]["organization_memberships"] == []

            for path in (
                f"/api/v1/organizations/{s4.org_a_id}",
                f"/api/v1/organizations/{s4.org_a_id}/profile-summary",
                f"/api/v1/organizations/{s4.org_a_id}/financial-summary",
                f"/api/v1/organizations/{s4.org_a_id}/grants",
                f"/api/v1/organizations/{s4.org_a_id}/expenditures",
                f"/api/v1/organizations/{s4.org_a_id}/documents",
                f"/api/v1/organizations/{s4.org_a_id}/disclosures",
                f"/api/v1/organizations/{s4.org_a_id}/review-cases",
            ):
                resp = await client.get(path)
                assert resp.status_code in (403, 404), f"{user_key} accessed {path}: {resp.status_code}"

            r_write = await client.post(
                f"/api/v1/organizations/{s4.org_a_id}/disclosures",
                headers=hdr,
                json={"public_name": "Should Fail"},
            )
            assert r_write.status_code in (403, 404)


@pytest.mark.asyncio
async def test_ngo_platform_admin_and_moderator_separation_of_duties(s4: Step04SeedResult) -> None:
    # NGO Finance cannot manage memberships, approve disclosures, review sources, or access admin
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_fin:
        hdr_fin = await _login(
            c_fin, "orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"]
        )
        assert (
            await c_fin.post(
                f"/api/v1/organizations/{s4.org_a_id}/members",
                headers=hdr_fin,
                json={"user_id": str(s4.users["revoked_member"]), "role": "NGO_FINANCE"},
            )
        ).status_code == 403
        assert (
            await c_fin.post(
                f"/api/v1/moderation/disclosures/{s4.snap_a2_draft_id}/approve",
                headers=hdr_fin,
                json={"confirm": True},
            )
        ).status_code == 403
        assert (await c_fin.get("/api/v1/admin/users")).status_code == 403
        assert (await c_fin.get("/api/v1/admin/ai-ops/overview")).status_code == 403

    # NGO Admin cannot self-approve disclosures or assign platform roles
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_adm:
        hdr_adm = await _login(
            c_adm, "orga.admin@step04.example.org", s4.ephemeral_passwords["orga_admin"]
        )
        assert (
            await c_adm.post(
                f"/api/v1/moderation/disclosures/{s4.snap_a2_draft_id}/approve",
                headers=hdr_adm,
                json={"confirm": True},
            )
        ).status_code == 403
        assert (
            await c_adm.post(
                f"/api/v1/admin/users/{s4.users['orga_admin']}/platform-roles",
                headers=hdr_adm,
                json={"role": "PLATFORM_ADMIN"},
            )
        ).status_code == 403

    # Platform Admin cannot inspect private ledgers, download docs, resolve review cases, or moderate disclosures
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_pa:
        hdr_pa = await _login(
            c_pa, "admin.step04@step04.example.org", s4.ephemeral_passwords["platform_admin"]
        )
        assert (await c_pa.get("/api/v1/admin/metrics")).status_code == 200
        assert (await c_pa.get("/api/v1/admin/ai-ops/overview")).status_code == 200
        for priv in (
            f"/api/v1/organizations/{s4.org_a_id}/financial-summary",
            f"/api/v1/organizations/{s4.org_a_id}/expenditures",
            f"/api/v1/organizations/{s4.org_a_id}/grants",
            f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/download",
            f"/api/v1/review/cases/{s4.case_a1_id}",
            "/api/v1/moderation/disclosures",
        ):
            r_pa = await c_pa.get(priv)
            assert r_pa.status_code in (403, 404), f"Platform admin reached {priv}: {r_pa.status_code}"
        assert (
            await c_pa.post(
                f"/api/v1/moderation/disclosures/{s4.snap_a2_draft_id}/approve",
                headers=hdr_pa,
                json={"confirm": True},
            )
        ).status_code == 403

    # Publication Moderator cannot access private NGO ledgers or admin endpoints
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_mod:
        await _login(c_mod, "mod.step04@step04.example.org", s4.ephemeral_passwords["moderator"])
        assert (await c_mod.get("/api/v1/moderation/disclosures")).status_code == 200
        for priv in (
            f"/api/v1/organizations/{s4.org_a_id}/financial-summary",
            f"/api/v1/organizations/{s4.org_a_id}/expenditures",
            f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/download",
            "/api/v1/admin/users",
            "/api/v1/admin/ai-ops/overview",
        ):
            r_mod = await c_mod.get(priv)
            assert r_mod.status_code in (403, 404), f"Moderator reached {priv}: {r_mod.status_code}"


@pytest.mark.asyncio
async def test_ai_ml_capability_and_tenant_data_isolation(s4: Step04SeedResult) -> None:
    assert get_settings().AI_PROVIDER == "disabled"

    # Org B Finance must not read/explain Org A findings or trigger ProofExtract on Org A docs
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_b:
        hdr_b = await _login(
            c_b, "orgb.finance@step04.example.org", s4.ephemeral_passwords["orgb_finance"]
        )
        assert (
            await c_b.get(f"/api/v1/organizations/{s4.org_a_id}/findings/{s4.finding_a1_id}/explanation")
        ).status_code in (403, 404)
        assert (
            await c_b.post(
                f"/api/v1/organizations/{s4.org_a_id}/findings/{s4.finding_a1_id}/explanation",
                headers=hdr_b,
                json={"language": "en", "use_optional_llm": False},
            )
        ).status_code in (403, 404)
        assert (
            await c_b.post(
                f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/extractions",
                headers=hdr_b,
                json={},
            )
        ).status_code in (403, 404)

    # Public AskJANVISHWAS fails closed for unpublished synthetic_demo / draft / retracted org records
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_pub:
        r_q = await c_pub.post(
            "/api/v1/public/questions",
            json={"question": "UNPUBLISHED_SYNTHETIC_DRAFT_WATER_SECRET_99", "use_optional_llm": False},
        )
        assert r_q.status_code in (200, 403, 404)
        if r_q.status_code == 200:
            body_text = r_q.text
            assert "1200000" not in body_text or "UNPUBLISHED_SYNTHETIC_DRAFT_WATER_SECRET_99" not in body_text


@pytest.mark.asyncio
async def test_postgres_rls_pooled_connection_reset_and_failed_tx_rollback(s4: Step04SeedResult) -> None:
    async with AsyncSessionLocal() as db:
        # 1. Set Org A context as restricted trustsetu_app and verify Org A rows visible
        await db.execute(text("SET LOCAL ROLE trustsetu_app"))
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(s4.org_a_id)})
        cnt_a = (await db.execute(text("SELECT count(*) FROM public.grants"))).scalar_one()
        assert cnt_a == 2

        # 2. Trigger intentional DB error inside TX and roll back
        with pytest.raises(DBAPIError):
            await db.execute(text("SELECT 1 / 0"))
        await db.rollback()

        # 3. Verify fresh transaction on same connection starts with ZERO RLS context (no stale leak!)
        await db.execute(text("SET LOCAL ROLE trustsetu_app"))
        cnt_after_rollback = (await db.execute(text("SELECT count(*) FROM public.grants"))).scalar_one()
        assert cnt_after_rollback == 0

        # 4. Verify switching to Org B context exposes only Org B rows
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(s4.org_b_id)})
        rows_b = (await db.execute(text("SELECT organization_id::text FROM public.grants"))).scalars().all()
        assert set(rows_b) == {str(s4.org_b_id)}
        await db.rollback()
