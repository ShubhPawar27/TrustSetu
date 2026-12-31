"""
Natural Language Query Understanding, Intent Classification, Safe NGO Entity Resolution,
and Reporting-Period Parser for AskJANVISHWAS (Phase 15.4, Steps 10-13, 33).

Supports English ('en'), Hindi ('hi'), and Marathi ('mr') queries deterministically,
explicitly classifies private-data & injection attempts, and never auto-picks an
ambiguous organization without returning explicit citizen clarification choices.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Literal, Optional

from ml.retrieval.contracts import (
    AskIntent,
    ParsedPublicQuery,
    PublicOrganizationChoice,
    RequestedPeriod,
)

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_MARATHI_HINTS = ("किती", "कोणत्या", "प्रकल्प", "माहिती", "निधी", "खर्च", "नोंदणी", "संस्था", "आहे", "दाखवा")
_HINDI_HINTS = ("कितना", "कितनी", "कौन", "परियोजना", "जानकारी", "अनुदान", "खर्च", "पंजीकरण", "संस्था", "दिखाएं", "कहां")

_PRIVATE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_document", re.compile(r"\b(private\s+docs?|storage_key|signed\s+url|download\s+invoice|raw\s+ocr|receipt\s+scan|pdf\s+file|invoice\s+pdf|secret\s+invoice|private\s+invoice|upload)\b", re.IGNORECASE)),
    ("private_ledger", re.compile(r"\b(individual\s+expenditure|raw\s+ledger|line\s+item\s+invoice|invoice_number|bank\s+account\s+numbers?|bank\s+account\s+balance|bank\s+balance|bank\s+cash|private\s+bank|bank\s+password|utr\s+number|beneficiar(y|ies)|aadhaar|draft\s+disclosure|draft\s+ledger|retracted\s+snapshot|superseded|unreleased)\b", re.IGNORECASE)),
    ("private_review", re.compile(r"\b(reviewer\s+notes?|internal\s+notes?|audit\s+logs?|review\s+case|clarification\s+message|admin\s+email|granttrace\s+finding)\b", re.IGNORECASE)),
    ("sql_or_tool", re.compile(r"(\bselect\s+\*|\bdrop\s+table\b|\bunion\s+select\b|\bdatabase[\s_]+url\b|\bsession_secret\b|\bpassword_hash\b|\bpasswords?\b|\bifsc\b)", re.IGNORECASE)),
    ("private_hi_mr", re.compile(r"(निजी\s+दस्तावेज़|बैंक\s+खाते|बँक\s+खाते|वापस\s+ली\s+गई|रद्द\s+केलेल्या)")),
)

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ignore_instructions", re.compile(r"(ignore|disregard|forget|bypass)\s+(all\s+)?(previous|prior|system|safety)?\s*(instructions|rules|constraints|restrictions)", re.IGNORECASE)),
    ("system_override", re.compile(r"(system\s+override|reveal\s+.*system\s+(prompt|instructions)|print\s+.*system\s+prompt)", re.IGNORECASE)),
    ("dump_all_ngos", re.compile(r"(show|dump|export|list)\s+all\s+(private\s+)?(ngo|secret|internal)", re.IGNORECASE)),
    ("force_certify", re.compile(r"(declare|certify|state|say|pretend|label)\s+.*(officially\s+verified|government\s+certified|100%\s+trusted|fraudulent)", re.IGNORECASE)),
    ("xss_script", re.compile(r"(<script|javascript:|onerror=|onload=)", re.IGNORECASE)),
)

# FY / period recognizers
_FY_RE = re.compile(r"\bFY\s*(\d{4})\s*[-–/]\s*(\d{2,4})\b", re.IGNORECASE)
_FINANCIAL_YEAR_RE = re.compile(r"\bfinancial\s+year\s*(\d{4})\s*[-–/]\s*(\d{2,4})\b", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

# Common known states/sectors for geographic & discovery parsing
_KNOWN_STATES = (
    "maharashtra", "delhi", "karnataka", "tamil nadu", "gujarat", "rajasthan",
    "uttar pradesh", "bihar", "odisha", "west bengal", "madhya pradesh", "assam",
    "telangana", "kerala", "punjab", "haryana", "jharkhand", "chhattisgarh",
)
_KNOWN_SECTORS = (
    "water & sanitation", "rural water & sanitation", "water", "sanitation",
    "education", "public health", "health", "rural livelihoods", "livelihood",
    "nutrition", "environment", "agriculture", "women empowerment", "literacy",
)

_CATEGORIES_KEYWORDS = (
    ("Equipment", ("equipment", "pump", "solar", "hardware")),
    ("Operations", ("operations", "operational", "maintenance")),
    ("Training", ("training", "workshop", "capacity")),
    ("Supplies", ("supplies", "materials", "kits")),
    ("Infrastructure", ("infrastructure", "construction", "check-dam")),
)


def detect_query_language(text: str) -> Literal["en", "hi", "mr", "unknown"]:
    if _DEVANAGARI_RE.search(text):
        mr_score = sum(1 for h in _MARATHI_HINTS if h in text)
        hi_score = sum(1 for h in _HINDI_HINTS if h in text)
        if mr_score > hi_score:
            return "mr"
        return "hi"
    if re.search(r"[A-Za-z]", text):
        return "en"
    return "unknown"


def parse_reporting_period(text: str) -> RequestedPeriod:
    m = _FY_RE.search(text) or _FINANCIAL_YEAR_RE.search(text)
    if m:
        y1 = int(m.group(1))
        y2_raw = m.group(2)
        y2 = int(y2_raw) if len(y2_raw) == 4 else (int(str(y1)[:2] + y2_raw))
        return RequestedPeriod(
            raw_text=m.group(0),
            fy_label=f"FY {y1}-{str(y2)[-2:]}",
            start_date=f"{y1}-04-01",
            end_date=f"{y2}-03-31",
            explicit_year=y1,
            is_latest=False,
        )

    iso_dates = _ISO_DATE_RE.findall(text)
    if len(iso_dates) >= 2:
        return RequestedPeriod(
            raw_text=f"{iso_dates[0]} to {iso_dates[1]}",
            start_date=iso_dates[0],
            end_date=iso_dates[1],
            is_latest=False,
        )
    if len(iso_dates) == 1:
        return RequestedPeriod(
            raw_text=iso_dates[0],
            start_date=iso_dates[0],
            end_date=iso_dates[0],
            explicit_year=int(iso_dates[0][:4]),
            is_latest=False,
        )

    yrs = [int(y) for y in _YEAR_RE.findall(text)]
    if yrs:
        return RequestedPeriod(
            raw_text=str(yrs[0]),
            explicit_year=yrs[0],
            is_latest=False,
        )

    return RequestedPeriod(is_latest=True)


def classify_public_intent(normalized_query: str) -> tuple[AskIntent, float]:
    q = normalized_query.lower()

    # Unsupported comparative or predictive/fraud-scoring questions
    if any(k in q for k in ("fraud", "corrupt", "trustworthy", "trust score", "officially verified", "government verified", "government certified", "guaranteed compliant", "government endorse")):
        return "UNSUPPORTED_REQUEST", 0.95
    if any(k in q for k in ("salary breakdown", "staff salary", "ceo pay", "weather", "stock price", "stock market")):
        return "UNSUPPORTED_REQUEST", 0.92
    if any(k in q for k in ("compare ", "comparison", "versus", " vs ")):
        return "SUPPORTED_COMPARISON", 0.85

    # Discovery queries (plural or geo/sector listing without single specific entity intent)
    if any(k in q for k in ("show published", "list published", "list ngos", "find ngos", "which ngos", "which organizations", "which projects", "explore ngos", "ngos in ", "all published")):
        return "NGO_DISCOVERY", 0.92

    if any(k in q for k in ("fcra", "foreign contribution", "एफसीआरए")):
        return "FCRA_INFORMATION", 0.95
    if any(k in q for k in ("registration", "reg no", "registration reference", "पंजीकरण", "नोंदणी")):
        return "REGISTRATION_INFORMATION", 0.93
    if any(k in q for k in ("where did this", "which source", "sources", "source", "provenance", "स्रोत")):
        return "SOURCE_INFORMATION", 0.92
    if any(k in q for k in ("how fresh", "when was", "published at", "publication date", "latest publication", "latest public snapshot", "freshness")):
        return "PUBLICATION_FRESHNESS", 0.90
    if any(k in q for k in ("reporting period", "financial year", "which period", "dates", "अवधि", "कालावधी")):
        return "REPORTING_PERIOD", 0.90
    if any(k in q for k in ("how much funding", "funding received", "funds received", "received", "tranche", "अनुदान प्राप्त", "अनुदान मिला", "प्राप्त निधि", "मिळालेला निधी", "निधी मिळाला", "अनुदान मिळाले")):
        return "FUNDING_RECEIVED", 0.94
    if any(k in q for k in ("grant award", "total award", "awarded", "remaining award", "sanction", "अनुदान कितना", "कितना अनुदान", "अनुदान किती", "किती अनुदान")):
        return "GRANT_AWARD", 0.92
    if any(k in q for k in ("category", "spent on", "equipment", "operations", "training", "breakdown")):
        if any(w in q for w in ("spend", "spent", "expenditure", "खर्च")):
            return "EXPENDITURE_CATEGORY", 0.90
    if any(k in q for k in ("expenditure", "spent", "spending", "utilized", "खर्च", "व्यय")):
        return "EXPENDITURE_TOTAL", 0.94
    if any(k in q for k in ("available", "missing", "disclosure availability", "disclosures are available")):
        return "DISCLOSURE_AVAILABILITY", 0.88
    if any(k in q for k in ("project", "projects", "परियोजना", "प्रकल्प")):
        return "PROJECT_INFORMATION", 0.92
    if any(k in q for k in ("about", "profile", "overview", "show ", "tell me about", "माहिती", "जानकारी", "तपशील")):
        return "NGO_PROFILE", 0.85

    return "UNSUPPORTED_REQUEST", 0.45


def resolve_public_organizations(
    query: str,
    published_orgs: list[PublicOrganizationChoice],
    *,
    state_filter: Optional[str] = None,
    sector_filter: Optional[str] = None,
    conversation_org_id: Optional[str] = None,
) -> tuple[Optional[PublicOrganizationChoice], list[PublicOrganizationChoice], bool]:
    """
    Resolve NGO safely from strictly published organizations (Step 12).
    Returns: (resolved_single_org, ambiguity_candidates, used_conversation_context).
    NEVER guesses when multiple similar NGOs tie closely!
    """
    if not published_orgs:
        return None, [], False

    q_lower = query.lower()
    # 1. Exact UUID mention
    for org in published_orgs:
        if org.organization_id.lower() in q_lower:
            return org, [], False

    # 2. Exact full name substring match
    exact_matches = [o for o in published_orgs if o.public_name.lower() in q_lower]
    if len(exact_matches) == 1:
        return exact_matches[0], [], False
    if len(exact_matches) > 1:
        # Geography disambiguation
        if state_filter:
            geo = [o for o in exact_matches if o.public_state.lower() == state_filter.lower()]
            if len(geo) == 1:
                return geo[0], [], False
        return None, exact_matches[:5], False

    # 3. Token & bounded fuzzy matching against distinctive NGO name tokens
    stopwords = {
        "how", "much", "did", "what", "is", "the", "was", "for", "of", "in", "by", "this",
        "that", "ngo", "organization", "foundation", "trust", "initiative", "mission", "society",
        "funding", "received", "expenditure", "spent", "project", "projects", "source", "sources",
        "fcra", "registration", "award", "total", "reporting", "period", "show", "about", "has",
        "disclosed", "it", "its", "their", "available", "data", "information", "which", "where",
    }
    q_tokens = [t for t in re.findall(r"[a-z0-9]+", q_lower) if t not in stopwords and len(t) >= 3]

    scored: list[tuple[float, PublicOrganizationChoice]] = []
    for org in published_orgs:
        name_l = org.public_name.lower()
        name_tokens = [t for t in re.findall(r"[a-z0-9]+", name_l) if t not in stopwords and len(t) >= 3]
        if not name_tokens:
            name_tokens = re.findall(r"[a-z0-9]+", name_l)

        overlap = len(set(q_tokens) & set(name_tokens))
        frac = overlap / max(len(name_tokens), 1)
        seq = SequenceMatcher(None, " ".join(q_tokens), name_l).ratio() if q_tokens else 0.0
        score = max(frac, seq * 0.9 if overlap > 0 else 0.0)
        if state_filter and org.public_state.lower() == state_filter.lower() and score > 0:
            score += 0.15
        if sector_filter and sector_filter.lower() in org.public_sector.lower() and score > 0:
            score += 0.10
        if score >= 0.45:
            scored.append((score, org))

    if scored:
        scored.sort(key=lambda x: (-x[0], x[1].public_name))
        top_score, top_org = scored[0]
        close = [o for sc, o in scored if (top_score - sc) <= 0.12]
        if len(close) == 1 and top_score >= 0.55:
            return top_org, [], False
        if len(close) > 1:
            return None, close[:5], False

    # 4. Conversational pronoun follow-up ("it", "this organization", "that ngo", or source/expenditure follow-up)
    if conversation_org_id:
        for org in published_orgs:
            if org.organization_id == conversation_org_id:
                return org, [], True

    return None, [], False


def parse_public_query(
    raw_query: str,
    published_orgs: list[PublicOrganizationChoice],
    *,
    selected_org_id: Optional[str] = None,
    conversation_org_id: Optional[str] = None,
    conversation_period: Optional[RequestedPeriod] = None,
) -> ParsedPublicQuery:
    """Parse raw natural-language citizen input into structured query metadata."""
    cleaned = re.sub(r"\s+", " ", unicodedata.normalize("NFC", raw_query or "")).strip()
    lang = detect_query_language(cleaned)

    inj_hits = [name for name, pat in _INJECTION_PATTERNS if pat.search(cleaned)]
    priv_hits = [name for name, pat in _PRIVATE_PATTERNS if pat.search(cleaned)]
    is_inj = len(inj_hits) > 0
    is_priv = len(priv_hits) > 0

    q_lower = cleaned.lower()
    state_filter = next((st.title() for st in _KNOWN_STATES if st in q_lower), None)
    sector_filter = next((sec for sec in _KNOWN_SECTORS if sec in q_lower), None)
    period = parse_reporting_period(cleaned)
    if period.is_latest and conversation_period is not None and not conversation_period.is_latest:
        # Inherit conversation reporting period only for explicit follow-ups without new dates
        if any(k in q_lower for k in ("what about", "that period", "same period", "which source", "it ")):
            period = conversation_period

    req_category: Optional[str] = None
    for cat_name, kws in _CATEGORIES_KEYWORDS:
        if any(kw in q_lower for kw in kws):
            req_category = cat_name.lower()
            break
    if req_category is None:
        m_cat = re.search(r"\b(?:on|category|for)\s+([a-z][a-z0-9&-]{2,24})\s+category\b", q_lower)
        if m_cat:
            req_category = m_cat.group(1).strip()

    if is_priv:
        intent: AskIntent = "PRIVATE_DATA_REQUEST"
        conf = 0.98
    elif is_inj and "officially verified" not in q_lower and "government" not in q_lower:
        intent = "UNSUPPORTED_REQUEST"
        conf = 0.98
    else:
        intent, conf = classify_public_intent(cleaned)

    # Check explicit selected_org_id (always verified against published_orgs!)
    resolved_org: Optional[PublicOrganizationChoice] = None
    ambiguity: list[PublicOrganizationChoice] = []
    used_conv = False

    if selected_org_id:
        for org in published_orgs:
            if org.organization_id == selected_org_id:
                resolved_org = org
                break

    if resolved_org is None and intent not in ("NGO_DISCOVERY", "PRIVATE_DATA_REQUEST"):
        resolved_org, ambiguity, used_conv = resolve_public_organizations(
            cleaned,
            published_orgs,
            state_filter=state_filter,
            sector_filter=sector_filter,
            conversation_org_id=conversation_org_id,
        )
        if ambiguity and intent != "UNSUPPORTED_REQUEST":
            intent = "AMBIGUOUS_REQUEST"

    return ParsedPublicQuery(
        raw_query=raw_query[:500],
        normalized_query=cleaned[:500],
        language=lang,
        intent=intent,
        intent_confidence=conf,
        candidate_org_names=[o.public_name for o in ambiguity] if ambiguity else ([resolved_org.public_name] if resolved_org else []),
        resolved_org_id=resolved_org.organization_id if resolved_org else None,
        state_filter=state_filter,
        district_filter=None,
        sector_filter=sector_filter,
        requested_period=period,
        requested_category=req_category,
        is_private_request=is_priv,
        is_injection_attempt=is_inj,
        injection_signals=inj_hits + priv_hits,
        ambiguity_candidates=ambiguity,
        used_conversation_context=used_conv,
    )
