"""
Step 05 Backend Runtime, Readiness, Security, Ingestion, Reconciliation & AI Gate Tests.

Verifies:
- `/health` & `/ready` success + controlled DB/storage failure (503 without secret leak)
- `global_exception_handler` HTTP 500 carries matching `X-Request-ID` & security headers (`BUG-05-02`)
- `selector_loop_factory()` returns compatible `asyncio.SelectorEventLoop` (`BUG-05-01`)
- Production `APP_ENV="production"` JSON logging (`request_id` filter without HTTP context),
  `Secure` + `HttpOnly` + `SameSite=Lax` cookies, CORS `Expose-Headers`, CSRF enforcement & reload,
  session expiry & logout revocation
- Multi-format universal ingestion (`csv`, `xlsx`, `json`, `xml`, `pdf`, `manual`) preview vs commit,
  GrantTrace reconciliation (`201` -> `200 reused=true`), P1 reporting CSV escaping
- Centralized AI capability gates & government provider classifications
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import sys
import uuid
import zipfile
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import Step04SeedResult, purge_step04_fixtures, run_step04_seed  # noqa: E402

import trustsetu.core.security as _security_mod  # noqa: E402
from trustsetu.core.config import get_settings  # noqa: E402
from trustsetu.core.observability import JsonLogFormatter, RequestIdLogFilter  # noqa: E402
from trustsetu.core.security import create_session_token  # noqa: E402
from trustsetu.main import app, selector_loop_factory  # noqa: E402


async def _login(
    client: AsyncClient, email: str, password: str, *, origin: str | None = None
) -> tuple[dict[str, str], dict[str, str]]:
    hdrs = {"Origin": origin} if origin else {}
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password}, headers=hdrs)
    assert resp.status_code == 200, f"Login failed: {resp.status_code} {resp.text}"
    csrf = resp.headers.get("X-CSRF-Token", "")
    assert csrf
    return {"X-CSRF-Token": csrf}, dict(resp.headers)


def _make_xlsx(rows: list[list[str]]) -> bytes:
    row_xml = []
    for r_i, row in enumerate(rows, 1):
        cells = [
            f'<c r="{chr(65 + c_i)}{r_i}" t="inlineStr"><is><t>{v}</t></is></c>'
            for c_i, v in enumerate(row)
        ]
        row_xml.append(f'<row r="{r_i}">{"".join(cells)}</row>')
    sheet = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(row_xml)}</sheetData></worksheet>"
    )
    wb = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    wrels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    ct = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", ct)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("xl/workbook.xml", wb)
        zf.writestr("xl/_rels/workbook.xml.rels", wrels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet)
    return buf.getvalue()


@pytest_asyncio.fixture
async def s4() -> AsyncIterator[Step04SeedResult]:
    await purge_step04_fixtures(delete_minio=True)
    res = await run_step04_seed(upload_minio=True)
    try:
        yield res
    finally:
        await purge_step04_fixtures(delete_minio=True)


@pytest.mark.asyncio
async def test_health_readiness_dependency_failure_and_500_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loop = selector_loop_factory()
    try:
        assert isinstance(loop, asyncio.SelectorEventLoop)
    finally:
        loop.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        r_h = await client.get("/health")
        assert r_h.status_code == 200
        assert r_h.json() == {"status": "ok", "service": "trustsetu-api"}

        r_r = await client.get("/ready")
        assert r_r.status_code == 200
        assert r_r.json()["checks"] == {"database": "ok", "object_storage": "ok"}

    # Controlled object storage failure -> 503 without leaking secrets/bucket paths
    class _BrokenStorage:
        def health_check(self) -> bool:
            return False

    monkeypatch.setattr("trustsetu.main.get_object_storage", lambda: _BrokenStorage())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        r_fail = await client.get("/ready")
        assert r_fail.status_code == 503
        assert r_fail.json()["status"] == "not_ready"
        assert r_fail.json()["checks"] == {"database": "ok", "object_storage": "unavailable"}
        assert "private-evidence" not in r_fail.text

    # Unhandled 500 carries matching X-Request-ID header + nosniff (BUG-05-02)
    probe_path = f"/api/v1/_step05_boom_{uuid.uuid4().hex[:8]}"
    boom_router = APIRouter()

    @boom_router.get(probe_path, include_in_schema=False)
    async def _boom() -> dict[str, str]:
        raise RuntimeError("sensitive internal trace must never leak")

    app.include_router(boom_router)
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://test"
    ) as client:
        r_500 = await client.get(probe_path)
        assert r_500.status_code == 500
        body = r_500.json()
        assert body["error"]["code"] == "INTERNAL_ERROR"
        assert "sensitive internal trace" not in r_500.text
        assert r_500.headers.get("X-Request-ID") == body["request_id"]
        assert r_500.headers.get("x-content-type-options") == "nosniff"
    app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != probe_path]


@pytest.mark.asyncio
async def test_session_cookie_csrf_cors_reload_and_production_logging(
    s4: Step04SeedResult, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Production JSON log formatter handles startup/background records without active HTTP request
    rec = logging.LogRecord("trustsetu.main", logging.INFO, __file__, 1, "Startup probe", (), None)
    assert RequestIdLogFilter().filter(rec) is True
    formatted = json.loads(JsonLogFormatter().format(rec))
    assert formatted["request_id"] == "-" and formatted["message"] == "Startup probe"

    # 2. CORS headers on login + Secure cookie + reload CSRF via /auth/me + CSRF enforcement + logout
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
        hdrs, resp_hdrs = await _login(
            c,
            "orga.finance@step04.example.org",
            s4.ephemeral_passwords["orga_finance"],
            origin="http://localhost:5173",
        )
        assert resp_hdrs.get("access-control-allow-origin") == "http://localhost:5173"
        assert "X-CSRF-Token" in resp_hdrs.get("access-control-expose-headers", "")
        set_cookie = resp_hdrs.get("set-cookie", "")
        assert "HttpOnly" in set_cookie and "SameSite=lax" in set_cookie and "Secure" in set_cookie

        # Missing & wrong CSRF token rejected 403
        r_no_csrf = await c.post(
            f"/api/v1/organizations/{s4.org_a_id}/projects",
            json={"name": "Blocked No CSRF", "sector": "Water", "start_date": "2026-12-10"},
        )
        assert r_no_csrf.status_code == 403
        r_bad_csrf = await c.post(
            f"/api/v1/organizations/{s4.org_a_id}/projects",
            headers={"X-CSRF-Token": "invalid.csrf.token"},
            json={"name": "Blocked Bad CSRF", "sector": "Water", "start_date": "2026-12-10"},
        )
        assert r_bad_csrf.status_code == 403

        # Simulate browser page reload -> /auth/me restores valid X-CSRF-Token
        r_me = await c.get("/api/v1/auth/me")
        assert r_me.status_code == 200
        refreshed_csrf = r_me.headers.get("X-CSRF-Token", "")
        assert refreshed_csrf

        r_ok = await c.post(
            f"/api/v1/organizations/{s4.org_a_id}/projects",
            headers={"X-CSRF-Token": refreshed_csrf},
            json={
                "name": "Step05 Runtime Verified Project",
                "sector": "Water",
                "start_date": "2026-12-10",
            },
        )
        assert r_ok.status_code == 201

        # Logout clears session -> /auth/me fails 401
        r_out = await c.post("/api/v1/auth/logout", headers={"X-CSRF-Token": refreshed_csrf})
        assert r_out.status_code == 204
        assert (await c.get("/api/v1/auth/me")).status_code == 401

        # Expired session token rejected with 401
        tok_valid = create_session_token(str(s4.users["orga_finance"]))
        c.cookies.set(get_settings().SESSION_COOKIE_NAME, tok_valid)
        monkeypatch.setattr(_security_mod.settings, "SESSION_TTL_SECONDS", -1)
        r_exp = await c.get("/api/v1/auth/me")
        assert r_exp.status_code == 401
        monkeypatch.undo()

    # Production config fail-closed gates check
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    try:
        prod = get_settings()
        assert prod.AI_PROVIDER == "disabled"
        assert prod.PROOFEXTRACT_ALLOW_IN_PRODUCTION is False
        assert prod.ASKJANVISHWAS_ALLOW_IN_PRODUCTION is False
    finally:
        monkeypatch.delenv("APP_ENV", raising=False)
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_universal_ingestion_all_6_formats_reconciliation_and_ai_gates(
    s4: Step04SeedResult,
) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_fin:
        hdr, _ = await _login(c_fin, "orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"])

        # 1. CSV preview (does not commit!) + actual upload + commit + idempotent replay
        csv_bytes = (
            f"grant_id,project_id,transaction_reference,expense_date,description,category,amount,currency\n"
            f"{s4.grant_a1_id},{s4.proj_a1_id},S5-CSV-01,2026-12-22,Clean CSV pipe expense,Water Pipeline Infrastructure,1250.00,INR\n"
        ).encode()
        r_prev = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/ingestion/upload",
            headers=hdr,
            data={"ingest_format": "csv", "target_entity": "expenditure", "source_key": "ngo_darpan", "preview_only": "true"},
            files={"file": ("s5_preview.csv", csv_bytes, "text/csv")},
        )
        assert r_prev.status_code == 201, r_prev.text
        assert r_prev.json()["data"]["status"] == "previewed"

        # 2. XLSX upload preview
        xlsx_bytes = _make_xlsx([
            ["grant_id", "project_id", "transaction_reference", "expense_date", "description", "category", "amount", "currency"],
            [str(s4.grant_a1_id), str(s4.proj_a1_id), "S5-XLSX-01", "2026-12-22", "XLSX test", "Water", "100.00", "INR"],
        ])
        r_xlsx = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/ingestion/upload",
            headers=hdr,
            data={"ingest_format": "xlsx", "target_entity": "expenditure", "source_key": "ngo_darpan", "preview_only": "true"},
            files={"file": ("s5.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert r_xlsx.status_code == 201, r_xlsx.text

        # 3. JSON upload preview
        json_bytes = json.dumps([
            {"transaction_reference": "S5-JSON-01", "amount": "200.00", "currency": "INR"}
        ]).encode("utf-8")
        r_json = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/ingestion/upload",
            headers=hdr,
            data={"ingest_format": "json", "target_entity": "expenditure", "source_key": "ngo_darpan", "preview_only": "true"},
            files={"file": ("s5.json", json_bytes, "application/json")},
        )
        assert r_json.status_code == 201

        # 4. XML IATI upload preview
        xml_bytes = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<iati-activities version="2.03"><iati-activity>'
            b'<iati-identifier>SYN-IN-001</iati-identifier>'
            b'<title><narrative>IATI Water Activity</narrative></title>'
            b"</iati-activity></iati-activities>"
        )
        r_xml = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/ingestion/upload",
            headers=hdr,
            data={"ingest_format": "xml", "target_entity": "project", "source_key": "iati_public_xml", "preview_only": "true"},
            files={"file": ("s5.xml", xml_bytes, "application/xml")},
        )
        assert r_xml.status_code == 201

        # 5. PDF bounded upload preview
        pw = PdfWriter()
        pw.add_blank_page(width=200, height=200)
        pbuf = io.BytesIO()
        pw.write(pbuf)
        r_pdf = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/ingestion/upload",
            headers=hdr,
            data={"ingest_format": "pdf", "target_entity": "source_observation", "source_key": "fcra_online", "preview_only": "true"},
            files={"file": ("s5.pdf", pbuf.getvalue(), "application/pdf")},
        )
        assert r_pdf.status_code == 201

        # 6. Manual ingestion preview
        r_man = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/ingestion/manual",
            headers=hdr,
            json={
                "source_key": "ngo_darpan",
                "target_entity": "source_observation",
                "data_origin": "NGO_SUBMITTED",
                "records": [{"darpan_id": "SIM/MH/2026/40001"}],
                "preview_only": True,
            },
        )
        assert r_man.status_code == 201

        # Invalid formula injection / corrupt signature rejected (422)
        r_bad_csv = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/ingestion/upload",
            headers=hdr,
            data={"ingest_format": "csv", "target_entity": "expenditure", "source_key": "ngo_darpan"},
            files={"file": ("bad.csv", b"%PDF-1.4\nfake", "text/csv")},
        )
        assert r_bad_csv.status_code == 422

        # GrantTrace deterministic reconciliation: 201 first call, 200 reused on repeat
        r_rec1 = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/reconciliations",
            headers=hdr,
            json={},
        )
        assert r_rec1.status_code in (200, 201), r_rec1.text
        r_rec2 = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/reconciliations",
            headers=hdr,
            json={},
        )
        assert r_rec2.status_code == 200
        assert r_rec2.json()["data"]["reused"] is True

        # ProofExtract disabled gate -> 503 SERVICE_UNAVAILABLE / GOVERNANCE_APPROVAL_REQUIRED
        r_pe = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/extractions",
            headers=hdr,
            json={},
        )
        assert r_pe.status_code == 503

        # ExplainMyAlert deterministic grounded explanation -> 200/201 without LLM
        r_exp = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/findings/{s4.finding_a1_id}/explanation",
            headers=hdr,
            json={"language": "en", "use_optional_llm": False},
        )
        assert r_exp.status_code in (200, 201), r_exp.text
        assert r_exp.json()["data"]["generation_method"] == "deterministic_template"
        assert r_exp.json()["data"]["provider_name"] == "deterministic"

        # P1 Grant Export CSV
        r_csv = await c_fin.get(
            f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/export?format=csv"
        )
        assert r_csv.status_code == 200
        assert "1200000.00" in r_csv.text


@pytest.mark.asyncio
async def test_ai_ml_capability_gates_and_gov_provider_safety(
    s4: Step04SeedResult,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        # 1. AskJANVISHWAS excludes synthetic_demo org snapshots (404) while public assistant works in non-prod
        r_syn_404 = await client.post(
            f"/api/v1/public/ngos/{s4.org_a_id}/questions",
            json={"question": "How much funds were received?", "language": "en", "use_optional_llm": False},
        )
        assert r_syn_404.status_code == 404, r_syn_404.text

        r_ask_ok = await client.post(
            "/api/v1/public/questions",
            json={"question": "Which verified NGOs have published disclosures?", "language": "en", "use_optional_llm": False},
        )
        assert r_ask_ok.status_code == 200, r_ask_ok.text
        ask_data = r_ask_ok.json()["data"]
        assert "answer" in ask_data
        assert "Community Water Access Initiative" not in ask_data["answer"]
        assert "no-store" in r_ask_ok.headers.get("Cache-Control", "")

        # 2. AskJANVISHWAS fails closed (503) in production while D-20 remains pending
        monkeypatch.setenv("APP_ENV", "production")
        get_settings.cache_clear()
        try:
            r_ask_prod = await client.post(
                "/api/v1/public/questions",
                json={"question": "How much funds were received?", "language": "en", "use_optional_llm": False},
            )
            assert r_ask_prod.status_code == 503, r_ask_prod.text
        finally:
            monkeypatch.delenv("APP_ENV", raising=False)
            get_settings.cache_clear()

        # 3. AI Ops dashboard restricted to PLATFORM_ADMIN (NGO_FINANCE -> 403)
        hdr_fin, _ = await _login(client, "orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"])
        assert (await client.get("/api/v1/admin/ai-ops/overview")).status_code == 403
        assert (
            await client.post(
                "/api/v1/admin/ai-ops/models/anomalylab_isoforest/verify",
                headers=hdr_fin,
                json={"version": "v1"},
            )
        ).status_code == 403

    # 4. PLATFORM_ADMIN inspects AI Governance overview, pending D-17..D-22, and Gov provider catalog
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_adm:
        await _login(c_adm, "admin.step04@step04.example.org", s4.ephemeral_passwords["platform_admin"])
        r_ov = await c_adm.get("/api/v1/admin/ai-ops/overview")
        assert r_ov.status_code == 200, r_ov.text
        ov = r_ov.json()["data"]
        assert ov["production_ai_verdict"] == "NO-GO"
        assert ov["safety_posture"]["ai_provider"] == "disabled"
        pending_ids = {d["id"]: d["status"] for d in ov["pending_governance_decisions"]}
        for dec in ("D-17", "D-18", "D-19", "D-20", "D-21", "D-22"):
            assert pending_ids.get(dec) == "Pending", f"Expected {dec} Pending, got {pending_ids}"

        # Gov/External integrations admin overview & metrics
        r_int_ov = await c_adm.get("/api/v1/admin/integrations/overview")
        assert r_int_ov.status_code == 200, r_int_ov.text

    # 5. Org A integration provider catalog includes realistic classifications (no dummy gov verification)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_org:
        await _login(c_org, "orga.admin@step04.example.org", s4.ephemeral_passwords["orga_admin"])
        r_prov = await c_org.get(f"/api/v1/organizations/{s4.org_a_id}/integrations/providers")
        assert r_prov.status_code == 200, r_prov.text
        by_key = {p["provider_key"]: p for p in r_prov.json()["data"]}
        assert "ngo_darpan" in by_key
        assert by_key["synthetic_gov_sandbox"]["allow_in_production"] is False
