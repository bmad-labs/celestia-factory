"""Story 9.20: the obligation rows and the sweep's actions (AD-26, FR-17, FR-27)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.escalation import OWNER_ESCALATION_KEY
from celestia.shared.domain.rules.obligations import (
    SETTLED_BY,
    open_obligations,
    overdue_actions,
    owners_catching_up,
)
from celestia.shared.domain.rules.session_end import session_end_request_id
from celestia.shared.domain.types.awake_duration import AwakeDuration

NOW = datetime(2026, 12, 6, 3, 0, tzinfo=UTC)
SETTINGS = TimeoutSettings()
STORY = "1-2"
LAB = "lab-1"
DEV = "lab-1-dev"
VALIDATOR = "lab-1-validator"
SHA = "d049ace9091d7145527d80fae22c4fb1d1abad43"


class FakeClock:
    """A clock whose wall time and awake time are set apart, so a sleep needs no suspend."""

    def __init__(self, now: datetime, awake_by_moment=None) -> None:
        self.wall = now
        self.awake_by_moment = dict(awake_by_moment or {})
        self.asked: list[datetime] = []

    def now(self) -> datetime:
        return self.wall

    def monotonic(self) -> float:
        return 0.0

    def awake_since(self, moment: datetime) -> AwakeDuration:
        self.asked.append(moment)
        return AwakeDuration(self.awake_by_moment.get(moment, timedelta(0)).total_seconds())


def _record(agent: str, kind: str, request_id: str, fields: dict, at: datetime) -> Record:
    return Record.create(agent, kind, request_id, fields, at)


def _item(to: str, at: datetime, item_id: str = "item-1", item: str = "message") -> Record:
    return _record(
        "runner",
        "inbox.item",
        f"item:{item_id}",
        {"to": to, "item": item, "ref": "ref-1", "summary": "Work waits"},
        at,
    )


def _dev_session(started_at: datetime = NOW - timedelta(hours=1), session_id: str = "sid-dev"):
    return make_session(DEV, Role.DEV, session_id, 2, status=SessionStatus.IDLE, started_at=started_at)


def _ack(agent: str, item_id: str, at: datetime) -> Record:
    return _record(agent, "inbox.acked", f"ack:{item_id}", {"items": [item_id]}, at)


def _outcome(agent: str, at: datetime) -> Record:
    return _record(agent, "request.submitted", f"request:{agent}:{at.isoformat()}", {"kind": "x"}, at)


def _move(
    story: str, to: str, at: datetime, record_id: str, sha: str | None = None, lab: str | None = LAB
) -> Record:
    fields: dict[str, object] = {"story_id": story, "to": to}
    if lab is not None:
        fields["lab_id"] = lab
    if sha is not None:
        fields["sha"] = sha
    return Record(
        id=record_id,
        time=at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        agent="delivery-manager",
        kind="run.state-changed",
        request_id=f"move:{record_id}",
        fields=fields,
    )


def _push(story: str | None, sha: str, at: datetime, record_id: str) -> Record:
    fields: dict[str, object] = {"branch": f"story/{story or 'shared'}-x", "sha": sha}
    if story is not None:
        fields["story_id"] = story
    return Record(
        id=record_id,
        time=at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        agent=DEV,
        kind="branch.pushed",
        request_id=f"push:{record_id}",
        fields=fields,
    )


def _result(story: str, head: str, at: datetime) -> Record:
    return _record("runner", "run.build-result", f"result:{head}", {"story_id": story, "head": head}, at)


def _holdout(story: str, sha: str, at: datetime) -> Record:
    return _record(
        "lab-1-validator",
        "holdout.result",
        f"holdout:{sha}:{at.isoformat()}",
        {"story_id": story, "target": "story", "scenario_id": "HS-1", "sha": sha, "result": "pass"},
        at,
    )


def _turn(agent: str, at: datetime, next_value: str = "unsettled") -> Record:
    return _record(
        "runner",
        "turn.ended",
        f"turn:{agent}:{at.isoformat()}:{next_value}",
        {"agent_id": agent, "session_id": "sid", "next": next_value, "blocks": 8},
        at,
    )


def _claimed(story: str = STORY, at: datetime = NOW - timedelta(minutes=30)) -> Record:
    return _move(story, "claimed", at, "01a24930-0000-7000-8000-000000000001")


def _po_session(
    at: datetime,
    record_id: str = "01a24930-0000-7000-8000-000000000041",
    session_id: str = "sid-po",
) -> Record:
    return _record("po", "session.started", f"po:session:{record_id}", {"session_id": session_id}, at)


def _plan_push(at: datetime, record_id: str = "01a24930-0000-7000-8000-000000000042") -> Record:
    return Record(
        id=record_id,
        time=at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        agent="po",
        kind="branch.pushed",
        request_id=f"push:{record_id}",
        fields={"branch": "plan/epic-4", "sha": SHA},
    )


def _split_decision(at: datetime, record_id: str = "01a24930-0000-7000-8000-000000000043") -> Record:
    return _record(
        "po", "decision.recorded", f"decision:{record_id}", {"subject": "split", "decision": "yes"}, at
    )


def test_should_open_an_item_obligation_for_the_recipient_when_an_inbox_item_is_written():
    # Arrange
    item = _item(DEV, NOW)
    records = {"agents/lab-1-dev/inbox.jsonl": [item]}

    # Act
    rows = open_obligations(records, (_dev_session(),), SETTINGS, NOW)

    # Assert
    [row] = rows
    assert (row.key, row.owner, row.deadline) == (
        f"item:{item.id}",
        "lab-1-dev",
        NOW + timedelta(minutes=10),
    )


def test_should_settle_the_item_obligation_when_the_owner_acks_and_records_an_outcome():
    # Arrange
    item = _item(DEV, NOW)
    records = {
        "agents/lab-1-dev/inbox.jsonl": [item, _ack(DEV, item.id, NOW + timedelta(minutes=1))],
        "requests.jsonl": [_outcome(DEV, NOW + timedelta(minutes=2))],
    }

    # Act
    rows = open_obligations(records, (_dev_session(),), SETTINGS, NOW + timedelta(minutes=3))

    # Assert
    assert rows == ()


def test_should_keep_the_item_obligation_open_when_the_owner_acks_and_records_nothing():
    # Arrange
    item = _item(DEV, NOW)
    records = {"agents/lab-1-dev/inbox.jsonl": [item, _ack(DEV, item.id, NOW + timedelta(minutes=1))]}

    # Act
    rows = open_obligations(records, (_dev_session(),), SETTINGS, NOW + timedelta(minutes=20))

    # Assert
    assert [row.key for row in rows] == [f"item:{item.id}"]


def test_should_settle_a_notice_item_on_its_ack_alone():
    # Arrange
    item = _item(DEV, NOW, item="notice")
    records = {"agents/lab-1-dev/inbox.jsonl": [item, _ack(DEV, item.id, NOW + timedelta(minutes=1))]}

    # Act
    rows = open_obligations(records, (_dev_session(),), SETTINGS, NOW + timedelta(minutes=20))

    # Assert
    assert rows == ()


def test_should_give_the_validating_row_to_the_dm_when_every_result_is_in():
    # Arrange
    records = {
        f"runs/{STORY}/state.jsonl": [
            _move(STORY, "building", NOW - timedelta(minutes=20), "01a24930-0000-7000-8000-000000000002"),
            _move(
                STORY, "validating", NOW - timedelta(minutes=10), "01a24939-546a-76a7-8299-9057865b81a1", SHA
            ),
        ],
        f"runs/{STORY}/holdouts.jsonl": [_holdout(STORY, SHA, NOW - timedelta(minutes=5))],
    }
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)

    # Act
    rows = open_obligations(records, sessions, SETTINGS, NOW)

    # Assert
    [row] = [row for row in rows if ":validating:" in row.key]
    assert (row.owner, row.deadline) == ("delivery-manager", NOW + timedelta(minutes=5))
    assert row.key.endswith(":01a24939-546a-76a7-8299-9057865b81a1")


def test_should_open_a_building_row_when_a_pushed_head_has_no_result():
    # Arrange
    push = _push(STORY, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000010")
    records = {
        f"runs/{STORY}/state.jsonl": [_claimed()],
        f"runs/{STORY}/holdouts.jsonl": [],
        "pushes.jsonl": [push],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    [row] = [row for row in rows if ":building:" in row.key]
    assert (row.key, row.owner, row.deadline) == (
        f"run:{STORY}:building:{push.id}",
        DEV,
        NOW + timedelta(minutes=8),
    )


def test_should_supersede_the_building_row_when_a_newer_push_arrives():
    # Arrange
    older = _push(STORY, "a" * 40, NOW - timedelta(minutes=20), "01a24930-0000-7000-8000-000000000011")
    newer = _push(STORY, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000012")
    records = {
        f"runs/{STORY}/state.jsonl": [_claimed()],
        "pushes.jsonl": [older, newer],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    [row] = [row for row in rows if ":building:" in row.key]
    assert row.key == f"run:{STORY}:building:{newer.id}"


def test_should_open_no_building_row_when_the_push_has_a_result_at_its_sha():
    # Arrange
    push = _push(STORY, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000013")
    records = {
        f"runs/{STORY}/state.jsonl": [_claimed(), _result(STORY, SHA, NOW - timedelta(minutes=1))],
        "pushes.jsonl": [push],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert [row for row in rows if ":building:" in row.key] == []


def test_should_skip_a_parked_row_when_an_escalation_names_the_story():
    # Arrange
    escalation = _record(
        "delivery-manager",
        "escalation.opened",
        "dm:escalation:1",
        {
            "issue": 7,
            "escalation_kind": "rescue",
            "question": "Park it?",
            "context": "context",
            "options": ["yes", "no"],
            "recommendation": "yes",
            "default": "wait",
            "default_safe": True,
            "deadline": (NOW + timedelta(hours=1)).isoformat(),
            "story_id": STORY,
        },
        NOW - timedelta(minutes=5),
    )
    records = {
        f"runs/{STORY}/state.jsonl": [
            _claimed(),
            _move(STORY, "parked", NOW - timedelta(minutes=1), "01a24930-0000-7000-8000-000000000014"),
        ],
        "escalations.jsonl": [escalation],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert [row for row in rows if ":parked:" in row.key] == []


def test_should_derive_the_same_keys_and_deadlines_from_the_same_records():
    # Arrange
    item = _item(DEV, NOW)
    records = {
        "agents/lab-1-dev/inbox.jsonl": [item],
        f"runs/{STORY}/state.jsonl": [_claimed()],
        "pushes.jsonl": [
            _push(STORY, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000015")
        ],
    }

    # Act
    first = open_obligations(records, (), SETTINGS, NOW)
    second = open_obligations(records, (), SETTINGS, NOW + timedelta(hours=3))

    # Assert
    assert first
    assert first == second


def test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00():
    # Arrange: J2's claim at 20:27:00 with no building move; 11 awake minutes is past the 10-minute wait.
    opened_at = NOW - timedelta(minutes=11)
    records = {f"runs/{STORY}/state.jsonl": [_claimed(at=opened_at)]}
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=11)})

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)
    actions = overdue_actions(rows, {}, SETTINGS, clock)

    # Assert
    [row] = rows
    assert (row.owner, row.deadline) == ("delivery-manager", opened_at + timedelta(minutes=10))
    assert [(action.kind, action.attempt) for action in actions] == [("rering", 1)]


def test_should_build_the_same_claimed_deadline_when_the_records_are_read_twice():
    # Arrange: a restart reads the same claim record; no clock or refusal count changes the deadline.
    records = {f"runs/{STORY}/state.jsonl": [_claimed()]}

    # Act
    first = open_obligations(records, (), SETTINGS, NOW)
    second = open_obligations(records, (), SETTINGS, NOW + timedelta(hours=2))

    # Assert
    assert first == second
    [row] = first
    assert row.deadline == NOW - timedelta(minutes=20)


def test_should_ring_again_when_a_row_is_overdue_and_below_the_cap():
    # Arrange
    opened_at = NOW - timedelta(minutes=20)
    row = _obligation(opened_at, NOW - timedelta(minutes=10))
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=20)})

    # Act
    actions = overdue_actions((row,), {}, SETTINGS, clock)

    # Assert
    assert [(action.kind, action.attempt) for action in actions] == [("rering", 1)]


def test_should_raise_health_once_when_the_rings_reach_the_cap():
    # Arrange
    opened_at = NOW - timedelta(minutes=20)
    row = _obligation(opened_at, NOW - timedelta(minutes=10))
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=20)})
    done = {
        row.key: [
            _record(
                "runner", "obligation.overdue", "ring:1", {"action": "rering"}, NOW - timedelta(minutes=3)
            ),
            _record(
                "runner", "obligation.overdue", "ring:2", {"action": "rering"}, NOW - timedelta(minutes=2)
            ),
        ]
    }

    # Act
    actions = overdue_actions((row,), done, SETTINGS, clock)

    # Assert
    assert [(action.kind, action.attempt) for action in actions] == [("health", 2)]


def test_should_escalate_once_when_escalate_after_min_passed():
    # Arrange
    opened_at = NOW - timedelta(minutes=90)
    row = _obligation(opened_at, NOW - timedelta(minutes=60))
    clock = FakeClock(
        NOW,
        {
            opened_at: timedelta(minutes=90),
            NOW - timedelta(minutes=60): timedelta(minutes=60),
        },
    )
    done = {
        row.key: [
            _record(
                "runner", "obligation.overdue", "ring:1", {"action": "rering"}, NOW - timedelta(minutes=3)
            ),
            _record(
                "runner", "obligation.overdue", "ring:2", {"action": "rering"}, NOW - timedelta(minutes=2)
            ),
            _record(
                "runner", "obligation.overdue", "health", {"action": "health"}, NOW - timedelta(minutes=2)
            ),
        ]
    }

    # Act
    actions = overdue_actions((row,), done, SETTINGS, clock)

    # Assert
    assert [(action.kind, action.attempt) for action in actions] == [("escalation", 2)]


def test_should_offer_the_escalation_again_when_the_owner_question_closed():
    # Arrange
    opened_at = NOW - timedelta(minutes=90)
    row = _obligation(opened_at, NOW - timedelta(minutes=60))
    clock = FakeClock(
        NOW,
        {
            opened_at: timedelta(minutes=90),
            NOW - timedelta(minutes=60): timedelta(minutes=60),
        },
    )
    done = {
        row.key: [
            _record(
                "runner", "obligation.overdue", "ring:1", {"action": "rering"}, NOW - timedelta(minutes=3)
            ),
            _record(
                "runner", "obligation.overdue", "ring:2", {"action": "rering"}, NOW - timedelta(minutes=2)
            ),
            _record(
                "runner", "obligation.overdue", "health", {"action": "health"}, NOW - timedelta(minutes=2)
            ),
            _record(
                "runner",
                "obligation.overdue",
                "escalation",
                {"action": "escalation"},
                NOW - timedelta(minutes=1),
            ),
        ]
    }

    # Act
    actions = overdue_actions((row,), done, SETTINGS, clock, frozenset({row.owner}))

    # Assert
    assert [(action.kind, action.attempt) for action in actions] == [("escalation", 2)]


def test_should_not_count_sleep_toward_a_deadline():
    # Arrange
    opened_at = NOW - timedelta(minutes=30)
    row = _obligation(opened_at, NOW - timedelta(minutes=10))
    clock = FakeClock(NOW, {opened_at: timedelta(0)})

    # Act
    actions = overdue_actions((row,), {}, SETTINGS, clock)

    # Assert
    assert actions == ()


def test_should_close_the_row_when_a_settling_record_comes_after_a_ring():
    # Arrange
    item = _item(DEV, NOW)
    inbox = [item]
    ring = {
        f"item:{item.id}": [
            _record(
                "runner", "obligation.overdue", "ring:1", {"action": "rering"}, NOW + timedelta(minutes=11)
            )
        ]
    }
    clock = FakeClock(
        NOW + timedelta(minutes=20),
        {
            NOW: timedelta(minutes=20),
            NOW + timedelta(minutes=11): timedelta(minutes=20),
        },
    )

    # Act
    before = open_obligations(
        {"agents/lab-1-dev/inbox.jsonl": inbox}, (_dev_session(),), SETTINGS, NOW + timedelta(minutes=11)
    )
    actions_before = overdue_actions(before, ring, SETTINGS, clock)
    settled = {
        "agents/lab-1-dev/inbox.jsonl": [
            item,
            _ack(DEV, item.id, NOW + timedelta(minutes=1)),
            _outcome(DEV, NOW + timedelta(minutes=2)),
        ],
        "requests.jsonl": [_outcome(DEV, NOW + timedelta(minutes=2))],
    }
    after = open_obligations(settled, (_dev_session(),), SETTINGS, NOW + timedelta(minutes=20))
    actions_after = overdue_actions(after, ring, SETTINGS, clock)

    # Assert
    assert [row.key for row in before] == [f"item:{item.id}"]
    assert [(action.kind, action.attempt) for action in actions_before] == [("rering", 2)]
    assert (after, actions_after) == ((), ())


def test_should_make_every_owned_row_overdue_when_the_session_turn_ended_unsettled():
    # Arrange
    owned = [
        _item("delivery-manager", NOW, item_id="item-1"),
        _item("delivery-manager", NOW, item_id="item-2"),
    ]
    foreign = _item("lab-1-dev", NOW, item_id="item-3")
    turn = _turn("delivery-manager", NOW + timedelta(minutes=1))
    records = {
        "agents/delivery-manager/inbox.jsonl": owned,
        "agents/lab-1-dev/inbox.jsonl": [foreign],
        "agents/delivery-manager/turns.jsonl": [turn],
    }
    clock = FakeClock(NOW + timedelta(minutes=1), {NOW: timedelta(minutes=1)})

    # Act
    rows = open_obligations(records, (_dev_session(),), SETTINGS, NOW + timedelta(minutes=1))
    actions = overdue_actions(rows, {}, SETTINGS, clock)

    # Assert
    owned_rows = [row for row in rows if row.owner == "delivery-manager"]
    foreign_row = next(row for row in rows if row.owner == "lab-1-dev")
    assert len(owned_rows) == 2
    assert all(row.deadline == NOW + timedelta(minutes=1) for row in owned_rows)
    assert foreign_row.deadline == NOW + timedelta(minutes=10)
    assert {action.key for action in actions} == {row.key for row in owned_rows}


def test_should_open_a_plan_row_for_the_po_when_no_plan_exists_and_no_plan_branch_was_pushed():
    # Arrange
    session = _po_session(NOW - timedelta(minutes=20))
    records = {"agents/po/sessions.jsonl": [session]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert (row.key, row.owner, row.opened_by, row.opened_at) == (
        "plan:acme-shop",
        "po",
        session.id,
        NOW - timedelta(minutes=20),
    )
    assert row.deadline == NOW - timedelta(minutes=5)
    assert row.summary == (
        "No plan exists at `staging`'s head and no Plan branch was pushed since 2026-12-06T02:40Z."
    )


def test_should_open_the_plan_row_at_the_oldest_po_session_when_the_po_restarted():
    # Arrange: a resume writes one more `session.started`; the Factory start is the first in the log.
    oldest = _po_session(NOW - timedelta(minutes=40), record_id="01a24930-0000-7000-8000-000000000044")
    newest = _po_session(NOW - timedelta(minutes=5), record_id="01a24930-0000-7000-8000-000000000045")
    records = {"agents/po/sessions.jsonl": [oldest, newest]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert (row.opened_by, row.opened_at, row.deadline) == (
        oldest.id,
        NOW - timedelta(minutes=40),
        NOW - timedelta(minutes=25),
    )


def test_should_open_the_plan_row_when_the_plan_push_is_before_the_current_session():
    # Arrange: a push before the current PO session does not settle its window.
    records = {
        "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
        "pushes.jsonl": [_plan_push(NOW - timedelta(minutes=50))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    assert [row.key for row in rows] == ["plan:acme-shop"]


def test_should_open_a_new_plan_window_when_the_po_restarts_with_a_new_session_id():
    # Arrange: an earlier PO session and its Plan push are behind the current session.
    old = NOW - timedelta(hours=3)
    current = NOW - timedelta(minutes=20)
    records = {
        "agents/po/sessions.jsonl": [
            _po_session(old, record_id="01a24930-0000-7000-8000-000000000046", session_id="sid-a"),
            _po_session(current, record_id="01a24930-0000-7000-8000-000000000047", session_id="sid-b"),
        ],
        "pushes.jsonl": [_plan_push(old + timedelta(hours=1))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert (row.opened_at, row.deadline) == (current, current + timedelta(minutes=15))


def test_should_settle_the_plan_row_when_a_plan_push_comes_after_the_current_session():
    # Arrange
    current = NOW - timedelta(minutes=20)
    records = {
        "agents/po/sessions.jsonl": [_po_session(current)],
        "pushes.jsonl": [_plan_push(current + timedelta(minutes=5))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    assert rows == ()


def test_should_keep_the_plan_window_when_a_resume_reports_the_same_session():
    # Arrange: a resume keeps its session id, so the oldest start of that id is the window.
    oldest = NOW - timedelta(minutes=40)
    records = {
        "agents/po/sessions.jsonl": [
            _po_session(oldest, record_id="01a24930-0000-7000-8000-00000000004c"),
            _po_session(NOW - timedelta(minutes=5), record_id="01a24930-0000-7000-8000-00000000004d"),
        ],
        "pushes.jsonl": [_plan_push(oldest - timedelta(minutes=10))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert row.opened_at == oldest


def test_should_open_the_plan_row_at_the_clear_start():
    # Arrange: the clear writes a start for the new id; a push before it does not settle the window.
    old = NOW - timedelta(hours=3)
    clear = NOW - timedelta(minutes=20)
    clear_start = _po_session(clear, record_id="01a24930-0000-7000-8000-000000000050", session_id="sid-b")
    records = {
        "agents/po/sessions.jsonl": [
            _po_session(old, session_id="sid-a"),
            clear_start,
        ],
        "pushes.jsonl": [_plan_push(old + timedelta(hours=1))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert (row.opened_at, row.deadline) == (clear, clear + timedelta(minutes=15))
    assert row.opened_by == clear_start.id


def test_should_settle_the_plan_row_when_a_push_comes_after_the_clear():
    # Arrange: the clear opens the window; a push in the cleared turn settles that window.
    old = NOW - timedelta(hours=3)
    clear = NOW - timedelta(minutes=20)
    records = {
        "agents/po/sessions.jsonl": [
            _po_session(old, session_id="sid-a"),
            _po_session(clear, session_id="sid-b"),
        ],
        "pushes.jsonl": [_plan_push(clear + timedelta(minutes=5))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    assert rows == ()


def test_should_keep_the_clear_window_when_a_stop_and_start_reports_the_same_session():
    # Arrange: a stop/start resumes the clear's id; its oldest start is still the clear.
    old = NOW - timedelta(hours=3)
    clear = NOW - timedelta(minutes=20)
    records = {
        "agents/po/sessions.jsonl": [
            _po_session(old, session_id="sid-a"),
            _po_session(clear, record_id="01a24930-0000-7000-8000-000000000051", session_id="sid-b"),
            _po_session(
                NOW - timedelta(minutes=5),
                record_id="01a24930-0000-7000-8000-000000000052",
                session_id="sid-b",
            ),
        ],
        "pushes.jsonl": [_plan_push(old + timedelta(hours=1))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert row.opened_at == clear


def test_should_choose_the_newest_po_session_id_when_the_log_holds_two():
    # Arrange: two PO starts with different ids; the newer id is the current session.
    older = _po_session(
        NOW - timedelta(minutes=40), record_id="01a24930-0000-7000-8000-000000000053", session_id="sid-a"
    )
    newer = _po_session(
        NOW - timedelta(minutes=20), record_id="01a24930-0000-7000-8000-000000000054", session_id="sid-b"
    )
    records = {"agents/po/sessions.jsonl": [older, newer]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert (row.opened_at, row.opened_by) == (NOW - timedelta(minutes=20), newer.id)


def test_should_open_a_new_plan_row_when_a_second_factory_run_starts():
    # Arrange: the first run's plan push settles its own session, not the second run's.
    first_start = NOW - timedelta(hours=3)
    second_start = NOW - timedelta(minutes=20)
    records = {
        "agents/po/sessions.jsonl": [
            _po_session(first_start, record_id="01a24930-0000-7000-8000-000000000048", session_id="sid-a"),
            _po_session(second_start, record_id="01a24930-0000-7000-8000-000000000049", session_id="sid-b"),
        ],
        "pushes.jsonl": [_plan_push(first_start + timedelta(hours=1))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert row.opened_at == second_start


def test_should_open_the_plan_row_when_a_split_decision_is_before_the_current_session():
    # Arrange: a decision from an earlier session does not settle the current window.
    old = NOW - timedelta(hours=3)
    current = NOW - timedelta(minutes=20)
    records = {
        "agents/po/sessions.jsonl": [
            _po_session(old, record_id="01a24930-0000-7000-8000-00000000004a", session_id="sid-a"),
            _po_session(current, record_id="01a24930-0000-7000-8000-00000000004b", session_id="sid-b"),
        ],
        "decisions.jsonl": [_split_decision(old + timedelta(hours=1))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    [row] = rows
    assert row.opened_at == current


def test_should_keep_the_plan_row_open_when_another_decision_subject_is_recorded():
    # Arrange: only a Plan approval settles the row; a silver or reading answer does not.
    records = {
        "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
        "decisions.jsonl": [
            _record(
                "po",
                "decision.recorded",
                "decision:silver",
                {"subject": "silver-pr", "decision": "yes"},
                NOW - timedelta(minutes=5),
            )
        ],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    assert [row.key for row in rows] == ["plan:acme-shop"]


def test_should_settle_the_plan_row_when_a_new_epic_decision_is_recorded():
    # Arrange: a Plan approval records `split` or `new-epic` (PLAN_SUBJECTS).
    records = {
        "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
        "decisions.jsonl": [
            _record(
                "po",
                "decision.recorded",
                "decision:new-epic",
                {"subject": "new-epic", "decision": "yes"},
                NOW - timedelta(minutes=5),
            )
        ],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False, repo="acme-shop")

    # Assert
    assert rows == ()


def test_should_settle_the_plan_row_when_a_plan_branch_is_pushed():
    # Arrange
    records = {
        "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
        "pushes.jsonl": [_plan_push(NOW - timedelta(minutes=5))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False)

    # Assert
    assert rows == ()


def test_should_settle_the_plan_row_when_a_split_decision_is_recorded():
    # Arrange
    records = {
        "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
        "decisions.jsonl": [_split_decision(NOW - timedelta(minutes=5))],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False)

    # Assert
    assert rows == ()


def test_should_open_no_plan_row_when_the_plan_is_present():
    # Arrange
    records = {"agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=True)

    # Assert
    assert rows == ()


def test_should_open_no_plan_row_when_no_po_session_started():
    # Arrange
    records = {"pushes.jsonl": []}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, plan_present=False)

    # Assert
    assert rows == ()


def test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack():
    # Arrange: `pr open` writes no `.factory` record; the registry mark is the outcome (A3).
    item = _item(DEV, NOW)
    acked_at = NOW + timedelta(minutes=1)
    records = {"agents/lab-1-dev/inbox.jsonl": [item, _ack(DEV, item.id, acked_at)]}
    sessions = (
        make_session(
            DEV,
            Role.DEV,
            "sid",
            1,
            status=SessionStatus.IDLE,
            last_outcome_at=acked_at + timedelta(minutes=1),
        ),
    )

    # Act
    rows = open_obligations(records, sessions, SETTINGS, NOW + timedelta(minutes=3))

    # Assert
    assert rows == ()


@pytest.mark.parametrize(
    ("before_ack", "settled"),
    [
        (timedelta(seconds=57), True),
        (timedelta(minutes=2), True),
        (timedelta(minutes=2, seconds=1), False),
        # The item arrived 10 minutes before the ack.
        (timedelta(minutes=11), False),
    ],
)
@pytest.mark.parametrize("source", ["record", "session"])
def test_should_settle_an_item_only_when_the_outcome_is_at_most_two_minutes_before_the_ack(
    before_ack, settled, source
):
    # Arrange
    item = _item(DEV, NOW)
    acked_at = NOW + timedelta(minutes=10)
    outcome_at = acked_at - before_ack
    records = {"agents/lab-1-dev/inbox.jsonl": [item, _ack(DEV, item.id, acked_at)]}
    session = make_session(DEV, Role.DEV, "sid", 1, status=SessionStatus.IDLE)
    if source == "record":
        records["requests.jsonl"] = [_outcome(DEV, outcome_at)]
    else:
        session = replace(session, last_outcome_at=outcome_at)

    # Act
    rows = open_obligations(records, (session,), SETTINGS, NOW + timedelta(minutes=30))

    # Assert
    assert [row.key for row in rows] == ([] if settled else [f"item:{item.id}"])


def test_should_keep_an_item_open_when_the_outcome_is_before_its_arrival():
    # Arrange: the work is one minute before the ack, but older than the item.
    item = _item(DEV, NOW)
    acked_at = NOW + timedelta(seconds=30)
    records = {
        "agents/lab-1-dev/inbox.jsonl": [item, _ack(DEV, item.id, acked_at)],
        "requests.jsonl": [_outcome(DEV, NOW - timedelta(seconds=30))],
    }

    # Act
    rows = open_obligations(records, (_dev_session(),), SETTINGS, NOW + timedelta(minutes=30))

    # Assert
    assert [row.key for row in rows] == [f"item:{item.id}"]


def test_should_have_no_overdue_row_when_the_push_and_the_message_came_just_before_the_ack():
    # Arrange: the recorded false alarm. The Dev pushed and reported, and acked its item 57 s later.
    day = datetime(2026, 12, 23, tzinfo=UTC)
    item = _item(DEV, day.replace(hour=18, minute=34, second=55))
    records = {
        "agents/lab-1-dev/inbox.jsonl": [
            item,
            _ack(DEV, item.id, day.replace(hour=18, minute=37, second=57)),
        ],
        "branches.jsonl": [_push(None, SHA, day.replace(hour=18, minute=37), "push-1")],
    }
    reported_at = day.replace(hour=18, minute=37, second=26)
    sessions = (
        make_session(DEV, Role.DEV, "sid", 1, status=SessionStatus.IDLE, last_outcome_at=reported_at),
    )

    # Act
    rows = open_obligations(records, sessions, SETTINGS, day.replace(hour=19, minute=30))

    # Assert
    assert rows == ()


def _obligation(opened_at: datetime, deadline: datetime):
    from celestia.shared.domain.entities.obligation import Obligation

    return Obligation("item:item-1", DEV, "item-1", opened_at, deadline)


def test_should_open_no_row_for_a_runner_reminder_item():
    # Arrange
    reminder = Record.create(
        "runner",
        "inbox.item",
        "runner:obligation:item:abc:1",
        {"to": DEV, "item": "notice", "ref": "r", "summary": "Overdue"},
        NOW,
    )
    health = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:abc",
        {"to": DEV, "item": "health", "ref": "r", "summary": "Health digest"},
        NOW,
    )
    records = {"agents/lab-1-dev/inbox.jsonl": [reminder, health]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert rows == ()


def test_should_ring_the_cap_then_health_then_escalate_a_stale_row():
    # Arrange
    opened_at = NOW - timedelta(minutes=90)
    deadline = NOW - timedelta(minutes=60)
    ring_at = NOW - timedelta(minutes=2)
    row = _obligation(opened_at, deadline)
    clock = FakeClock(
        NOW,
        {
            opened_at: timedelta(minutes=90),
            deadline: timedelta(minutes=60),
            ring_at: timedelta(minutes=2),
        },
    )
    done: dict = {row.key: []}

    # Act
    first = overdue_actions((row,), done, SETTINGS, clock)
    done[row.key].append(_record("runner", "obligation.overdue", "ring:1", {"action": "rering"}, ring_at))
    second = overdue_actions((row,), done, SETTINGS, clock)
    done[row.key].append(_record("runner", "obligation.overdue", "ring:2", {"action": "rering"}, ring_at))
    third = overdue_actions((row,), done, SETTINGS, clock)
    done[row.key].append(_record("runner", "obligation.overdue", "health", {"action": "health"}, ring_at))
    fourth = overdue_actions((row,), done, SETTINGS, clock)

    # Assert
    assert [(action.kind, action.attempt) for action in first] == [("rering", 1)]
    assert [(action.kind, action.attempt) for action in second] == [("rering", 2)]
    assert [(action.kind, action.attempt) for action in third] == [("health", 2)]
    assert [(action.kind, action.attempt) for action in fourth] == [("escalation", 2)]


def test_should_settle_an_item_when_the_turn_record_names_the_owner_in_agent_id():
    # Arrange
    item = _item(DEV, NOW)
    records = {
        "agents/lab-1-dev/inbox.jsonl": [
            item,
            _ack(DEV, item.id, NOW + timedelta(minutes=1)),
        ],
        "agents/lab-1-dev/turns.jsonl": [_turn("lab-1-dev", NOW + timedelta(minutes=2), "none")],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW + timedelta(minutes=3))

    # Assert
    assert rows == ()


def test_should_settle_an_item_when_the_ack_and_the_outcome_share_a_time():
    # Arrange
    at = NOW + timedelta(minutes=1)
    item = _item(DEV, NOW)
    records = {
        "agents/lab-1-dev/inbox.jsonl": [item, _ack(DEV, item.id, at)],
        "requests.jsonl": [_outcome(DEV, at)],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW + timedelta(minutes=3))

    # Assert
    assert rows == ()


def test_should_open_no_validating_row_when_the_run_names_no_lab(caplog):
    # Arrange
    records = {
        f"runs/{STORY}/state.jsonl": [
            _move(
                STORY,
                "validating",
                NOW - timedelta(minutes=10),
                "01a24930-0000-7000-8000-000000000021",
                SHA,
                None,
            )
        ],
        f"runs/{STORY}/holdouts.jsonl": [_holdout(STORY, SHA, NOW - timedelta(minutes=5))],
    }
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)

    # Act
    rows = open_obligations(records, sessions, SETTINGS, NOW)

    # Assert
    assert [row for row in rows if ":validating:" in row.key] == []
    assert "names no Lab" in caplog.text


def test_should_open_no_building_row_when_the_story_moved_past_building():
    # Arrange
    push = _push(STORY, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000022")
    records = {
        f"runs/{STORY}/state.jsonl": [
            _claimed(),
            _move(STORY, "building", NOW - timedelta(minutes=20), "01a24930-0000-7000-8000-000000000023"),
            _move(STORY, "merged", NOW - timedelta(minutes=1), "01a24930-0000-7000-8000-000000000024"),
        ],
        "pushes.jsonl": [push],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert [row for row in rows if ":building:" in row.key] == []


def test_should_open_no_building_row_when_the_state_log_is_missing(caplog):
    # Arrange
    push = _push(STORY, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000025")
    records = {"pushes.jsonl": [push]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert rows == ()
    assert "no state log" in caplog.text


def test_should_open_no_building_row_when_the_state_log_holds_a_result_but_no_move(caplog):
    # Arrange
    push = _push(STORY, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000027")
    records = {
        f"runs/{STORY}/state.jsonl": [_result(STORY, SHA, NOW - timedelta(minutes=1))],
        "pushes.jsonl": [push],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert rows == ()
    assert "holds no move" in caplog.text


def test_should_open_no_building_row_when_a_shared_agent_pushes():
    # Arrange
    push = _push(None, SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000026")
    records = {
        f"runs/{STORY}/state.jsonl": [_claimed()],
        "pushes.jsonl": [push],
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert [row for row in rows if ":building:" in row.key] == []


def test_should_carry_the_settling_records_of_each_row_kind():
    # Arrange
    records = {
        "agents/lab-1-dev/inbox.jsonl": [_item(DEV, NOW)],
        "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
        "runs/1-2/state.jsonl": [
            _move("1-2", "claimed", NOW - timedelta(minutes=30), "01a24930-0000-7000-8000-000000000031")
        ],
        "runs/1-3/state.jsonl": [
            _move(
                "1-3", "validating", NOW - timedelta(minutes=10), "01a24930-0000-7000-8000-000000000032", SHA
            )
        ],
        "runs/1-3/holdouts.jsonl": [_holdout("1-3", SHA, NOW - timedelta(minutes=5))],
        "runs/1-4/state.jsonl": [
            _move(
                "1-4", "reviewing", NOW - timedelta(minutes=10), "01a24930-0000-7000-8000-000000000033", SHA
            )
        ],
        "runs/1-5/state.jsonl": [
            _move("1-5", "grading", NOW - timedelta(minutes=10), "01a24930-0000-7000-8000-000000000034")
        ],
        "runs/1-6/state.jsonl": [
            _move("1-6", "parked", NOW - timedelta(minutes=10), "01a24930-0000-7000-8000-000000000035")
        ],
        "pushes.jsonl": [
            _push("1-2", SHA, NOW - timedelta(minutes=2), "01a24930-0000-7000-8000-000000000036")
        ],
    }
    sessions = (
        make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),
        _dev_session(),
    )

    # Act
    rows = open_obligations(records, sessions, SETTINGS, NOW, plan_present=False)

    # Assert
    by_state = {
        "item"
        if row.key.startswith("item:")
        else "plan"
        if row.key.startswith("plan:")
        else row.key.split(":")[2]: row.settled_by
        for row in rows
    }
    assert by_state == dict(SETTLED_BY)


def test_should_open_a_row_for_a_runner_help_escalation_notice():
    # Arrange
    notice = Record.create(
        "runner",
        "inbox.item",
        "runner:help-escalation:rec-1",
        {"to": "delivery-manager", "item": "notice", "ref": "rec-1", "summary": "A Help Request ran out"},
        NOW,
    )
    records = {"agents/delivery-manager/inbox.jsonl": [notice]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    [row] = rows
    assert (row.key, row.owner) == (f"item:{notice.id}", "delivery-manager")


@pytest.mark.parametrize(("closed", "owners"), [((), [DEV]), (("lab-1",), []), (("lab-2",), [DEV])])
def test_should_open_an_item_row_only_when_the_lab_of_the_agent_is_not_closed(closed, owners):
    # Arrange
    records = {
        "agents/lab-1-dev/inbox.jsonl": [_item(DEV, NOW)],
        "labs.jsonl": [
            _record("runner", "lab.destroyed", f"destroyed:{lab}", {"lab_id": lab}, NOW) for lab in closed
        ],
    }

    # Act
    rows = open_obligations(records, (_dev_session(),), SETTINGS, NOW)

    # Assert
    assert [row.owner for row in rows] == owners


def test_should_open_no_item_row_when_the_lab_agent_has_no_session():
    # Arrange
    records = {"agents/lab-1-dev/inbox.jsonl": [_item(DEV, NOW - timedelta(hours=2))]}

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    assert rows == ()


def test_should_count_the_item_deadline_from_the_session_start_when_the_lab_agent_started_later():
    # Arrange: the item waited two hours between two sessions, and the new session is five minutes old.
    arrived, started = NOW - timedelta(hours=2), NOW - timedelta(minutes=5)
    records = {"agents/lab-1-dev/inbox.jsonl": [_item(DEV, arrived)]}
    clock = FakeClock(NOW, {arrived: timedelta(hours=2), started: timedelta(minutes=5)})

    # Act
    rows = open_obligations(records, (_dev_session(started_at=started),), SETTINGS, NOW)
    actions = overdue_actions(rows, {}, SETTINGS, clock)

    # Assert
    [row] = rows
    assert (row.opened_at, row.deadline) == (arrived, started + timedelta(minutes=10))
    assert actions == ()


def test_should_ring_the_item_when_the_new_session_passed_its_own_deadline():
    # Arrange
    arrived, started = NOW - timedelta(hours=2), NOW - timedelta(minutes=11)
    records = {"agents/lab-1-dev/inbox.jsonl": [_item(DEV, arrived)]}
    clock = FakeClock(NOW, {arrived: timedelta(hours=2), started: timedelta(minutes=11)})

    # Act
    rows = open_obligations(records, (_dev_session(started_at=started),), SETTINGS, NOW)
    actions = overdue_actions(rows, {}, SETTINGS, clock)

    # Assert
    assert [(action.kind, action.attempt) for action in actions] == [("rering", 1)]


@pytest.mark.parametrize(("noticed_for", "opens"), [("sid-old", False), ("sid-dev", True)])
def test_should_open_a_stop_notice_row_only_for_the_session_it_names(noticed_for, opens):
    # Arrange
    notice = _record(
        "runner",
        "inbox.item",
        "runner:notice:story-end",
        {"to": DEV, "item": "notice", "ref": "lab:lab-1", "summary": "Save", "session_id": noticed_for},
        NOW,
    )

    # Act
    rows = open_obligations({"agents/lab-1-dev/inbox.jsonl": [notice]}, (_dev_session(),), SETTINGS, NOW)

    # Assert
    assert bool(rows) is opens


def test_should_keep_the_deadline_of_the_new_session_when_an_earlier_turn_ended_unsettled():
    # Arrange
    arrived, started = NOW - timedelta(hours=2), NOW - timedelta(minutes=5)
    records = {
        "agents/lab-1-dev/inbox.jsonl": [_item(DEV, arrived)],
        "agents/lab-1-dev/turns.jsonl": [_turn(DEV, NOW - timedelta(hours=1))],
    }

    # Act
    [row] = open_obligations(records, (_dev_session(started_at=started),), SETTINGS, NOW)

    # Assert
    assert row.deadline == started + timedelta(minutes=10)


def _late_item(awake: timedelta):
    """One item row past both rings and the health problem, `awake` after it opened."""
    opened_at = NOW - awake
    deadline = opened_at + timedelta(minutes=SETTINGS.item_outcome_wait_min)
    row = replace(_obligation(opened_at, deadline), owner="po")
    clock = FakeClock(NOW, {opened_at: awake, deadline: NOW - deadline})
    done = {
        row.key: [
            _record("runner", "obligation.overdue", f"{action}:{number}", {"action": action}, opened_at)
            for number, action in enumerate(("rering", "rering", "health"))
        ]
    }
    return row, done, clock


@pytest.mark.parametrize(
    ("awake", "catching_up", "expected"),
    [
        (timedelta(hours=1), frozenset({"po"}), []),
        (timedelta(hours=1), frozenset(), ["escalation"]),
        (timedelta(hours=1), frozenset({"architect"}), ["escalation"]),
        (timedelta(hours=3), frozenset({"po"}), ["escalation"]),
    ],
    ids=["owner-at-work", "nobody-at-work", "another-owner-at-work", "past-the-limit"],
)
def test_should_hold_the_question_about_an_item_only_while_its_owner_catches_up(awake, catching_up, expected):
    # Arrange
    row, done, clock = _late_item(awake)

    # Act
    actions = overdue_actions((row,), done, SETTINGS, clock, catching_up=catching_up)

    # Assert
    assert [action.kind for action in actions] == expected


def test_should_ask_about_a_run_row_when_its_owner_is_at_work():
    # Arrange
    row, done, clock = _late_item(timedelta(hours=1))
    run_row = replace(row, key="run:1-2:building:x")
    run_done = {run_row.key: done[row.key]}

    # Act
    actions = overdue_actions((run_row,), run_done, SETTINGS, clock, catching_up=frozenset({"po"}))

    # Assert
    assert [action.kind for action in actions] == ["escalation"]


@pytest.mark.parametrize(
    ("status", "idle_for", "expected"),
    [
        (SessionStatus.BUSY, timedelta(hours=5), frozenset({"po"})),
        (SessionStatus.IDLE, timedelta(minutes=1), frozenset({"po"})),
        (SessionStatus.IDLE, timedelta(hours=5), frozenset()),
    ],
    ids=["busy", "just-idle", "idle-for-long"],
)
def test_should_name_the_owners_who_still_read_their_inbox(status, idle_for, expected):
    # Arrange
    stopped_at = NOW - idle_for
    session = make_session("po", Role.PO, "sid-po", 7, status=status, last_stop_at=stopped_at)
    clock = FakeClock(NOW, {stopped_at: idle_for})

    # Act
    owners = owners_catching_up({}, (session,), SETTINGS, clock)

    # Assert
    assert owners == expected


def test_should_not_name_a_busy_owner_whose_launch_has_an_end_record():
    # Arrange
    session = make_session("po", Role.PO, "sid-po", 7, status=SessionStatus.BUSY)
    end = _record("runner", "session.ended", session_end_request_id(session), {"agent_id": "po"}, NOW)
    logs = {"sessions.jsonl": [end]}

    # Act
    owners = owners_catching_up(logs, (session,), SETTINGS, FakeClock(NOW))

    # Assert
    assert owners == frozenset()


def _asked_and_ended(*ends: tuple[str, datetime], request_id: str = "dm:escalation:1") -> list[Record]:
    """One question about the parked Story, and the records that end it."""
    question = _record(
        "delivery-manager",
        "escalation.opened",
        request_id,
        {
            "issue": 7,
            "escalation_kind": "decision",
            "question": "Go on?",
            "context": "context",
            "options": ["yes", "no"],
            "recommendation": "yes",
            "default": "wait",
            "default_safe": False,
            "deadline": (NOW + timedelta(hours=1)).isoformat(),
            "story_id": STORY,
        },
        NOW - timedelta(hours=2),
    )
    return [
        question,
        *(
            _record("delivery-manager", kind, f"end:{number}", {"escalation_id": question.id}, at)
            for number, (kind, at) in enumerate(ends)
        ),
    ]


PARKED_AT = NOW - timedelta(hours=3)
ANSWERED_AT = NOW - timedelta(minutes=5)


@pytest.mark.parametrize(
    ("ends", "request_id", "starts"),
    [
        ([("escalation.answered", ANSWERED_AT)], "dm:escalation:1", ANSWERED_AT),
        (
            [("escalation.answered", ANSWERED_AT), ("escalation.closed", NOW - timedelta(minutes=1))],
            "dm:escalation:1",
            ANSWERED_AT,
        ),
        ([("escalation.closed", ANSWERED_AT)], f"{OWNER_ESCALATION_KEY}delivery-manager", PARKED_AT),
    ],
    ids=["answered", "first-end-counts", "own-question-of-the-sweep"],
)
def test_should_start_the_clock_of_a_parked_story_at_the_answer_when_the_user_held_a_question(
    ends, request_id, starts
):
    # Arrange
    records = {
        f"runs/{STORY}/state.jsonl": [
            _move(STORY, "parked", PARKED_AT, "01a24930-0000-7000-8000-000000000014")
        ],
        "escalations.jsonl": _asked_and_ended(*ends, request_id=request_id),
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW)

    # Assert
    [row] = [row for row in rows if ":parked:" in row.key]
    assert row.deadline == starts + timedelta(minutes=SETTINGS.parked_wait_min)


@pytest.mark.parametrize(
    ("state", "planned", "open_rows"),
    [
        ("parked", frozenset({"9-9"}), 0),
        ("parked", frozenset({STORY}), 1),
        ("parked", None, 1),
        ("claimed", frozenset({"9-9"}), 1),
    ],
)
def test_should_drop_only_the_row_of_a_parked_story_when_the_plan_does_not_hold_it(state, planned, open_rows):
    # Arrange
    records = {
        f"runs/{STORY}/state.jsonl": [_move(STORY, state, PARKED_AT, "01a24930-0000-7000-8000-000000000014")]
    }

    # Act
    rows = open_obligations(records, (), SETTINGS, NOW, planned=planned)

    # Assert
    assert len([row for row in rows if f":{state}:" in row.key]) == open_rows
