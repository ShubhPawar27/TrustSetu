"""
File validation, sanitization, checksum generation, and malware-scan policy
for private evidence uploads (SECURITY.md §4, Decision D-09).

Supported P0 formats: PDF, JPG, JPEG, PNG.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import socket
import struct
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PurePosixPath, PureWindowsPath

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError, file_too_large, invalid_file_type, validation_error
from trustsetu.models.evidence import ALLOWED_EXTENSIONS, ALLOWED_MIME_TYPES

_EXT_TO_CANONICAL_MIME: dict[str, str] = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

_PDF_DANGEROUS_TOKENS = (
    b"/JavaScript",
    b"/JS",
    b"/Launch",
    b"/RichMedia",
)

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]")

_ALLOWED_CSV_DECLARED_MIMES = frozenset({
    "text/csv",
    "application/csv",
    "text/plain",
    "application/vnd.ms-excel",
    "application/octet-stream",
})
_BINARY_FILE_PREFIXES = (
    b"%PDF-",
    b"\xff\xd8\xff",
    b"\x89PNG\r\n\x1a\n",
    b"PK\x03\x04",
    b"GIF87a",
    b"GIF89a",
    b"\x7fELF",
    b"MZ",
)


@dataclass(frozen=True)
class ValidatedUpload:
    sanitized_filename: str
    mime_type: str
    size_bytes: int
    sha256_checksum: str
    raw_bytes: bytes
    processing_status: str  # 'ready' | 'quarantined'
    scan_status: str        # 'not_scanned' | 'clean' | 'infected' | 'scan_unavailable'
    scanned_at: datetime | None


def sanitize_display_filename(raw_filename: str | None) -> str:
    """
    Strip directory traversal paths, null bytes, and control characters from a filename.
    Returns a safe display filename with a validated extension.
    """
    if not raw_filename or "\x00" in raw_filename:
        raise validation_error(
            [{"field": "file", "code": "INVALID_FILENAME", "message": "Invalid or missing filename."}]
        )

    # Strip both POSIX and Windows directory components
    base = PureWindowsPath(PurePosixPath(raw_filename).name).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip().lstrip(".")
    if not cleaned:
        raise validation_error(
            [{"field": "file", "code": "INVALID_FILENAME", "message": "Filename must contain valid characters."}]
        )

    _, ext = os.path.splitext(cleaned.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise invalid_file_type(["PDF", "JPG", "JPEG", "PNG"])

    if len(cleaned) > 200:
        stem, _ = os.path.splitext(cleaned)
        cleaned = f"{stem[: 200 - len(ext)]}{ext}"

    return cleaned


def _detect_signature_mime(data: bytes) -> str | None:
    """Detect actual MIME type using magic bytes."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def _validate_pdf_safety(data: bytes) -> None:
    """Verify PDF parses cleanly and contains no dangerous active script actions."""
    # Check raw dictionary tokens for executable/script actions
    for token in _PDF_DANGEROUS_TOKENS:
        if token in data:
            raise validation_error(
                [
                    {
                        "field": "file",
                        "code": "UNSAFE_PDF_CONTENT",
                        "message": "PDF files containing embedded JavaScript, Launch, or RichMedia actions are rejected.",
                    }
                ]
            )

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if len(reader.pages) < 1:
            raise validation_error(
                [{"field": "file", "code": "MALFORMED_FILE", "message": "PDF contains no readable pages."}]
            )
        # Inspect document root catalog for OpenAction / Names / JavaScript
        root = reader.trailer.get("/Root")
        if root is not None:
            root_obj = root.get_object()
            if "/Names" in root_obj:
                names = root_obj["/Names"].get_object()
                if "/JavaScript" in names:
                    raise validation_error(
                        [
                            {
                                "field": "file",
                                "code": "UNSAFE_PDF_CONTENT",
                                "message": "PDF contains embedded JavaScript and cannot be accepted.",
                            }
                        ]
                    )
    except AppError:
        raise
    except (PdfReadError, Exception) as exc:
        raise validation_error(
            [{"field": "file", "code": "MALFORMED_FILE", "message": "Malformed or unreadable PDF file."}]
        ) from exc


def _validate_image_safety(data: bytes, expected_format: str) -> None:
    """Verify JPEG/PNG image structure using Pillow decode verification."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img2:
            if img2.format != expected_format:
                raise invalid_file_type(["PDF", "JPG", "JPEG", "PNG"])
            img2.load()
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise validation_error(
            [{"field": "file", "code": "MALFORMED_FILE", "message": "Malformed or corrupted image file."}]
        ) from exc


def run_malware_scan(data: bytes) -> tuple[str, str, datetime | None]:
    """
    Enforce deployment malware scanning policy (Decision D-09).

    - When MALWARE_SCAN_POLICY == 'disabled': explicitly marks scan_status='not_scanned'
      (never falsely reports 'clean' / malware-free!).
    - When MALWARE_SCAN_POLICY == 'clamav_required': executes ClamAV INSTREAM TCP scan.
      If infected -> raises AppError (422) / quarantines.
      If scanner unreachable -> raises 503 DEPENDENCY_UNAVAILABLE (fails closed;
      never serves unscanned files when scanning is required).
    """
    settings = get_settings()
    if settings.MALWARE_SCAN_POLICY == "disabled":
        return "ready", "not_scanned", None

    # ClamAV INSTREAM protocol
    try:
        with socket.create_connection((settings.CLAMAV_HOST, settings.CLAMAV_PORT), timeout=10) as sock:
            sock.sendall(b"zINSTREAM\x00")
            chunk_size = 65536
            for idx in range(0, len(data), chunk_size):
                chunk = data[idx : idx + chunk_size]
                sock.sendall(struct.pack("!I", len(chunk)) + chunk)
            sock.sendall(struct.pack("!I", 0))
            reply = sock.recv(4096).decode("utf-8", errors="replace").strip("\x00\r\n ")
    except OSError as exc:
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="Malware scanner is required by policy but is currently unavailable.",
        ) from exc

    now = datetime.now(tz=UTC)
    if reply.endswith("OK"):
        return "ready", "clean", now
    if "FOUND" in reply:
        raise validation_error(
            [
                {
                    "field": "file",
                    "code": "MALWARE_DETECTED",
                    "message": "Uploaded file failed malware screening and was rejected.",
                }
            ]
        )

    raise AppError(
        status_code=503,
        code="DEPENDENCY_UNAVAILABLE",
        message="Malware scanner returned an unexpected status; upload rejected.",
    )


async def read_and_validate_upload(upload: UploadFile) -> ValidatedUpload:
    """
    Stream, bound, hash, signature-check, structurally verify, and scan an uploaded file.
    """
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES

    sanitized_name = sanitize_display_filename(upload.filename)
    _, ext = os.path.splitext(sanitized_name.lower())
    expected_mime = _EXT_TO_CANONICAL_MIME[ext]

    declared_mime = (upload.content_type or "").split(";")[0].strip().lower()
    if declared_mime and declared_mime not in ALLOWED_MIME_TYPES:
        raise invalid_file_type(["PDF", "JPG", "JPEG", "PNG"])
    if declared_mime and declared_mime != expected_mime:
        raise validation_error(
            [
                {
                    "field": "file",
                    "code": "MIME_EXTENSION_MISMATCH",
                    "message": "Declared file content type does not match the file extension.",
                }
            ]
        )

    # Stream in chunks while enforcing MAX_UPLOAD_SIZE_BYTES and computing SHA-256
    hasher = hashlib.sha256()
    buf = bytearray()
    total = 0
    chunk_size = 65536

    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise file_too_large()
        buf.extend(chunk)
        hasher.update(chunk)

    if total == 0:
        raise validation_error(
            [{"field": "file", "code": "EMPTY_FILE", "message": "Uploaded file is empty (0 bytes)."}]
        )

    raw_bytes = bytes(buf)
    detected_mime = _detect_signature_mime(raw_bytes)
    if detected_mime is None or detected_mime != expected_mime:
        raise validation_error(
            [
                {
                    "field": "file",
                    "code": "INVALID_FILE_SIGNATURE",
                    "message": "File signature does not match a valid PDF, JPEG, or PNG document.",
                }
            ]
        )

    if detected_mime == "application/pdf":
        _validate_pdf_safety(raw_bytes)
    elif detected_mime == "image/jpeg":
        _validate_image_safety(raw_bytes, "JPEG")
    elif detected_mime == "image/png":
        _validate_image_safety(raw_bytes, "PNG")

    processing_status, scan_status, scanned_at = run_malware_scan(raw_bytes)

    return ValidatedUpload(
        sanitized_filename=sanitized_name,
        mime_type=detected_mime,
        size_bytes=total,
        sha256_checksum=hasher.hexdigest().lower(),
        raw_bytes=raw_bytes,
        processing_status=processing_status,
        scan_status=scan_status,
        scanned_at=scanned_at,
    )


@dataclass(frozen=True)
class ValidatedCsvUpload:
    sanitized_filename: str
    mime_type: str
    size_bytes: int
    sha256_checksum: str
    raw_bytes: bytes
    decoded_text: str
    processing_status: str
    scan_status: str
    scanned_at: datetime | None


def sanitize_csv_filename(raw_filename: str | None) -> str:
    """
    Strip directory traversal paths, null bytes, and control characters from a CSV filename.
    Requires a .csv extension.
    """
    if not raw_filename or "\x00" in raw_filename:
        raise validation_error(
            [{"field": "file", "code": "INVALID_FILENAME", "message": "Invalid or missing CSV filename."}]
        )

    base = PureWindowsPath(PurePosixPath(raw_filename).name).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip().lstrip(".")
    if not cleaned:
        raise validation_error(
            [{"field": "file", "code": "INVALID_FILENAME", "message": "Filename must contain valid characters."}]
        )

    _, ext = os.path.splitext(cleaned.lower())
    if ext != ".csv":
        raise invalid_file_type(["CSV"])

    if len(cleaned) > 200:
        stem, _ = os.path.splitext(cleaned)
        cleaned = f"{stem[: 200 - len(ext)]}{ext}"

    return cleaned


async def read_and_validate_csv_upload(upload: UploadFile) -> ValidatedCsvUpload:
    """
    Stream, bound, hash, binary-guard, UTF-8/UTF-8 BOM decode, and malware-scan an uploaded CSV.
    """
    settings = get_settings()
    max_bytes = settings.MAX_CSV_IMPORT_SIZE_BYTES

    sanitized_name = sanitize_csv_filename(upload.filename)
    declared_mime = (upload.content_type or "").split(";")[0].strip().lower()
    if declared_mime and declared_mime not in _ALLOWED_CSV_DECLARED_MIMES:
        raise invalid_file_type(["CSV"])

    hasher = hashlib.sha256()
    buf = bytearray()
    total = 0
    chunk_size = 65536

    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise file_too_large()
        buf.extend(chunk)
        hasher.update(chunk)

    if total == 0:
        raise validation_error(
            [{"field": "file", "code": "EMPTY_FILE", "message": "Uploaded CSV file is empty (0 bytes)."}]
        )

    raw_bytes = bytes(buf)
    if b"\x00" in raw_bytes or any(raw_bytes.startswith(sig) for sig in _BINARY_FILE_PREFIXES):
        raise validation_error(
            [
                {
                    "field": "file",
                    "code": "BINARY_CONTENT_NOT_ALLOWED",
                    "message": "Uploaded file contains binary content instead of plain UTF-8 CSV text.",
                }
            ]
        )

    try:
        decoded_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise validation_error(
            [
                {
                    "field": "file",
                    "code": "INVALID_ENCODING",
                    "message": "CSV file must be valid UTF-8 or UTF-8 with BOM encoding.",
                }
            ]
        ) from exc

    if not decoded_text.strip():
        raise validation_error(
            [{"field": "file", "code": "EMPTY_FILE", "message": "Uploaded CSV file contains no data."}]
        )

    processing_status, scan_status, scanned_at = run_malware_scan(raw_bytes)

    return ValidatedCsvUpload(
        sanitized_filename=sanitized_name,
        mime_type="text/csv",
        size_bytes=total,
        sha256_checksum=hasher.hexdigest().lower(),
        raw_bytes=raw_bytes,
        decoded_text=decoded_text,
        processing_status=processing_status,
        scan_status=scan_status,
        scanned_at=scanned_at,
    )
