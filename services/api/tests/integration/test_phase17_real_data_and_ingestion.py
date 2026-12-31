"""
Phase 17 Real-World Data, Multi-Format Ingestion, Reviewer Scope & Environment Separation Tests.

Non-destructive: cleans up only synthetic test entities created during this test module so
live `real_world` and `synthetic_demo` datasets remain completely intact.
"""

from __future__ import annotations

import io
import uuid
import zipfile
from datetime import date
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.main import app
from trustsetu.modules.ingestion.connectors import _assert_allowed_url
from trustsetu.modules.ingestion.service import parse_raw_payload
from trustsetu.modules.reconciliation.input_snapshot import (
    EvidenceRefSnapshot,
    ExpenditureSnapshot,
    ReceiptSnapshot,
    ReconciliationInputSnapshot,
)
from trustsetu.modules.reconciliation.rules.rule07_unmatched_receipt import Rule07UnmatchedReceipt
from trustsetu.modules.reconciliation.rules.rule08_duplicate_document import Rule08DuplicateDocument
from trustsetu.modules.reconciliation.rules.rule09_missing_uc import (
    Rule09MissingUtilizationCertificate,
)
from trustsetu.modules.reconciliation.rules.rule10_unusual_pattern import (
    Rule10UnusualExpenditurePattern,
)

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
SEEDED_GRANT_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
SEEDED_PROJECT_ID = "c1111111-1111-1111-1111-111111111111"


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


def _build_minimal_xlsx(rows: list[list[str]]) -> bytes:
    """Create a valid minimal OOXML .xlsx archive in-memory using stdlib zipfile."""
    buf = io.BytesIO()
    row_xml_parts: list[str] = []
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, val in enumerate(row):
            col_letter = chr(ord("A") + c_idx)
            safe = (
                val.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            cells.append(f'<c r="{col_letter}{r_idx}" t="inlineStr"><is><t>{safe}</t></is></c>')
        row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(row_xml_parts)}</sheetData></worksheet>'
    )
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_reviewer_identity_and_organization_name_resolution() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await _login(client, "reviewer@audit.gov.in")

        me_res = await client.get("/api/v1/auth/me")
        assert me_res.status_code == 200, me_res.text
        user_data = me_res.json()["data"]
        assignments = user_data["reviewer_assignments"]
        assert len(assignments) >= 1
        for a in assignments:
            assert a["organization_name"], "Expected resolved organization_name on assignment"
            assert not str(a["organization_name"]).startswith("11111111"), "No raw UUID placeholder"

        org_list = await client.get("/api/v1/organizations")
        assert org_list.status_code == 200, org_list.text
        assert org_list.json()["count"] >= 1

        org_get = await client.get(f"/api/v1/organizations/{ORG1_ID}")
        assert org_get.status_code == 200, org_get.text
        assert org_get.json()["data"]["name"]

        prof_sum = await client.get(f"/api/v1/organizations/{ORG1_ID}/profile-summary")
        assert prof_sum.status_code == 200, prof_sum.text

        workload = await client.get("/api/v1/review/workload")
        assert workload.status_code == 200, workload.text
        wdata = workload.json()["data"]
        assert wdata["assigned_organizations_count"] >= 1
        assert len(wdata["assigned_organizations"]) >= 1

        # Cross-tenant unassigned organization returns 403/404 concealment
        denied = await client.get(f"/api/v1/organizations/{ORG2_ID}")
        assert denied.status_code in (403, 404)


@pytest.mark.asyncio
async def test_grants_multi_currency_installments_and_expenditure_export() -> None:
    created_grant_id: str | None = None
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        csrf = await _login(client, "finance@communitywater.org")

        # Reject USD when not international_development + FX rate
        bad_g = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "Bad USD Grant",
                "funding_source": "Donor",
                "award_amount": "1000.00",
                "currency": "USD",
                "start_date": "2026-04-01",
            },
            headers=csrf,
        )
        assert bad_g.status_code == 422

        # Allow explicit international_development + inr_conversion_rate
        good_g = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": f"Phase 17 Intl USD Grant {uuid.uuid4().hex[:6]}",
                "funding_source": "International Water Alliance",
                "funding_category": "international_development",
                "financial_year": "FY 2026-27",
                "award_amount": "25000.00",
                "sanctioned_amount": "25000.00",
                "released_amount": "15000.00",
                "currency": "USD",
                "inr_conversion_rate": "84.50",
                "start_date": "2026-04-01",
                "status": "active",
            },
            headers=csrf,
        )
        assert good_g.status_code == 201, good_g.text
        created_grant_id = good_g.json()["data"]["id"]
        assert good_g.json()["data"]["currency"] == "USD"
        assert good_g.json()["data"]["funding_category"] == "international_development"

        inst = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{created_grant_id}/installments",
            json={
                "installment_number": 1,
                "tranche_reference": "TR-P17-01",
                "sanctioned_amount": "15000.00",
                "released_amount": "15000.00",
                "release_date": "2026-05-01",
                "status": "released",
            },
            headers=csrf,
        )
        assert inst.status_code == 201, inst.text
        list_inst = await client.get(f"/api/v1/organizations/{ORG1_ID}/grants/{created_grant_id}/installments")
        assert list_inst.status_code == 200
        assert len(list_inst.json()["data"]) == 1

        exp_csv = await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures/export?format=csv")
        assert exp_csv.status_code == 200
        assert "transaction_reference" in exp_csv.text

    if created_grant_id:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
            await db.execute(
                text("DELETE FROM grant_installments WHERE grant_id = :gid"),
                {"gid": created_grant_id},
            )
            await db.execute(text("DELETE FROM grants WHERE id = :gid"), {"gid": created_grant_id})
            await db.commit()


@pytest.mark.asyncio
async def test_multi_format_ingestion_parsers_commit_rollback_and_security() -> None:
    # 1. Verify XML XXE blocking + SSRF URL allowlist
    with pytest.raises(ValueError):
        _assert_allowed_url("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(ValueError):
        parse_raw_payload(
            ingest_format="xml",
            raw_bytes=b'<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root/>',
        )

    # 2. Verify JSON & Excel (.xlsx) & IATI XML parsers cleanly
    xlsx_bytes = _build_minimal_xlsx([
        ["transaction_reference", "expense_date", "category", "description", "amount", "currency"],
        ["XLSX-P17-001", "2026-06-15", "Field Operations", "Solar pump parts", "4250.50", "INR"],
        ["BAD-XLSX-ROW", "not-a-date", "Field Operations", "Broken date row", "-10.00", "INR"],
    ])
    parsed_xlsx = parse_raw_payload(ingest_format="xlsx", raw_bytes=xlsx_bytes)
    assert len(parsed_xlsx) == 2

    iati_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <iati-activities version="2.03">
      <iati-activity default-currency="USD">
        <iati-identifier>IATI-TEST-IN-001</iati-identifier>
        <title><narrative>Clean Water India Pilot</narrative></title>
        <recipient-country code="IN"/>
        <participating-org role="4"><narrative>Water Partner India</narrative></participating-org>
        <transaction>
          <transaction-type code="3"/>
          <transaction-date iso-date="2026-05-10"/>
          <value currency="USD">1200.00</value>
          <description><narrative>Equipment disbursement</narrative></description>
        </transaction>
      </iati-activity>
    </iati-activities>"""
    parsed_xml = parse_raw_payload(ingest_format="xml", raw_bytes=iati_xml)
    assert len(parsed_xml) == 1
    assert parsed_xml[0]["external_record_id"] == "IATI-TEST-IN-001"

    # 3. API end-to-end XLSX preview -> stage -> error CSV -> commit -> rollback
    batch_id: str | None = None
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        csrf = await _login(client, "finance@communitywater.org")

        ds_res = await client.get("/api/v1/data-sources")
        assert ds_res.status_code == 200
        assert len(ds_res.json()["data"]) >= 10

        prev_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/ingestion/upload",
            files={"file": ("phase17.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={
                "ingest_format": "xlsx",
                "target_entity": "expenditure",
                "source_key": "ngo_darpan",
                "data_origin": "NGO_SUBMITTED",
                "preview_only": "true",
            },
            headers=csrf,
        )
        assert prev_res.status_code == 201, prev_res.text
        assert prev_res.json()["data"]["status"] == "previewed"
        assert prev_res.json()["data"]["valid_records"] == 1
        assert prev_res.json()["data"]["failed_records"] == 1

        stage_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/ingestion/upload",
            files={"file": ("phase17.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={
                "ingest_format": "xlsx",
                "target_entity": "expenditure",
                "source_key": "ngo_darpan",
                "data_origin": "NGO_SUBMITTED",
                "idempotency_key": f"p17-xlsx-{uuid.uuid4()}",
                "preview_only": "false",
                "auto_commit": "false",
            },
            headers=csrf,
        )
        assert stage_res.status_code == 201, stage_res.text
        batch_id = stage_res.json()["data"]["id"]
        assert batch_id

        err_csv = await client.get(f"/api/v1/organizations/{ORG1_ID}/ingestion/batches/{batch_id}/errors")
        assert err_csv.status_code == 200
        assert "Monetary amount" in err_csv.text or "Invalid" in err_csv.text

        commit_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/ingestion/batches/{batch_id}/commit",
            json={},
            headers=csrf,
        )
        assert commit_res.status_code == 200, commit_res.text
        assert commit_res.json()["data"]["committed_records"] == 1

        rb_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/ingestion/batches/{batch_id}/rollback",
            json={"reason": "Phase 17 automated rollback verification"},
            headers=csrf,
        )
        assert rb_res.status_code == 200, rb_res.text
        assert rb_res.json()["data"]["status"] == "rolled_back"

        # Verify Org1 cannot read under Org2 path and Reviewer cannot write/commit ingestion batches
        cross_err = await client.get(f"/api/v1/organizations/{ORG2_ID}/ingestion/batches/{batch_id}/errors")
        assert cross_err.status_code in (403, 404)

        rev_csrf = await _login(client, "reviewer@audit.gov.in")
        rev_commit = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/ingestion/batches/{batch_id}/commit",
            json={},
            headers=rev_csrf,
        )
        assert rev_commit.status_code == 403

    if batch_id:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
            raw_targets = (
                await db.execute(
                    text("SELECT target_entity_id, source_record_id FROM raw_ingestion_records WHERE batch_id = :bid"),
                    {"bid": batch_id},
                )
            ).all()
            exp_ids = [str(r[0]) for r in raw_targets if r[0]]
            src_ids = [str(r[1]) for r in raw_targets if r[1]]
            await db.execute(text("DELETE FROM raw_ingestion_records WHERE batch_id = :bid"), {"bid": batch_id})
            if exp_ids:
                await db.execute(text("DELETE FROM expenditures WHERE id = ANY(:eids)"), {"eids": exp_ids})
            if src_ids:
                await db.execute(text("DELETE FROM source_records WHERE id = ANY(:sids)"), {"sids": src_ids})
            await db.execute(text("DELETE FROM ingestion_batches WHERE id = :bid"), {"bid": batch_id})
            await db.commit()


def test_granttrace_rules_07_to_10_deterministic_evaluation() -> None:
    snap = ReconciliationInputSnapshot(
        organization_id=ORG1_ID,
        grant_id=SEEDED_GRANT_ID,
        grant_award_amount=Decimal("100000.00"),
        grant_sanctioned_amount=Decimal("100000.00"),
        grant_start_date=date(2026, 4, 1),
        grant_end_date=None,
        grant_reporting_period_start=None,
        grant_reporting_period_end=None,
        project_start_date=date(2026, 4, 1),
        project_end_date=None,
        ruleset_version="2.0",
        evaluation_period_start=None,
        evaluation_period_end=None,
        grant_status="completed",
        receipts=[
            ReceiptSnapshot(id="r1", amount=Decimal("60000.00"), receipt_date=date(2026, 4, 1), reference_number="TR-1"),
            ReceiptSnapshot(id="r2", amount=Decimal("60000.00"), receipt_date=date(2026, 5, 1), reference_number="TR-1"),
        ],
        current_allocations=[],
        posted_expenditures=[
            ExpenditureSnapshot(
                id=f"e{i}",
                project_id=SEEDED_PROJECT_ID,
                transaction_reference=f"TX-{i}",
                invoice_reference=f"INV-{i}",
                expense_date=date(2026, 6, i + 1),
                category="Operations",
                status="posted",
                source_row_number=None,
                import_batch_id=None,
                supersedes_expenditure_id=None,
                amount=Decimal("100.00") if i < 14 else Decimal("25000.00"),
                evidence_refs=[
                    EvidenceRefSnapshot(link_id=f"lk-{i}", document_version_id="dv-shared", processing_status="ready")
                ]
                if i < 2
                else [],
            )
            for i in range(15)
        ],
        reported_balances=[],
        has_utilization_certificate=False,
    )
    assert len(Rule07UnmatchedReceipt().evaluate(snap).findings) == 2  # excess receipt + dup ref
    assert len(Rule08DuplicateDocument().evaluate(snap).findings) == 1  # dv-shared across 2 invoices
    assert len(Rule09MissingUtilizationCertificate().evaluate(snap).findings) == 1  # completed without UC
    assert len(Rule10UnusualExpenditurePattern().evaluate(snap).findings) == 1  # 25000 >> mean + 3*stdev


@pytest.mark.asyncio
async def test_public_portal_strictly_excludes_synthetic_demo_data() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ngos_res = await client.get("/api/v1/public/ngos?page_size=50")
        assert ngos_res.status_code == 200
        for row in ngos_res.json()["data"]:
            assert "[SYNTHETIC DEMO]" not in row["public_name"]
            assert row.get("data_origin") != "SYNTHETIC_DEMO"

        analytics_res = await client.get("/api/v1/public/analytics")
        assert analytics_res.status_code == 200
        assert "by_state" in analytics_res.json()["data"]


@pytest.mark.asyncio
async def test_production_blocks_synthetic_demo_snapshot_publication() -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock, patch

    from trustsetu.core.errors import AppError
    from trustsetu.modules.disclosures.publication_service import approve_and_publish_snapshot

    fake_snap = SimpleNamespace(
        id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        status="submitted",
        environment_scope="synthetic_demo",
        version=1,
    )
    fake_result = MagicMock()
    fake_result.scalar_one_or_none.return_value = fake_snap
    fake_db = AsyncMock()
    fake_db.execute.return_value = fake_result

    with patch(
        "trustsetu.modules.disclosures.publication_service.get_settings",
        return_value=SimpleNamespace(APP_ENV="production"),
    ):
        with pytest.raises(AppError) as exc_info:
            await approve_and_publish_snapshot(
                fake_db,
                snapshot_id=fake_snap.id,
                actor_user_id=uuid.uuid4(),
                expected_version=1,
                confirm=True,
                request_id="req-prod-guard",
            )
        assert exc_info.value.status_code == 409

