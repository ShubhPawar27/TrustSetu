"""
ml/document_ai/native_pdf.py — Native PDF Text & Bounding-Box Extraction (Step 9)

Extracts text, line/word spans, normalized bounding boxes [0..1], reading order,
repeated headers/footers detection, and table rows using pdfplumber (MIT) with
pypdf fallback. Never fabricates text for empty/scanned pages.
"""
from __future__ import annotations

import io
from collections import Counter
from typing import Optional

from ml.document_ai.contracts import BoundingBox, TextSpan


def _normalize_bbox(
    page: int,
    x0: float,
    top: float,
    x1: float,
    bottom: float,
    width: float,
    height: float,
) -> BoundingBox:
    w = max(width, 1.0)
    h = max(height, 1.0)
    return BoundingBox(
        page=page,
        x0=round(max(0.0, min(1.0, x0 / w)), 4),
        y0=round(max(0.0, min(1.0, top / h)), 4),
        x1=round(max(0.0, min(1.0, x1 / w)), 4),
        y1=round(max(0.0, min(1.0, bottom / h)), 4),
        coord_space="normalized_0_1",
    )


def _group_words_into_lines(words: list[dict], y_tolerance: float = 4.0) -> list[dict]:
    """Sort words into visual reading lines by (top, x0)."""
    if not words:
        return []
    sorted_words = sorted(words, key=lambda w: (round(w["top"] / y_tolerance), w["x0"]))
    lines: list[list[dict]] = []
    current_line: list[dict] = []
    current_y: Optional[float] = None

    for w in sorted_words:
        if current_y is None or abs(w["top"] - current_y) <= y_tolerance:
            current_line.append(w)
            if current_y is None:
                current_y = w["top"]
        else:
            lines.append(sorted(current_line, key=lambda x: x["x0"]))
            current_line = [w]
            current_y = w["top"]
    if current_line:
        lines.append(sorted(current_line, key=lambda x: x["x0"]))

    merged: list[dict] = []
    for line_words in lines:
        merged.append({
            "text": " ".join(w["text"] for w in line_words),
            "x0": min(w["x0"] for w in line_words),
            "top": min(w["top"] for w in line_words),
            "x1": max(w["x1"] for w in line_words),
            "bottom": max(w["bottom"] for w in line_words),
        })
    return merged


def extract_native_pdf_pages(
    data: bytes,
    target_pages: Optional[list[int]] = None,
) -> dict[int, dict]:
    """
    Extract structured line spans and full text for selected 1-based page numbers.
    Returns {page_number: {"text": str, "spans": list[TextSpan], "tables": list, "warnings": list[str]}}.
    """
    results: dict[int, dict] = {}
    repeated_top_lines: Counter[str] = Counter()

    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                if target_pages is not None and page_num not in target_pages:
                    continue

                warnings: list[str] = []
                w = float(page.width or 612.0)
                h = float(page.height or 792.0)

                words = page.extract_words(
                    keep_blank_chars=False,
                    x_tolerance=3,
                    y_tolerance=3,
                ) or []
                lines = _group_words_into_lines(words)
                spans: list[TextSpan] = []
                for ln in lines:
                    spans.append(
                        TextSpan(
                            text=ln["text"],
                            page=page_num,
                            bbox=_normalize_bbox(
                                page_num, ln["x0"], ln["top"], ln["x1"], ln["bottom"], w, h
                            ),
                            engine_confidence=None,  # Native PDF text has no OCR confidence
                            source="native_text",
                        )
                    )

                if lines:
                    repeated_top_lines[lines[0]["text"].strip()] += 1

                # Extract raw text cleanly; preserve line layout
                raw_text = "\n".join(s.text for s in spans)
                if not raw_text.strip():
                    raw_text = (page.extract_text() or "").strip()

                tables = []
                try:
                    tables = page.extract_tables() or []
                except Exception:
                    warnings.append(f"Page {page_num}: table extraction skipped")

                results[page_num] = {
                    "text": raw_text,
                    "spans": spans,
                    "tables": tables,
                    "warnings": warnings,
                    "repeated_headers": [],
                }

        # Tag repeated multi-page headers when >1 page shares identical top line
        if len(results) > 1:
            headers = [txt for txt, cnt in repeated_top_lines.items() if cnt > 1 and txt]
            for page_info in results.values():
                page_info["repeated_headers"] = headers

    except Exception as exc:
        # Clean pypdf fallback if pdfplumber fails on malformed coordinate streams
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data), strict=False)
        for page_num, page in enumerate(reader.pages, start=1):
            if target_pages is not None and page_num not in target_pages:
                continue
            txt = (page.extract_text() or "").strip()
            spans = [
                TextSpan(text=line, page=page_num, bbox=None, engine_confidence=None, source="native_text")
                for line in txt.splitlines()
                if line.strip()
            ]
            results[page_num] = {
                "text": txt,
                "spans": spans,
                "tables": [],
                "warnings": [f"Fallback to pypdf on page {page_num}: {exc}"],
                "repeated_headers": [],
            }

    return results
