"""Step 06 Integration Tests: Reporting CSV Exports, AI Governance Rollback Guardrails, and Public Discovery."""
from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from trustsetu.main import app

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import Step04SeedResult, purge_step04_fixtures, run_step04_seed  # noqa: E402


async def _login_step04(email: str, password: str) -> tuple[AsyncClient, str]:
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    cookie = res.cookies.get("ts360_session")
    assert cookie
    client.cookies.set("ts360_session", cookie)
    csrf = res.headers.get("X-CSRF-Token") or res.headers.get("x-csrf-token") or ""
    return client, csrf


@pytest_asyncio.fixture
async def s4() -> AsyncIterator[Step04SeedResult]:
    await purge_step04_fixtures(delete_minio=True)
    res = await run_step04_seed(upload_minio=False)
    try:
        yield res
    finally:
        await purge_step04_fixtures(delete_minio=True)


@pytest.mark.asyncio
async def test_reporting_csv_exports_and_cross_tenant_denial(s4: Step04SeedResult) -> None:
    """Verify CSV exports return disclaimer + INR metrics and conceal cross-tenant org resources."""
    ngo1_c, _ = await _login_step04("orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"])
    ngo2_c, _ = await _login_step04("orgb.finance@step04.example.org", s4.ephemeral_passwords["orgb_finance"])
    try:
        r_gcsv = await ngo1_c.get(
            f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/export",
            params={"format": "csv"},
        )
        assert r_gcsv.status_code == 200, r_gcsv.text
        assert "text/csv" in r_gcsv.headers.get("content-type", "")
        assert "Application-generated report from TrustSetu360" in r_gcsv.text
        assert "GRANT_AWARD" in r_gcsv.text
        assert "SUMMARY_RECOGNIZED_EXPENDITURE" in r_gcsv.text

        r_pcsv = await ngo1_c.get(
            f"/api/v1/organizations/{s4.org_a_id}/projects/{s4.proj_a1_id}/export",
            params={"format": "csv"},
        )
        assert r_pcsv.status_code == 200, r_pcsv.text
        assert "PROJECT_TOTAL_ALLOCATED" in r_pcsv.text

        # Cross-tenant concealment on reports
        assert (
            await ngo2_c.get(
                f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/export",
                params={"format": "csv"},
            )
        ).status_code == 404
        assert (
            await ngo2_c.get(
                f"/api/v1/organizations/{s4.org_a_id}/projects/{s4.proj_a1_id}/export",
                params={"format": "json"},
            )
        ).status_code == 404
    finally:
        await ngo1_c.aclose()
        await ngo2_c.aclose()


@pytest.mark.asyncio
async def test_reviewer_case_exports_and_rbac_boundaries(s4: Step04SeedResult) -> None:
    """Verify assigned Org A reviewer exports Org A case CSV/JSON while Org B reviewer and NGO user are denied."""
    rev_a, _ = await _login_step04("rev.orga@step04.example.org", s4.ephemeral_passwords["reviewer_orga"])
    rev_b, _ = await _login_step04("rev.orgb@step04.example.org", s4.ephemeral_passwords["reviewer_orgb"])
    ngo1_c, _ = await _login_step04("orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"])
    try:
        r_json = await rev_a.get(f"/api/v1/review/cases/{s4.case_a1_id}/export", params={"format": "json"})
        assert r_json.status_code == 200, r_json.text
        assert r_json.json()["data"]["case"]["id"] == str(s4.case_a1_id)

        r_csv = await rev_a.get(f"/api/v1/review/cases/{s4.case_a1_id}/export", params={"format": "csv"})
        assert r_csv.status_code == 200, r_csv.text
        assert "Application-generated report from TrustSetu360" in r_csv.text

        assert (await rev_b.get(f"/api/v1/review/cases/{s4.case_a1_id}/export", params={"format": "json"})).status_code in (403, 404)
        assert (await ngo1_c.get(f"/api/v1/review/cases/{s4.case_a1_id}/export", params={"format": "json"})).status_code in (403, 404)
    finally:
        await rev_a.aclose()
        await rev_b.aclose()
        await ngo1_c.aclose()


@pytest.mark.asyncio
async def test_ai_ops_rollback_guardrails_and_public_discovery(s4: Step04SeedResult) -> None:
    """Verify rollback blocks invalid/non-admin transitions and public JANVISHWAS search/analytics hide synthetic records."""
    adm_c, adm_csrf = await _login_step04("admin.step04@step04.example.org", s4.ephemeral_passwords["platform_admin"])
    ngo_c, ngo_csrf = await _login_step04("orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"])
    anon = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    try:
        r_forb = await ngo_c.post(
            "/api/v1/admin/ai-ops/models/askjanvishwas_hybrid/rollback",
            json={"from_version": "15.4.0", "to_version": "15.4.0", "reason": "Unauthorized check"},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert r_forb.status_code == 403

        r_miss = await adm_c.post(
            "/api/v1/admin/ai-ops/models/askjanvishwas_hybrid/rollback",
            json={"from_version": "15.4.0", "to_version": "99.9.9", "reason": "Invalid version check"},
            headers={"X-CSRF-Token": adm_csrf},
        )
        assert r_miss.status_code == 404

        r_analytics = await anon.get("/api/v1/public/analytics")
        assert r_analytics.status_code == 200, r_analytics.text

        r_ngos = await anon.get("/api/v1/public/ngos", params={"search": "Community", "page": 1, "page_size": 10})
        assert r_ngos.status_code == 200, r_ngos.text
        assert r_ngos.json()["meta"]["page"] == 1
        # Synthetic published Org A snapshot must NEVER surface in public directory
        returned_ids = {item["organization_id"] for item in r_ngos.json()["data"]}
        assert str(s4.org_a_id) not in returned_ids
        # Retracted synthetic snapshot returns 404
        assert (await anon.get(f"/api/v1/public/ngos/{s4.org_b_id}")).status_code == 404
    finally:
        await adm_c.aclose()
        await ngo_c.aclose()
        await anon.aclose()
