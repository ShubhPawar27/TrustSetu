"""
Deterministic Public Knowledge Corpus Builder & Preprocessor (Phase 15.4, Steps 5-9).

Builds strictly allowlisted, provenance-bound chunks from approved `published`
public snapshot projections (`build_enhanced_public_profile` / public snapshot dicts).
Never accesses private ledger tables, private documents, draft/retracted snapshots,
or restricted keys.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from ml.retrieval.contracts import (
    CHUNKING_VERSION,
    CORPUS_V2_VERSION,
    PublicChunkType,
    PublicCorpusChunk,
    PublicCorpusManifest,
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"\s+")

FORBIDDEN_CORPUS_PATTERNS = (
    "storage_key",
    "x-amz-signature",
    "x-amz-credential",
    "password_hash",
    "reviewer internal note",
    "fraud_score",
    "trust_score",
    "trustworthiness_score",
    "transaction_reference",
    "invoice_reference",
)


def preprocess_public_text(text: Optional[str], max_len: int = 1200) -> str:
    """Apply Unicode NFC normalization, safe HTML tag removal, and control-char stripping."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFC", str(text))
    no_html = _HTML_TAG_RE.sub(" ", norm)
    no_ctrl = _CTRL_CHARS_RE.sub(" ", no_html)
    collapsed = _MULTI_SPACE_RE.sub(" ", no_ctrl).strip()
    if len(collapsed) > max_len:
        collapsed = collapsed[: max_len - 3].rstrip() + "..."
    return collapsed


def assert_public_chunk_safe(chunk: PublicCorpusChunk) -> None:
    """Fail closed if any restricted pattern slips into a chunk."""
    blob = f"{chunk.title} {chunk.text} {chunk.source_name or ''} {chunk.source_url or ''}".lower()
    for pat in FORBIDDEN_CORPUS_PATTERNS:
        if pat in blob:
            raise ValueError(f"Privacy boundary breach detected in public corpus chunk: {pat}")


def _fmt_inr_opt(val: Any) -> Optional[str]:
    if val is None or val == "":
        return None
    try:
        dec = Decimal(str(val).replace(",", "").strip()).quantize(Decimal("0.01"))
        return f"{dec:.2f}"
    except (InvalidOperation, ValueError):
        return None


def _compute_chunk_sha(chunk: PublicCorpusChunk) -> str:
    data = chunk.model_dump(exclude={"content_sha256"})
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_chunks_from_public_profile(profile: dict[str, Any]) -> list[PublicCorpusChunk]:
    """
    Chunk a currently `published` JANVISHWAS profile dict into self-contained,
    provenance-bound knowledge units (Step 8).
    """
    org = profile.get("organization") or {}
    pub = profile.get("publication") or {}
    if pub.get("status") != "published":
        # Strict public boundary: skip non-published snapshots completely
        return []

    org_id = str(org.get("organization_id") or org.get("id") or "")
    snapshot_id = str(pub.get("snapshot_id") or f"snap-{org_id}-v{pub.get('version_number', 1)}")
    version_num = int(pub.get("version_number") or 1)
    pub_name = preprocess_public_text(org.get("public_name"), 200)
    pub_state = preprocess_public_text(org.get("public_state"), 100)
    pub_district = preprocess_public_text(org.get("public_district"), 100)
    pub_sector = preprocess_public_text(org.get("public_sector"), 120)
    pub_desc = preprocess_public_text(org.get("public_description"), 800)
    p_start = pub.get("reporting_period_start")
    p_end = pub.get("reporting_period_end")
    period_str = (
        f"{p_start} to {p_end}"
        if p_start and p_end
        else (f"From {p_start}" if p_start else "Reporting period not specified")
    )
    published_at = str(pub.get("published_at") or "")

    chunks: list[PublicCorpusChunk] = []
    seen_hashes: set[str] = set()

    def _add_chunk(
        *,
        suffix: str,
        chunk_type: PublicChunkType,
        title: str,
        text: str,
        amount_inr: Optional[str] = None,
        currency: Optional[str] = None,
        category_label: Optional[str] = None,
        source_name: Optional[str] = None,
        source_status: Optional[str] = None,
        source_date: Optional[str] = None,
        source_url: Optional[str] = None,
    ) -> None:
        c = PublicCorpusChunk(
            chunk_id=f"{snapshot_id}:{suffix}",
            organization_id=org_id,
            snapshot_id=snapshot_id,
            snapshot_version=version_num,
            chunk_type=chunk_type,
            title=preprocess_public_text(title, 200),
            text=preprocess_public_text(text, 1200),
            public_name=pub_name,
            public_state=pub_state,
            public_district=pub_district,
            public_sector=pub_sector,
            reporting_period_start=p_start,
            reporting_period_end=p_end,
            published_at=published_at,
            amount_inr=amount_inr,
            currency=currency,
            category_label=category_label,
            source_name=preprocess_public_text(source_name, 160) if source_name else None,
            source_status=source_status,
            source_date=source_date,
            source_url=source_url,
            language="en",
        )
        c.content_sha256 = _compute_chunk_sha(c)
        assert_public_chunk_safe(c)
        if c.content_sha256 not in seen_hashes:
            seen_hashes.add(c.content_sha256)
            chunks.append(c)

    # 1. NGO Overview Chunk
    _add_chunk(
        suffix="overview",
        chunk_type="ngo_overview",
        title=f"{pub_name} — Public Transparency Overview",
        text=(
            f"Organization: {pub_name}. Location: {pub_district}, {pub_state}. "
            f"Sector: {pub_sector}. Reporting Period: {period_str}. "
            f"Snapshot Version: v{version_num}, Published At: {published_at}. "
            f"Description: {pub_desc or 'No public description provided.'}"
        ),
        source_name="Published JANVISHWAS Snapshot Metadata",
        source_status="NGO_SUBMITTED",
        source_date=published_at[:10] if published_at else None,
    )

    # 2. Reporting Period Chunk
    _add_chunk(
        suffix="period",
        chunk_type="reporting_period",
        title=f"{pub_name} — Reporting Period & Publication Freshness",
        text=(
            f"{pub_name} latest published disclosure covers reporting period {period_str} "
            f"(publication version v{version_num}, published at {published_at})."
        ),
        source_name="Published JANVISHWAS Snapshot Metadata",
        source_status="NGO_SUBMITTED",
        source_date=published_at[:10] if published_at else None,
    )

    # 3. Funding items (keep amount + currency + reporting period + source bound together!)
    for idx, item in enumerate(profile.get("funding") or []):
        amt = _fmt_inr_opt(item.get("amount_value"))
        label = preprocess_public_text(item.get("label"), 160)
        sname = preprocess_public_text(item.get("source_name"), 160) or "Disclosed Funding Source"
        sstat = str(item.get("source_status") or "NGO_SUBMITTED")
        sdt = str(item.get("source_date") or "")
        amt_desc = f"INR {amt}" if amt is not None else preprocess_public_text(item.get("text_value") or "Not available")
        _add_chunk(
            suffix=f"funding_{idx}",
            chunk_type="funding_fact",
            title=f"{pub_name} — Funding: {label}",
            text=(
                f"For {pub_name} during reporting period {period_str}: {label} is {amt_desc} "
                f"(source: {sname}, source_status: {sstat}, observation_date: {sdt}, snapshot v{version_num})."
            ),
            amount_inr=amt,
            currency="INR" if amt is not None else None,
            category_label=str(item.get("item_type") or label),
            source_name=sname,
            source_status=sstat,
            source_date=sdt,
            source_url=item.get("source_url"),
        )

    # 4. Expenditure items (totals & categories bound to provenance)
    for idx, item in enumerate(profile.get("expenditure") or []):
        amt = _fmt_inr_opt(item.get("amount_value"))
        label = preprocess_public_text(item.get("label"), 160)
        itype = str(item.get("item_type") or "expenditure_total")
        ctype: PublicChunkType = "expenditure_category" if itype == "expenditure_category" else "expenditure_fact"
        sname = preprocess_public_text(item.get("source_name"), 160) or "Disclosed Expenditure Record"
        sstat = str(item.get("source_status") or "NGO_SUBMITTED")
        sdt = str(item.get("source_date") or "")
        amt_desc = f"INR {amt}" if amt is not None else preprocess_public_text(item.get("text_value") or "Not available")
        _add_chunk(
            suffix=f"exp_{idx}",
            chunk_type=ctype,
            title=f"{pub_name} — Expenditure: {label}",
            text=(
                f"For {pub_name} during reporting period {period_str}: {label} reported as {amt_desc} "
                f"(source: {sname}, source_status: {sstat}, observation_date: {sdt}, snapshot v{version_num})."
            ),
            amount_inr=amt,
            currency="INR" if amt is not None else None,
            category_label=label,
            source_name=sname,
            source_status=sstat,
            source_date=sdt,
            source_url=item.get("source_url"),
        )

    # 5. Published projects
    for idx, item in enumerate(profile.get("projects") or []):
        amt = _fmt_inr_opt(item.get("amount_value"))
        label = preprocess_public_text(item.get("label"), 160)
        tval = preprocess_public_text(item.get("text_value"), 500)
        sname = preprocess_public_text(item.get("source_name"), 160) or "Disclosed Project Summary"
        sstat = str(item.get("source_status") or "NGO_SUBMITTED")
        sdt = str(item.get("source_date") or "")
        budget_txt = f" (Allocated/budgeted: INR {amt})" if amt is not None else ""
        _add_chunk(
            suffix=f"proj_{idx}",
            chunk_type="project_summary",
            title=f"{pub_name} — Project: {label}",
            text=(
                f"Published project for {pub_name} ({pub_sector}, {pub_state}) in {period_str}: "
                f"{label}{budget_txt}. {tval} (source: {sname}, status: {sstat}, date: {sdt})."
            ),
            amount_inr=amt,
            currency="INR" if amt is not None else None,
            category_label=label,
            source_name=sname,
            source_status=sstat,
            source_date=sdt,
            source_url=item.get("source_url"),
        )

    # 6. Registrations, FCRA & Transparency Availability Indicators
    for idx, item in enumerate(profile.get("registrations") or []):
        label = preprocess_public_text(item.get("label"), 160)
        tval = preprocess_public_text(item.get("text_value"), 300)
        sname = preprocess_public_text(item.get("source_name"), 160) or "Public Registration Indicator"
        sstat = str(item.get("source_status") or "NGO_SUBMITTED")
        sdt = str(item.get("source_date") or "")
        _add_chunk(
            suffix=f"reg_{idx}",
            chunk_type="fcra_registration",
            title=f"{pub_name} — {label}",
            text=(
                f"Public indicator for {pub_name}: {label} = {tval or 'Not specified'} "
                f"(source: {sname}, status: {sstat}, date: {sdt})."
            ),
            category_label=str(item.get("item_type") or label),
            source_name=sname,
            source_status=sstat,
            source_date=sdt,
            source_url=item.get("source_url"),
        )

    for idx, item in enumerate(profile.get("transparency_indicators") or []):
        itype = str(item.get("item_type") or "disclosure_availability")
        if itype in ("registration_reference", "fcra_reference"):
            continue  # Already captured cleanly above
        label = preprocess_public_text(item.get("label"), 160)
        tval = preprocess_public_text(item.get("text_value"), 300)
        sname = preprocess_public_text(item.get("source_name"), 160) or "Disclosure Availability Indicator"
        sstat = str(item.get("source_status") or "NOT_ASSESSED")
        sdt = str(item.get("source_date") or "")
        ctype2: PublicChunkType = "fcra_registration" if "fcra" in label.lower() else "disclosure_availability"
        _add_chunk(
            suffix=f"ind_{idx}",
            chunk_type=ctype2,
            title=f"{pub_name} — {label}",
            text=(
                f"{pub_name} transparency indicator '{label}': {tval} "
                f"(source: {sname}, status: {sstat}, date: {sdt})."
            ),
            category_label=label,
            source_name=sname,
            source_status=sstat,
            source_date=sdt,
            source_url=item.get("source_url"),
        )

    # 7. Deduplicated Source Observations
    for idx, src in enumerate(profile.get("sources") or []):
        sname = preprocess_public_text(src.get("source_name"), 160) or "Public Source"
        sstat = str(src.get("source_status") or "NGO_SUBMITTED")
        sdt = str(src.get("source_date") or "")
        _add_chunk(
            suffix=f"src_{idx}",
            chunk_type="source_observation",
            title=f"{pub_name} — Source: {sname}",
            text=(
                f"Approved disclosure source for {pub_name} ({period_str}): {sname}, "
                f"source_status={sstat}, observation_date={sdt}, snapshot v{version_num}."
            ),
            source_name=sname,
            source_status=sstat,
            source_date=sdt,
            source_url=src.get("source_url"),
        )

    return chunks


def build_corpus_and_manifest(
    profiles: list[dict[str, Any]],
    *,
    embedding_model_id: Optional[str] = None,
    embedding_dim: Optional[int] = None,
    index_config: Optional[dict[str, Any]] = None,
    is_synthetic: bool = True,
) -> tuple[list[PublicCorpusChunk], PublicCorpusManifest]:
    """Build reproducible corpus chunks + SHA-256 manifest strictly from published profiles."""
    all_chunks: list[PublicCorpusChunk] = []
    snap_versions: dict[str, int] = {}

    for prof in profiles:
        pub = prof.get("publication") or {}
        if pub.get("status") != "published":
            continue
        org_id = str((prof.get("organization") or {}).get("organization_id") or "")
        if org_id:
            snap_versions[org_id] = int(pub.get("version_number") or 1)
        all_chunks.extend(build_chunks_from_public_profile(prof))

    all_chunks.sort(key=lambda c: c.chunk_id)
    corpus_json = json.dumps([c.model_dump() for c in all_chunks], sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(corpus_json.encode("utf-8")).hexdigest()

    manifest = PublicCorpusManifest(
        corpus_version=CORPUS_V2_VERSION,
        chunking_version=CHUNKING_VERSION,
        generated_at=datetime.now(timezone.utc).isoformat(),
        snapshot_count=len(snap_versions),
        snapshot_versions=snap_versions,
        chunk_count=len(all_chunks),
        content_sha256=digest,
        embedding_model_id=embedding_model_id,
        embedding_dim=embedding_dim,
        index_config=index_config or {},
        is_synthetic=is_synthetic,
    )
    return all_chunks, manifest
