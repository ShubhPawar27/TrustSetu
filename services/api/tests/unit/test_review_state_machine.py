"""
Unit tests for Phase 11 Review Case Explicit State Machine & Action Guards.
"""
from __future__ import annotations

import pytest

from trustsetu.core.errors import AppError
from trustsetu.modules.review_cases.state_machine import (
    ALL_CASE_STATUSES,
    TERMINAL_STATUSES,
    get_available_actions_for_status,
    validate_transition,
)


def test_valid_full_workflow_and_multi_round_clarification() -> None:
    # 1. new -> under_review
    spec, nxt, msg = validate_transition(
        current_status="new",
        action="start_review",
        actor_kind="REVIEWER",
        message=None,
    )
    assert spec.event_type == "review_started"
    assert nxt == "under_review"
    assert msg is None
    assert not spec.is_terminal

    # 2. under_review -> clarification_requested (Round 1)
    spec, nxt, msg = validate_transition(
        current_status="under_review",
        action="request_clarification",
        actor_kind="REVIEWER",
        message="  Please upload invoice INV-101 payment proof.  ",
    )
    assert spec.event_type == "clarification_requested"
    assert nxt == "clarification_requested"
    assert msg == "Please upload invoice INV-101 payment proof."

    # 3. clarification_requested -> response_received (NGO Round 1)
    spec, nxt, msg = validate_transition(
        current_status="clarification_requested",
        action="submit_ngo_response",
        actor_kind="NGO",
        message="Uploaded scanned bank advice.",
    )
    assert spec.event_type == "ngo_response"
    assert nxt == "response_received"
    assert msg == "Uploaded scanned bank advice."

    # 4. response_received -> clarification_requested (Round 2)
    spec, nxt, _ = validate_transition(
        current_status="response_received",
        action="request_clarification",
        actor_kind="REVIEWER",
        message="Need vendor GST confirmation as well.",
    )
    assert nxt == "clarification_requested"


@pytest.mark.parametrize(
    ("start_status", "action", "expected_target", "expected_event"),
    [
        ("under_review", "resolve", "resolved", "resolved"),
        ("response_received", "resolve", "resolved", "resolved"),
        ("under_review", "mark_unsubstantiated", "unsubstantiated", "unsubstantiated"),
        ("response_received", "mark_unsubstantiated", "unsubstantiated", "unsubstantiated"),
        ("under_review", "escalate", "escalated", "escalated"),
        ("response_received", "escalate", "escalated", "escalated"),
    ],
)
def test_terminal_decisions(
    start_status: str,
    action: str,
    expected_target: str,
    expected_event: str,
) -> None:
    spec, nxt, msg = validate_transition(
        current_status=start_status,
        action=action,
        actor_kind="REVIEWER",
        message="Evidence and rationale verified.",
    )
    assert spec.is_terminal is True
    assert spec.event_type == expected_event
    assert nxt == expected_target
    assert msg == "Evidence and rationale verified."


def test_internal_notes_keep_status_unchanged_in_non_terminal_states() -> None:
    for st in ALL_CASE_STATUSES - TERMINAL_STATUSES:
        spec, nxt, msg = validate_transition(
            current_status=st,
            action="add_note",
            actor_kind="REVIEWER",
            message="Institutional working note",
        )
        assert spec.event_type == "note"
        assert nxt == st
        assert msg == "Institutional working note"
        assert spec.is_terminal is False


@pytest.mark.parametrize(
    ("status", "action", "actor"),
    [
        ("new", "resolve", "REVIEWER"),
        ("new", "mark_unsubstantiated", "REVIEWER"),
        ("new", "escalate", "REVIEWER"),
        ("new", "request_clarification", "REVIEWER"),
        ("new", "submit_ngo_response", "NGO"),
        ("under_review", "start_review", "REVIEWER"),
        ("under_review", "submit_ngo_response", "NGO"),
        ("clarification_requested", "start_review", "REVIEWER"),
        ("clarification_requested", "request_clarification", "REVIEWER"),
        ("clarification_requested", "resolve", "REVIEWER"),
        ("clarification_requested", "mark_unsubstantiated", "REVIEWER"),
        ("clarification_requested", "escalate", "REVIEWER"),
        ("response_received", "start_review", "REVIEWER"),
        ("response_received", "submit_ngo_response", "NGO"),
    ],
)
def test_invalid_transitions_rejected_with_state_conflict(
    status: str, action: str, actor: str
) -> None:
    with pytest.raises(AppError) as exc:
        validate_transition(
            current_status=status,
            action=action,
            actor_kind=actor,
            message="Rationale text",
        )
    assert exc.value.status_code == 409
    assert exc.value.code == "STATE_CONFLICT"


@pytest.mark.parametrize("terminal_status", sorted(TERMINAL_STATUSES))
@pytest.mark.parametrize(
    ("action", "actor"),
    [
        ("start_review", "REVIEWER"),
        ("request_clarification", "REVIEWER"),
        ("resolve", "REVIEWER"),
        ("mark_unsubstantiated", "REVIEWER"),
        ("escalate", "REVIEWER"),
        ("add_note", "REVIEWER"),
        ("submit_ngo_response", "NGO"),
    ],
)
def test_terminal_states_are_completely_immutable(
    terminal_status: str, action: str, actor: str
) -> None:
    with pytest.raises(AppError) as exc:
        validate_transition(
            current_status=terminal_status,
            action=action,
            actor_kind=actor,
            message="Attempt after close",
        )
    assert exc.value.status_code == 409
    assert exc.value.code == "STATE_CONFLICT"


@pytest.mark.parametrize(
    ("status", "action", "actor"),
    [
        ("under_review", "request_clarification", "REVIEWER"),
        ("clarification_requested", "submit_ngo_response", "NGO"),
        ("under_review", "resolve", "REVIEWER"),
        ("under_review", "mark_unsubstantiated", "REVIEWER"),
        ("response_received", "escalate", "REVIEWER"),
        ("under_review", "add_note", "REVIEWER"),
    ],
)
def test_missing_or_blank_message_raises_422(status: str, action: str, actor: str) -> None:
    for bad_msg in (None, "", "   \t\n "):
        with pytest.raises(AppError) as exc:
            validate_transition(
                current_status=status,
                action=action,
                actor_kind=actor,
                message=bad_msg,
            )
        assert exc.value.status_code == 422
        assert exc.value.code == "VALIDATION_ERROR"


def test_wrong_actor_rejected_and_available_actions_exact() -> None:
    with pytest.raises(AppError) as exc:
        validate_transition(
            current_status="under_review",
            action="resolve",
            actor_kind="NGO",
            message="Trying to self-resolve",
        )
    assert exc.value.status_code == 409

    with pytest.raises(AppError) as exc2:
        validate_transition(
            current_status="clarification_requested",
            action="submit_ngo_response",
            actor_kind="REVIEWER",
            message="Trying to spoof NGO response",
        )
    assert exc2.value.status_code == 409

    assert set(get_available_actions_for_status("new", "REVIEWER")) == {"start_review", "add_note"}
    assert set(get_available_actions_for_status("under_review", "REVIEWER")) == {
        "request_clarification",
        "resolve",
        "mark_unsubstantiated",
        "escalate",
        "add_note",
    }
    assert set(get_available_actions_for_status("clarification_requested", "NGO")) == {
        "submit_ngo_response"
    }
    assert get_available_actions_for_status("resolved", "REVIEWER") == []
    assert get_available_actions_for_status("escalated", "NGO") == []
