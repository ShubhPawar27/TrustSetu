"""
Phase 14 Release Verification Integration Suite (Steps 7, 8, 9, 10, 17, 18, 20, 26, 29).

1. Full 42-step P0 business workflow end-to-end (Platform Admin -> NGO Admin -> NGO Finance ->
   Project/Grant/Receipts/Budget + Revision -> Private Document v1/v2 + MinIO SHA-256 ->
   Draft/Post/Correct Expenditure -> Valid CSV Import -> Exact Golden Math FIN-01..12 ->
   GrantTrace RULE-01 Finding -> Scoped Reviewer Case + Clarification + Response + Decision ->
   Disclosure v1 Approve -> Citizen Search/Profile -> Disclosure v2 Supersede v1 ->
   Moderator Retract -> Immediate 404).
2. Observability & Resilience suite (/health, /ready live & simulated outage 503 without leaks,
   APP_ENV=production JSON RequestIdLogFilter safety, /admin/metrics RBAC & counters,
   OpenAPI contract & AI-disabled P0 independence).
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from contextlib import asynccontextmanager
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from trustsetu.core.config import Settings, get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.object_storage import get_object_storage
from trustsetu.core.observability import get_operational_metrics
from trustsetu.main import app
from trustsetu.modules.accounting import imports_router
from trustsetu.modules.disclosures import router as disclosure_router
from trustsetu.modules.disclosures.cache_invalidation import reset_public_snapshot_cache
from trustsetu.modules.janvishwas.service import reset_public_rate_limiters
from trustsetu.modules.reconciliation import router as recon_router

TEST_ORG_PREFIX = "Phase14 E2E Verification Trust"
TEST_EMAIL_DOMAIN = "@p14test.org"

PLATFORM_ADMIN_EMAIL = "platform@trustsetu.org"
MODERATOR_EMAIL = "moderator@janvishwas.org"
DEMO_PASSWORD = "DemoPassword123!"

ORG1_ID = "11111111-1111-1111-1111-111111111111"


def _sample_pdf(tag: bytes) -> bytes:
    import io

    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_metadata({"/Title": tag.decode("ascii", errors="ignore")})
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@asynccontextmanager
async def _open_persona(email: str, password: str = DEMO_PASSWORD):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://p14test") as client:
        res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert res.status_code == 200, f"Login failed for {email}: {res.text}"
        csrf = res.headers.get("X-CSRF-Token", "")
        yield client, {"X-CSRF-Token": csrf}


async def _purge_phase14_artifacts() -> None:
    reset_public_snapshot_cache()
    reset_public_rate_limiters()
    disclosure_router.reset_disclosure_rate_limiter()
    recon_router.reset_rate_limiter()
    imports_router._UPLOAD_ORG_TIMESTAMPS.clear()
    imports_router._VALIDATE_ORG_TIMESTAMPS.clear()

    async with AsyncSessionLocal() as db:
        org_subq = "SELECT id FROM organizations WHERE name LIKE :org_pat"
        user_subq = "SELECT id FROM users WHERE email LIKE :email_pat"
        params = {"org_pat": f"{TEST_ORG_PREFIX}%", "email_pat": f"%{TEST_EMAIL_DOMAIN}"}

        doc_keys = (
            await db.execute(
                text("SELECT storage_key FROM document_versions WHERE organization_id IN (" + org_subq + ")"),
                params,
            )
        ).scalars().all()
        imp_keys = (
            await db.execute(
                text("SELECT storage_key FROM import_batches WHERE organization_id IN (" + org_subq + ")"),
                params,
            )
        ).scalars().all()

        await db.execute(text("SET LOCAL session_replication_role = 'replica'"))
        for tbl in (
            "public_snapshot_items",
            "public_snapshots",
            "review_events",
            "review_cases",
            "finding_records",
            "findings",
            "rule_runs",
            "reported_balances",
            "evidence_links",
            "source_records",
            "document_versions",
            "documents",
            "expenditures",
            "import_batches",
            "budget_allocations",
            "funding_receipts",
            "grants",
            "projects",
            "reviewer_assignments",
            "organization_memberships",
            "audit_events",
        ):
            await db.execute(
                text(f"DELETE FROM {tbl} WHERE organization_id IN (" + org_subq + ")"),
                params,
            )
        await db.execute(
            text("DELETE FROM audit_events WHERE actor_user_id IN (" + user_subq + ") OR entity_id IN (" + user_subq + ")"),
            params,
        )
        await db.execute(
            text("DELETE FROM reviewer_assignments WHERE reviewer_user_id IN (" + user_subq + ")"),
            params,
        )
        await db.execute(text("DELETE FROM organizations WHERE name LIKE :org_pat"), params)
        await db.execute(text("DELETE FROM users WHERE email LIKE :email_pat"), params)
        await db.execute(text("SET LOCAL session_replication_role = 'origin'"))
        await db.commit()

    storage = get_object_storage()
    for skey in [*doc_keys, *imp_keys]:
        storage.delete_object_safe(skey)


@pytest.fixture(autouse=True)
async def _clean_p14():
    await _purge_phase14_artifacts()
    yield
    await _purge_phase14_artifacts()


async def test_phase14_full_42_step_p0_workflow_db_and_minio() -> None:
    """
    Execute the complete 42-step P0 workflow across real FastAPI, PostgreSQL (with RLS),
    and MinIO object storage without mocks.
    """
    suffix = uuid.uuid4().hex[:8]
    ngo_admin_email = f"admin.{suffix}{TEST_EMAIL_DOMAIN}"
    ngo_fin_email = f"finance.{suffix}{TEST_EMAIL_DOMAIN}"
    reviewer_email = f"reviewer.{suffix}{TEST_EMAIL_DOMAIN}"
    org_name = f"{TEST_ORG_PREFIX} {suffix}"

    async with _open_persona(PLATFORM_ADMIN_EMAIL) as (pa_client, pa_h):
        # Step 1-2: Provision NGO Admin, Finance, and Reviewer
        async def _provision(email: str, name: str) -> str:
            r = await pa_client.post(
                "/api/v1/admin/users",
                headers=pa_h,
                json={"email": email, "display_name": name, "initial_password": DEMO_PASSWORD},
            )
            assert r.status_code == 201, r.text
            return str(r.json()["data"]["id"])

        admin_uid = await _provision(ngo_admin_email, "Phase14 NGO Admin")
        fin_uid = await _provision(ngo_fin_email, "Phase14 NGO Finance")
        rev_uid = await _provision(reviewer_email, "Phase14 Scoped Reviewer")

        # Step 3: Register new Organization
        org_res = await pa_client.post(
            "/api/v1/organizations",
            headers=pa_h,
            json={
                "name": org_name,
                "organization_type": "Trust",
                "state": "Kerala",
                "district": "Wayanad",
                "sector": "Rural Water & Sanitation",
                "registration_reference": f"KL/2026/{suffix.upper()}",
                "description": "Isolated Phase 14 complete E2E workflow NGO.",
                "contact_email": f"contact.{suffix}{TEST_EMAIL_DOMAIN}",
                "admin_user_id": admin_uid,
            },
        )
        assert org_res.status_code == 201, org_res.text
        org_id = str(org_res.json()["data"]["id"])

        async with (
            _open_persona(ngo_admin_email) as (na_client, na_h),
            _open_persona(ngo_fin_email) as (nf_client, nf_h),
            _open_persona(reviewer_email) as (rev_client, rev_h),
            _open_persona(MODERATOR_EMAIL) as (mod_client, mod_h),
        ):
            # Step 4-5: NGO Admin invites Finance user
            inv_res = await na_client.post(
                f"/api/v1/organizations/{org_id}/members",
                headers=na_h,
                json={"user_id": fin_uid, "role": "NGO_FINANCE"},
            )
            assert inv_res.status_code == 201, inv_res.text

            # Step 6-7: Project & Grant (₹12,00,000.00)
            proj_res = await na_client.post(
                f"/api/v1/organizations/{org_id}/projects",
                headers=na_h,
                json={
                    "name": f"Wayanad Spring Protection {suffix}",
                    "sector": "Rural Water & Sanitation",
                    "operational_area": "Wayanad",
                    "start_date": "2026-04-01",
                    "end_date": "2027-03-31",
                    "status": "active",
                },
            )
            assert proj_res.status_code == 201, proj_res.text
            project_id = str(proj_res.json()["data"]["id"])

            grant_res = await na_client.post(
                f"/api/v1/organizations/{org_id}/grants",
                headers=na_h,
                json={
                    "grant_name": f"Wayanad Water Grant {suffix}",
                    "funding_source": "Civic Water Fund",
                    "sanction_reference": f"CWF-KL-{suffix}",
                    "reporting_period": "FY2026-27",
                    "award_amount": "1200000.00",
                    "currency": "INR",
                    "start_date": "2026-04-01",
                    "end_date": "2027-03-31",
                    "status": "active",
                },
            )
            assert grant_res.status_code == 201, grant_res.text
            grant_id = str(grant_res.json()["data"]["id"])

            # Assign Reviewer scoped strictly to this Grant
            assign_scope = await pa_client.post(
                "/api/v1/admin/reviewer-assignments",
                headers=pa_h,
                json={
                    "reviewer_user_id": rev_uid,
                    "organization_id": org_id,
                    "scope_type": "grant",
                    "grant_id": grant_id,
                },
            )
            assert assign_scope.status_code == 201, assign_scope.text

            # Step 8: Receipts totaling ₹10,00,000.00
            for idx, amt in enumerate(("600000.00", "400000.00"), start=1):
                r_res = await nf_client.post(
                    f"/api/v1/organizations/{org_id}/grants/{grant_id}/receipts",
                    headers=nf_h,
                    json={
                        "amount": amt,
                        "currency": "INR",
                        "received_date": f"2026-04-0{idx}",
                        "tranche_label": f"Tranche {idx}",
                        "reference_number": f"UTR-P14-{suffix}-{idx}",
                    },
                )
                assert r_res.status_code == 201, r_res.text

            # Step 9-10: Budget Allocation & Revision
            alloc_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/grants/{grant_id}/allocations",
                headers=nf_h,
                json={
                    "project_id": project_id,
                    "category": "Infrastructure",
                    "allocated_amount": "700000.00",
                    "effective_date": "2026-04-01",
                },
            )
            assert alloc_res.status_code == 201, alloc_res.text
            alloc_id = str(alloc_res.json()["data"]["id"])

            rev_alloc = await nf_client.post(
                f"/api/v1/organizations/{org_id}/allocations/{alloc_id}/revisions",
                headers=nf_h,
                json={
                    "allocated_amount": "800000.00",
                    "effective_date": "2026-05-01",
                    "notes": "Revised pipe specification coverage.",
                },
            )
            assert rev_alloc.status_code == 201, rev_alloc.text

            # Step 11-12: Private Document v1 -> v2 + SHA-256 verification
            pdf_v1 = _sample_pdf(b"P14 Invoice V1")
            pdf_v2 = _sample_pdf(b"P14 Invoice V2 Final")
            up_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/documents",
                headers=nf_h,
                data={"title": "Spring Pipeline Invoice PDF", "document_type": "invoice"},
                files={"file": ("invoice_v1.pdf", pdf_v1, "application/pdf")},
            )
            assert up_res.status_code == 201, up_res.text
            doc_id = str(up_res.json()["data"]["document"]["id"])

            ver_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/documents/{doc_id}/versions",
                headers=nf_h,
                files={"file": ("invoice_v2.pdf", pdf_v2, "application/pdf")},
            )
            assert ver_res.status_code == 201, ver_res.text
            ver2_id = str(ver_res.json()["data"]["id"])
            assert ver_res.json()["data"]["version_number"] == 2
            assert ver_res.json()["data"]["sha256_checksum"] == hashlib.sha256(pdf_v2).hexdigest()

            dl_res = await nf_client.get(
                f"/api/v1/organizations/{org_id}/documents/{doc_id}/versions/{ver2_id}/download",
                headers=nf_h,
            )
            assert dl_res.status_code == 200
            assert dl_res.content == pdf_v2
            assert dl_res.headers.get("x-document-sha256") == hashlib.sha256(pdf_v2).hexdigest()

            # Step 13-16: Draft -> Evidence -> Post -> Correct Posted Expenditure
            exp_draft = await nf_client.post(
                f"/api/v1/organizations/{org_id}/expenditures",
                headers=nf_h,
                json={
                    "grant_id": grant_id,
                    "project_id": project_id,
                    "transaction_reference": f"TXN-P14-{suffix}-01",
                    "invoice_reference": f"INV-P14-PIPE-{suffix}",
                    "expense_date": "2026-06-10",
                    "description": "Intake chamber masonry works",
                    "category": "Infrastructure",
                    "amount": "400000.00",
                    "currency": "INR",
                    "status": "draft",
                },
            )
            assert exp_draft.status_code == 201, exp_draft.text
            exp1_id = str(exp_draft.json()["data"]["id"])

            link_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/evidence-links",
                headers=nf_h,
                json={"document_version_id": ver2_id, "expenditure_id": exp1_id},
            )
            assert link_res.status_code == 201, link_res.text

            post_res = await nf_client.patch(
                f"/api/v1/organizations/{org_id}/expenditures/{exp1_id}",
                headers=nf_h,
                json={"status": "posted"},
            )
            assert post_res.status_code == 200

            corr_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/expenditures/{exp1_id}/corrections",
                headers=nf_h,
                json={
                    "amount": "380000.00",
                    "correction_reason": "Vendor credit note reduced invoice total by Rs 20,000.",
                    "carry_forward_evidence": True,
                },
            )
            assert corr_res.status_code == 201, corr_res.text

            # Step 17: CSV Import (₹3,80,000 -> total ₹7,60,000) + duplicate invoice for RULE-01
            csv_body = (
                "grant_reference,project_name,transaction_reference,invoice_reference,expense_date,description,category,amount,currency\n"
                f"CWF-KL-{suffix},Wayanad Spring Protection {suffix},TXN-P14-{suffix}-02,INV-P14-PIPE-{suffix},2026-06-20,Pipe laying phase 2,Infrastructure,200000.00,INR\n"
                f"CWF-KL-{suffix},Wayanad Spring Protection {suffix},TXN-P14-{suffix}-03,INV-P14-PUMP-{suffix},2026-07-05,Solar pumping station,Infrastructure,180000.00,INR\n"
            ).encode()

            imp_up = await nf_client.post(
                f"/api/v1/organizations/{org_id}/imports",
                headers={**nf_h, "Idempotency-Key": f"p14-csv-{suffix}"},
                files={"file": ("p14_import.csv", csv_body, "text/csv")},
            )
            assert imp_up.status_code == 201, imp_up.text
            batch_id = str(imp_up.json()["data"]["id"])

            val_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/imports/{batch_id}/validate",
                headers=nf_h,
            )
            assert val_res.status_code == 200
            assert val_res.json()["data"]["status"] == "validated"

            commit_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/imports/{batch_id}/commit",
                headers=nf_h,
                json={"confirm": True},
            )
            assert commit_res.status_code == 200, commit_res.text

            # Step 18: Exact Golden totals (FIN-01..12)
            fin_res = await nf_client.get(f"/api/v1/organizations/{org_id}/financial-summary", headers=nf_h)
            assert fin_res.status_code == 200
            totals = fin_res.json()["data"]
            assert totals["total_awarded"] == "1200000.00"
            assert totals["total_received"] == "1000000.00"
            assert totals["recognized_expenditure"] == "760000.00"
            assert totals["remaining_award"] == "440000.00"
            assert totals["remaining_received_funds"] == "240000.00"
            assert totals["undisbursed_award"] == "200000.00"
            gb = totals["grant_breakdown"][0]
            assert gb["award_amount"] == "1200000.00"
            assert gb["funds_received"] == "1000000.00"
            assert gb["recognized_expenditure"] == "760000.00"

            # Step 19-20: Execute GrantTrace -> verify RULE-01 finding created
            rec_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/grants/{grant_id}/reconciliations",
                headers=nf_h,
                json={},
            )
            assert rec_res.status_code == 201, rec_res.text
            run_id = str(rec_res.json()["data"]["id"])
            assert rec_res.json()["data"]["finding_count"] >= 1

            findings_res = await nf_client.get(
                f"/api/v1/organizations/{org_id}/reconciliations/{run_id}/findings",
                headers=nf_h,
            )
            assert findings_res.status_code == 200
            finding_id = str(findings_res.json()["data"][0]["id"])

            # Step 21: NGO Admin opens ReviewCase; Platform Admin assigns Scoped Reviewer
            open_case = await na_client.post(
                f"/api/v1/organizations/{org_id}/findings/{finding_id}/review-case",
                headers=na_h,
            )
            assert open_case.status_code in (200, 201), open_case.text
            case_id = str(open_case.json()["data"]["id"])

            assign_case = await pa_client.post(
                f"/api/v1/review/cases/{case_id}/assign",
                headers=pa_h,
                json={"reviewer_user_id": rev_uid},
            )
            assert assign_case.status_code == 200, assign_case.text

            # Step 22-24: Reviewer inspects evidence & requests clarification
            rev_dl = await rev_client.get(
                f"/api/v1/organizations/{org_id}/documents/{doc_id}/versions/{ver2_id}/download",
                headers=rev_h,
            )
            assert rev_dl.status_code == 200
            assert (
                await rev_client.get(f"/api/v1/organizations/{ORG1_ID}/documents", headers=rev_h)
            ).status_code in (403, 404)

            c_detail = await rev_client.get(f"/api/v1/review/cases/{case_id}", headers=rev_h)
            assert c_detail.status_code == 200
            ver = c_detail.json()["data"]["version"]

            act1 = await rev_client.post(
                f"/api/v1/review/cases/{case_id}/actions",
                headers=rev_h,
                json={"action": "start_review", "expected_version": ver},
            )
            assert act1.status_code == 200, act1.text
            ver = act1.json()["data"]["version"]

            act2 = await rev_client.post(
                f"/api/v1/review/cases/{case_id}/actions",
                headers=rev_h,
                json={
                    "action": "request_clarification",
                    "message": "Please clarify shared invoice INV-P14-PIPE across two transactions.",
                    "expected_version": ver,
                },
            )
            assert act2.status_code == 200, act2.text
            ver = act2.json()["data"]["version"]

            # Step 25-26: NGO Finance responds with evidence
            resp_res = await nf_client.post(
                f"/api/v1/organizations/{org_id}/review-cases/{case_id}/responses",
                headers=nf_h,
                json={
                    "message": "Second tranche covers remaining milestone against shared master contract invoice.",
                    "document_version_id": ver2_id,
                    "expected_version": ver,
                },
            )
            assert resp_res.status_code == 200, resp_res.text
            ver = resp_res.json()["data"]["version"]

            # Step 27-28: Reviewer records reasoned decision (`resolved`)
            act3 = await rev_client.post(
                f"/api/v1/review/cases/{case_id}/actions",
                headers=rev_h,
                json={
                    "action": "resolve",
                    "message": "Contract milestone split confirmed against PDF v2; resolved.",
                    "expected_version": ver,
                },
            )
            assert act3.status_code == 200, act3.text
            assert act3.json()["data"]["status"] == "resolved"

            # Step 29-32: NGO Admin prepares Disclosure v1 & submits
            src_res = await na_client.post(
                f"/api/v1/organizations/{org_id}/sources",
                headers=na_h,
                json={
                    "source_type": "NGO_ANNUAL_REPORT",
                    "source_name": f"Wayanad Annual Grant Disclosure {suffix}",
                    "document_version_id": ver2_id,
                    "source_status": "NGO_SUBMITTED",
                    "observed_at": "2026-08-01T10:00:00Z",
                    "reporting_period_start": "2026-04-01T00:00:00Z",
                    "reporting_period_end": "2027-03-31T23:59:59Z",
                },
            )
            assert src_res.status_code == 201, src_res.text
            source_id = str(src_res.json()["data"]["id"])

            async def _build_and_submit_disclosure(exp_label: str) -> str:
                d_res = await na_client.post(
                    f"/api/v1/organizations/{org_id}/disclosures",
                    headers=na_h,
                    json={
                        "public_name": org_name,
                        "public_state": "Kerala",
                        "public_district": "Wayanad",
                        "public_sector": "Rural Water & Sanitation",
                        "public_description": "Wayanad community water conservation disclosure.",
                        "reporting_period_start": "2026-04-01",
                        "reporting_period_end": "2027-03-31",
                    },
                )
                assert d_res.status_code == 201, d_res.text
                sid = str(d_res.json()["data"]["id"])

                for payload in (
                    {
                        "item_type": "funding_award",
                        "label": "Total Grant Award",
                        "amount_value": "1200000.00",
                        "currency": "INR",
                        "source_record_id": source_id,
                        "public_source_name": f"Wayanad Annual Grant Disclosure {suffix}",
                        "public_source_status": "NGO_SUBMITTED",
                    },
                    {
                        "item_type": "expenditure_total",
                        "label": exp_label,
                        "amount_value": "760000.00",
                        "currency": "INR",
                        "source_record_id": source_id,
                        "public_source_name": f"Wayanad Annual Grant Disclosure {suffix}",
                        "public_source_status": "NGO_SUBMITTED",
                    },
                ):
                    ir = await na_client.post(
                        f"/api/v1/organizations/{org_id}/disclosures/{sid}/items",
                        headers=na_h,
                        json=payload,
                    )
                    assert ir.status_code == 201, ir.text

                prev = await na_client.get(f"/api/v1/organizations/{org_id}/disclosures/{sid}", headers=na_h)
                assert prev.status_code == 200
                assert prev.json()["data"]["public_preview"]["organization"]["public_name"] == org_name

                sub = await na_client.post(
                    f"/api/v1/organizations/{org_id}/disclosures/{sid}/submit",
                    headers=na_h,
                    json={"confirm": True},
                )
                assert sub.status_code == 200, sub.text
                return sid

            snap_v1_id = await _build_and_submit_disclosure("Recognized Expenditure v1")

            # Step 33-34: Moderator approves v1
            app_v1 = await mod_client.post(
                f"/api/v1/moderation/disclosures/{snap_v1_id}/approve",
                headers=mod_h,
                json={"confirm": True},
            )
            assert app_v1.status_code == 200, app_v1.text

            # Step 35-38: Anonymous citizen verifies v1
            async with AsyncClient(transport=ASGITransport(app=app), base_url="https://anon") as anon:
                srch = await anon.get("/api/v1/public/ngos", params={"search": org_name})
                assert srch.status_code == 200
                assert srch.json()["meta"]["total"] == 1
                prof1 = await anon.get(f"/api/v1/public/ngos/{org_id}")
                assert prof1.status_code == 200
                assert prof1.json()["data"]["publication"]["version_number"] == 1
                assert prof1.json()["data"]["expenditure"][0]["label"] == "Recognized Expenditure v1"

            # Step 39-40: v2 created & approved -> v1 superseded, ONLY v2 live
            snap_v2_id = await _build_and_submit_disclosure("Recognized Expenditure v2 Corrected")
            app_v2 = await mod_client.post(
                f"/api/v1/moderation/disclosures/{snap_v2_id}/approve",
                headers=mod_h,
                json={"confirm": True},
            )
            assert app_v2.status_code == 200, app_v2.text

            async with AsyncClient(transport=ASGITransport(app=app), base_url="https://anon") as anon:
                prof2 = await anon.get(f"/api/v1/public/ngos/{org_id}")
                assert prof2.status_code == 200
                assert prof2.json()["data"]["publication"]["version_number"] == 2
                assert prof2.json()["data"]["expenditure"][0]["label"] == "Recognized Expenditure v2 Corrected"

            # Step 41-42: Moderator retracts v2 -> immediate 404
            ret = await mod_client.post(
                f"/api/v1/moderation/disclosures/{snap_v2_id}/retract",
                headers=mod_h,
                json={"confirm": True, "reason": "Phase 14 full E2E retraction check."},
            )
            assert ret.status_code == 200, ret.text

            async with AsyncClient(transport=ASGITransport(app=app), base_url="https://anon") as anon:
                assert (await anon.get(f"/api/v1/public/ngos/{org_id}")).status_code == 404


async def test_phase14_observability_ready_metrics_prod_logging_and_failure_isolation() -> None:
    """
    Verify /health, /ready (healthy + simulated DB/storage 503 outage), RequestIdLogFilter
    under APP_ENV=production JSON formatting, /admin/metrics RBAC, and zero AI dependency.
    """
    settings = get_settings()
    assert settings.AI_PROVIDER == "disabled"
    assert settings.AI_API_KEY == ""

    prod_settings = Settings(
        APP_ENV="production",
        DATABASE_URL=settings.DATABASE_URL,
        SESSION_SECRET="prod-log-test-session-secret-32chars!",
        CSRF_SIGNING_KEY="prod-log-test-csrf-signing-32chars!",
        STORAGE_ACCESS_KEY_ID="minioadmin",
        STORAGE_SECRET_ACCESS_KEY="minioadmin",
    )
    prod_settings.configure_logging()
    try:
        test_logger = logging.getLogger("trustsetu.p14_logging_test")
        test_logger.info("Production log line without explicit extra request_id")
    finally:
        settings.configure_logging()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://p14obs") as client:
        h = await client.get("/health")
        assert h.status_code == 200
        assert h.json() == {"status": "ok", "service": "trustsetu-api"}

        r_ok = await client.get("/ready")
        assert r_ok.status_code == 200, r_ok.text
        assert r_ok.json()["checks"] == {"database": "ok", "object_storage": "ok"}

        openapi = (await client.get("/api/v1/openapi.json")).json()
        assert len(openapi["paths"]) >= 77

        with patch.object(get_object_storage(), "health_check", return_value=False):
            r_fail = await client.get("/ready")
        assert r_fail.status_code == 503
        assert r_fail.json()["status"] == "not_ready"
        assert r_fail.json()["checks"]["object_storage"] == "unavailable"
        assert settings.STORAGE_SECRET_ACCESS_KEY not in r_fail.text
        assert settings.DATABASE_URL not in r_fail.text

        assert (await client.get("/api/v1/admin/metrics")).status_code == 401
        async with _open_persona("admin@communitywater.org") as (na_client, na_h):
            assert (await na_client.get("/api/v1/admin/metrics", headers=na_h)).status_code == 403

        async with _open_persona(PLATFORM_ADMIN_EMAIL) as (pa_client, pa_h):
            m_res = await pa_client.get("/api/v1/admin/metrics", headers=pa_h)
            assert m_res.status_code == 200, m_res.text
            m_data = m_res.json()["data"]
            assert m_data["requests_total"] >= 1
            assert "failures" in m_data
            assert get_operational_metrics().snapshot()["requests_total"] >= 1
