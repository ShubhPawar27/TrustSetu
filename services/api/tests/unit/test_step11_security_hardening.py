"""
Step 11 Defensive Security Hardening Regression Tests.

Verifies:
1. Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
   `Permissions-Policy`, `Cross-Origin-Opener-Policy`) on API responses.
2. Universal ingestion router invokes `run_malware_scan` before parsing uploaded files.
3. ProofExtract blocks `not_scanned` documents whenever `MALWARE_SCAN_POLICY=clamav_required`.
4. `apps/web/nginx.conf` declares Content-Security-Policy & frame-ancestors 'none'.
5. `infrastructure/clamav/docker-compose.clamav.yml` pins version and binds loopback only.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from trustsetu.core.errors import AppError
from trustsetu.main import app
from trustsetu.modules.ingestion import router as ingestion_router
from trustsetu.modules.proofextract import service as pe_service

REPO_ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.asyncio
async def test_api_security_headers_present_on_health() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in (resp.headers.get("Permissions-Policy") or "")
    assert resp.headers.get("Cross-Origin-Opener-Policy") == "same-origin"
    assert "X-Request-ID" in resp.headers


def test_ingestion_router_wires_malware_scan() -> None:
    assert hasattr(ingestion_router, "run_malware_scan")
    src = Path(ingestion_router.__file__).read_text(encoding="utf-8")
    assert "run_malware_scan(raw_bytes)" in src
    assert src.index("run_malware_scan(raw_bytes)") < src.index("parse_raw_payload(")


@pytest.mark.asyncio
async def test_proofextract_blocks_unscanned_when_clamav_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pe_service, "assert_proofextract_enabled", lambda: None)
    monkeypatch.setattr(pe_service, "_enforce_rate_limit", lambda _oid: None)
    monkeypatch.setattr(
        pe_service,
        "get_settings",
        lambda: SimpleNamespace(
            MALWARE_SCAN_POLICY="clamav_required",
            PROOFEXTRACT_PREPROCESS_PROFILE="contrast_deskew",
        ),
    )

    fake_doc = SimpleNamespace(id=None)
    fake_ver = SimpleNamespace(
        processing_status="ready",
        scan_status="not_scanned",
        sha256_checksum="a" * 64,
    )
    res_doc = MagicMock()
    res_doc.scalar_one_or_none.return_value = fake_doc
    res_ver = MagicMock()
    res_ver.scalar_one_or_none.return_value = fake_ver
    fake_db = MagicMock()
    fake_db.execute = AsyncMock(side_effect=[res_doc, res_ver])

    from uuid import uuid4

    from trustsetu.modules.proofextract.schemas import InitiateExtractionRequest

    with pytest.raises(AppError) as exc:
        await pe_service.initiate_extraction(
            fake_db,
            organization_id=uuid4(),
            document_id=uuid4(),
            version_id=uuid4(),
            actor_id=uuid4(),
            payload=InitiateExtractionRequest(),
        )
    assert exc.value.status_code == 503


def test_nginx_csp_and_clamav_compose_loopback_hardening() -> None:
    nginx = (REPO_ROOT / "apps" / "web" / "nginx.conf").read_text(encoding="utf-8")
    assert "Content-Security-Policy" in nginx
    assert "frame-ancestors 'none'" in nginx
    assert "Permissions-Policy" in nginx
    assert "Cross-Origin-Opener-Policy" in nginx

    clamav = (REPO_ROOT / "infrastructure" / "clamav" / "docker-compose.clamav.yml").read_text(encoding="utf-8")
    assert "clamav/clamav:1.4" in clamav
    assert "127.0.0.1:3310:3310" in clamav
    assert "no-new-privileges:true" in clamav
    assert "mem_limit:" in clamav
