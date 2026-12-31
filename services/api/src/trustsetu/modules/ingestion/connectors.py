"""
Permitted Real-World Data Source Connectors.

Strict compliance:
- Only connects to verified open public URLs on an explicit host allowlist.
- Respects rate limits, bounded timeouts, and payload caps.
- Never scrapes CAPTCHA-gated portals, bypasses HTTP 403/auth, or fabricates government data.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any
from urllib.parse import urlparse

import httpx

from trustsetu.modules.ingestion.parsers import MAX_INGEST_BYTES, parse_xml_bytes

ALLOWED_PUBLIC_SOURCE_HOSTS = frozenset({
    "search.worldbank.org",
    "api.worldbank.org",
    "unstats.un.org",
    "open.unicef.org",
    "unicefdatasites.prod.acquia-sites.com",
    "iatiregistry.org",
    "aidstream.s3.us-west-2.amazonaws.com",
    "data.gov.in",
})


def _assert_allowed_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() not in ALLOWED_PUBLIC_SOURCE_HOSTS:
        raise ValueError(f"Blocked unapproved external URL host: {parsed.hostname}")
    return url


async def _bounded_get_bytes(url: str, *, timeout_s: float = 30.0) -> bytes:
    _assert_allowed_url(url)
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            current_url = url
            async with httpx.AsyncClient(timeout=timeout_s, follow_redirects=False) as client:
                for _hop in range(3):
                    _assert_allowed_url(current_url)
                    resp = await client.get(
                        current_url,
                        headers={"User-Agent": "TrustSetu360-JANVISHWAS/1.0 (Open-Data-Ingestion)"},
                    )
                    if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("location"):
                        from urllib.parse import urljoin

                        current_url = urljoin(current_url, resp.headers["location"])
                        continue
                    resp.raise_for_status()
                    if len(resp.content) > MAX_INGEST_BYTES:
                        raise ValueError(f"Response from {current_url} exceeds {MAX_INGEST_BYTES} bytes.")
                    return resp.content
                raise ValueError(f"Too many redirects fetching {url}")
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(0.3)
    assert last_exc is not None
    raise last_exc


async def fetch_world_bank_india_projects(
    *,
    max_projects: int = 120,
    rows_per_page: int = 50,
) -> list[dict[str, Any]]:
    """Fetch real India development projects from World Bank Search API v2 (CC BY 4.0)."""
    collected: list[dict[str, Any]] = []
    offset = 0
    while len(collected) < max_projects:
        rows = min(rows_per_page, max_projects - len(collected))
        url = (
            "https://search.worldbank.org/api/v2/projects"
            f"?countrycode_exact=IN&format=json&rows={rows}&os={offset}"
            "&fl=id,project_name,status,totalamt,grantamt,ibrdcommamt,idacommamt,"
            "boardapprovaldate,closingdate,impagency,sector1,theme1,countryshortname,url"
        )
        raw = await _bounded_get_bytes(url, timeout_s=20.0)
        payload = json.loads(raw.decode("utf-8"))
        proj_dict = payload.get("projects") or {}
        if not proj_dict:
            break
        batch_count = 0
        for pid, item in proj_dict.items():
            if not isinstance(item, dict):
                continue
            batch_count += 1
            # Keep upstream field names and missing values intact for source review.
            collected.append({
                **item,
                "external_record_id": str(item.get("id") or pid),
                "source_url": item.get("url") or f"https://projects.worldbank.org/en/projects-operations/project-detail/{pid}",
            })
        if batch_count < rows:
            break
        offset += batch_count
        await asyncio.sleep(0.25)
    return collected


async def fetch_un_sdg_india_data(
    *,
    goals: tuple[int, ...] = (1, 3, 4, 6),
    page_size: int = 40,
) -> list[dict[str, Any]]:
    """Fetch official UN SDG India (M49=356) indicator observations."""
    rows: list[dict[str, Any]] = []
    for goal in goals:
        url = f"https://unstats.un.org/sdgs/UNSDGAPIV5/v1/sdg/Goal/Data?goal={goal}&areaCode=356&pageSize={page_size}"
        raw = await _bounded_get_bytes(url, timeout_s=20.0)
        payload = json.loads(raw.decode("utf-8"))
        for item in payload.get("data") or []:
            rows.append({
                "external_record_id": f"UNSDG-IN-G{goal}-{item.get('series')}-{item.get('timePeriodStart')}",
                "goal": str(goal),
                "series_code": item.get("series"),
                "series_description": item.get("seriesDescription"),
                "indicator": item.get("indicator"),
                "year": item.get("timePeriodStart"),
                "value": item.get("value"),
                "geo_area": item.get("geoAreaName") or "India",
                "source_url": "https://unstats.un.org/sdgs/",
            })
        await asyncio.sleep(0.2)
    return rows


async def fetch_iati_india_xml_feed(
    *,
    feed_url: str = "https://open.unicef.org/sites/transparency/files/countrydata/iatiActivity_India.xml",
    max_activities: int = 250,
) -> list[dict[str, Any]]:
    """Fetch and parse real India-filtered IATI 2.03 XML activities and transactions."""
    raw = await _bounded_get_bytes(feed_url, timeout_s=60.0)
    return parse_xml_bytes(raw, country_filter="IN", max_activities=max_activities)


async def fetch_ogd_india_catalog(
    *,
    keyword: str = "NGO",
    limit: int = 15,
) -> list[dict[str, Any]]:
    """Fetch official OGD India (data.gov.in) dataset catalog metadata."""
    from urllib.parse import quote

    url = f"https://data.gov.in/backend/dmspublic/v1/resources?filters[title]={quote(keyword)}&limit={limit}&format=json"
    raw = await _bounded_get_bytes(url, timeout_s=20.0)
    payload = json.loads(raw.decode("utf-8"))
    rows = (payload.get("data") or {}).get("rows") or []
    out: list[dict[str, Any]] = []
    for row in rows:
        out.append({
            "catalog_uuid": (row.get("catalog_uuid") or [None])[0],
            "title": (row.get("title") or ["OGD Dataset"])[0],
            "catalog_title": (row.get("catalog_title") or [None])[0],
            "ministry": (row.get("cdos_state_ministry") or [None])[0],
            "datafile_url": (row.get("datafile") or [None])[0],
            "node_alias": (row.get("node_alias") or [None])[0],
        })
    return out
