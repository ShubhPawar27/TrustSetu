"""
Multi-Format Safe Parsers for Data Ingestion Engine.

Supports:
- csv (UTF-8 / UTF-8 BOM)
- xlsx (Safe bounded OOXML parser using stdlib zipfile + defusedxml)
- json (array or wrapped data/rows/records/projects, depth-capped)
- xml (defusedxml native IATI 2.03 <iati-activity> parser + generic XML record elements)
- pdf (permitted bounded pypdf metadata/text extractor with script-token rejection)
- manual (JSON record list, depth-capped)

Security bounds:
- Prevents zip bombs via actual decompressed byte counting (`MAX_INGEST_BYTES = 64 MB`, `MAX_XLSX_CELLS = 50000`)
- Rejects macro-enabled workbooks (`xl/vbaProject.bin`) and unsafe spreadsheet formulas
- Disables external DTD/entity expansion and DOCTYPE via `defusedxml` + explicit string checks
- Rejects binary signatures disguised as text payloads and enforces JSON nesting depth <= 16
- Neutralizes dangerous privilege-escalation columns
"""
from __future__ import annotations

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

from defusedxml import ElementTree as DefusedET

MAX_INGEST_BYTES = 64 * 1024 * 1024  # 64 MB cap for XML/XLSX/CSV streams
MAX_XLSX_CELLS = 50_000
MAX_RECORDS_PER_BATCH = 10_000
MAX_JSON_DEPTH = 16
MAX_IATI_TRANSACTIONS_PER_ACTIVITY = 200

_FORMULA_PREFIXES = ("=", "+", "@", "\t", "\r")
_BINARY_SIGNATURES = (
    b"MZ",
    b"\x7fELF",
    b"%PDF-",
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",
    b"GIF87a",
    b"GIF89a",
)
_PDF_DANGEROUS_TOKENS = (b"/JavaScript", b"/JS", b"/Launch", b"/RichMedia")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]")

FORBIDDEN_FIELDS = frozenset({
    "id",
    "created_by",
    "uploaded_by",
    "platform_roles",
    "password_hash",
    "environment_scope",
})


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula prefixes on exported CSV cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def sanitize_ingest_filename(raw_filename: str | None, expected_format: str) -> str:
    """Validate and strip path traversal, null bytes, and mismatched macro extensions."""
    if not raw_filename or "\x00" in raw_filename:
        raise ValueError("Invalid or missing upload filename.")
    if ".." in raw_filename or "/" in raw_filename or "\\" in raw_filename:
        base = PureWindowsPath(PurePosixPath(raw_filename).name).name
        if not base:
            raise ValueError("Invalid traversal filename.")
    else:
        base = raw_filename
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip().lstrip(".")
    if not cleaned:
        raise ValueError("Upload filename contains no valid characters.")
    lower = cleaned.lower()
    if lower.endswith((".xlsm", ".xltm", ".exe", ".dll", ".bat", ".cmd", ".ps1", ".sh")):
        raise ValueError(f"Unsafe executable or macro-enabled file extension rejected: {cleaned}")
    expected_ext = f".{expected_format.lower()}"
    if expected_format.lower() in ("csv", "xlsx", "json", "xml", "pdf") and "." in lower:
        if not lower.endswith(expected_ext):
            raise ValueError(f"Filename extension does not match declared ingest_format '{expected_format}'.")
    return cleaned[:200]


def validate_magic_bytes(ingest_format: str, data: bytes) -> None:
    """Verify uploaded file magic bytes strictly match declared ingest_format."""
    if len(data) == 0:
        raise ValueError("Uploaded ingestion file must not be empty.")
    fmt = ingest_format.lower()
    if fmt == "xlsx":
        if not data.startswith(b"PK\x03\x04"):
            raise ValueError("Invalid Excel (.xlsx) file signature; expected OOXML ZIP header.")
        return
    if fmt == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file signature; expected %PDF- header.")
        return
    if fmt in ("csv", "json", "xml"):
        if b"\x00" in data[:4096]:
            raise ValueError(f"Binary null bytes prohibited in text {fmt.upper()} payload.")
        for sig in _BINARY_SIGNATURES + (b"PK\x03\x04",):
            if data.startswith(sig):
                raise ValueError(f"Binary file signature rejected for {fmt.upper()} ingestion format.")
        if fmt == "xml":
            stripped = data.lstrip(b"\xef\xbb\xbf \t\r\n")
            if not stripped.startswith(b"<"):
                raise ValueError("Invalid XML payload; expected XML root element starting with '<'.")
        elif fmt == "json":
            stripped = data.lstrip(b"\xef\xbb\xbf \t\r\n")
            if not stripped.startswith((b"{", b"[")):
                raise ValueError("Invalid JSON payload; expected '{' or '[' root.")


def _check_json_depth(obj: Any, *, max_depth: int = MAX_JSON_DEPTH) -> None:
    """Iterative depth check to reject deeply nested JSON bombs without stack overflow."""
    stack: list[tuple[Any, int]] = [(obj, 1)]
    while stack:
        cur, depth = stack.pop()
        if depth > max_depth:
            raise ValueError(f"JSON nesting exceeds maximum allowed depth of {max_depth}.")
        if isinstance(cur, dict):
            for val in cur.values():
                if isinstance(val, (dict, list)):
                    stack.append((val, depth + 1))
        elif isinstance(cur, list):
            for val in cur:
                if isinstance(val, (dict, list)):
                    stack.append((val, depth + 1))


def _is_numeric_literal(s: str) -> bool:
    try:
        Decimal(s.replace(",", "").strip())
        return True
    except (InvalidOperation, ValueError):
        return False


def _neutralize_formula_value(val: str, *, key_name: str) -> str:
    """Reject or neutralize spreadsheet formula payloads in ingested text cells."""
    if not val:
        return val
    # Allow signed numbers in explicit numeric fields or pure signed literals like -3035.00
    if val[0] == "-" and _is_numeric_literal(val):
        return val
    if val[0] in _FORMULA_PREFIXES or (val[0] == "-" and not _is_numeric_literal(val)):
        raise ValueError(
            f"Potentially unsafe spreadsheet formula prefix detected in field '{key_name}'."
        )
    return val


def _sanitize_key(k: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", k.strip().lower()).strip("_")


def _clean_record(raw: dict[str, Any], *, reject_formulas: bool = False) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for k, v in raw.items():
        nk = _sanitize_key(str(k))
        if not nk or nk in FORBIDDEN_FIELDS:
            continue
        if isinstance(v, str):
            v = v.strip()
            if v == "":
                v = None
            elif reject_formulas:
                v = _neutralize_formula_value(v, key_name=nk)
        cleaned[nk] = v
    return cleaned


def parse_csv_bytes(data: bytes) -> list[dict[str, Any]]:
    validate_magic_bytes("csv", data)
    if len(data) > MAX_INGEST_BYTES:
        raise ValueError("CSV payload exceeds maximum allowed size.")
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row.")
    rows: list[dict[str, Any]] = []
    for row in reader:
        if len(rows) >= MAX_RECORDS_PER_BATCH:
            break
        cleaned = _clean_record(dict(row), reject_formulas=True)
        if any(v is not None for v in cleaned.values()):
            rows.append(cleaned)
    return rows


def _col_ref_to_idx(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha()).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _read_zip_member_bounded(zf: zipfile.ZipFile, name: str, remaining_budget: list[int]) -> bytes:
    """Read zip member while tracking ACTUAL decompressed bytes to stop zip bombs."""
    chunks: list[bytes] = []
    with zf.open(name) as fp:
        while True:
            chunk = fp.read(65536)
            if not chunk:
                break
            remaining_budget[0] -= len(chunk)
            if remaining_budget[0] < 0:
                raise ValueError("Excel archive expanded bytes exceed zip-bomb safety limit.")
            chunks.append(chunk)
    return b"".join(chunks)


def _assert_no_xml_dtd(raw_bytes: bytes) -> None:
    upper_head = raw_bytes[:16384].decode("utf-8", errors="ignore").upper()
    if "<!DOCTYPE" in upper_head or "<!ENTITY" in upper_head:
        raise ValueError("XML DOCTYPE/ENTITY declarations are prohibited for XXE protection.")


def parse_xlsx_bytes(data: bytes) -> list[dict[str, Any]]:
    validate_magic_bytes("xlsx", data)
    if len(data) > MAX_INGEST_BYTES:
        raise ValueError("Excel (.xlsx) payload exceeds maximum allowed size.")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid Excel (.xlsx) archive.") from exc

    with zf:
        names = zf.namelist()
        # Reject macro-enabled Excel workbooks explicitly
        if any("vbaproject.bin" in n.lower() for n in names):
            raise ValueError("Macro-enabled Excel workbooks (.xlsm / vbaProject.bin) are prohibited.")
        total_uncompressed = sum(info.file_size for info in zf.infolist())
        if total_uncompressed > MAX_INGEST_BYTES * 2:
            raise ValueError("Excel archive declared size exceeds safety limit.")

        budget = [MAX_INGEST_BYTES * 2]
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            ss_bytes = _read_zip_member_bounded(zf, "xl/sharedStrings.xml", budget)
            _assert_no_xml_dtd(ss_bytes)
            ss_root = DefusedET.fromstring(ss_bytes)
            for si in ss_root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    parts = [
                        (t.text or "")
                        for t in si.iter()
                        if t.tag.endswith("}t") or t.tag == "t"
                    ]
                    shared_strings.append("".join(parts))

        sheet_names = sorted(
            n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
        )
        if not sheet_names:
            raise ValueError("Excel workbook contains no worksheets.")

        ws_bytes = _read_zip_member_bounded(zf, sheet_names[0], budget)
        _assert_no_xml_dtd(ws_bytes)
        ws_root = DefusedET.fromstring(ws_bytes)
        grid_rows: list[list[str]] = []
        cell_count = 0
        for row_el in ws_root.iter():
            if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                continue
            row_vals: dict[int, str] = {}
            max_col = 0
            for c_el in row_el:
                if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                    continue
                cell_count += 1
                if cell_count > MAX_XLSX_CELLS:
                    raise ValueError("Excel sheet exceeds maximum cell limit.")
                ref = c_el.attrib.get("r", "")
                col_idx = _col_ref_to_idx(ref) if ref else len(row_vals)
                max_col = max(max_col, col_idx)
                ctype = c_el.attrib.get("t", "")
                val_text = ""
                if ctype == "inlineStr":
                    val_text = "".join(
                        t.text or ""
                        for t in c_el.iter()
                        if t.tag.endswith("}t") or t.tag == "t"
                    )
                else:
                    # Reject live formula elements (`<f>`) paired with missing/unsafe values
                    f_el = next((ch for ch in c_el if ch.tag.endswith("}f") or ch.tag == "f"), None)
                    v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                    if f_el is not None and f_el.text and f_el.text.strip().upper().startswith(("CMD", "HYPERLINK", "WEBSERVICE")):
                        raise ValueError("Unsafe executable spreadsheet formula function rejected.")
                    raw_v = (v_el.text or "").strip() if v_el is not None else ""
                    if ctype == "s" and raw_v.isdigit():
                        idx = int(raw_v)
                        val_text = shared_strings[idx] if idx < len(shared_strings) else ""
                    else:
                        val_text = raw_v
                row_vals[col_idx] = val_text.strip()
            if row_vals:
                dense = [row_vals.get(i, "") for i in range(max_col + 1)]
                if any(x != "" for x in dense):
                    grid_rows.append(dense)

        if len(grid_rows) < 2:
            return []
        headers = [_sanitize_key(h) or f"col_{i}" for i, h in enumerate(grid_rows[0])]
        records: list[dict[str, Any]] = []
        for r in grid_rows[1 : MAX_RECORDS_PER_BATCH + 1]:
            rec = {headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers))}
            cleaned = _clean_record(rec, reject_formulas=True)
            if any(v is not None for v in cleaned.values()):
                records.append(cleaned)
        return records


def parse_json_bytes(data: bytes) -> list[dict[str, Any]]:
    validate_magic_bytes("json", data)
    if len(data) > MAX_INGEST_BYTES:
        raise ValueError("JSON payload exceeds maximum allowed size.")
    obj = json.loads(data.decode("utf-8"))
    _check_json_depth(obj, max_depth=MAX_JSON_DEPTH)
    if isinstance(obj, list):
        items = obj
    elif isinstance(obj, dict):
        items = None
        for key in ("data", "records", "rows", "results", "items"):
            if isinstance(obj.get(key), list):
                items = obj[key]
                break
        if items is None and isinstance(obj.get("projects"), dict):
            items = list(obj["projects"].values())
        if items is None:
            items = [obj]
    else:
        raise ValueError("JSON payload must be an object or array of objects.")

    assert items is not None
    out: list[dict[str, Any]] = []
    for item in items[:MAX_RECORDS_PER_BATCH]:
        if isinstance(item, dict):
            out.append(_clean_record(item, reject_formulas=True))
    return out


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _first_narrative(el: ET.Element | None) -> str | None:
    if el is None:
        return None
    for ch in el.iter():
        if _local_tag(ch.tag) == "narrative" and ch.text and ch.text.strip():
            return ch.text.strip()
    if el.text and el.text.strip():
        return el.text.strip()
    return None


def parse_xml_bytes(data: bytes, *, country_filter: str | None = "IN", max_activities: int = 500) -> list[dict[str, Any]]:
    """
    Parse XML bytes securely via defusedxml. Supports IATI 2.03 <iati-activity> streams
    and generic XML record elements. Rejects all DOCTYPE/ENTITY declarations.
    """
    validate_magic_bytes("xml", data)
    if len(data) > MAX_INGEST_BYTES:
        raise ValueError("XML payload exceeds maximum allowed size.")
    raw_text = data.decode("utf-8", errors="replace")
    upper_text = raw_text.upper()
    if "<!ENTITY" in upper_text or "<!DOCTYPE" in upper_text:
        raise ValueError("XML DOCTYPE/ENTITY declarations are prohibited for security.")

    # Stream-parse IATI activities safely using defusedxml
    if "<iati-activity" in raw_text:
        records: list[dict[str, Any]] = []
        ctx = DefusedET.iterparse(io.BytesIO(data), events=("end",), forbid_dtd=True, forbid_entities=True, forbid_external=True)
        for _event, elem in ctx:
            if _local_tag(elem.tag) != "iati-activity":
                continue
            default_curr = elem.attrib.get("default-currency", "USD")
            recipient_codes = [
                rc.attrib.get("code", "").upper()
                for rc in elem.findall("recipient-country")
                if rc.attrib.get("code")
            ]
            if country_filter and recipient_codes and country_filter.upper() not in recipient_codes:
                elem.clear()
                continue

            iati_id = (elem.findtext("iati-identifier") or "").strip()
            title = _first_narrative(elem.find("title")) or iati_id
            desc = _first_narrative(elem.find("description"))

            implementing_org = None
            funding_org = None
            reporting_org = _first_narrative(elem.find("reporting-org"))
            for po in elem.findall("participating-org"):
                role = po.attrib.get("role", "")
                name = _first_narrative(po) or po.attrib.get("ref")
                if role == "4" and not implementing_org and name:
                    implementing_org = name
                elif role == "1" and not funding_org and name:
                    funding_org = name
                elif not implementing_org and name:
                    implementing_org = name

            sector_el = elem.find("sector")
            sector = _first_narrative(sector_el) or (sector_el.attrib.get("code") if sector_el is not None else None) or "Development & Relief"

            start_date = None
            end_date = None
            for ad in elem.findall("activity-date"):
                atype = ad.attrib.get("type", "")
                iso = ad.attrib.get("iso-date")
                if atype in ("1", "2") and iso and not start_date:
                    start_date = iso[:10]
                if atype in ("3", "4") and iso:
                    end_date = iso[:10]

            budgets: list[dict[str, Any]] = []
            total_budget = Decimal("0.00")
            for b in elem.findall("budget"):
                val_el = b.find("value")
                if val_el is not None and val_el.text:
                    budgets.append({
                        "amount": val_el.text.strip(),
                        "currency": val_el.attrib.get("currency", default_curr),
                        "value_date": val_el.attrib.get("value-date"),
                    })
                    try:
                        total_budget += Decimal(val_el.text.strip())
                    except (InvalidOperation, ValueError):
                        pass

            all_tx_els = elem.findall("transaction")
            txns: list[dict[str, Any]] = []
            for tx in all_tx_els[:MAX_IATI_TRANSACTIONS_PER_ACTIVITY]:
                tt_el = tx.find("transaction-type")
                tv_el = tx.find("value")
                td_el = tx.find("transaction-date")
                tx_desc = _first_narrative(tx.find("description"))
                if tv_el is not None and tv_el.text:
                    txns.append({
                        "type_code": tt_el.attrib.get("code", "") if tt_el is not None else "",
                        "amount": tv_el.text.strip(),
                        "currency": tv_el.attrib.get("currency", default_curr),
                        "date": (td_el.attrib.get("iso-date") if td_el is not None else None) or tv_el.attrib.get("value-date"),
                        "description": tx_desc,
                    })

            records.append({
                "external_record_id": iati_id,
                "title": title,
                "description": desc,
                "reporting_org": reporting_org,
                "funding_agency": funding_org or reporting_org or "International Publisher",
                "implementing_organization": implementing_org or reporting_org or "International Partner Agency",
                "organization_type": "International Development Publisher",
                "sector": sector,
                "currency": default_curr,
                "start_date": start_date,
                "source_start_date_missing": start_date is None,
                "end_date": end_date,
                "total_budget": f"{total_budget:.2f}" if total_budget > 0 else None,
                "budgets": budgets,
                "transactions": txns,
                "transactions_truncated": len(all_tx_els) > MAX_IATI_TRANSACTIONS_PER_ACTIVITY,
                "recipient_countries": recipient_codes or ["IN"],
            })
            elem.clear()
            if len(records) >= max_activities:
                break
        return records

    # Generic XML fallback (defusedxml forbids DTD/entities/external)
    root = DefusedET.fromstring(data, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    out: list[dict[str, Any]] = []
    for child in list(root)[:MAX_RECORDS_PER_BATCH]:
        rec: dict[str, Any] = dict(child.attrib)
        for sub in child:
            rec[_local_tag(sub.tag)] = (sub.text or "").strip()
        if rec:
            out.append(_clean_record(rec, reject_formulas=True))
    return out


def parse_pdf_bytes(data: bytes) -> list[dict[str, Any]]:
    """Extract bounded text lines / key:value pairs safely after PDF script rejection."""
    validate_magic_bytes("pdf", data)
    if len(data) > MAX_INGEST_BYTES:
        raise ValueError("PDF payload exceeds maximum allowed size.")
    for token in _PDF_DANGEROUS_TOKENS:
        if token in data:
            raise ValueError("PDF containing JavaScript, Launch, or RichMedia actions is prohibited.")
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data), strict=False)
    root = reader.trailer.get("/Root")
    if root is not None:
        root_obj = root.get_object()
        if "/Names" in root_obj and "/JavaScript" in root_obj["/Names"].get_object():
            raise ValueError("PDF containing catalog JavaScript actions is prohibited.")
    records: list[dict[str, Any]] = []
    for page_num, page in enumerate(reader.pages[:50], start=1):
        txt = (page.extract_text() or "").strip()
        if not txt:
            continue
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        kv: dict[str, Any] = {"page_number": page_num, "raw_text_excerpt": txt[:800]}
        for ln in lines:
            if ":" in ln and len(ln.split(":", 1)[0]) <= 40:
                k, v = ln.split(":", 1)
                sk = _sanitize_key(k)
                if sk and sk not in FORBIDDEN_FIELDS and v.strip():
                    kv[sk] = v.strip()
        records.append(kv)
    return records


def parse_manual_records(payload: list[dict[str, Any]] | dict[str, Any]) -> list[dict[str, Any]]:
    _check_json_depth(payload, max_depth=MAX_JSON_DEPTH)
    items = payload if isinstance(payload, list) else [payload]
    return [_clean_record(r, reject_formulas=True) for r in items[:MAX_RECORDS_PER_BATCH] if isinstance(r, dict)]
