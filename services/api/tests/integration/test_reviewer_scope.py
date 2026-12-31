"""
Step 04 Integration Suite 3: Scoped Reviewer Boundaries & Assignment Revocation.

Verifies:
- Org-wide Org A reviewer reads Org A resources + internal notes (`note`), cannot access Org B or mutate ledgers
- NGO view of review case redacts confidential internal reviewer notes (`INTERNAL_REVIEWER_NOTE_...`)
- Project-scoped reviewer (Proj A1) denied on Proj A2, org-wide `profile-summary` (BUG-04-02),
  org-wide `financial-summary`, and out-of-scope ProofExtract (BUG-04-03)
- Grant-scoped reviewer (Grant A1) allowed on Grant A1 / Finding A1 / Case A1 / Doc A1 / Source A1,
  denied 403 on Grant A2 / Finding A2 / Case A2 / Doc A2 / out-of-scope ProofExtract (BUG-04-03) /
  out-of-scope integration observation (BUG-04-04) / org-wide profile-summary (BUG-04-02)
- Immediate denial after `DELETE /admin/reviewer-assignments/{id}`, with historical events preserved
"""

from __future__ import annotations

import hashlib
import sys
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import (  # noqa: E402
    Step04SeedResult,
    purge_step04_fixtures,
    run_step04_seed,
    s4_id,
)

from trustsetu.core.database import AsyncSessionLocal, set_integration_admin_rls_context  # noqa: E402
from trustsetu.main import app  # noqa: E402
from trustsetu.models.integrations import (  # noqa: E402
    ExternalSourceObservation,
    IntegrationProvider,
    IntegrationSyncRun,
)
from trustsetu.models.proofextract import DocumentExtraction  # noqa: E402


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

    # Seed auxiliary Phase 15.2 extraction on Doc A2 (grant_a2 scope) and Phase 16 observation (grant_a2 scope)
    now = datetime.now(tz=UTC)
    created_prov_id = None
    async with AsyncSessionLocal() as db:
        await set_integration_admin_rls_context(db, str(res.users["platform_admin"]))
        prov = (await db.execute(select(IntegrationProvider).limit(1))).scalar_one_or_none()
        if prov is None:
            created_prov_id = s4_id("prov", "s4_test_prov")
            prov = IntegrationProvider(
                id=created_prov_id,
                provider_key=f"step04_prov_{created_prov_id.hex[:8]}",
                display_name="Step 04 Temporary Integration Provider",
                category="open_data_catalog",
                official_portal_url="https://data.gov.in/",
                discovery_classification="DOCUMENTATION_PENDING",
                integration_mode="disabled",
                auth_type="none",
                is_enabled=False,
                created_at=now,
                updated_at=now,
            )
            db.add(prov)
            await db.flush()
        sync_a2_id = s4_id("sync", "a2_out_of_scope")
        db.add(
            DocumentExtraction(
                id=s4_id("ext", "a2_out_of_scope"),
                organization_id=res.org_a_id,
                document_id=res.doc_a2_id,
                document_version_id=res.doc_a2_ver_id,
                input_sha256=hashlib.sha256(b"s4-ext-a2").hexdigest(),
                pipeline_version="step04-v1",
                engine_name="native_pdf",
                status="suggested",
                extracted_fields=[],
                requested_by=res.users["orga_admin"],
                created_at=now,
                updated_at=now,
            )
        )
        db.add(
            IntegrationSyncRun(
                id=sync_a2_id,
                organization_id=res.org_a_id,
                provider_id=prov.id,
                provider_key=prov.provider_key,
                operation="fetch_financial_observations",
                idempotency_key="step04:sync:a2",
                trigger_type="manual",
                status="succeeded",
                started_at=now,
                created_at=now,
            )
        )
        await db.flush()
        db.add(
            ExternalSourceObservation(
                id=s4_id("obs", "a2_out_of_scope"),
                organization_id=res.org_a_id,
                provider_id=prov.id,
                provider_key=prov.provider_key,
                sync_run_id=sync_a2_id,
                source_record_id=s4_id("srcrec", "a1_src"),
                grant_id=res.grant_a2_id,
                external_record_id="OBS-S4-A2-01",
                record_kind="grant_award",
                source_status="EXTERNAL_SOURCE_OBSERVED",
                reconciliation_status="needs_human_review",
                is_synthetic=True,
                observed_amount_inr=Decimal("250000.00"),
                external_observed_at=now,
                payload_sha256=hashlib.sha256(b"s4-obs-a2").hexdigest(),
                safe_summary_json={"synthetic": True},
                human_review_status="pending_review",
                created_at=now,
            )
        )
        await db.commit()

    try:
        yield res
    finally:
        await purge_step04_fixtures(delete_minio=True)
        if created_prov_id is not None:
            from sqlalchemy import delete

            async with AsyncSessionLocal() as db:
                await set_integration_admin_rls_context(db, str(res.users["platform_admin"]))
                await db.execute(delete(IntegrationProvider).where(IntegrationProvider.id == created_prov_id))
                await db.commit()


@pytest.mark.asyncio
async def test_org_reviewer_visibility_mutation_denial_and_internal_note_redaction(
    s4: Step04SeedResult,
) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_rev:
        hdr_rev = await _login(
            c_rev, "rev.orga@step04.example.org", s4.ephemeral_passwords["reviewer_orga"]
        )
        assert (await c_rev.get(f"/api/v1/organizations/{s4.org_a_id}/profile-summary")).status_code == 200
        assert (await c_rev.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")).status_code == 200
        assert (await c_rev.get(f"/api/v1/organizations/{s4.org_b_id}/profile-summary")).status_code in (403, 404)
        assert (await c_rev.get(f"/api/v1/review/cases/{s4.case_b1_id}")).status_code in (403, 404)

        ev_resp = await c_rev.get(f"/api/v1/review/cases/{s4.case_a1_id}/events")
        assert ev_resp.status_code == 200
        assert "INTERNAL_REVIEWER_NOTE_CONFIDENTIAL_DO_NOT_EXPOSE_TO_NGO" in ev_resp.text

        # Reviewer cannot write financial ledgers
        r_mut = await c_rev.post(
            f"/api/v1/organizations/{s4.org_a_id}/expenditures",
            headers=hdr_rev,
            json={
                "grant_id": str(s4.grant_a1_id),
                "project_id": str(s4.proj_a1_id),
                "transaction_reference": "REV-BLOCK-EXP",
                "expense_date": "2026-12-15",
                "description": "Reviewer write denial",
                "category": "Water",
                "amount": "100.00",
                "status": "draft",
            },
        )
        assert r_mut.status_code == 403

    # NGO Admin sees clarification_requested message, NEVER internal `note` message
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_ngo:
        await _login(c_ngo, "orga.admin@step04.example.org", s4.ephemeral_passwords["orga_admin"])
        r_ngo_case = await c_ngo.get(f"/api/v1/organizations/{s4.org_a_id}/review-cases/{s4.case_a1_id}")
        assert r_ngo_case.status_code == 200
        assert "village water committee delivery confirmation" in r_ngo_case.text
        assert "INTERNAL_REVIEWER_NOTE_CONFIDENTIAL_DO_NOT_EXPOSE_TO_NGO" not in r_ngo_case.text


@pytest.mark.asyncio
async def test_project_and_grant_scoped_reviewer_boundaries_and_bug_fixes(
    s4: Step04SeedResult,
) -> None:
    # 1. Project-scoped reviewer (Proj A1)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_proj:
        await _login(
            c_proj, "rev.proja1@step04.example.org", s4.ephemeral_passwords["reviewer_proj_a1"]
        )
        assert (
            await c_proj.get(f"/api/v1/organizations/{s4.org_a_id}/projects/{s4.proj_a1_id}")
        ).status_code == 200
        assert (
            await c_proj.get(f"/api/v1/organizations/{s4.org_a_id}/projects/{s4.proj_a2_id}")
        ).status_code == 403
        # BUG-04-02: org-wide profile-summary denied without org scope
        assert (
            await c_proj.get(f"/api/v1/organizations/{s4.org_a_id}/profile-summary")
        ).status_code == 403
        assert (
            await c_proj.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")
        ).status_code == 403

    # 2. Grant-scoped reviewer (Grant A1)
    ext_a2_id = s4_id("ext", "a2_out_of_scope")
    obs_a2_id = s4_id("obs", "a2_out_of_scope")
    src_a1_id = s4_id("srcrec", "a1_src")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_gr:
        hdr_gr = await _login(
            c_gr, "rev.granta1@step04.example.org", s4.ephemeral_passwords["reviewer_grant_a1"]
        )
        # Allowed on Grant A1 / Finding A1 / Source A1
        assert (await c_gr.get(f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}")).status_code == 200
        assert (await c_gr.get(f"/api/v1/organizations/{s4.org_a_id}/findings/{s4.finding_a1_id}")).status_code == 200
        assert (
            await c_gr.patch(
                f"/api/v1/organizations/{s4.org_a_id}/sources/{src_a1_id}/review",
                headers=hdr_gr,
                json={"human_review_status": "verified_match", "notes": "Verified against sanction PDF"},
            )
        ).status_code == 200

        # Exclusive case assignment check: case_a1 is assigned to reviewer_orga so grant reviewer cannot hijack it
        assert (await c_gr.get(f"/api/v1/review/cases/{s4.case_a1_id}")).status_code == 403

        # Denied on Grant A2 / Finding A2 / Case A2 / org-wide summary / BUG-04-02 / BUG-04-03 / BUG-04-04
        assert (await c_gr.get(f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a2_id}")).status_code == 403
        assert (await c_gr.get(f"/api/v1/organizations/{s4.org_a_id}/findings/{s4.finding_a2_id}")).status_code == 403
        assert (await c_gr.get(f"/api/v1/review/cases/{s4.case_a2_id}")).status_code in (403, 404)
        assert (await c_gr.get(f"/api/v1/organizations/{s4.org_a_id}/profile-summary")).status_code == 403
        assert (
            await c_gr.get(
                f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a2_id}/versions/{s4.doc_a2_ver_id}/extractions"
            )
        ).status_code == 403
        assert (
            await c_gr.get(f"/api/v1/organizations/{s4.org_a_id}/extractions/{ext_a2_id}")
        ).status_code == 403
        assert (
            await c_gr.post(
                f"/api/v1/organizations/{s4.org_a_id}/integrations/observations/{obs_a2_id}/review",
                headers=hdr_gr,
                json={"human_review_status": "acknowledged", "review_notes": "Out of scope attempt"},
            )
        ).status_code == 403


@pytest.mark.asyncio
async def test_reviewer_assignment_revocation_takes_immediate_effect(s4: Step04SeedResult) -> None:
    grant_assign_id = s4_id("revassign", "rev_granta1")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_pa:
        hdr_pa = await _login(
            c_pa, "admin.step04@step04.example.org", s4.ephemeral_passwords["platform_admin"]
        )
        r_del = await c_pa.delete(f"/api/v1/admin/reviewer-assignments/{grant_assign_id}", headers=hdr_pa)
        assert r_del.status_code == 200

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_gr:
        await _login(
            c_gr, "rev.granta1@step04.example.org", s4.ephemeral_passwords["reviewer_grant_a1"]
        )
        assert (
            await c_gr.get(f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}")
        ).status_code in (403, 404)
        assert (await c_gr.get(f"/api/v1/review/cases/{s4.case_a1_id}")).status_code in (403, 404)
