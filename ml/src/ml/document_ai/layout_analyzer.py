"""
ml/document_ai/layout_analyzer.py — Deterministic Document Layout Analysis (Step 13)

Groups extracted TextSpans (from either native PDF or RapidOCR) into semantic
regions using vertical band heuristics, keyword cues, and reading order:
- heading
- invoice_metadata
- vendor_details
- recipient_details
- item_table
- totals_summary
- footer

Preserves page coordinates and reading order for downstream field extraction.
"""
from __future__ import annotations

import re
from typing import Optional

from ml.document_ai.contracts import BoundingBox, LayoutRegion, TextSpan

_METADATA_CUES = re.compile(
    r"(?i)\b(invoice\s*(?:no|num|number|#)|inv\s*#|voucher\s*(?:no|#)|receipt\s*(?:no|ref|#)|"
    r"date|dated|ref(?:erence)?\s*(?:no|#)?|po\s*(?:no|#))\b"
)
_VENDOR_CUES = re.compile(r"(?i)\b(vendor|supplier|billed\s*by|from|counterparty|payee|issued\s*by)\b")
_RECIPIENT_CUES = re.compile(r"(?i)\b(bill\s*to|billed\s*to|recipient|organization|org\b|buyer|payer)\b")
_TABLE_CUES = re.compile(r"(?i)\b(description|qty|quantity|rate|unit\s*price|item|particulars|amount)\b")
_TOTALS_CUES = re.compile(
    r"(?i)\b(sub\s*-?\s*total|subtotal|discount|tax|gst|cgst|sgst|igst|grand\s*total|"
    r"total\s*(?:payable|due|amount)?|net\s*amount)\b"
)
_FOOTER_CUES = re.compile(r"(?i)\b(synthetic\s*test\s*document|not\s*a\s*valid|authorised\s*signatory|terms)\b")


def _cluster_spans_into_lines(spans: list[TextSpan], y_tol: float = 0.018) -> list[dict]:
    """Group spans into horizontal reading-order lines."""
    if not spans:
        return []

    def _y(s: TextSpan) -> float:
        return s.bbox.y0 if s.bbox else 0.0

    def _x(s: TextSpan) -> float:
        return s.bbox.x0 if s.bbox else 0.0

    ordered = sorted(spans, key=lambda s: (s.page, round(_y(s) / y_tol), _x(s)))
    lines: list[list[TextSpan]] = []
    cur: list[TextSpan] = []
    cur_y: Optional[float] = None
    cur_page: Optional[int] = None

    for s in ordered:
        sy = _y(s)
        if cur_page != s.page or cur_y is None or (s.bbox and abs(sy - cur_y) > y_tol) or s.bbox is None:
            if cur:
                lines.append(cur)
            cur = [s]
            cur_y = sy
            cur_page = s.page
        else:
            cur.append(s)
    if cur:
        lines.append(cur)

    merged: list[dict] = []
    for grp in lines:
        grp_sorted = sorted(grp, key=_x)
        text = " ".join(x.text.strip() for x in grp_sorted if x.text.strip())
        if not text:
            continue
        boxes = [x.bbox for x in grp_sorted if x.bbox is not None]
        bbox = None
        if boxes:
            bbox = BoundingBox(
                page=grp_sorted[0].page,
                x0=min(b.x0 for b in boxes),
                y0=min(b.y0 for b in boxes),
                x1=max(b.x1 for b in boxes),
                y1=max(b.y1 for b in boxes),
                coord_space="normalized_0_1",
            )
        merged.append({
            "page": grp_sorted[0].page,
            "text": text,
            "bbox": bbox,
            "spans": grp_sorted,
        })
    return merged


def _classify_line(text: str, y_rel: float, line_idx: int) -> str:
    if _FOOTER_CUES.search(text) or y_rel >= 0.85:
        return "footer"
    if _TOTALS_CUES.search(text):
        return "totals_summary"
    if _VENDOR_CUES.search(text):
        return "vendor_details"
    if _RECIPIENT_CUES.search(text):
        return "recipient_details"
    if _METADATA_CUES.search(text):
        return "invoice_metadata"
    if _TABLE_CUES.search(text):
        return "item_table"
    if line_idx <= 2 and y_rel <= 0.18:
        return "heading"
    return "unclassified"


def analyze_layout(spans: list[TextSpan]) -> tuple[list[LayoutRegion], list[dict]]:
    """
    Reconstruct logical lines and semantic layout regions from extracted spans.
    Returns (regions, reconstructed_lines).
    """
    lines = _cluster_spans_into_lines(spans)
    if not lines:
        return [], []

    grouped_lines: dict[tuple[int, str], list[dict]] = {}
    for idx, ln in enumerate(lines):
        y_rel = ln["bbox"].y0 if ln["bbox"] else min(0.95, idx * 0.04)
        rtype = _classify_line(ln["text"], y_rel, idx)
        ln["region_type"] = rtype
        grouped_lines.setdefault((ln["page"], rtype), []).append(ln)

    regions: list[LayoutRegion] = []
    for (page, rtype), r_lines in sorted(grouped_lines.items(), key=lambda kv: (kv[0][0], kv[1][0]["bbox"].y0 if kv[1][0]["bbox"] else 0.0)):
        boxes = [l["bbox"] for l in r_lines if l["bbox"] is not None]
        region_bbox = None
        if boxes:
            region_bbox = BoundingBox(
                page=page,
                x0=min(b.x0 for b in boxes),
                y0=min(b.y0 for b in boxes),
                x1=max(b.x1 for b in boxes),
                y1=max(b.y1 for b in boxes),
                coord_space="normalized_0_1",
            )
        regions.append(
            LayoutRegion(
                region_type=rtype,  # type: ignore[arg-type]
                page=page,
                text="\n".join(l["text"] for l in r_lines),
                lines=[l["text"] for l in r_lines],
                bbox=region_bbox,
            )
        )

    return regions, lines
