"""
ml/document_ai/file_guard.py — Secure Document Input Validation (Steps 7 & 28)

Treats every document input as untrusted adversarial input:
- Verifies magic bytes (PDF, JPEG, PNG) rather than trusting extension alone
- Rejects active PDF exploit dictionaries (/JavaScript, /JS, /Launch, /RichMedia)
- Enforces max file size (10 MB default), max PDF page count (50 default), and
  max image decompression pixel bounds (40M pixels default)
- Rejects path traversal and arbitrary external URLs
- Computes immutable SHA-256 checksum
"""
from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Optional

from PIL import Image, UnidentifiedImageError

from ml.document_ai.contracts import FileValidationMetadata

DEFAULT_MAX_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
DEFAULT_MAX_PAGES = 50
DEFAULT_MAX_IMAGE_PIXELS = 40_000_000  # Prevent decompression bombs
ALLOWED_EXTENSIONS = frozenset({".pdf", ".jpg", ".jpeg", ".png"})
ALLOWED_MIME_TYPES = frozenset({"application/pdf", "image/jpeg", "image/png"})

_PDF_DANGEROUS_TOKENS = (
    b"/JavaScript",
    b"/JS",
    b"/Launch",
    b"/RichMedia",
)


class FileSecurityError(Exception):
    """Raised when an uploaded/acquired document violates security or format bounds."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def sanitize_filename(raw_name: str) -> str:
    """Strip path traversal components and control characters safely."""
    if not raw_name or "\x00" in raw_name:
        raise FileSecurityError("INVALID_FILENAME", "Missing filename or null byte detected.")
    if raw_name.lower().startswith(("http://", "https://", "file://")):
        raise FileSecurityError("UNTRUSTED_URL_REJECTED", "External URLs are not permitted as document paths.")
    base = PureWindowsPath(PurePosixPath(raw_name).name).name
    if not base or base in (".", ".."):
        raise FileSecurityError("INVALID_FILENAME", "Invalid filename.")
    _, ext = os.path.splitext(base.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise FileSecurityError("INVALID_FILE_TYPE", f"Unsupported file extension '{ext}'. Allowed: PDF, JPG, JPEG, PNG.")
    return base[:200]


def detect_magic_mime(data: bytes) -> Optional[str]:
    """Detect canonical MIME type strictly via magic bytes."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def validate_document_bytes(
    data: bytes,
    filename: str,
    document_id: str,
    document_version_id: str,
    expected_sha256: Optional[str] = None,
    max_size_bytes: int = DEFAULT_MAX_SIZE_BYTES,
    max_pages: int = DEFAULT_MAX_PAGES,
    max_image_pixels: int = DEFAULT_MAX_IMAGE_PIXELS,
) -> FileValidationMetadata:
    """
    Validate untrusted document bytes and return verified metadata.
    Never modifies the input buffer.
    """
    clean_name = sanitize_filename(filename)

    if not data:
        raise FileSecurityError("EMPTY_FILE", "Document payload is empty.")
    size_bytes = len(data)
    if size_bytes > max_size_bytes:
        raise FileSecurityError(
            "FILE_TOO_LARGE",
            f"Document size ({size_bytes} bytes) exceeds limit ({max_size_bytes} bytes).",
        )

    sha256 = hashlib.sha256(data).hexdigest()
    if expected_sha256 and sha256 != expected_sha256.lower():
        raise FileSecurityError(
            "CHECKSUM_MISMATCH",
            f"SHA-256 mismatch: expected {expected_sha256[:12]}..., got {sha256[:12]}...",
        )

    mime = detect_magic_mime(data)
    if mime is None or mime not in ALLOWED_MIME_TYPES:
        raise FileSecurityError("INVALID_FILE_TYPE", "File magic bytes do not match PDF, JPEG, or PNG.")

    _, ext = os.path.splitext(clean_name.lower())
    expected_mime_for_ext = {
        ".pdf": "application/pdf",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
    }[ext]
    if mime != expected_mime_for_ext:
        raise FileSecurityError(
            "MIME_EXTENSION_MISMATCH",
            f"File extension '{ext}' does not match detected content '{mime}'.",
        )

    page_count = 1
    dims: Optional[tuple[int, int]] = None

    if mime == "application/pdf":
        for token in _PDF_DANGEROUS_TOKENS:
            if token in data:
                raise FileSecurityError(
                    "UNSAFE_PDF_CONTENT",
                    f"PDF contains restricted active content token ({token.decode('ascii', errors='ignore')}).",
                )
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data), strict=False)
            page_count = len(reader.pages)
        except Exception as exc:
            raise FileSecurityError("CORRUPT_DOCUMENT", f"Unable to parse PDF structure: {exc}") from exc

        if page_count <= 0:
            raise FileSecurityError("EMPTY_PDF", "PDF has zero pages.")
        if page_count > max_pages:
            raise FileSecurityError(
                "PAGE_LIMIT_EXCEEDED",
                f"PDF page count ({page_count}) exceeds limit ({max_pages}).",
            )
        route = "native_pdf_text"  # Refined by classifier
    else:
        prior_limit = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = max_image_pixels
        try:
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
            with Image.open(io.BytesIO(data)) as img:
                dims = img.size
                if dims[0] * dims[1] > max_image_pixels:
                    raise FileSecurityError(
                        "IMAGE_TOO_LARGE",
                        f"Image pixel count ({dims[0]}x{dims[1]}) exceeds limit ({max_image_pixels}).",
                    )
        except FileSecurityError:
            raise
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
            raise FileSecurityError("CORRUPT_IMAGE", f"Invalid or unsafe image file: {exc}") from exc
        finally:
            Image.MAX_IMAGE_PIXELS = prior_limit
        route = "image_png" if mime == "image/png" else "image_jpeg"

    return FileValidationMetadata(
        document_id=document_id,
        document_version_id=document_version_id,
        filename=clean_name,
        mime_type=mime,
        size_bytes=size_bytes,
        sha256=sha256,
        page_count=page_count,
        image_dimensions=dims,
        document_route=route,
    )


def validate_local_file_safe(
    file_path: Path,
    allowed_root: Optional[Path] = None,
) -> Path:
    """Resolve local path safely (used only in CLI/offline sandbox, never from API users)."""
    resolved = file_path.resolve()
    if not resolved.exists() or not resolved.is_file():
        raise FileSecurityError("FILE_NOT_FOUND", f"File not found: {file_path}")
    if allowed_root is not None:
        root_res = allowed_root.resolve()
        if root_res not in resolved.parents and resolved != root_res:
            raise FileSecurityError("PATH_OUTSIDE_ROOT", "Path escapes allowed directory.")
    return resolved
