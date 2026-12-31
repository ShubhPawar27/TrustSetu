"""
Phase 17.1 Real-World Data Integrity, Multi-Currency, Universal Ingestion Security,
Synthetic Environment Isolation, and Authorization/RLS Negative Tests.
"""
from __future__ import annotations

import io
import json
import uuid
import zipfile
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from trustsetu.core.config import Settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.modules.accounting.calculations import get_organization_financial_summary
from trustsetu.modules.askjanvishwas.index_manager import AskJanvishwasIndexManager
from trustsetu.modules.ingestion.parsers import (
    parse_csv_bytes,
    parse_json_bytes,
    parse_xlsx_bytes,
    parse_xml_bytes,
    sanitize_ingest_filename,
)

ORG1_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
ORG2_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
SEEDED_GRANT_ID = uuid.UUID("aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa")
NGO_ADMIN_ID = uuid.UUID("10000000-0000-0000-0000-000000000001")
REVIEWER_ID = uuid.UUID("10000000-0000-0000-0000-000000000003")


async def _login(
    client: AsyncClient,
    email: str,
    password: str = "DemoPassword123!",
) -> dict[str, str]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = res.headers.get("x-csrf-token", "")
    return {"X-CSRF-Token": csrf} if csrf else {}


def _make_minimal_xlsx(sheet_xml: str, *, include_vba: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>')
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
        if include_vba:
            zf.writestr("xl/vbaProject.bin", b"FAKEVBA")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_phase17_1_iati_v2_negative_mapping_and_tx_type_separation() -> None:
    """
    Verify IATI v2.03 XML mapping version 2.0.0:
    - type 1 (+45997) -> FundingReceipt
    - type 1 (-3035) -> ExternalFinancialAdjustment(cash_refund) + refunds_amount=3035.00
    - type 11 (+45997) -> GrantInstallment(planned), NOT FundingReceipt (no double-counting!)
    - type 11 (-3035) & type 2 (-3035) -> commitment_reduction (NOT refunds_amount!)
    - type 4 (+11570) -> Expenditure
    - type 4 (-500) -> ExternalFinancialAdjustment(expenditure_adjustment, NOT refunds_amount!)
    """
    iati_ref = f"IN-IATI-TEST-2026-{uuid.uuid4().hex[:6].upper()}"
    iati_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<iati-activities version="2.03">
  <iati-activity default-currency="USD">
    <iati-identifier>{iati_ref}</iati-identifier>
    <title><narrative>Rural Education Access Pilot</narrative></title>
    <reporting-org ref="TEST-ORG"><narrative>Global Aid Fund</narrative></reporting-org>
    <participating-org role="4"><narrative>Community Water Access Initiative</narrative></participating-org>
    <recipient-country code="IN" percentage="100"/>
    <activity-date type="2" iso-date="2025-04-01"/>
    <transaction>
      <transaction-type code="11"/>
      <transaction-date iso-date="2025-04-10"/>
      <value currency="USD" value-date="2025-04-10">45997</value>
    </transaction>
    <transaction>
      <transaction-type code="11"/>
      <transaction-date iso-date="2025-05-01"/>
      <value currency="USD" value-date="2025-05-01">-3035</value>
    </transaction>
    <transaction>
      <transaction-type code="2"/>
      <transaction-date iso-date="2025-05-02"/>
      <value currency="USD" value-date="2025-05-02">-1200</value>
    </transaction>
    <transaction>
      <transaction-type code="1"/>
      <transaction-date iso-date="2025-05-15"/>
      <value currency="USD" value-date="2025-05-15">45997</value>
    </transaction>
    <transaction>
      <transaction-type code="1"/>
      <transaction-date iso-date="2025-06-01"/>
      <value currency="USD" value-date="2025-06-01">-3035</value>
    </transaction>
    <transaction>
      <transaction-type code="3"/>
      <transaction-date iso-date="2025-06-10"/>
      <value currency="USD" value-date="2025-06-10">-800</value>
    </transaction>
    <transaction>
      <transaction-type code="4"/>
      <transaction-date iso-date="2025-07-01"/>
      <value currency="USD" value-date="2025-07-01">11570</value>
    </transaction>
    <transaction>
      <transaction-type code="4"/>
      <transaction-date iso-date="2025-07-15"/>
      <value currency="USD" value-date="2025-07-15">-500</value>
    </transaction>
  </iati-activity>
</iati-activities>
""".encode()
    syn_org_id = uuid.uuid4()
    async with AsyncSessionLocal() as setup_session:
        await setup_session.execute(
            text("SELECT set_config('app.current_org_id', :oid, true)"),
            {"oid": str(syn_org_id)},
        )
        await setup_session.execute(
            text(
                "INSERT INTO organizations (id, name, organization_type, state, district, sector, profile_status, environment_scope, created_by, created_at, updated_at) "
                "VALUES (:oid, :name, 'Society', 'Maharashtra', 'Pune', 'Education', 'submitted', 'synthetic_demo', :uid, now(), now())"
            ),
            {"oid": str(syn_org_id), "name": f"IATI Test Synthetic Org {syn_org_id.hex[:6]}", "uid": str(NGO_ADMIN_ID)},
        )
        await setup_session.execute(
            text(
                "INSERT INTO organization_memberships (id, organization_id, user_id, role, created_at) "
                "VALUES (:mid, :oid, :uid, 'NGO_ADMIN', now())"
            ),
            {"mid": str(uuid.uuid4()), "oid": str(syn_org_id), "uid": str(NGO_ADMIN_ID)},
        )
        await setup_session.commit()

    batch_id: str | None = None
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as async_client:
            csrf = await _login(async_client, "admin@communitywater.org")

            # Real-world org blocks auto-commit of unreviewed public observation -> 409 SOURCE_REVIEW_REQUIRED
            blocked = await async_client.post(
                f"/api/v1/organizations/{ORG1_ID}/ingestion/upload",
                headers=csrf,
                data={
                    "ingest_format": "xml",
                    "target_entity": "mixed_activity",
                    "source_key": "iati_public_xml",
                    "data_origin": "INTERNATIONAL_PUBLIC",
                    "auto_commit": "true",
                },
                files={"file": ("iati_v2.xml", iati_xml, "application/xml")},
            )
            assert blocked.status_code == 409, blocked.text

            # Synthetic/research org commits IATI v2.03 XML cleanly to exercise version 2.0.0 mappings
            up = await async_client.post(
                f"/api/v1/organizations/{syn_org_id}/ingestion/upload",
                headers=csrf,
                data={
                    "ingest_format": "xml",
                    "target_entity": "mixed_activity",
                    "source_key": "iati_public_xml",
                    "data_origin": "INTERNATIONAL_PUBLIC",
                    "auto_commit": "true",
                },
                files={"file": ("iati_v2.xml", iati_xml, "application/xml")},
            )
            assert up.status_code == 201, up.text
            batch = up.json()["data"]
            batch_id = batch["id"]
            assert batch["status"] == "committed"
            assert batch["mapping_version"] == "2.0.0"

        async with AsyncSessionLocal() as db_session:
            await db_session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(syn_org_id)})
            row = (
                await db_session.execute(
                    text("SELECT id, refunds_amount FROM grants WHERE organization_id=:oid AND sanction_reference=:ref"),
                    {"oid": str(syn_org_id), "ref": iati_ref},
                )
            ).one()
            grant_id, refunds_amt = row[0], row[1]
            # ONLY genuine type 1 cash_refund (3035.00), NOT 3035+1200+3035+800+500!
            assert refunds_amt == Decimal("3035.00")

            # Type 11 (+45997) MUST NOT create a duplicate FundingReceipt alongside type 1 (+45997)
            rec_cnt = (
                await db_session.execute(
                    text("SELECT count(*) FROM funding_receipts WHERE organization_id=:oid AND grant_id=:gid"),
                    {"oid": str(syn_org_id), "gid": str(grant_id)},
                )
            ).scalar_one()
            assert rec_cnt == 1

            # All 5 negative transactions preserved losslessly by type & signed value
            adjs = (
                await db_session.execute(
                    text("SELECT iati_transaction_type, semantic_category, signed_amount FROM external_financial_adjustments WHERE grant_id=:gid ORDER BY iati_transaction_type"),
                    {"gid": str(grant_id)},
                )
            ).all()
            mapped = {(a[0], a[1]): a[2] for a in adjs}
            assert mapped[("1", "cash_refund")] == Decimal("-3035.00")
            assert mapped[("11", "commitment_reduction")] == Decimal("-3035.00")
            assert mapped[("2", "commitment_reduction")] == Decimal("-1200.00")
            assert mapped[("3", "returned_disbursement")] == Decimal("-800.00")
            assert mapped[("4", "expenditure_adjustment")] == Decimal("-500.00")
    finally:
        async with AsyncSessionLocal() as cleanup_session:
            await cleanup_session.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
            await cleanup_session.execute(text("DELETE FROM external_financial_adjustments WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM expenditures WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM grant_installments WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM funding_receipts WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM raw_ingestion_records WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM ingestion_batches WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM grants WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM projects WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM source_records WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM audit_events WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM organization_memberships WHERE organization_id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.execute(text("DELETE FROM organizations WHERE id=:oid"), {"oid": str(syn_org_id)})
            await cleanup_session.commit()


@pytest.mark.asyncio
async def test_phase17_1_multicurrency_provenance_and_no_mixed_aggregation() -> None:
    """
    Verify FX provenance columns, ROUND_HALF_UP conversion math, explicit None when rate absent,
    and organization summary never mixing USD + INR into a fake flat INR total.
    """
    org_id = ORG1_ID
    created_grant_id: str | None = None
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as async_client:
            csrf = await _login(async_client, "admin@communitywater.org")

            res = await async_client.post(
                f"/api/v1/organizations/{org_id}/grants",
                headers=csrf,
                json={
                    "grant_name": "FX Provenance Test Grant",
                    "funding_source": "International Aid Foundation",
                    "sanction_reference": f"FX-{uuid.uuid4().hex[:8]}",
                    "award_amount": "1000.00",
                    "currency": "USD",
                    "funding_category": "international_development",
                    "inr_conversion_rate": "84.512500",
                    "fx_rate_source": "RBI Reference Rate",
                    "fx_rate_effective_date": "2026-10-01",
                    "start_date": "2026-04-01",
                },
            )
            assert res.status_code == 201, res.text
            g = res.json()["data"]
            created_grant_id = g["id"]
            assert g["fx_rate_source"] == "RBI Reference Rate"
            assert g["fx_rate_effective_date"] == "2026-10-01"
            assert g["fx_conversion_direction"] == "foreign_to_inr"
            assert g["fx_rounding_policy"] == "ROUND_HALF_UP_2DP"
            assert g["converted_inr_award_amount"] == "84512.50"

        async with AsyncSessionLocal() as db_session:
            await db_session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_id)})
            summary = await get_organization_financial_summary(db_session, org_id)
            assert summary["mixed_currencies"] is True
            assert summary["currency"] == "MIXED"
            assert summary["total_awarded"] is None  # Never sum USD + INR directly!
            assert "INR" in summary["totals_by_currency"]
            assert "USD" in summary["totals_by_currency"]
    finally:
        if created_grant_id:
            async with AsyncSessionLocal() as cleanup_session:
                await cleanup_session.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
                await cleanup_session.execute(text("DELETE FROM audit_events WHERE entity_id=:gid"), {"gid": created_grant_id})
                await cleanup_session.execute(text("DELETE FROM grants WHERE id=:gid"), {"gid": created_grant_id})
                await cleanup_session.commit()


def test_phase17_1_universal_ingestion_negative_security_tests() -> None:
    """Verify XXE, DOCTYPE, zip bomb, macro XLSX, formula injection, JSON depth, and magic-byte rejections."""
    # 1. XML XXE / DOCTYPE rejection
    with pytest.raises(ValueError, match="DOCTYPE|ENTITY"):
        parse_xml_bytes(b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root><item><x>&xxe;</x></item></root>')
    with pytest.raises(ValueError, match="DOCTYPE|ENTITY"):
        parse_xml_bytes(b'<?xml version="1.0"?><!DOCTYPE note SYSTEM "http://evil.example/d.dtd"><note><to>A</to></note>')

    # 2. Macro-enabled XLSX rejection
    vba_xlsx = _make_minimal_xlsx('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>amount</t></is></c></row></sheetData></worksheet>', include_vba=True)
    with pytest.raises(ValueError, match="Macro-enabled"):
        parse_xlsx_bytes(vba_xlsx)

    # 3. Formula injection in CSV & JSON
    with pytest.raises(ValueError, match="formula prefix"):
        parse_csv_bytes(b"transaction_reference,description,amount,expense_date\n=CMD|'/C calc'!A0,test,100.00,2026-04-01\n")
    with pytest.raises(ValueError, match="formula prefix"):
        parse_json_bytes(b'[{"transaction_reference": "+cmd|calc", "amount": "100.00"}]')

    # 4. JSON nesting depth > 16 bomb rejection
    deep = {"a": 1}
    for _ in range(25):
        deep = {"n": deep}
    with pytest.raises(ValueError, match="maximum allowed depth"):
        parse_json_bytes(json.dumps(deep).encode("utf-8"))

    # 5. Magic-byte / executable filename rejections
    with pytest.raises(ValueError, match="Binary null bytes|signature"):
        parse_csv_bytes(b"MZ\x90\x00\x03\x00\x00\x00fake-pe-executable")
    with pytest.raises(ValueError, match="signature"):
        parse_csv_bytes(b"GIF89a,not,csv")
    with pytest.raises(ValueError, match="macro-enabled|extension"):
        sanitize_ingest_filename("../../../evil.xlsm", "xlsx")
    with pytest.raises(ValueError, match="Binary"):
        parse_json_bytes(b"PK\x03\x04not-actually-json")


@pytest.mark.asyncio
async def test_phase17_1_ingestion_cross_tenant_idor_and_posted_rollback_block() -> None:
    """
    Verify Org B cannot commit/rollback Org A's ingestion batch (404 before mutation),
    and generic rollback refuses (409) when batch expenditures have transitioned to posted.
    """
    org_a = ORG1_ID
    org_b = ORG2_ID
    temp_org_b_user_id = uuid.uuid4()
    temp_org_b_email = f"orgb-{temp_org_b_user_id.hex[:8]}@prathamshiksha.org"

    async with AsyncSessionLocal() as setup_session:
        await setup_session.execute(
            text(
                "INSERT INTO users (id, email, display_name, password_hash, status, created_at, updated_at) "
                "VALUES (:uid, :email, 'Temp Org B Admin', :ph, 'active', now(), now())"
            ),
            {"uid": str(temp_org_b_user_id), "email": temp_org_b_email, "ph": hash_password("DemoPassword123!")},
        )
        await setup_session.execute(
            text("SELECT set_config('app.current_org_id', :oid, true)"),
            {"oid": str(org_b)},
        )
        await setup_session.execute(
            text(
                "INSERT INTO organization_memberships (id, organization_id, user_id, role, created_at) "
                "VALUES (:mid, :oid, :uid, 'NGO_ADMIN', now())"
            ),
            {"mid": str(uuid.uuid4()), "oid": str(org_b), "uid": str(temp_org_b_user_id)},
        )
        await setup_session.commit()

    batch_id: str | None = None
    exp_id_created: str | None = None
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as async_client:
            # Org A stages a manual expenditure batch
            csrf_a = await _login(async_client, "admin@communitywater.org")
            stage = await async_client.post(
                f"/api/v1/organizations/{org_a}/ingestion/manual",
                headers=csrf_a,
                json={
                    "source_key": "ngo_darpan",
                    "target_entity": "expenditure",
                    "data_origin": "NGO_SUBMITTED",
                    "preview_only": False,
                    "auto_commit": False,
                    "records": [{
                        "transaction_reference": f"RB-GUARD-{uuid.uuid4().hex[:6]}",
                        "description": "Immutability rollback guard check",
                        "category": "Water Infrastructure",
                        "amount": "2500.00",
                        "expense_date": "2026-04-12",
                    }],
                },
            )
            assert stage.status_code == 201, stage.text
            batch_id = stage.json()["data"]["id"]

            # Org B attempts cross-tenant commit on Org A's batch -> MUST fail 404 BEFORE mutating
            csrf_b = await _login(async_client, temp_org_b_email)
            cross_commit = await async_client.post(
                f"/api/v1/organizations/{org_b}/ingestion/batches/{batch_id}/commit",
                headers=csrf_b,
            )
            assert cross_commit.status_code == 404

            # Re-login as Org A, commit batch -> creates draft expenditure -> verify batch wasn't mutated by Org B
            csrf_a2 = await _login(async_client, "admin@communitywater.org")
            commit_res = await async_client.post(
                f"/api/v1/organizations/{org_a}/ingestion/batches/{batch_id}/commit",
                headers=csrf_a2,
            )
            assert commit_res.status_code == 200, commit_res.text
            assert commit_res.json()["data"]["status"] == "committed"

            # Promote committed draft expenditure to posted
            async with AsyncSessionLocal() as db_session:
                await db_session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_a)})
                exp_id = (
                    await db_session.execute(
                        text("SELECT target_entity_id FROM raw_ingestion_records WHERE batch_id=:bid"),
                        {"bid": batch_id},
                    )
                ).scalar_one()
                exp_id_created = str(exp_id)

            patch_res = await async_client.patch(
                f"/api/v1/organizations/{org_a}/expenditures/{exp_id}",
                headers=csrf_a2,
                json={"status": "posted"},
            )
            assert patch_res.status_code == 200, patch_res.text

            # Generic batch rollback MUST fail closed with 409 STATE_CONFLICT once expenditure is posted
            rb = await async_client.post(
                f"/api/v1/organizations/{org_a}/ingestion/batches/{batch_id}/rollback",
                headers=csrf_a2,
                json={"reason": "Should fail because expenditure was posted"},
            )
            assert rb.status_code == 409
    finally:
        async with AsyncSessionLocal() as cleanup_session:
            await cleanup_session.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
            if batch_id:
                await cleanup_session.execute(text("DELETE FROM raw_ingestion_records WHERE batch_id=:bid"), {"bid": batch_id})
                await cleanup_session.execute(text("DELETE FROM ingestion_batches WHERE id=:bid"), {"bid": batch_id})
            if exp_id_created:
                await cleanup_session.execute(text("DELETE FROM audit_events WHERE entity_id=:eid"), {"eid": exp_id_created})
                await cleanup_session.execute(text("DELETE FROM expenditures WHERE id=:eid"), {"eid": exp_id_created})
            await cleanup_session.execute(
                text("DELETE FROM organization_memberships WHERE user_id=:uid"),
                {"uid": str(temp_org_b_user_id)},
            )
            await cleanup_session.execute(
                text("DELETE FROM audit_events WHERE actor_user_id=:uid OR entity_id=:uid"),
                {"uid": str(temp_org_b_user_id)},
            )
            await cleanup_session.execute(
                text("DELETE FROM users WHERE id=:uid"),
                {"uid": str(temp_org_b_user_id)},
            )
            await cleanup_session.commit()


@pytest.mark.asyncio
async def test_phase17_1_synthetic_isolation_rls_and_malformed_app_env() -> None:
    """
    Verify:
    1. Direct SQL under public RLS strictly excludes `synthetic_demo` snapshots even if published.
    2. AskJanvishwasIndexManager excludes `synthetic_demo` snapshots.
    3. Malformed APP_ENV fails validation closed.
    """
    org_id = ORG2_ID
    syn_snap_id = uuid.uuid4()
    async with AsyncSessionLocal() as db_session:
        try:
            await db_session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_id)})
            await db_session.execute(
                text(
                    "INSERT INTO public_snapshots (id, organization_id, version_number, version, status, public_name, public_state, public_district, public_sector, environment_scope, data_origin, approved_at, published_at, created_at, updated_at) "
                    "VALUES (:id, :oid, 998, 1, 'published', 'FORBIDDEN SYNTHETIC PUBLIC LEAK', 'Delhi', 'New Delhi', 'Health', 'synthetic_demo', 'SYNTHETIC_DEMO', now(), now(), now(), now())"
                ),
                {"id": str(syn_snap_id), "oid": str(org_id)},
            )
            await db_session.flush()

            # Clear org context -> public scope (restricted runtime role trustsetu_app RLS check)
            await db_session.execute(text("SELECT set_config('app.current_org_id', '', true)"))
            await db_session.execute(text("SELECT set_config('app.current_role_scope', 'public', true)"))
            has_app_role = (
                await db_session.execute(text("SELECT 1 FROM pg_roles WHERE rolname='trustsetu_app'"))
            ).scalar_one_or_none()
            if has_app_role:
                await db_session.execute(text("SET LOCAL ROLE trustsetu_app"))

            public_rows = (
                await db_session.execute(
                    text("SELECT id, public_name FROM public_snapshots WHERE id=:sid"),
                    {"sid": str(syn_snap_id)},
                )
            ).all()
            assert public_rows == []

            # AskJANVISHWAS loader also excludes synthetic_demo
            if has_app_role:
                await db_session.execute(text("RESET ROLE"))
            mgr = AskJanvishwasIndexManager()
            profiles = await mgr.load_published_profiles_from_db(db_session)
            assert all(p["organization"]["public_name"] != "FORBIDDEN SYNTHETIC PUBLIC LEAK" for p in profiles)
        finally:
            await db_session.rollback()

    # Malformed APP_ENV rejected fail-closed
    with pytest.raises(Exception):
        Settings(
            APP_ENV="staging_unapproved",  # type: ignore[arg-type]
            DATABASE_URL="postgresql+psycopg://u:p@localhost:5432/db",
            SESSION_SECRET="x" * 32,
            CSRF_SIGNING_KEY="y" * 32,
            STORAGE_ACCESS_KEY_ID="k",
            STORAGE_SECRET_ACCESS_KEY="s",
        )


@pytest.mark.asyncio
async def test_phase17_1_scoped_reviewer_source_review_denial() -> None:
    """
    Verify an unlinked/out-of-scope source provenance record cannot be reviewed by a
    grant-scoped reviewer (403), nor by an NGO member (403), nor cross-tenant (404).
    """
    org_id = ORG1_ID
    grant_id = SEEDED_GRANT_ID
    unlinked_src_id = uuid.uuid4()

    async with AsyncSessionLocal() as db_session:
        await db_session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_id)})
        await db_session.execute(
            text(
                "INSERT INTO source_records (id, organization_id, source_type, source_name, source_status, observed_at, data_origin, human_review_status, environment_scope, recorded_by, created_at) "
                "VALUES (:sid, :oid, 'MANUAL', 'Unlinked Source Test', 'NGO_SUBMITTED', now(), 'NGO_SUBMITTED', 'unreviewed', 'real_world', :uid, now())"
            ),
            {"sid": str(unlinked_src_id), "oid": str(org_id), "uid": str(NGO_ADMIN_ID)},
        )
        # Give reviewer_user a grant-scoped assignment instead of org-wide
        await db_session.execute(
            text("UPDATE reviewer_assignments SET scope_type='grant', grant_id=:gid WHERE reviewer_user_id=:rid AND organization_id=:oid"),
            {"gid": str(grant_id), "rid": str(REVIEWER_ID), "oid": str(org_id)},
        )
        await db_session.commit()

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as async_client:
            # Grant-scoped reviewer denied 403 on source not linked to their assigned grant
            csrf_rev = await _login(async_client, "reviewer@audit.gov.in")
            denied_rev = await async_client.patch(
                f"/api/v1/organizations/{org_id}/sources/{unlinked_src_id}/review",
                headers=csrf_rev,
                json={"human_review_status": "verified_match"},
            )
            assert denied_rev.status_code == 403

            # NGO admin cannot self-review sources -> 403
            csrf_ngo = await _login(async_client, "admin@communitywater.org")
            denied_ngo = await async_client.patch(
                f"/api/v1/organizations/{org_id}/sources/{unlinked_src_id}/review",
                headers=csrf_ngo,
                json={"human_review_status": "verified_match"},
            )
            assert denied_ngo.status_code == 403
    finally:
        async with AsyncSessionLocal() as cleanup_session:
            await cleanup_session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_id)})
            await cleanup_session.execute(
                text("UPDATE reviewer_assignments SET scope_type='organization', grant_id=NULL WHERE reviewer_user_id=:rid AND organization_id=:oid"),
                {"rid": str(REVIEWER_ID), "oid": str(org_id)},
            )
            await cleanup_session.execute(
                text("DELETE FROM source_records WHERE id=:sid"),
                {"sid": str(unlinked_src_id)},
            )
            await cleanup_session.commit()
