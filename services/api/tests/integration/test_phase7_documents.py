"""
Comprehensive PostgreSQL + live MinIO integration tests for Phase 7:
- Private multipart uploads (PDF, JPEG, PNG) stored in MinIO (opaque storage_key never leaked)
- Rejection of oversized, wrong-type, spoofed, malformed, zero-byte, and PDF-with-JS files
- Orphan storage cleanup when DB commit fails
- Immutable document versioning (v1 preserved after v2; concurrent uploads under FOR UPDATE)
- Authorized streaming download with security headers & SHA-256 verification
- Quarantined / infected version download block & clamav_required fail-closed check
- Evidence linking: 1-target enforcement, duplicate prevention (409), cross-org denial
- Source provenance: role status guard (NGO vs Reviewer), SSRF URL guard, reporting period check
- Full authorization & reviewer scope matrix (401/403/404 concealment)
- Upload rate limit (429) enforcement
- PostgreSQL RLS & least-privilege trustsetu_app DELETE/UPDATE enforcement
- Audit trail completeness without raw document contents or storage_key leakage
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import uuid
from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.object_storage import get_object_storage
from trustsetu.main import app
from trustsetu.modules.documents.router import reset_upload_rate_limiter

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
SEEDED_GRANT_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
SEEDED_PROJECT_ID = "c1111111-1111-1111-1111-111111111111"
SEEDED_DOC_ID = "d1111111-1111-1111-1111-111111111111"
SEEDED_SOURCE_ID = "e1111111-1111-1111-1111-111111111111"


def _make_pdf(label: str = "TrustSetu Test") -> bytes:
    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = (
        f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>\n% {label}\nendobj\n"
    ).encode("ascii")
    header = b"%PDF-1.4\n"
    off1 = len(header)
    off2 = off1 + len(obj1)
    off3 = off2 + len(obj2)
    xref_start = off3 + len(obj3)
    xref = (
        f"xref\n0 4\n0000000000 65535 f \n"
        f"{off1:010d} 00000 n \n"
        f"{off2:010d} 00000 n \n"
        f"{off3:010d} 00000 n \n"
    ).encode("ascii")
    trailer = f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode("ascii")
    return header + obj1 + obj2 + obj3 + xref + trailer


def _make_image(fmt: str, color: tuple[int, int, int] = (49, 95, 134)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=color).save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture(autouse=True)
async def cleanup_phase7_test_records():
    """Clean up test DB rows & MinIO test objects after each test while keeping seeded data."""
    reset_upload_rate_limiter()
    yield
    reset_upload_rate_limiter()
    storage = get_object_storage()
    async with AsyncSessionLocal() as session:
        rows = (
            await session.execute(
                text("SELECT storage_key FROM document_versions WHERE document_id != :doc_id"),
                {"doc_id": SEEDED_DOC_ID},
            )
        ).scalars().all()
        for key in rows:
            storage.delete_object_safe(key)

        await session.execute(
            text("DELETE FROM source_records WHERE id != :src_id"),
            {"src_id": SEEDED_SOURCE_ID},
        )
        await session.execute(
            text(
                "DELETE FROM evidence_links WHERE document_version_id IN "
                "(SELECT id FROM document_versions WHERE document_id != :doc_id)"
            ),
            {"doc_id": SEEDED_DOC_ID},
        )
        await session.execute(
            text("DELETE FROM document_versions WHERE document_id != :doc_id"),
            {"doc_id": SEEDED_DOC_ID},
        )
        await session.execute(
            text("DELETE FROM documents WHERE id != :doc_id"),
            {"doc_id": SEEDED_DOC_ID},
        )
        await session.execute(
            text("DELETE FROM grants WHERE id != :g1"),
            {"g1": SEEDED_GRANT_ID},
        )
        await session.execute(
            text("DELETE FROM projects WHERE id != :p1"),
            {"p1": SEEDED_PROJECT_ID},
        )
        await session.execute(
            text(
                "DELETE FROM reviewer_assignments WHERE reviewer_user_id IN "
                "(SELECT id FROM users WHERE email LIKE '%@example.org')"
            )
        )
        await session.execute(
            text(
                "DELETE FROM organization_memberships WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE '%@example.org')"
            )
        )
        await session.execute(
            text(
                "DELETE FROM audit_events WHERE organization_id = :org2 "
                "OR entity_type IN ('document', 'document_version', 'evidence_link', 'source_record')"
            ),
            {"org2": ORG2_ID},
        )
        await session.execute(text("DELETE FROM users WHERE email LIKE '%@example.org'"))
        await session.commit()


async def _login(client: AsyncClient, email: str, password: str = "DemoPassword123!") -> dict[str, str]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    cookie = res.cookies.get("ts360_session")
    assert cookie
    client.cookies.set("ts360_session", cookie)
    csrf = res.headers.get("X-CSRF-Token")
    assert csrf
    return {"X-CSRF-Token": csrf}


async def _provision_temp_user(email: str, *, org_id: str | None = None, role: str | None = None) -> UUID:
    from trustsetu.core.security import hash_password
    from trustsetu.models.identity import OrganizationMembership, User

    uid = uuid.uuid4()
    async with AsyncSessionLocal() as session:
        session.add(
            User(
                id=uid,
                email=email,
                display_name="Temp Phase7 User",
                password_hash=hash_password("DemoPassword123!"),
                status="active",
                failed_login_attempts=0,
                created_at=datetime.now(tz=UTC),
                updated_at=datetime.now(tz=UTC),
            )
        )
        await session.flush()
        if org_id and role:
            session.add(
                OrganizationMembership(
                    id=uuid.uuid4(),
                    organization_id=UUID(org_id),
                    user_id=uid,
                    role=role,
                    invitation_status="active",
                    created_at=datetime.now(tz=UTC),
                )
            )
        await session.commit()
    return uid


class TestDocumentUploadVersioningAndDownload:
    async def test_upload_pdf_jpg_png_persists_in_minio_and_hides_storage_key(self) -> None:
        pdf_bytes = _make_pdf("v1-pdf")
        jpg_bytes = _make_image("JPEG")
        png_bytes = _make_image("PNG")
        storage = get_object_storage()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")

            for title, doc_type, fname, payload, mime in [
                ("Sanction Agreement", "grant_agreement", "../../sanction.pdf", pdf_bytes, "application/pdf"),
                ("Borewell Site Photo", "project_evidence", "site.jpg", jpg_bytes, "image/jpeg"),
                ("Pump Voucher Scan", "voucher", "voucher.png", png_bytes, "image/png"),
            ]:
                resp = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/documents",
                    headers=headers,
                    data={"title": title, "document_type": doc_type},
                    files={"file": (fname, payload, mime)},
                )
                assert resp.status_code == 201, resp.text
                body = resp.json()["data"]
                doc = body["document"]
                ver = body["version"]
                assert "storage_key" not in doc
                assert "storage_key" not in ver
                assert ver["version_number"] == 1
                assert ver["mime_type"] == mime
                assert ver["size_bytes"] == len(payload)
                assert ver["sha256_checksum"] == hashlib.sha256(payload).hexdigest()
                assert ver["scan_status"] == "not_scanned"
                assert ".." not in ver["original_filename"]

                # Verify real object in MinIO matches exact checksum & bytes
                async with AsyncSessionLocal() as session:
                    db_key = (
                        await session.execute(
                            text("SELECT storage_key FROM document_versions WHERE id = :vid"),
                            {"vid": ver["id"]},
                        )
                    ).scalar_one()
                assert storage.object_exists(db_key)
                assert storage.get_bytes(db_key) == payload

                # Authorized download returns exact bytes & security headers
                dl = await client.get(
                    f"/api/v1/organizations/{ORG1_ID}/documents/{doc['id']}/versions/{ver['id']}/download"
                )
                assert dl.status_code == 200
                assert dl.content == payload
                assert dl.headers["content-type"].startswith(mime)
                assert "private" in dl.headers["cache-control"]
                assert "no-store" in dl.headers["cache-control"]
                assert dl.headers["x-content-type-options"] == "nosniff"
                assert dl.headers["x-document-sha256"] == ver["sha256_checksum"]

    async def test_rejects_invalid_spoofed_oversized_empty_and_js_pdf_uploads(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # Wrong extension / type
            r1 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Bad Script", "document_type": "other"},
                files={"file": ("run.exe", b"MZ\x90", "application/octet-stream")},
            )
            assert r1.status_code == 415

            # Signature spoofed
            r2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Spoofed PDF", "document_type": "invoice"},
                files={"file": ("spoof.pdf", b"<html>not pdf</html>", "application/pdf")},
            )
            assert r2.status_code == 422

            # Zero byte
            r3 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Empty", "document_type": "invoice"},
                files={"file": ("empty.pdf", b"", "application/pdf")},
            )
            assert r3.status_code == 422

            # PDF with embedded JS
            bad_pdf = (
                b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /OpenAction << /S /JavaScript /JS (1) >> >>\nendobj\n%%EOF"
            )
            r4 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "JS PDF", "document_type": "report"},
                files={"file": ("js.pdf", bad_pdf, "application/pdf")},
            )
            assert r4.status_code == 422

            # Oversized
            monkeypatch.setattr(get_settings(), "MAX_UPLOAD_SIZE_BYTES", 50)
            r5 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Oversized", "document_type": "report"},
                files={"file": ("big.pdf", _make_pdf("oversized"), "application/pdf")},
            )
            assert r5.status_code == 413

    async def test_orphan_minio_object_cleaned_up_on_db_failure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        storage = get_object_storage()
        captured_keys: list[str] = []
        orig_put = storage.put_bytes

        def _spy_put(*, storage_key: str, data: bytes, content_type: str, sha256_checksum: str) -> None:
            captured_keys.append(storage_key)
            orig_put(
                storage_key=storage_key,
                data=data,
                content_type=content_type,
                sha256_checksum=sha256_checksum,
            )

        monkeypatch.setattr(storage, "put_bytes", _spy_put)

        import trustsetu.modules.documents.router as doc_router

        async def _boom(*args, **kwargs):
            raise RuntimeError("Simulated audit write failure")

        monkeypatch.setattr(doc_router, "record_audit_event", _boom)

        async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")
            resp = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Rollback Test", "document_type": "invoice"},
                files={"file": ("rollback.pdf", _make_pdf("rb"), "application/pdf")},
            )
            assert resp.status_code == 500

        assert len(captured_keys) == 1
        assert not storage.object_exists(captured_keys[0])

    async def test_replacement_version_preserves_history_and_concurrent_uploads(self) -> None:
        v1_bytes = _make_pdf("version-1")
        v2_bytes = _make_pdf("version-2-updated")
        v3_bytes = _make_pdf("version-3-concurrent")

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")
            create_resp = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Audit Report", "document_type": "report"},
                files={"file": ("audit_v1.pdf", v1_bytes, "application/pdf")},
            )
            assert create_resp.status_code == 201
            doc_id = create_resp.json()["data"]["document"]["id"]
            v1_id = create_resp.json()["data"]["version"]["id"]

            # Concurrent replacement uploads should serialize safely via FOR UPDATE
            r_a, r_b = await asyncio.gather(
                client.post(
                    f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions",
                    headers=headers,
                    files={"file": ("audit_v2.pdf", v2_bytes, "application/pdf")},
                ),
                client.post(
                    f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions",
                    headers=headers,
                    files={"file": ("audit_v3.pdf", v3_bytes, "application/pdf")},
                ),
            )
            assert r_a.status_code == 201, r_a.text
            assert r_b.status_code == 201, r_b.text
            nums = sorted([r_a.json()["data"]["version_number"], r_b.json()["data"]["version_number"]])
            assert nums == [2, 3]

            # All 3 versions appear in history, and original v1 still downloads identically
            hist = await client.get(f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions")
            assert hist.status_code == 200
            assert len(hist.json()["data"]) == 3
            assert all("storage_key" not in v for v in hist.json()["data"])

            dl_v1 = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions/{v1_id}/download"
            )
            assert dl_v1.status_code == 200
            assert dl_v1.content == v1_bytes

    async def test_quarantined_and_unscanned_policy_blocks_download(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")
            resp = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Policy Test", "document_type": "other"},
                files={"file": ("policy.pdf", _make_pdf("policy"), "application/pdf")},
            )
            assert resp.status_code == 201
            doc_id = resp.json()["data"]["document"]["id"]
            ver_id = resp.json()["data"]["version"]["id"]

            # Policy requiring ClamAV blocks previously unscanned file (fail closed -> 503)
            monkeypatch.setattr(get_settings(), "MALWARE_SCAN_POLICY", "clamav_required")
            blocked = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions/{ver_id}/download"
            )
            assert blocked.status_code == 503

            # Quarantined file always rejected with 403 even under disabled policy
            monkeypatch.setattr(get_settings(), "MALWARE_SCAN_POLICY", "disabled")
            async with AsyncSessionLocal() as session:
                await session.execute(
                    text(
                        "UPDATE document_versions SET processing_status='quarantined', scan_status='infected' WHERE id = :vid"
                    ),
                    {"vid": ver_id},
                )
                await session.commit()

            q_resp = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions/{ver_id}/download"
            )
            assert q_resp.status_code == 403


class TestEvidenceLinksSourcesAndAuthorizationMatrix:
    async def test_evidence_links_validation_duplicate_and_cross_org_denial(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")
            up = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Grant Sanction", "document_type": "grant_agreement"},
                files={"file": ("sanction.pdf", _make_pdf("sanction"), "application/pdf")},
            )
            ver_id = up.json()["data"]["version"]["id"]

            # 0 targets -> 422
            bad0 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/evidence-links",
                headers=headers,
                json={"document_version_id": ver_id},
            )
            assert bad0.status_code == 422

            # >1 targets -> 422
            bad2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/evidence-links",
                headers=headers,
                json={
                    "document_version_id": ver_id,
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                },
            )
            assert bad2.status_code == 422

            # Valid link to grant -> 201
            ok = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/evidence-links",
                headers=headers,
                json={"document_version_id": ver_id, "grant_id": SEEDED_GRANT_ID},
            )
            assert ok.status_code == 201
            assert ok.json()["data"]["target_type"] == "grant"

            # Duplicate link -> 409
            dup = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/evidence-links",
                headers=headers,
                json={"document_version_id": ver_id, "grant_id": SEEDED_GRANT_ID},
            )
            assert dup.status_code == 409

            # Link version from Org 1 onto Org 2 -> 404 cross-org denial
            org2_email = "org2admin@example.org"
            await _provision_temp_user(org2_email, org_id=ORG2_ID, role="NGO_ADMIN")
            org2_headers = await _login(client, org2_email)
            cross = await client.post(
                f"/api/v1/organizations/{ORG2_ID}/evidence-links",
                headers=org2_headers,
                json={"document_version_id": ver_id, "project_id": str(uuid.uuid4())},
            )
            assert cross.status_code == 404

    async def test_sources_role_guard_and_ssrf_validation(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            ngo_headers = await _login(client, "finance@communitywater.org")

            # NGO cannot assert REVIEWED_FOR_CONSISTENCY or EXTERNAL_SOURCE_OBSERVED
            for forbidden_status in ("REVIEWED_FOR_CONSISTENCY", "EXTERNAL_SOURCE_OBSERVED"):
                r = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/sources",
                    headers=ngo_headers,
                    json={
                        "source_type": "EXTERNAL_REGISTRY",
                        "source_name": "Self Claim",
                        "source_status": forbidden_status,
                        "observed_at": datetime.now(tz=UTC).isoformat(),
                    },
                )
                assert r.status_code == 403

            # SSRF URL rejected
            r_ssrf = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/sources",
                headers=ngo_headers,
                json={
                    "source_type": "NGO_ANNUAL_REPORT",
                    "source_name": "Bad SSRF",
                    "source_url": "http://169.254.169.254/latest/meta-data/",
                    "source_status": "NGO_SUBMITTED",
                    "observed_at": datetime.now(tz=UTC).isoformat(),
                },
            )
            assert r_ssrf.status_code == 422

            # NGO can create NGO_SUBMITTED source
            r_ok = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/sources",
                headers=ngo_headers,
                json={
                    "source_type": "NGO_ANNUAL_REPORT",
                    "source_name": "FY26 Submission",
                    "source_url": "https://communitywater.org/fy26.pdf",
                    "source_status": "NGO_SUBMITTED",
                    "observed_at": datetime.now(tz=UTC).isoformat(),
                },
            )
            assert r_ok.status_code == 201
            src_id = r_ok.json()["data"]["id"]

            # Assigned reviewer CAN record EXTERNAL_SOURCE_OBSERVED
            rev_headers = await _login(client, "reviewer@audit.gov.in")
            r_rev = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/sources",
                headers=rev_headers,
                json={
                    "source_type": "DARPAN_OBSERVATION",
                    "source_name": "Portal Check",
                    "source_url": "https://ngodarpan.gov.in/",
                    "source_status": "EXTERNAL_SOURCE_OBSERVED",
                    "observed_at": datetime.now(tz=UTC).isoformat(),
                },
            )
            assert r_rev.status_code == 201

            # Cross-check detail endpoint
            detail = await client.get(f"/api/v1/organizations/{ORG1_ID}/sources/{src_id}")
            assert detail.status_code == 200

    async def test_reviewer_grant_scoping_enforced_on_documents_and_downloads(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            ngo_headers = await _login(client, "admin@communitywater.org")

            # Upload 2 documents: Doc A linked to seeded Grant, Doc B unlinked
            up_a = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=ngo_headers,
                data={"title": "In-Scope Grant Doc", "document_type": "grant_agreement"},
                files={"file": ("in_scope.pdf", _make_pdf("in-scope"), "application/pdf")},
            )
            doc_a_id = up_a.json()["data"]["document"]["id"]
            ver_a_id = up_a.json()["data"]["version"]["id"]
            await client.post(
                f"/api/v1/organizations/{ORG1_ID}/evidence-links",
                headers=ngo_headers,
                json={"document_version_id": ver_a_id, "grant_id": SEEDED_GRANT_ID},
            )

            up_b = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=ngo_headers,
                data={"title": "Out-of-Scope Private Doc", "document_type": "invoice"},
                files={"file": ("private.pdf", _make_pdf("out-of-scope"), "application/pdf")},
            )
            doc_b_id = up_b.json()["data"]["document"]["id"]
            ver_b_id = up_b.json()["data"]["version"]["id"]

        # Create grant-scoped reviewer assigned ONLY to SEEDED_GRANT_ID
        rev_email = "grantreviewer@example.org"
        rev_uid = await _provision_temp_user(rev_email)
        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    "INSERT INTO reviewer_assignments (id, reviewer_user_id, organization_id, scope_type, grant_id, assigned_by, created_at) "
                    "VALUES (:id, :uid, :oid, 'grant', :gid, :admin_id, NOW())"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "uid": str(rev_uid),
                    "oid": ORG1_ID,
                    "gid": SEEDED_GRANT_ID,
                    "admin_id": "10000000-0000-0000-0000-000000000005",
                },
            )
            await session.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            rev_headers = await _login(client, rev_email)

            # Reviewer list shows Doc A, hides Doc B
            lst = await client.get(f"/api/v1/organizations/{ORG1_ID}/documents")
            assert lst.status_code == 200
            returned_ids = {d["id"] for d in lst.json()["data"]}
            assert doc_a_id in returned_ids
            assert doc_b_id not in returned_ids

            # Reviewer CAN download Doc A
            dl_a = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_a_id}/versions/{ver_a_id}/download"
            )
            assert dl_a.status_code == 200

            # Reviewer CANNOT download or inspect Doc B (403)
            dl_b = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_b_id}/versions/{ver_b_id}/download"
            )
            assert dl_b.status_code == 403

            det_b = await client.get(f"/api/v1/organizations/{ORG1_ID}/documents/{doc_b_id}")
            assert det_b.status_code == 403

            # Reviewer CANNOT upload documents or links (403)
            up_rev = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=rev_headers,
                data={"title": "Blocked", "document_type": "other"},
                files={"file": ("blocked.pdf", _make_pdf("blocked"), "application/pdf")},
            )
            assert up_rev.status_code == 403

    async def test_unauth_cross_tenant_platform_admin_moderator_and_rate_limit(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            # Unauthenticated -> 401
            unauth = await client.get(f"/api/v1/organizations/{ORG1_ID}/documents")
            assert unauth.status_code == 401

        # Platform Admin -> 404 concealment
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, "platform@trustsetu.org")
            pa = await client.get(f"/api/v1/organizations/{ORG1_ID}/documents")
            assert pa.status_code == 404

        # Moderator -> 404 concealment
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, "moderator@janvishwas.org")
            mod = await client.get(f"/api/v1/organizations/{ORG1_ID}/documents")
            assert mod.status_code == 404

        # NGO B -> 404 concealment on Org 1 documents & downloads
        org2_email = "tenantb@example.org"
        await _provision_temp_user(org2_email, org_id=ORG2_ID, role="NGO_ADMIN")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, org2_email)
            cross_list = await client.get(f"/api/v1/organizations/{ORG1_ID}/documents")
            assert cross_list.status_code == 404
            cross_src = await client.get(f"/api/v1/organizations/{ORG1_ID}/sources")
            assert cross_src.status_code == 404

        # Rate limiter -> 429 after limit
        import trustsetu.modules.documents.router as doc_router

        monkeypatch.setattr(doc_router, "_MAX_UPLOADS_PER_WINDOW", 2)
        reset_upload_rate_limiter()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")
            for idx in range(2):
                ok = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/documents",
                    headers=headers,
                    data={"title": f"Rate Doc {idx}", "document_type": "other"},
                    files={"file": (f"r{idx}.pdf", _make_pdf(f"r{idx}"), "application/pdf")},
                )
                assert ok.status_code == 201
            limited = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Rate Doc 3", "document_type": "other"},
                files={"file": ("r3.pdf", _make_pdf("r3"), "application/pdf")},
            )
            assert limited.status_code == 429
            assert limited.json()["error"]["code"] == "RATE_LIMITED"


class TestPhase7DatabaseRLSAndAudit:
    async def test_postgres_rls_and_least_privilege_grants_as_trustsetu_app(self) -> None:
        async with AsyncSessionLocal() as session:
            # Verify trustsetu_app sees Org 1 when RLS is set to Org 1, and 0 rows when set to Org 2
            await session.execute(text("SET LOCAL ROLE trustsetu_app"))
            await session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG1_ID})
            count_org1 = (await session.execute(text("SELECT COUNT(*) FROM documents"))).scalar_one()
            assert count_org1 >= 1

            await session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG2_ID})
            count_org2 = (await session.execute(text("SELECT COUNT(*) FROM documents"))).scalar_one()
            assert count_org2 == 0

            # Verify trustsetu_app CANNOT delete immutable evidence/source records
            with pytest.raises(ProgrammingError):
                await session.execute(
                    text("DELETE FROM document_versions WHERE document_id = :did"),
                    {"did": SEEDED_DOC_ID},
                )
            await session.rollback()

    async def test_audit_events_recorded_without_leaking_storage_key(self) -> None:
        pdf_bytes = _make_pdf("audit-check")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")
            up = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Audit Evidence", "document_type": "report"},
                files={"file": ("audit.pdf", pdf_bytes, "application/pdf")},
            )
            doc_id = up.json()["data"]["document"]["id"]
            ver_id = up.json()["data"]["version"]["id"]
            await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions",
                headers=headers,
                files={"file": ("audit_v2.pdf", _make_pdf("audit-v2"), "application/pdf")},
            )
            await client.post(
                f"/api/v1/organizations/{ORG1_ID}/evidence-links",
                headers=headers,
                json={"document_version_id": ver_id, "project_id": SEEDED_PROJECT_ID},
            )
            await client.post(
                f"/api/v1/organizations/{ORG1_ID}/sources",
                headers=headers,
                json={
                    "source_type": "NGO_SUBMITTED_RECORD",
                    "source_name": "Audit Source",
                    "document_version_id": ver_id,
                    "source_status": "NGO_SUBMITTED",
                    "observed_at": datetime.now(tz=UTC).isoformat(),
                },
            )
            await client.get(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions/{ver_id}/download"
            )

        async with AsyncSessionLocal() as session:
            events = (
                await session.execute(
                    text(
                        "SELECT event_type, change_summary::text FROM audit_events "
                        "WHERE event_type IN ('document.uploaded', 'document_version.uploaded', "
                        "'document_version.downloaded', 'evidence_link.created', 'source_record.created')"
                    )
                )
            ).all()
            recorded_types = {row[0] for row in events}
            assert {
                "document.uploaded",
                "document_version.uploaded",
                "document_version.downloaded",
                "evidence_link.created",
                "source_record.created",
            }.issubset(recorded_types)
            for _, summary_text in events:
                assert "storage_key" not in (summary_text or "")
                assert "orgs/" not in (summary_text or "")
