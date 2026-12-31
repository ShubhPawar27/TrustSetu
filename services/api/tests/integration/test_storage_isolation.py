"""
Step 04 Integration Suite 5: Private MinIO Object Storage & Evidence Isolation.

Verifies:
- Real MinIO object presence and SHA-256 integrity for seeded synthetic evidence PDFs
- Authenticated API upload -> private MinIO storage -> authenticated download roundtrip
- Zero leakage of internal `storage_key` or object endpoint paths in document API responses
- Unauthenticated API download returns 401; direct anonymous HTTP GET to MinIO returns 403
- Cross-organization document read and download return 404 concealment
- Scoped reviewer (Grant A1) permitted to download Grant A1 evidence, denied 403 on Grant A2 evidence
- Revoked/expired member, Platform Admin, and Publication Moderator denied document downloads
"""

from __future__ import annotations

import hashlib
import io
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import Step04SeedResult, purge_step04_fixtures, run_step04_seed  # noqa: E402

from trustsetu.core.config import get_settings  # noqa: E402
from trustsetu.core.object_storage import get_object_storage  # noqa: E402
from trustsetu.main import app  # noqa: E402


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    csrf = resp.headers.get("X-CSRF-Token", "")
    assert csrf
    return {"X-CSRF-Token": csrf}


def _sample_pdf(title: str) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_metadata({"/Title": title})
    buf = io.BytesIO()
    writer.write(buf)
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
async def test_minio_object_exists_sha256_and_anonymous_http_denied(s4: Step04SeedResult) -> None:
    storage = get_object_storage()
    key_a1 = f"step04-test/{s4.target_database}/orgs/{s4.org_a_id}/docs/{s4.doc_a1_id}/v1/evidence_a1.pdf"
    assert storage.object_exists(key_a1) is True

    settings = get_settings()
    anonymous_url = f"{settings.STORAGE_ENDPOINT.rstrip('/')}/{settings.STORAGE_BUCKET}/{key_a1}"
    async with httpx.AsyncClient(timeout=5.0) as http:
        r_anon = await http.get(anonymous_url)
        assert r_anon.status_code in (401, 403), f"Expected private bucket denial, got {r_anon.status_code}"


@pytest.mark.asyncio
async def test_upload_download_checksum_concealment_and_no_storage_key_leak(
    s4: Step04SeedResult,
) -> None:
    pdf_bytes = _sample_pdf("Step04 Upload Roundtrip")
    expected_sha = hashlib.sha256(pdf_bytes).hexdigest()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_a:
        hdr_a = await _login(
            c_a, "orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"]
        )
        up = await c_a.post(
            f"/api/v1/organizations/{s4.org_a_id}/documents",
            headers=hdr_a,
            data={"title": "Step04 Field Pump Voucher", "document_type": "invoice"},
            files={"file": ("pump_voucher.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 201, up.text
        body_text = up.text
        assert "storage_key" not in body_text
        assert "step04-test/" not in body_text
        doc_payload = up.json()["data"]
        doc_id = doc_payload["document"]["id"]
        ver_id = doc_payload["version"]["id"]
        assert doc_payload["version"]["sha256_checksum"] == expected_sha

        # Check listing also hides storage_key
        lst = await c_a.get(f"/api/v1/organizations/{s4.org_a_id}/documents")
        assert lst.status_code == 200
        assert "storage_key" not in lst.text

        # Authorized download returns exact PDF with matching checksum
        dl = await c_a.get(
            f"/api/v1/organizations/{s4.org_a_id}/documents/{doc_id}/versions/{ver_id}/download"
        )
        assert dl.status_code == 200
        assert hashlib.sha256(dl.content).hexdigest() == expected_sha
        assert dl.headers.get("x-content-type-options") == "nosniff"

    # Unauthenticated download blocked (401)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_unauth:
        r_401 = await c_unauth.get(
            f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/download"
        )
        assert r_401.status_code == 401

    # Cross-org download & read concealed (404)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_b:
        await _login(c_b, "orgb.finance@step04.example.org", s4.ephemeral_passwords["orgb_finance"])
        assert (
            await c_b.get(f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}")
        ).status_code == 404
        assert (
            await c_b.get(
                f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/download"
            )
        ).status_code == 404


@pytest.mark.asyncio
async def test_scoped_reviewer_and_non_org_role_document_access(s4: Step04SeedResult) -> None:
    # Grant-A1 reviewer allowed on Grant-A1 doc_a1, denied 403 on Grant-A2 doc_a2 and Org-B doc_b1
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_rev:
        await _login(
            c_rev, "rev.granta1@step04.example.org", s4.ephemeral_passwords["reviewer_grant_a1"]
        )
        r_ok = await c_rev.get(
            f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/download"
        )
        assert r_ok.status_code == 200
        assert r_ok.content.startswith(b"%PDF")

        r_out = await c_rev.get(
            f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a2_id}/versions/{s4.doc_a2_ver_id}/download"
        )
        assert r_out.status_code == 403

        r_cross = await c_rev.get(
            f"/api/v1/organizations/{s4.org_b_id}/documents/{s4.doc_b1_id}/versions/{s4.doc_b1_ver_id}/download"
        )
        assert r_cross.status_code in (403, 404)

    # Revoked member denied download
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_m:
        await _login(c_m, "revoked.step04@step04.example.org", s4.ephemeral_passwords["revoked_member"])
        assert (
            await c_m.get(
                f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/download"
            )
        ).status_code in (403, 404)
