"""
Unit tests for Phase 7 file validation, filename sanitization, malware scan policy,
and SSRF-safe source URL validation.
"""

from __future__ import annotations

import hashlib
import io
import socket

import pytest
from PIL import Image
from starlette.datastructures import Headers, UploadFile

from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError
from trustsetu.core.file_validation import (
    read_and_validate_upload,
    run_malware_scan,
    sanitize_display_filename,
)
from trustsetu.modules.documents.router import _validate_safe_source_url


def make_valid_pdf(extra_dict: bytes = b"") -> bytes:
    """Construct a valid single-page PDF readable by pypdf."""
    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R " + extra_dict + b">>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>\nendobj\n"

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


def make_valid_image(fmt: str) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (12, 12), color=(22, 103, 91))
    img.save(buf, format=fmt)
    return buf.getvalue()


def make_upload(filename: str, data: bytes, content_type: str) -> UploadFile:
    return UploadFile(
        file=io.BytesIO(data),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


class TestSanitizeFilename:
    def test_strips_traversal_and_unsafe_chars(self) -> None:
        assert sanitize_display_filename("../../../etc/invoice#1.pdf") == "invoice_1.pdf"
        assert sanitize_display_filename(r"C:\Users\demo\scan photo.png") == "scan photo.png"

    def test_rejects_null_byte_and_disallowed_extension(self) -> None:
        with pytest.raises(AppError) as exc:
            sanitize_display_filename("evil\x00.pdf")
        assert exc.value.status_code == 422

        with pytest.raises(AppError) as exc2:
            sanitize_display_filename("payload.exe")
        assert exc2.value.status_code == 415


class TestReadAndValidateUpload:
    async def test_valid_pdf_jpeg_png_and_checksum(self) -> None:
        pdf_bytes = make_valid_pdf()
        res_pdf = await read_and_validate_upload(make_upload("grant.pdf", pdf_bytes, "application/pdf"))
        assert res_pdf.mime_type == "application/pdf"
        assert res_pdf.size_bytes == len(pdf_bytes)
        assert res_pdf.sha256_checksum == hashlib.sha256(pdf_bytes).hexdigest()
        assert res_pdf.scan_status == "not_scanned"
        assert res_pdf.processing_status == "ready"

        jpg_bytes = make_valid_image("JPEG")
        res_jpg = await read_and_validate_upload(make_upload("voucher.jpg", jpg_bytes, "image/jpeg"))
        assert res_jpg.mime_type == "image/jpeg"

        png_bytes = make_valid_image("PNG")
        res_png = await read_and_validate_upload(make_upload("site.png", png_bytes, "image/png"))
        assert res_png.mime_type == "image/png"

    async def test_rejects_empty_and_oversized_files(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(AppError) as empty_exc:
            await read_and_validate_upload(make_upload("empty.pdf", b"", "application/pdf"))
        assert empty_exc.value.status_code == 422
        assert empty_exc.value.details and empty_exc.value.details[0]["code"] == "EMPTY_FILE"

        monkeypatch.setattr(get_settings(), "MAX_UPLOAD_SIZE_BYTES", 100)
        with pytest.raises(AppError) as large_exc:
            await read_and_validate_upload(make_upload("big.pdf", make_valid_pdf(), "application/pdf"))
        assert large_exc.value.status_code == 413
        assert large_exc.value.code == "FILE_TOO_LARGE"

    async def test_rejects_spoofed_signature_and_mime_mismatch(self) -> None:
        with pytest.raises(AppError) as spoof_exc:
            await read_and_validate_upload(
                make_upload("fake.pdf", b"MZ\x90\x00ThisIsAnExecutable", "application/pdf")
            )
        assert spoof_exc.value.status_code == 422
        assert spoof_exc.value.details and spoof_exc.value.details[0]["code"] == "INVALID_FILE_SIGNATURE"

        png_bytes = make_valid_image("PNG")
        with pytest.raises(AppError) as mismatch_exc:
            await read_and_validate_upload(make_upload("photo.jpg", png_bytes, "image/jpeg"))
        assert mismatch_exc.value.status_code == 422

        with pytest.raises(AppError) as bad_declared_exc:
            await read_and_validate_upload(make_upload("doc.pdf", make_valid_pdf(), "text/html"))
        assert bad_declared_exc.value.status_code == 415

    async def test_rejects_malformed_pdf_image_and_pdf_javascript(self) -> None:
        with pytest.raises(AppError) as js_exc:
            await read_and_validate_upload(
                make_upload(
                    "scripted.pdf",
                    make_valid_pdf(b"/OpenAction << /S /JavaScript /JS (app.alert(1)) >> "),
                    "application/pdf",
                )
            )
        assert js_exc.value.status_code == 422
        assert js_exc.value.details and js_exc.value.details[0]["code"] == "UNSAFE_PDF_CONTENT"

        with pytest.raises(AppError) as bad_pdf:
            await read_and_validate_upload(
                make_upload("broken.pdf", b"%PDF-1.4\nnot-a-valid-xref-table", "application/pdf")
            )
        assert bad_pdf.value.status_code == 422
        assert bad_pdf.value.details and bad_pdf.value.details[0]["code"] == "MALFORMED_FILE"

        with pytest.raises(AppError) as bad_png:
            await read_and_validate_upload(
                make_upload("broken.png", b"\x89PNG\r\n\x1a\ncorrupted-bytes", "image/png")
            )
        assert bad_png.value.status_code == 422
        assert bad_png.value.details and bad_png.value.details[0]["code"] == "MALFORMED_FILE"


class TestMalwareScanPolicy:
    def test_disabled_policy_marks_not_scanned(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(get_settings(), "MALWARE_SCAN_POLICY", "disabled")
        proc, scan, scanned_at = run_malware_scan(b"sample")
        assert proc == "ready"
        assert scan == "not_scanned"
        assert scanned_at is None

    def test_clamav_required_clean_infected_and_fail_closed(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(get_settings(), "MALWARE_SCAN_POLICY", "clamav_required")

        class FakeSock:
            def __init__(self, reply: bytes) -> None:
                self._reply = reply

            def __enter__(self) -> FakeSock:
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def sendall(self, _data: bytes) -> None:
                return None

            def recv(self, _n: int) -> bytes:
                return self._reply

        monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: FakeSock(b"stream: OK\x00"))
        proc, scan, scanned_at = run_malware_scan(b"clean")
        assert proc == "ready"
        assert scan == "clean"
        assert scanned_at is not None

        monkeypatch.setattr(
            socket, "create_connection", lambda *a, **kw: FakeSock(b"stream: Eicar-Test-Signature FOUND\x00")
        )
        with pytest.raises(AppError) as inf_exc:
            run_malware_scan(b"infected")
        assert inf_exc.value.status_code == 422
        assert inf_exc.value.details and inf_exc.value.details[0]["code"] == "MALWARE_DETECTED"

        def _fail_connect(*args: object, **kwargs: object) -> None:
            raise OSError("connection refused")

        monkeypatch.setattr(socket, "create_connection", _fail_connect)
        with pytest.raises(AppError) as unavail_exc:
            run_malware_scan(b"any")
        assert unavail_exc.value.status_code == 503
        assert unavail_exc.value.code == "DEPENDENCY_UNAVAILABLE"


class TestSafeSourceUrlValidation:
    @pytest.mark.parametrize(
        "bad_url",
        [
            "file:///etc/passwd",
            "javascript:alert(1)",
            "http://localhost/admin",
            "http://127.0.0.1:9000/private-evidence",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/internal",
            "http://[::1]/secret",
            "https://user:secret@example.org/doc",
        ],
    )
    def test_rejects_ssrf_and_unsafe_urls(self, bad_url: str) -> None:
        with pytest.raises(ValueError):
            _validate_safe_source_url(bad_url)

    def test_accepts_public_http_https_urls(self) -> None:
        assert _validate_safe_source_url("https://ngodarpan.gov.in/") == "https://ngodarpan.gov.in/"
        assert _validate_safe_source_url("  ") is None
        assert _validate_safe_source_url(None) is None
