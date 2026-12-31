"""
Explicit Server-Side Review Case State Machine — TrustSetu360 × JANVISHWAS (Phase 11).

State-Transition Contract:
- Terminal states ('resolved', 'unsubstantiated', 'escalated') are IMMUTABLE.
- Invalid transitions raise AppError(409, STATE_CONFLICT).
- Missing required message/rationale raises AppError(422, VALIDATION_ERROR).
- Multiple clarification rounds are supported via:
    under_review -> clarification_requested -> response_received -> clarification_requested -> ...
- Institutional notes ('add_note' -> event_type='note') are permitted in any non-terminal
  state without altering case status, and remain hidden from NGO endpoints.
"""
from __future__ import annotations

from dataclasses import dataclass

from trustsetu.core.errors import state_conflict, validation_error

TERMINAL_STATUSES = frozenset({"resolved", "unsubstantiated", "escalated"})
NON_TERMINAL_STATUSES = frozenset(
    {"new", "under_review", "clarification_requested", "response_received"}
)
ALL_CASE_STATUSES = TERMINAL_STATUSES | NON_TERMINAL_STATUSES

REVIEWER_ACTIONS = frozenset(
    {
        "start_review",
        "request_clarification",
        "resolve",
        "mark_unsubstantiated",
        "escalate",
        "add_note",
    }
)


@dataclass(frozen=True)
class TransitionSpec:
    action: str
    allowed_from: frozenset[str]
    target_status: str | None  # None means status stays unchanged (e.g. 'add_note')
    event_type: str
    permitted_actor: str  # 'REVIEWER' | 'NGO'
    requires_message: bool
    is_terminal: bool
    audit_event_type: str


TRANSITION_MATRIX: dict[str, TransitionSpec] = {
    "start_review": TransitionSpec(
        action="start_review",
        allowed_from=frozenset({"new"}),
        target_status="under_review",
        event_type="review_started",
        permitted_actor="REVIEWER",
        requires_message=False,
        is_terminal=False,
        audit_event_type="review_case.review_started",
    ),
    "request_clarification": TransitionSpec(
        action="request_clarification",
        allowed_from=frozenset({"under_review", "response_received"}),
        target_status="clarification_requested",
        event_type="clarification_requested",
        permitted_actor="REVIEWER",
        requires_message=True,
        is_terminal=False,
        audit_event_type="review_case.clarification_requested",
    ),
    "submit_ngo_response": TransitionSpec(
        action="submit_ngo_response",
        allowed_from=frozenset({"clarification_requested"}),
        target_status="response_received",
        event_type="ngo_response",
        permitted_actor="NGO",
        requires_message=True,
        is_terminal=False,
        audit_event_type="review_case.ngo_response_submitted",
    ),
    "resolve": TransitionSpec(
        action="resolve",
        allowed_from=frozenset({"under_review", "response_received"}),
        target_status="resolved",
        event_type="resolved",
        permitted_actor="REVIEWER",
        requires_message=True,
        is_terminal=True,
        audit_event_type="review_case.resolved",
    ),
    "mark_unsubstantiated": TransitionSpec(
        action="mark_unsubstantiated",
        allowed_from=frozenset({"under_review", "response_received"}),
        target_status="unsubstantiated",
        event_type="unsubstantiated",
        permitted_actor="REVIEWER",
        requires_message=True,
        is_terminal=True,
        audit_event_type="review_case.marked_unsubstantiated",
    ),
    "escalate": TransitionSpec(
        action="escalate",
        allowed_from=frozenset({"under_review", "response_received"}),
        target_status="escalated",
        event_type="escalated",
        permitted_actor="REVIEWER",
        requires_message=True,
        is_terminal=True,
        audit_event_type="review_case.escalated",
    ),
    "add_note": TransitionSpec(
        action="add_note",
        allowed_from=NON_TERMINAL_STATUSES,
        target_status=None,
        event_type="note",
        permitted_actor="REVIEWER",
        requires_message=True,
        is_terminal=False,
        audit_event_type="review_case.note_added",
    ),
}


def validate_transition(
    *,
    current_status: str,
    action: str,
    actor_kind: str,
    message: str | None,
) -> tuple[TransitionSpec, str, str | None]:
    """
    Validate requested action against current status, actor kind, and required message.
    Returns (TransitionSpec, next_status, cleaned_message).
    """
    spec = TRANSITION_MATRIX.get(action)
    if spec is None:
        raise validation_error(
            [{"field": "action", "code": "INVALID_ACTION", "message": f"Unsupported action '{action}'."}]
        )

    if spec.permitted_actor != actor_kind:
        raise state_conflict(f"Action '{action}' is not permitted for actor type '{actor_kind}'.")

    if current_status in TERMINAL_STATUSES:
        raise state_conflict(
            f"Case is already finalized in terminal state '{current_status}' and cannot be modified."
        )

    if current_status not in spec.allowed_from:
        raise state_conflict(
            f"Cannot execute '{action}' when case status is '{current_status}'. "
            f"Allowed statuses: {', '.join(sorted(spec.allowed_from))}."
        )

    cleaned_msg = message.strip() if message else None
    if spec.requires_message and not cleaned_msg:
        field_name = "message"
        raise validation_error(
            [
                {
                    "field": field_name,
                    "code": "MESSAGE_REQUIRED",
                    "message": f"A nonblank explanation or rationale is required for '{action}'.",
                }
            ]
        )

    next_status = spec.target_status if spec.target_status is not None else current_status
    return spec, next_status, cleaned_msg


def get_available_actions_for_status(status: str, actor_kind: str) -> list[str]:
    """Return allowed actions for UI presentation (backend remains authoritative)."""
    if status in TERMINAL_STATUSES:
        return []
    return [
        action
        for action, spec in TRANSITION_MATRIX.items()
        if spec.permitted_actor == actor_kind and status in spec.allowed_from
    ]
