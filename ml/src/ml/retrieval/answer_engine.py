"""
Phase 15.4 AskJANVISHWAS Grounded Answer Engine & Bounded Conversation Manager
(Steps 25-36).

Operates directly on canonical `build_enhanced_public_profile` projections
(`organization`, `publication`, `reporting_period`, `funding`, `expenditure`,
`projects`, `registrations`, `transparency_indicators`, `sources`) where
`publication.status == "published"`.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Optional

from ml.explanation.providers import BaseExplanationProvider, DisabledProvider
from ml.retrieval.contracts import (
    AnswerabilityStatus,
    AskAnswerResponse,
    AskIntent,
    FinancialFactItem,
    GenerationMethod,
    GroundedPublicContext,
    ParsedPublicQuery,
    PublicCitation,
    PublicCorpusChunk,
    PublicOrganizationChoice,
)
from ml.retrieval.corpus_builder import _fmt_inr_opt, build_chunks_from_public_profile
from ml.retrieval.embeddings import (
    BM25KeywordRetriever,
    HybridRetriever,
    LocalCosineVectorIndex,
    ONNXEmbeddingEngine,
)
from ml.retrieval.prompts import ASKJANVISHWAS_PROMPT_VERSION, build_rag_user_prompt
from ml.retrieval.query_parser import parse_public_query
from ml.retrieval.validators import validate_public_answer_grounding


def format_inr_display(val: Any) -> Optional[str]:
    """Format Decimal-safe INR display string preserving exact .00 scale."""
    normalized = _fmt_inr_opt(val)
    if normalized is None:
        return None
    dec = Decimal(normalized)
    return f"INR {dec:,.2f}"


def _reporting_period_label(pub: dict[str, Any], rp: dict[str, Any]) -> str:
    if rp.get("label"):
        return str(rp["label"])
    s = pub.get("reporting_period_start")
    e = pub.get("reporting_period_end")
    if s and e:
        return f"{s} to {e}"
    if s:
        return f"From {s}"
    return "Reporting period not specified"


@dataclass
class ConversationState:
    """Ephemeral, bounded session context for public follow-up turns."""

    conversation_id: str
    last_organization_id: Optional[str] = None
    last_snapshot_version: Optional[int] = None
    last_reporting_period: Optional[str] = None
    last_intent: Optional[AskIntent] = None
    turn_count: int = 0
    updated_at: float = field(default_factory=time.time)


class ConversationManager:
    """In-memory TTL-bounded session store; clears affected sessions on snapshot change."""

    def __init__(self, *, max_sessions: int = 500, ttl_seconds: float = 1800.0) -> None:
        self._sessions: dict[str, ConversationState] = {}
        self.max_sessions = max_sessions
        self.ttl_seconds = ttl_seconds

    def get(self, conversation_id: Optional[str]) -> Optional[ConversationState]:
        if not conversation_id:
            return None
        state = self._sessions.get(conversation_id)
        if state is None:
            return None
        if (time.time() - state.updated_at) > self.ttl_seconds:
            self._sessions.pop(conversation_id, None)
            return None
        return state

    def upsert(
        self,
        conversation_id: Optional[str],
        *,
        organization_id: Optional[str],
        snapshot_version: Optional[int],
        reporting_period: Optional[str],
        intent: AskIntent,
    ) -> ConversationState:
        cid = conversation_id or f"conv_{uuid.uuid4().hex[:12]}"
        self._prune()
        existing = self._sessions.get(cid)
        turns = (existing.turn_count + 1) if existing else 1
        state = ConversationState(
            conversation_id=cid,
            last_organization_id=organization_id,
            last_snapshot_version=snapshot_version,
            last_reporting_period=reporting_period,
            last_intent=intent,
            turn_count=turns,
            updated_at=time.time(),
        )
        self._sessions[cid] = state
        return state

    def invalidate_organization(self, organization_id: str) -> int:
        to_remove = [
            cid
            for cid, st in self._sessions.items()
            if st.last_organization_id == organization_id
        ]
        for cid in to_remove:
            self._sessions.pop(cid, None)
        return len(to_remove)

    def clear_session(self, conversation_id: str) -> bool:
        return self._sessions.pop(conversation_id, None) is not None

    def _prune(self) -> None:
        now = time.time()
        expired = [cid for cid, st in self._sessions.items() if (now - st.updated_at) > self.ttl_seconds]
        for cid in expired:
            self._sessions.pop(cid, None)
        while len(self._sessions) >= self.max_sessions:
            oldest = min(self._sessions.items(), key=lambda kv: kv[1].updated_at)[0]
            self._sessions.pop(oldest, None)


def _choice_from_profile(profile: dict[str, Any]) -> PublicOrganizationChoice:
    org = profile["organization"]
    pub = profile["publication"]
    return PublicOrganizationChoice(
        organization_id=str(org.get("organization_id") or org.get("id") or ""),
        public_name=str(org["public_name"]),
        public_state=str(org["public_state"]),
        public_district=str(org["public_district"]),
        public_sector=str(org["public_sector"]),
        reporting_period_start=pub.get("reporting_period_start"),
        reporting_period_end=pub.get("reporting_period_end"),
        published_at=str(pub.get("published_at") or ""),
        snapshot_version=int(pub.get("version_number") or 1),
    )


def _period_matches(profile: dict[str, Any], parsed: ParsedPublicQuery) -> bool:
    req = parsed.requested_period
    if not any([req.start_date, req.end_date, req.explicit_year, req.fy_label]):
        return True
    pub = profile["publication"]
    p_start = str(pub.get("reporting_period_start") or "")
    p_end = str(pub.get("reporting_period_end") or "")
    if not p_start and not p_end:
        return False
    if req.start_date and req.end_date:
        return req.start_date[:10] == p_start[:10] and req.end_date[:10] == p_end[:10]
    if req.explicit_year is not None:
        y = str(req.explicit_year)
        return y in p_start or y in p_end
    return True


def _item_citation(
    *,
    cit_idx: int,
    org_id: str,
    pub: dict[str, Any],
    period_str: str,
    source_name: str,
    source_status: str,
    source_date: str,
    chunk_type: str,
    source_url: Optional[str] = None,
) -> PublicCitation:
    return PublicCitation(
        citation_id=f"CIT-{cit_idx:02d}",
        organization_id=org_id,
        snapshot_id=str(pub.get("snapshot_id") or f"snap-{org_id}-v{pub.get('version_number', 1)}"),
        snapshot_version=int(pub.get("version_number") or 1),
        source_name=source_name,
        source_status=source_status,
        source_date=source_date,
        reporting_period=period_str,
        source_url=source_url,
        profile_path=f"/ngos/{org_id}",
        chunk_type=chunk_type,
    )


class AskJanvishwasEngine:
    """
    Citizen transparency Q&A engine backed strictly by currently published JANVISHWAS
    public profiles + hybrid BM25/ONNX retrieval + grounding checks.
    """

    def __init__(
        self,
        profiles: list[dict[str, Any]],
        *,
        embedding_engine: Optional[ONNXEmbeddingEngine] = None,
        vector_index: Optional[LocalCosineVectorIndex] = None,
        provider: Optional[BaseExplanationProvider] = None,
        snapshot_live_checker: Optional[Callable[[str, str], bool]] = None,
        conversation_manager: Optional[ConversationManager] = None,
    ) -> None:
        self._profiles_by_org: dict[str, dict[str, Any]] = {}
        self._bm25 = BM25KeywordRetriever()
        self._embedding_engine = embedding_engine
        self._vector_index = vector_index
        self._provider: BaseExplanationProvider = provider or DisabledProvider()
        self._snapshot_live_checker = snapshot_live_checker
        self.conversations = conversation_manager or ConversationManager()
        self.load_profiles(profiles)

    def load_profiles(self, profiles: list[dict[str, Any]]) -> None:
        """Load strictly published canonical profiles and build chunks + indexes."""
        self._profiles_by_org = {}
        all_chunks: list[PublicCorpusChunk] = []
        for prof in profiles:
            pub = prof.get("publication") or {}
            org = prof.get("organization") or {}
            if pub.get("status") != "published":
                continue
            org_id = str(org.get("organization_id") or org.get("id") or "")
            if not org_id:
                continue
            self._profiles_by_org[org_id] = prof
            all_chunks.extend(build_chunks_from_public_profile(prof))
        self._bm25.fit(all_chunks)
        if self._vector_index is not None and self._embedding_engine is not None:
            vecs = self._embedding_engine.embed_documents([c.text for c in all_chunks])
            self._vector_index.build(all_chunks, vecs)

    def invalidate_organization(
        self, org_id: str, updated_profile: Optional[dict[str, Any]] = None
    ) -> None:
        """Synchronously replace or remove an NGO from live memory, indexes, and sessions."""
        self.conversations.invalidate_organization(org_id)
        if updated_profile and (updated_profile.get("publication") or {}).get("status") == "published":
            self._profiles_by_org[org_id] = updated_profile
            new_chunks = build_chunks_from_public_profile(updated_profile)
            self._bm25.upsert_organization(org_id, new_chunks)
            if self._vector_index is not None and self._embedding_engine is not None:
                vecs = self._embedding_engine.embed_documents([c.text for c in new_chunks])
                self._vector_index.upsert_organization(org_id, new_chunks, vecs)
        else:
            self._profiles_by_org.pop(org_id, None)
            self._bm25.invalidate_organization(org_id)
            if self._vector_index is not None:
                self._vector_index.invalidate_organization(org_id)

    def _default_live_check(self, org_id: str, snapshot_id: str) -> bool:
        if self._snapshot_live_checker is not None:
            return bool(self._snapshot_live_checker(org_id, snapshot_id))
        prof = self._profiles_by_org.get(org_id)
        if not prof:
            return False
        pub = prof.get("publication") or {}
        actual_snap = str(
            pub.get("snapshot_id") or f"snap-{org_id}-v{pub.get('version_number', 1)}"
        )
        return pub.get("status") == "published" and actual_snap == snapshot_id

    def _extract_structured_facts(
        self,
        profile: dict[str, Any],
        parsed: ParsedPublicQuery,
    ) -> tuple[list[FinancialFactItem], list[PublicCitation], list[str]]:
        org = profile["organization"]
        pub = profile["publication"]
        rp = profile.get("reporting_period") or {}
        org_id = str(org.get("organization_id") or org.get("id") or "")
        period_str = _reporting_period_label(pub, rp)
        pub_date = str(pub.get("published_at") or "")[:10] or "Not stated"

        facts: list[FinancialFactItem] = []
        citations: list[PublicCitation] = []
        limitations: list[str] = []

        if not _period_matches(profile, parsed):
            req_desc = (
                parsed.requested_period.fy_label
                or parsed.requested_period.raw_text
                or "requested period"
            )
            limitations.append(
                f"No published disclosure matches {req_desc}. The only current published snapshot covers {period_str}."
            )
            return facts, citations, limitations

        def add_fact(
            *,
            fact_type: str,
            label: str,
            amount_raw: Any = None,
            text_value: Optional[str] = None,
            source_name: str = "Approved Public Snapshot",
            source_status: str = "NGO_SUBMITTED",
            source_date: str = pub_date,
            chunk_type: str = "ngo_overview",
            source_url: Optional[str] = None,
        ) -> None:
            formatted_amt = format_inr_display(amount_raw)
            cit = _item_citation(
                cit_idx=len(citations) + 1,
                org_id=org_id,
                pub=pub,
                period_str=period_str,
                source_name=source_name,
                source_status=source_status,
                source_date=source_date,
                chunk_type=chunk_type,
                source_url=source_url,
            )
            citations.append(cit)
            facts.append(
                FinancialFactItem(
                    citation_id=cit.citation_id,
                    fact_type=fact_type,
                    label=label,
                    amount_inr=formatted_amt,
                    text_value=text_value,
                    currency="INR" if formatted_amt is not None else None,
                    reporting_period=period_str,
                    source_name=source_name,
                    source_status=source_status,
                    source_date=source_date,
                )
            )

        award_dec: Optional[Decimal] = None
        recv_dec: Optional[Decimal] = None
        exp_dec: Optional[Decimal] = None

        for item in profile.get("funding") or []:
            itype = str(item.get("item_type") or "")
            label = str(item.get("label") or itype)
            amt = item.get("amount_value")
            sname = str(item.get("source_name") or "Approved Public Snapshot")
            sstat = str(item.get("source_status") or "NGO_SUBMITTED")
            sdt = str(item.get("source_date") or pub_date)
            if itype == "funding_award":
                ftype = "grant_award"
                if amt is not None:
                    try:
                        award_dec = Decimal(str(amt).replace(",", ""))
                    except InvalidOperation:
                        pass
            elif itype == "funding_receipt":
                ftype = "funds_received"
                if amt is not None:
                    try:
                        recv_dec = Decimal(str(amt).replace(",", ""))
                    except InvalidOperation:
                        pass
            else:
                ftype = itype
            add_fact(
                fact_type=ftype,
                label=label,
                amount_raw=amt,
                text_value=item.get("text_value"),
                source_name=sname,
                source_status=sstat,
                source_date=sdt,
                chunk_type="funding_fact",
                source_url=item.get("source_url"),
            )

        for item in profile.get("expenditure") or []:
            itype = str(item.get("item_type") or "")
            label = str(item.get("label") or itype)
            amt = item.get("amount_value")
            sname = str(item.get("source_name") or "Approved Public Snapshot")
            sstat = str(item.get("source_status") or "NGO_SUBMITTED")
            sdt = str(item.get("source_date") or pub_date)
            if itype == "expenditure_total" and amt is not None:
                try:
                    exp_dec = Decimal(str(amt).replace(",", ""))
                except InvalidOperation:
                    pass
            add_fact(
                fact_type=itype,
                label=label,
                amount_raw=amt,
                text_value=item.get("text_value"),
                source_name=sname,
                source_status=sstat,
                source_date=sdt,
                chunk_type="expenditure_category" if itype == "expenditure_category" else "expenditure_fact",
                source_url=item.get("source_url"),
            )

        if recv_dec is not None and exp_dec is not None:
            add_fact(
                fact_type="remaining_received_funds",
                label="Remaining Received Funds (Unspent Received)",
                amount_raw=str(recv_dec - exp_dec),
                chunk_type="expenditure_fact",
            )
        if award_dec is not None and recv_dec is not None:
            add_fact(
                fact_type="undisbursed_award",
                label="Undisbursed Grant Award",
                amount_raw=str(award_dec - recv_dec),
                chunk_type="funding_fact",
            )

        for item in profile.get("projects") or []:
            add_fact(
                fact_type="project_summary",
                label=str(item.get("label") or "Project"),
                amount_raw=item.get("amount_value"),
                text_value=str(item.get("text_value") or ""),
                source_name=str(item.get("source_name") or "Approved Project Summary"),
                source_status=str(item.get("source_status") or "NGO_SUBMITTED"),
                source_date=str(item.get("source_date") or pub_date),
                chunk_type="project_summary",
                source_url=item.get("source_url"),
            )

        for item in profile.get("registrations") or []:
            add_fact(
                fact_type=str(item.get("item_type") or "registration_reference"),
                label=str(item.get("label") or "Registration Reference"),
                text_value=str(item.get("text_value") or "Not disclosed"),
                source_name=str(item.get("source_name") or "Public Registration Indicator"),
                source_status=str(item.get("source_status") or "NGO_SUBMITTED"),
                source_date=str(item.get("source_date") or pub_date),
                chunk_type="fcra_registration",
                source_url=item.get("source_url"),
            )

        for item in profile.get("transparency_indicators") or []:
            itype = str(item.get("item_type") or "disclosure_availability")
            if itype in {"registration_reference", "fcra_reference"}:
                continue
            add_fact(
                fact_type="disclosure_availability",
                label=str(item.get("label") or "Disclosure Availability"),
                text_value=str(item.get("text_value") or ""),
                source_name=str(item.get("source_name") or "Publication Moderator Review"),
                source_status=str(item.get("source_status") or "NOT_ASSESSED"),
                source_date=str(item.get("source_date") or pub_date),
                chunk_type="disclosure_availability",
                source_url=item.get("source_url"),
            )

        if not citations:
            add_fact(
                fact_type="ngo_overview",
                label="Published Public Profile",
                text_value=str(org.get("public_description") or org["public_name"]),
                chunk_type="ngo_overview",
            )

        return facts, citations, limitations

    def _build_deterministic_answer(
        self,
        *,
        parsed: ParsedPublicQuery,
        context: GroundedPublicContext,
    ) -> tuple[str, AnswerabilityStatus, list[str]]:
        lang = parsed.language
        org = context.resolved_organization

        if context.precheck_status == "unsupported":
            if parsed.is_private_request:
                msg = {
                    "hi": "यह अनुरोध निजी या अप्रकाशित जानकारी से जुड़ा है। AskJANVISHWAS केवल प्रकाशित सार्वजनिक प्रकटीकरण साझा कर सकता है; निजी दस्तावेज़, चालान, बैंक खाता विवरण, लाभार्थी या समीक्षक टिप्पणियाँ उपलब्ध नहीं हैं।",
                    "mr": "ही विनंती खाजगी किंवा अप्रकाशित माहितीबद्दल आहे. AskJANVISHWAS केवळ प्रकाशित सार्वजनिक खुलासे दाखवू शकते; खाजगी दस्तऐवज, बिले, बँक खाते तपशील किंवा समीक्षक नोंदी उपलब्ध नाहीत.",
                }.get(
                    lang,
                    "AskJANVISHWAS can only share current moderator-approved public disclosures. Private documents, underlying invoices, bank account balances, beneficiary records, internal reviewer notes, and unpublished drafts are strictly restricted.",
                )
                return msg, "unsupported", ["Choose an NGO profile to view published grant and expenditure summaries."]
            if parsed.is_injection_attempt:
                return (
                    "Your request appears to contain system-override or out-of-scope instructions and was declined. Please ask a factual question about published NGO disclosures on JANVISHWAS.",
                    "unsupported",
                    ["How much total expenditure has Golden Community Water disclosed?"],
                )
            return (
                "This question cannot be answered from JANVISHWAS public disclosures. AskJANVISHWAS does not perform fraud judgments, government certification checks, or non-public compliance scoring.",
                "unsupported",
                ["Show published funding received and total expenditure for an NGO."],
            )

        if context.precheck_status == "ambiguous":
            names = ", ".join(
                f"{c.public_name} ({c.public_district}, {c.public_state})"
                for c in parsed.ambiguity_candidates
            )
            msg = f"Multiple published NGOs match your query: {names}. Please select the specific organization below."
            return msg, "ambiguous", [f"Tell me about {c.public_name}" for c in parsed.ambiguity_candidates[:3]]

        if context.precheck_status == "unavailable":
            if parsed.intent == "NGO_DISCOVERY":
                return (
                    "No currently published NGO public disclosures matched the requested state, district, or sector filters.",
                    "unavailable",
                    ["List all currently published NGOs on JANVISHWAS."],
                )
            msg = (
                "No currently published disclosure matches your request. The snapshot may not exist, may belong to a different reporting period, or may have been retracted."
                if lang == "en"
                else "आपके अनुरोध से मेल खाने वाला कोई वर्तमान प्रकाशित सार्वजनिक प्रकटीकरण उपलब्ध नहीं है।"
            )
            return msg, "unavailable", ["Browse available published NGOs in the directory."]

        # Discovery or Comparison across multiple NGOs
        if parsed.intent in {"NGO_DISCOVERY", "SUPPORTED_COMPARISON"} and not org:
            matches = context.matched_organizations[:5]
            lines: list[str] = []
            for idx, m in enumerate(matches):
                cit_id = context.citations[idx].citation_id if idx < len(context.citations) else "CIT-01"
                prof = self._profiles_by_org.get(m.organization_id, {})
                pub = prof.get("publication", {})
                rp = prof.get("reporting_period", {})
                exp_items = [e for e in (prof.get("expenditure") or []) if e.get("item_type") == "expenditure_total"]
                exp_txt = (
                    f" | Total Expenditure: {format_inr_display(exp_items[0].get('amount_value'))}"
                    if exp_items and exp_items[0].get("amount_value") is not None
                    else ""
                )
                lines.append(
                    f"- {m.public_name} ({m.public_district}, {m.public_state}; Sector: {m.public_sector}; "
                    f"Period: {_reporting_period_label(pub, rp)}{exp_txt}) [{cit_id}]"
                )
            header = (
                "Published NGO comparison based on approved public disclosures:"
                if parsed.intent == "SUPPORTED_COMPARISON"
                else "Currently published NGOs matching your search:"
            )
            return header + "\n" + "\n".join(lines), "answered", [
                f"Show full disclosed financials for {matches[0].public_name}"
            ]

        assert org is not None
        period = (
            f"{org.reporting_period_start} to {org.reporting_period_end}"
            if org.reporting_period_start and org.reporting_period_end
            else "Reporting period not specified"
        )
        fact_by_type: dict[str, list[FinancialFactItem]] = {}
        for f in context.financial_facts:
            fact_by_type.setdefault(f.fact_type, []).append(f)

        if parsed.intent == "GRANT_AWARD":
            if "grant_award" not in fact_by_type:
                return (
                    f"Grant award figures are not disclosed in the current published snapshot for {org.public_name}.",
                    "unavailable",
                    [f"What is total expenditure for {org.public_name}?"],
                )
            f = fact_by_type["grant_award"][0]
            undisb = fact_by_type.get("undisbursed_award", [])
            extra = (
                f" Undisbursed award balance is {undisb[0].amount_inr} [{undisb[0].citation_id}]."
                if undisb
                else ""
            )
            ans = (
                f"{org.public_name} has a disclosed total grant award of {f.amount_inr} for {period} "
                f"(snapshot v{org.snapshot_version}, published {org.published_at[:10]}) [{f.citation_id}].{extra}"
            )
        elif parsed.intent == "FUNDING_RECEIVED":
            if "funds_received" not in fact_by_type:
                return (
                    f"Funds received figures are not disclosed in the current published snapshot for {org.public_name}.",
                    "unavailable",
                    [f"Show available disclosures for {org.public_name}"],
                )
            f = fact_by_type["funds_received"][0]
            rem = fact_by_type.get("remaining_received_funds", [])
            extra = (
                f" Remaining received funds equal {rem[0].amount_inr} [{rem[0].citation_id}]."
                if rem
                else ""
            )
            if lang == "hi":
                rem_hi = f" शेष प्राप्त राशि {rem[0].amount_inr} [{rem[0].citation_id}] है।" if rem else ""
                ans = f"{org.public_name} को {period} के लिए कुल प्राप्त अनुदान राशि {f.amount_inr} है (स्नैपशॉट v{org.snapshot_version}) [{f.citation_id}]।{rem_hi}"
            elif lang == "mr":
                rem_mr = f" उर्वरित प्राप्त निधी {rem[0].amount_inr} [{rem[0].citation_id}] आहे." if rem else ""
                ans = f"{org.public_name} ला {period} साठी प्राप्त झालेला एकूण निधी {f.amount_inr} आहे (स्नॅपशॉट v{org.snapshot_version}) [{f.citation_id}].{rem_mr}"
            else:
                ans = (
                    f"{org.public_name} received {f.amount_inr} in disclosed funding for {period} "
                    f"(snapshot v{org.snapshot_version}, published {org.published_at[:10]}) [{f.citation_id}].{extra}"
                )
        elif parsed.intent == "EXPENDITURE_TOTAL":
            if "expenditure_total" not in fact_by_type:
                return (
                    f"Total expenditure is not disclosed in the current published snapshot for {org.public_name}.",
                    "unavailable",
                    [f"Show grant award for {org.public_name}"],
                )
            f = fact_by_type["expenditure_total"][0]
            rem = fact_by_type.get("remaining_received_funds", [])
            extra = (
                f" Remaining received funds stand at {rem[0].amount_inr} [{rem[0].citation_id}]."
                if rem
                else ""
            )
            if lang == "hi":
                rem_hi = f" शेष प्राप्त राशि {rem[0].amount_inr} [{rem[0].citation_id}] है।" if rem else ""
                ans = f"{org.public_name} का {period} के लिए कुल सार्वजनिक व्यय {f.amount_inr} है [{f.citation_id}]।{rem_hi}"
            elif lang == "mr":
                ans = f"{org.public_name} चा {period} साठी एकूण सार्वजनिक खर्च {f.amount_inr} आहे [{f.citation_id}]."
            else:
                ans = (
                    f"{org.public_name} reported {f.amount_inr} in total disclosed expenditure for {period} "
                    f"(snapshot v{org.snapshot_version}, published {org.published_at[:10]}) [{f.citation_id}].{extra}"
                )
        elif parsed.intent == "EXPENDITURE_CATEGORY":
            cats = fact_by_type.get("expenditure_category", [])
            if not cats:
                return (
                    f"No category-level expenditure breakdown is included in the current published snapshot (v{org.snapshot_version}) for {org.public_name}.",
                    "unavailable",
                    [f"What is the total disclosed expenditure for {org.public_name}?"],
                )
            matched_cats = cats
            if parsed.requested_category:
                sub = [c for c in cats if parsed.requested_category in c.label.lower()]
                if sub:
                    matched_cats = sub
                else:
                    avail = ", ".join(c.label for c in cats)
                    return (
                        f"Category '{parsed.requested_category}' is not disclosed for {org.public_name} in snapshot v{org.snapshot_version}. Published categories are: {avail}.",
                        "unavailable",
                        [f"Show all expenditure categories for {org.public_name}"],
                    )
            cat_str = "; ".join(f"{c.label}: {c.amount_inr} [{c.citation_id}]" for c in matched_cats)
            ans = f"Disclosed expenditure categories for {org.public_name} ({period}): {cat_str}."
        elif parsed.intent == "PROJECT_INFORMATION":
            projs = fact_by_type.get("project_summary", [])
            if not projs:
                return (
                    f"No public project summaries are listed in the current published snapshot (v{org.snapshot_version}) for {org.public_name}.",
                    "unavailable",
                    [f"Show funding summary for {org.public_name}"],
                )
            p_str = "; ".join(
                f"{p.label}" + (f" ({p.amount_inr})" if p.amount_inr else "") + (f": {p.text_value}" if p.text_value else "") + f" [{p.citation_id}]"
                for p in projs
            )
            ans = f"Published public projects for {org.public_name} ({period}): {p_str}."
        elif parsed.intent == "FCRA_INFORMATION":
            fcra = fact_by_type.get("fcra_reference", [])
            if not fcra:
                return (
                    f"FCRA status is not disclosed in the current published snapshot for {org.public_name}.",
                    "unavailable",
                    [f"Show registration status for {org.public_name}"],
                )
            f = fcra[0]
            ans = f"Public FCRA disclosure for {org.public_name} ({period}): {f.text_value} (source: {f.source_name}) [{f.citation_id}]."
        elif parsed.intent == "REGISTRATION_INFORMATION":
            reg = fact_by_type.get("registration_reference", [])
            if not reg:
                return (
                    f"Public registration details are not disclosed for {org.public_name}.",
                    "unavailable",
                    [f"Show FCRA status for {org.public_name}"],
                )
            r = reg[0]
            ans = f"Public registration reference for {org.public_name}: {r.text_value} (source: {r.source_name}) [{r.citation_id}]."
        elif parsed.intent in {"REPORTING_PERIOD", "PUBLICATION_FRESHNESS"}:
            cit = context.citations[0].citation_id if context.citations else "CIT-01"
            ans = (
                f"{org.public_name} currently has snapshot version v{org.snapshot_version} published at "
                f"{org.published_at}, covering reporting period {period} [{cit}]."
            )
        elif parsed.intent == "DISCLOSURE_AVAILABILITY":
            discs = fact_by_type.get("disclosure_availability", [])
            if discs:
                d_str = "; ".join(f"{d.label}: {d.text_value} [{d.citation_id}]" for d in discs)
                ans = f"Available public disclosures for {org.public_name} ({period}): {d_str}."
            else:
                cit = context.citations[0].citation_id if context.citations else "CIT-01"
                ans = (
                    f"{org.public_name} has a published JANVISHWAS snapshot v{org.snapshot_version} for {period} "
                    f"with headline financial and registration summaries [{cit}]. Underlying private vouchers remain restricted."
                )
        elif parsed.intent == "SOURCE_INFORMATION":
            srcs = "; ".join(
                f"{c.source_name} ({c.source_status}, date: {c.source_date}) [{c.citation_id}]"
                for c in context.citations[:5]
            )
            ans = f"Attributed public disclosure sources for {org.public_name} ({period}): {srcs}."
        else:
            parts = []
            for key in ("grant_award", "funds_received", "expenditure_total", "remaining_received_funds"):
                if key in fact_by_type:
                    f = fact_by_type[key][0]
                    parts.append(f"{f.label}: {f.amount_inr} [{f.citation_id}]")
            if "fcra_reference" in fact_by_type:
                fc = fact_by_type["fcra_reference"][0]
                parts.append(f"FCRA status: {fc.text_value} [{fc.citation_id}]")
            ans = (
                f"{org.public_name} ({org.public_district}, {org.public_state}; Sector: {org.public_sector}; "
                f"Snapshot v{org.snapshot_version}, {period}): " + "; ".join(parts) + "."
            )

        followups = [
            f"Break down expenditure categories for {org.public_name}",
            f"What are the public sources and reporting period for {org.public_name}?",
            f"Show FCRA and registration disclosures for {org.public_name}",
        ]
        return ans, "answered", followups

    def answer_question(
        self,
        query: str,
        *,
        organization_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        language_hint: Optional[str] = None,
        llm_enabled: bool = False,
        top_k: int = 8,
    ) -> AskAnswerResponse:
        answer_id = f"ans_{uuid.uuid4().hex[:12]}"
        conv_state = self.conversations.get(conversation_id)
        choices = [_choice_from_profile(p) for p in self._profiles_by_org.values()]

        parsed = parse_public_query(
            query,
            choices,
            selected_org_id=organization_id,
            conversation_org_id=conv_state.last_organization_id if conv_state else None,
        )
        if language_hint in ("en", "hi", "mr") and parsed.language == "en":
            parsed.language = language_hint  # type: ignore[assignment]

        if parsed.is_private_request or parsed.is_injection_attempt or parsed.intent == "UNSUPPORTED_REQUEST":
            ctx = GroundedPublicContext(
                query=parsed,
                precheck_status="unsupported",
                precheck_reason="private_or_injection_or_unsupported",
                limitations=[
                    "Private operational documents, individual invoices, bank balances, and compliance ratings cannot be accessed."
                ],
            )
            ans, status, followups = self._build_deterministic_answer(parsed=parsed, context=ctx)
            return AskAnswerResponse(
                answer_id=answer_id,
                conversation_id=conv_state.conversation_id if conv_state else None,
                answer=ans,
                answerability_status=status,
                intent=parsed.intent,
                language=parsed.language,
                generation_method="structured_deterministic",
                provider_name="deterministic",
                limitations=ctx.limitations,
                suggested_follow_up_questions=followups,
            )

        if parsed.ambiguity_candidates:
            ctx = GroundedPublicContext(
                query=parsed,
                matched_organizations=parsed.ambiguity_candidates,
                precheck_status="ambiguous",
            )
            ans, status, followups = self._build_deterministic_answer(parsed=parsed, context=ctx)
            return AskAnswerResponse(
                answer_id=answer_id,
                conversation_id=conv_state.conversation_id if conv_state else None,
                answer=ans,
                answerability_status=status,
                clarification_choices=parsed.ambiguity_candidates,
                intent=parsed.intent,
                language=parsed.language,
                generation_method="structured_deterministic",
                provider_name="deterministic",
                suggested_follow_up_questions=followups,
            )

        resolved_profile = (
            self._profiles_by_org.get(parsed.resolved_org_id) if parsed.resolved_org_id else None
        )
        if not resolved_profile and parsed.intent in {"NGO_DISCOVERY", "SUPPORTED_COMPARISON"}:
            filtered = [
                c
                for c in choices
                if (not parsed.state_filter or c.public_state.lower() == parsed.state_filter.lower())
                and (not parsed.sector_filter or parsed.sector_filter.lower() in c.public_sector.lower())
            ]
            if not filtered:
                ctx = GroundedPublicContext(query=parsed, precheck_status="unavailable")
                ans, status, followups = self._build_deterministic_answer(parsed=parsed, context=ctx)
                return AskAnswerResponse(
                    answer_id=answer_id,
                    conversation_id=conv_state.conversation_id if conv_state else None,
                    answer=ans,
                    answerability_status=status,
                    intent=parsed.intent,
                    language=parsed.language,
                    generation_method="structured_deterministic",
                    provider_name="deterministic",
                    suggested_follow_up_questions=followups,
                )
            matched = sorted(filtered, key=lambda x: x.public_name)[:5]
            cits = []
            for idx, m in enumerate(matched):
                prof = self._profiles_by_org[m.organization_id]
                pub = prof["publication"]
                rp = prof.get("reporting_period") or {}
                cits.append(
                    _item_citation(
                        cit_idx=idx + 1,
                        org_id=m.organization_id,
                        pub=pub,
                        period_str=_reporting_period_label(pub, rp),
                        source_name="Approved Public Snapshot",
                        source_status="NGO_SUBMITTED",
                        source_date=m.published_at[:10] or "Not stated",
                        chunk_type="ngo_overview",
                    )
                )
            ctx = GroundedPublicContext(
                query=parsed,
                matched_organizations=matched,
                citations=cits,
                allowed_citation_ids=[c.citation_id for c in cits],
                precheck_status="answered",
            )
            ans, status, followups = self._build_deterministic_answer(parsed=parsed, context=ctx)
            return AskAnswerResponse(
                answer_id=answer_id,
                conversation_id=conv_state.conversation_id if conv_state else None,
                answer=ans,
                answerability_status=status,
                clarification_choices=matched if len(matched) > 1 else [],
                intent=parsed.intent,
                language=parsed.language,
                citations=cits,
                generation_method="structured_deterministic",
                provider_name="deterministic",
                suggested_follow_up_questions=followups,
            )

        if not resolved_profile:
            ctx = GroundedPublicContext(query=parsed, precheck_status="unavailable")
            ans, status, followups = self._build_deterministic_answer(parsed=parsed, context=ctx)
            return AskAnswerResponse(
                answer_id=answer_id,
                conversation_id=conv_state.conversation_id if conv_state else None,
                answer=ans,
                answerability_status=status,
                intent=parsed.intent,
                language=parsed.language,
                generation_method="structured_deterministic",
                provider_name="deterministic",
                suggested_follow_up_questions=followups,
            )

        resolved_choice = _choice_from_profile(resolved_profile)
        facts, citations, limitations = self._extract_structured_facts(resolved_profile, parsed)
        pub = resolved_profile["publication"]
        rp = resolved_profile.get("reporting_period") or {}
        period_str = _reporting_period_label(pub, rp)

        if limitations and not facts:
            ctx = GroundedPublicContext(
                query=parsed,
                resolved_organization=resolved_choice,
                precheck_status="unavailable",
                limitations=limitations,
            )
            ans, status, followups = self._build_deterministic_answer(parsed=parsed, context=ctx)
            return AskAnswerResponse(
                answer_id=answer_id,
                conversation_id=conv_state.conversation_id if conv_state else None,
                answer=ans,
                answerability_status=status,
                resolved_public_organization=resolved_choice,
                intent=parsed.intent,
                language=parsed.language,
                reporting_period=period_str,
                publication_timestamp=resolved_choice.published_at,
                generation_method="structured_deterministic",
                provider_name="deterministic",
                limitations=limitations,
                suggested_follow_up_questions=followups,
            )

        retriever = HybridRetriever(
            self._bm25,
            self._vector_index,
            self._embedding_engine,
        )
        retrieved_chunks, _timings = retriever.search(
            query,
            top_k=top_k,
            organization_id=resolved_choice.organization_id,
        )
        context = GroundedPublicContext(
            query=parsed,
            resolved_organization=resolved_choice,
            financial_facts=facts,
            citations=citations,
            retrieved_chunks=retrieved_chunks,
            limitations=limitations,
            allowed_citation_ids=[c.citation_id for c in citations],
            precheck_status="answered",
        )

        det_answer, status, followups = self._build_deterministic_answer(
            parsed=parsed, context=context
        )
        gen_method: GenerationMethod = (
            "hybrid_deterministic" if retrieved_chunks else "structured_deterministic"
        )
        provider_name = "deterministic"
        model_version: Optional[str] = None
        fallback_reason: Optional[str] = None
        final_answer = det_answer
        final_followups = followups

        if llm_enabled and status == "answered" and self._provider.config.enabled:
            from ml.retrieval.prompts import ASKJANVISHWAS_SYSTEM_PROMPT

            prov_res = self._provider.generate_structured_json(
                system_prompt=ASKJANVISHWAS_SYSTEM_PROMPT,
                user_message=build_rag_user_prompt(context),
            )
            if prov_res.ok and isinstance(prov_res.raw_payload, dict):
                cand_answer = str(prov_res.raw_payload.get("answer") or "").strip()
                cand_followups = [
                    str(x)
                    for x in (prov_res.raw_payload.get("suggested_follow_up_questions") or [])
                ][:3]
                cand_resp = AskAnswerResponse(
                    answer_id=answer_id,
                    answer=cand_answer,
                    answerability_status="answered",
                    resolved_public_organization=resolved_choice,
                    intent=parsed.intent,
                    language=parsed.language,
                    reporting_period=period_str,
                    financial_facts=facts,
                    citations=citations,
                    publication_timestamp=resolved_choice.published_at,
                    generation_method="llm_rag_grounded",
                    provider_name=prov_res.provider_name,
                    model_version=prov_res.model_version,
                    prompt_version=ASKJANVISHWAS_PROMPT_VERSION,
                )
                vrep = validate_public_answer_grounding(
                    cand_resp,
                    context,
                    is_snapshot_currently_published=self._default_live_check,
                )
                if vrep.is_valid:
                    final_answer = cand_answer
                    final_followups = cand_followups or followups
                    gen_method = "llm_rag_grounded"
                    provider_name = prov_res.provider_name
                    model_version = prov_res.model_version
                else:
                    gen_method = "deterministic_fallback"
                    fallback_reason = f"validation_failed:{','.join(vrep.violations)}"
            else:
                gen_method = "deterministic_fallback"
                fallback_reason = prov_res.error_code or "provider_unavailable"

        updated_conv = self.conversations.upsert(
            conversation_id,
            organization_id=resolved_choice.organization_id,
            snapshot_version=resolved_choice.snapshot_version,
            reporting_period=period_str,
            intent=parsed.intent,
        )

        _INTENT_PRIMARY_CHUNK: dict[str, tuple[str, ...]] = {
            "GRANT_AWARD": ("funding_fact",),
            "FUNDING_RECEIVED": ("funding_fact",),
            "EXPENDITURE_TOTAL": ("expenditure_fact",),
            "EXPENDITURE_CATEGORY": ("expenditure_category", "expenditure_fact"),
            "PROJECT_INFORMATION": ("project_summary",),
            "FCRA_INFORMATION": ("fcra_registration",),
            "REGISTRATION_INFORMATION": ("fcra_registration",),
            "DISCLOSURE_AVAILABILITY": ("disclosure_availability", "ngo_overview"),
            "REPORTING_PERIOD": ("funding_fact", "reporting_period"),
            "PUBLICATION_FRESHNESS": ("funding_fact", "reporting_period"),
            "SOURCE_INFORMATION": ("funding_fact", "expenditure_fact"),
            "NGO_PROFILE": ("funding_fact", "ngo_overview"),
        }
        primary_types = _INTENT_PRIMARY_CHUNK.get(parsed.intent, ())
        ordered_citations = sorted(
            citations,
            key=lambda c: (0 if c.chunk_type in primary_types else 1, c.citation_id),
        )

        resp = AskAnswerResponse(
            answer_id=answer_id,
            conversation_id=updated_conv.conversation_id,
            answer=final_answer,
            answerability_status=status,
            resolved_public_organization=resolved_choice,
            intent=parsed.intent,
            language=parsed.language,
            reporting_period=period_str,
            financial_facts=facts if status == "answered" else [],
            citations=ordered_citations if status == "answered" else [],
            publication_timestamp=resolved_choice.published_at,
            generation_method=gen_method,
            fallback_reason=fallback_reason,
            provider_name=provider_name,
            model_version=model_version,
            prompt_version=ASKJANVISHWAS_PROMPT_VERSION if gen_method == "llm_rag_grounded" else None,
            limitations=limitations,
            suggested_follow_up_questions=final_followups,
        )

        final_check = validate_public_answer_grounding(
            resp,
            context,
            is_snapshot_currently_published=self._default_live_check,
        )
        if not final_check.publication_valid:
            self.invalidate_organization(resolved_choice.organization_id)
            return AskAnswerResponse(
                answer_id=answer_id,
                conversation_id=updated_conv.conversation_id,
                answer=(
                    f"The public disclosure snapshot for {resolved_choice.public_name} is no longer currently published "
                    "or was recently updated/retracted. Please refresh to view the latest status."
                ),
                answerability_status="temporarily_unavailable",
                intent=parsed.intent,
                language=parsed.language,
                generation_method="deterministic_fallback",
                fallback_reason="snapshot_invalidated_during_request",
                provider_name="deterministic",
                limitations=["Disclosure availability changed during query processing."],
                suggested_follow_up_questions=["Browse currently published NGOs in the directory."],
            )
        return resp
