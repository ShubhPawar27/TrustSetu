"""
ml/document_ai/classifier.py — Page-Level Document Classification and Routing (Step 8)

Inspects actual PDF pages (character count, alphanumeric ratio, embedded image presence)
and standalone images to assign an explicit route:
- native_pdf_text: all non-empty pages have usable native text
- scanned_pdf_image: pages have little/no usable native text (route to OCR)
- hybrid_pdf: mix of native-text and image/scanned pages
- image_png / image_jpeg: image documents (route to OCR)
- unsupported: unreadable or zero usable pages
"""
from __future__ import annotations

import io
from typing import Tuple

from ml.document_ai.contracts import DocumentRoute, PageClassification

MIN_USABLE_TEXT_CHARS = 25
MIN_ALNUM_CHARS = 12


def _is_usable_native_text(text: str) -> bool:
    """Verify extracted text is sufficiently dense and not just stray punctuation."""
    stripped = text.strip()
    if len(stripped) < MIN_USABLE_TEXT_CHARS:
        return False
    alnum = sum(1 for c in stripped if c.isalnum())
    return alnum >= MIN_ALNUM_CHARS


def classify_document(
    data: bytes,
    mime_type: str,
) -> Tuple[DocumentRoute, list[PageClassification]]:
    """
    Determine document-level route and per-page extraction route.
    Uses pdfplumber/pypdf text inspection; never guesses from extension.
    """
    if mime_type == "image/png":
        return "image_png", [
            PageClassification(
                page_number=1,
                route="ocr",
                native_char_count=0,
                has_embedded_images=True,
                reason="PNG image routed directly to CV preprocessing + OCR.",
            )
        ]
    if mime_type == "image/jpeg":
        return "image_jpeg", [
            PageClassification(
                page_number=1,
                route="ocr",
                native_char_count=0,
                has_embedded_images=True,
                reason="JPEG image routed directly to CV preprocessing + OCR.",
            )
        ]
    if mime_type != "application/pdf":
        return "unsupported", []

    pages: list[PageClassification] = []
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                txt = page.extract_text() or ""
                has_imgs = len(page.images) > 0
                char_count = len(txt.strip())
                if _is_usable_native_text(txt):
                    pages.append(
                        PageClassification(
                            page_number=idx,
                            route="native_text",
                            native_char_count=char_count,
                            has_embedded_images=has_imgs,
                            reason=f"Extracted {char_count} usable native PDF chars.",
                        )
                    )
                elif has_imgs or char_count == 0:
                    pages.append(
                        PageClassification(
                            page_number=idx,
                            route="ocr",
                            native_char_count=char_count,
                            has_embedded_images=has_imgs,
                            reason="Insufficient/absent native text; page requires rendering + OCR.",
                        )
                    )
                else:
                    pages.append(
                        PageClassification(
                            page_number=idx,
                            route="ocr",
                            native_char_count=char_count,
                            has_embedded_images=has_imgs,
                            reason=f"Low/garbled native text ({char_count} chars); routed to OCR fallback.",
                        )
                    )
    except Exception:
        # Fallback to pypdf inspection if pdfplumber cannot parse
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data), strict=False)
        for idx, page in enumerate(reader.pages, start=1):
            txt = page.extract_text() or ""
            char_count = len(txt.strip())
            has_imgs = len(getattr(page, "images", [])) > 0
            route = "native_text" if _is_usable_native_text(txt) else "ocr"
            pages.append(
                PageClassification(
                    page_number=idx,
                    route=route,
                    native_char_count=char_count,
                    has_embedded_images=has_imgs,
                    reason="Classified via pypdf fallback.",
                )
            )

    if not pages:
        return "unsupported", []

    routes = {p.route for p in pages}
    if routes == {"native_text"}:
        doc_route: DocumentRoute = "native_pdf_text"
    elif "native_text" in routes and "ocr" in routes:
        doc_route = "hybrid_pdf"
    elif "ocr" in routes:
        doc_route = "scanned_pdf_image"
    else:
        doc_route = "unsupported"

    return doc_route, pages
