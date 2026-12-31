"""
Explicit Server-Side Disclosure & Publication State Machine — TrustSetu360 × JANVISHWAS (Phase 12).

Workflow:
  draft -> submitted (NGO_ADMIN)
  returned -> submitted (NGO_ADMIN resubmission after edits)
  submitted -> returned (PUBLICATION_MODERATOR, mandatory reason)
  submitted -> published (PUBLICATION_MODERATOR; atomically supersedes prior published snapshot)
  published -> retracted (PUBLICATION_MODERATOR, mandatory reason + confirmation)
"""
from __future__ import annotations

from dataclasses import dataclass

from trustsetu.core.errors import state_conflict, validation_error

EDITABLE_STATUSES = frozenset({"draft", "returned"})
PUBLIC_VISIBLE_STATUSES = frozenset({"published"})
HISTORICAL_TERMINAL_STATUSES = frozenset({"superseded", "retracted"})
IMMUTABLE_CONTENT_STATUSES = frozenset({"published", "superseded", "retracted"})
ALL_DISCLOSURE_STATUSES = frozenset(
    {"draft", "submitted", "returned", "published", "superseded", "retracted"}
)


@dataclass(frozen=True)
class DisclosureTransitionSpec:
    action: str
    allowed_from: frozenset[str]
    target_status: str
    required_actor: str  # 'NGO_ADMIN' | 'PUBLICATION_MODERATOR'
    requires_reason: bool
    audit_event_type: str


DISCLOSURE_TRANSITIONS: dict[str, DisclosureTransitionSpec] = {
    "submit": DisclosureTransitionSpec(
        action="submit",
        allowed_from=frozenset({"draft", "returned"}),
        target_status="submitted",
        required_actor="NGO_ADMIN",
        requires_reason=False,
        audit_event_type="disclosure.submitted",
    ),
    "return_for_correction": DisclosureTransitionSpec(
        action="return_for_correction",
        allowed_from=frozenset({"submitted"}),
        target_status="returned",
        required_actor="PUBLICATION_MODERATOR",
        requires_reason=True,
        audit_event_type="disclosure.returned",
    ),
    "approve": DisclosureTransitionSpec(
        action="approve",
        allowed_from=frozenset({"submitted"}),
        target_status="published",
        required_actor="PUBLICATION_MODERATOR",
        requires_reason=False,
        audit_event_type="disclosure.approved",
    ),
    "retract": DisclosureTransitionSpec(
        action="retract",
        allowed_from=frozenset({"published"}),
        target_status="retracted",
        required_actor="PUBLICATION_MODERATOR",
        requires_reason=True,
        audit_event_type="disclosure.retracted",
    ),
}


def validate_disclosure_transition(
    *,
    current_status: str,
    action: str,
    actor_role: str,
    reason: str | None = None,
) -> tuple[DisclosureTransitionSpec, str | None]:
    spec = DISCLOSURE_TRANSITIONS.get(action)
    if spec is None:
        raise validation_error(
            [{"field": "action", "code": "INVALID_ACTION", "message": f"Unsupported action '{action}'."}]
        )

    if spec.required_actor != actor_role:
        raise state_conflict(f"Action '{action}' requires role '{spec.required_actor}'.")

    if current_status not in spec.allowed_from:
        raise state_conflict(
            f"Cannot execute '{action}' when snapshot status is '{current_status}'. "
            f"Permitted statuses: {', '.join(sorted(spec.allowed_from))}."
        )

    cleaned_reason = reason.strip() if reason else None
    if spec.requires_reason and not cleaned_reason:
        raise validation_error(
            [
                {
                    "field": "reason",
                    "code": "REASON_REQUIRED",
                    "message": f"A clear written reason is required to {action.replace('_', ' ')}.",
                }
            ]
        )

    return spec, cleaned_reason
