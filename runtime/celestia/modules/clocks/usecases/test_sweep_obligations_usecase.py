"""Story 9.20: the obligation sweep (AD-26, FR-17, FR-27)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from fnmatch import fnmatch
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.clocks.models.requests.sweep_obligations_request import (
    SweepObligationsRequest,
)
from celestia.modules.clocks.usecases.sweep_obligations_usecase import SweepObligationsUseCase
from celestia.modules.help.usecases.fakes import escalation_body, machine_words
from celestia.modules.help.usecases.fakes import repository as record_repository
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.obligation import OBLIGATION_RECORD
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.health_digest import OBLIGATION_KEY, request_key
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 12, 6, 2, 51, tzinfo=UTC)
STORY = "todo-cli.1"
STORY_TITLE = "Add a task to the list"
LAB = "lab-1"
DEV = "lab-1-dev"
VALIDATOR = "lab-1-validator"
SHA = "d049ace9091d7145527d80fae22c4fb1d1abad43"
VALIDATING_ID = "01a24939-546a-76a7-8299-9057865b81a1"
VALIDATING_KEY = f"run:{STORY}:validating:{VALIDATING_ID}"
PLAN_INDEX = ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
PLAN_KEY = "plan:acme-shop"


class FakeClock:
    """A clock the test moves: `awake` is the awake time since any moment not named."""

    def __init__(self, now: datetime, awake_by_moment=None) -> None:
        self.wall = now
        self.awake_by_moment = dict(awake_by_moment or {})

    def now(self) -> datetime:
        return self.wall

    def monotonic(self) -> float:
        return 0.0

    def awake_since(self, moment: datetime) -> AwakeDuration:
        return AwakeDuration(self.awake_by_moment.get(moment, timedelta(0)).total_seconds())

    def advance(self, seconds: int) -> None:
        self.wall += timedelta(seconds=seconds)
        self.awake_by_moment[self.wall - timedelta(seconds=seconds)] = timedelta(seconds=seconds)


class StrictClock(FakeClock):
    """A clock that subtracts an unmapped moment, as `SystemClockApi` does, so a naive time raises."""

    def awake_since(self, moment: datetime) -> AwakeDuration:
        if moment in self.awake_by_moment:
            return AwakeDuration(self.awake_by_moment[moment].total_seconds())
        return AwakeDuration.between(moment, self.wall, ())


class FakeRecords:
    """The record store with the real request-id contract and fnmatch over the live logs."""

    def __init__(self, seeded=None, append_errors=None) -> None:
        self.paths = {path: list(records) for path, records in (seeded or {}).items()}
        self.append_errors = dict(append_errors or {})
        self.appended: list[tuple[str, Record]] = []
        self.append_calls: dict[str, int] = {}
        self._first: dict[tuple[str, str], Record] = {}

    def append(self, path, record):
        self.append_calls[path] = self.append_calls.get(path, 0) + 1
        if path in self.append_errors:
            raise self.append_errors[path]
        first = self._first.get((path, record.request_id))
        if first is not None:
            if first.same_content(record):
                return first
            raise FactoryError(ErrorCode.REQUEST_ID_REUSED, f"{path}: request id reused")
        self._first[(path, record.request_id)] = record
        self.paths.setdefault(path, []).append(record)
        self.appended.append((path, record))
        return record

    def seed(self, path, record):
        """Put a record in the store without counting an append, as a cut write leaves it."""
        self._first[(path, record.request_id)] = record
        self.paths.setdefault(path, []).append(record)

    def records(self, path):
        return list(self.paths.get(path, ()))

    def tail(self, path, count):
        return self.records(path)[-count:]

    def log_paths(self, pattern):
        return tuple(path for path in self.paths if fnmatch(path, pattern))

    def find_by_request_id(self, path, request_id):
        return self._first.get((path, request_id))


class OverlappingRecords(FakeRecords):
    """A store two sweeps share when both read the ledger before either writes, and it folds no repeat.

    Two loops that start in the same tick read one `obligations.jsonl` view, so both compute the same
    action; `find_by_request_id` still sees every write, and only the sweep's own guards stop a second
    one. `append` folds no repeat, so a removed guard leaves two records.
    """

    def __init__(self, seeded=None) -> None:
        super().__init__(seeded)
        self.held: tuple[str, list[Record]] | None = None

    def hold(self, path: str) -> None:
        """Serve the records read now to every later `records` call for `path`, as two loops share one read."""
        self.held = (path, list(self.paths.get(path, ())))

    def records(self, path):
        if self.held is not None and self.held[0] == path:
            return list(self.held[1])
        return super().records(path)

    def append(self, path, record):
        self.append_calls[path] = self.append_calls.get(path, 0) + 1
        if path in self.append_errors:
            raise self.append_errors[path]
        self._first[(path, record.request_id)] = record
        self.paths.setdefault(path, []).append(record)
        self.appended.append((path, record))
        return record


class FakeHealth:
    def __init__(self, problems=()) -> None:
        self.open = {problem.key: problem for problem in problems}

    def problems(self):
        return list(self.open.values())

    def add(self, key, message, now):
        self.open[key] = HealthProblem(key, message, now)

    def remove(self, key):
        self.open.pop(key, None)


class FakeBus:
    def __init__(self) -> None:
        self.commands = []
        self.failures: list[Exception] = []

    def execute(self, command):
        self.commands.append(command)
        if self.failures:
            raise self.failures.pop(0)


class FakeConfig:
    def __init__(self, settings: TimeoutSettings | None = None) -> None:
        self.settings = settings or TimeoutSettings()

    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(timeouts=self.settings))


class FakeRegistry:
    def __init__(self, sessions=()) -> None:
        self.registered = list(sessions)
        self.calls = 0

    def sessions(self):
        self.calls += 1
        return self.registered


class FakeGit:
    """`ls_tree` as the sweep reads the plan presence: a staging tree, or a read fault."""

    def __init__(self, tree=(PLAN_INDEX,), error: Exception | None = None) -> None:
        self.tree = tuple(tree)
        self.error = error

    def ls_tree(self, path, ref):
        if self.error is not None:
            raise self.error
        return self.tree


def _record_id(prefix: str, number: int) -> str:
    return f"01a24930-{prefix}-7000-8000-{number:012d}"


def _move(to: str, at: datetime, record_id: str, sha: str | None = None, story: str = STORY) -> Record:
    fields: dict[str, object] = {"story_id": story, "to": to, "lab_id": LAB}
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


def _push(story: str, sha: str, at: datetime, record_id: str) -> Record:
    return Record(
        id=record_id,
        time=at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        agent=DEV,
        kind="branch.pushed",
        request_id=f"push:{record_id}",
        fields={"branch": f"story/{story}-x", "sha": sha, "story_id": story},
    )


def _heldout(at: datetime, story: str = STORY) -> Record:
    return Record.create(
        VALIDATOR,
        "holdout.result",
        f"holdout:{at.isoformat()}",
        {"story_id": story, "target": "story", "scenario_id": "HS-1", "sha": SHA, "result": "pass"},
        at,
    )


def _r10_seed() -> dict[str, list[Record]]:
    """The R10 evidence: the validation pass, the Validator's message, and the DM's answer.

    Source: `tests/uat/run/2026-12-06-03/evidence/final/runs/todo-cli.1.state.jsonl` lines 1-4. The
    holdout pass at `02:40:45` is `tests/uat/run/2026-12-06-03/log.md:28`.
    """
    return {
        f"runs/{STORY}/state.jsonl": [
            _move("claimed", datetime(2026, 12, 6, 2, 31, 1, 593000, tzinfo=UTC), _record_id("c0d9", 1)),
            _move("building", datetime(2026, 12, 6, 2, 35, 37, 745000, tzinfo=UTC), _record_id("34f7", 2)),
            Record.create(
                "runner",
                "run.build-result",
                "runner:build:todo-cli.1:d049ace9091d:0",
                {"story_id": STORY, "status": "in-review", "head": SHA},
                datetime(2026, 12, 6, 2, 40, 10, 196000, tzinfo=UTC),
            ),
            _move("validating", datetime(2026, 12, 6, 2, 40, 23, 658000, tzinfo=UTC), VALIDATING_ID, SHA),
        ],
        f"runs/{STORY}/holdouts.jsonl": [_heldout(datetime(2026, 12, 6, 2, 40, 45, tzinfo=UTC))],
        f"agents/{'delivery-manager'}/inbox.jsonl": [
            Record.create(
                "runner",
                "inbox.item",
                "validator:message:todo-cli.1",
                {"to": "delivery-manager", "item": "message", "ref": VALIDATING_ID, "summary": "passes"},
                datetime(2026, 12, 6, 2, 40, 30, tzinfo=UTC),
            ),
            Record.create(
                "delivery-manager",
                "inbox.acked",
                "dm:ack:validator-message",
                {"items": []},
                datetime(2026, 12, 6, 2, 41, 0, tzinfo=UTC),
            ),
        ],
        "channels/dm-user.jsonl": [
            Record.create(
                "delivery-manager",
                "channel.message",
                "dm:message:waiting",
                {"channel": "dm-user", "from": "delivery-manager", "text": "I am waiting on the verdict"},
                datetime(2026, 12, 6, 2, 41, 2, tzinfo=UTC),
            )
        ],
    }


def _r10_ack_seed() -> dict[str, list[Record]]:
    """The same seed, with the DM message's ack naming the item id it must settle."""
    seeded = _r10_seed()
    path = "agents/delivery-manager/inbox.jsonl"
    item, ack = seeded[path]
    seeded[path] = [
        item,
        Record.create(
            "delivery-manager",
            "inbox.acked",
            "dm:ack:validator-message",
            {"items": [item.id]},
            datetime(2026, 12, 6, 2, 41, 0, tzinfo=UTC),
        ),
    ]
    assert ack.kind == "inbox.acked"
    return seeded


def _validating_logs(deadline_minutes_ago: int = 1) -> dict[str, list[Record]]:
    """A validating row whose last holdout result is old enough for the DM's deadline to have passed."""
    result_at = NOW - timedelta(minutes=deadline_minutes_ago + 10)
    return {
        f"runs/{STORY}/state.jsonl": [
            _move("building", NOW - timedelta(minutes=60), _record_id("34f7", 2)),
            _move("validating", NOW - timedelta(minutes=30), VALIDATING_ID, SHA),
        ],
        f"runs/{STORY}/holdouts.jsonl": [_heldout(result_at)],
    }


class FakePlan:
    """The plan with one Story title; every other Story is not in it, as the real read refuses it.

    `ids` holds the Story ids that `stories()` lists; an empty tuple drops no row of the sweep.
    """

    def __init__(self, ids: tuple[str, ...] = ()) -> None:
        self.ids = ids
        self.failure: Exception | None = None

    def stories(self):
        if self.failure is not None:
            raise self.failure
        return tuple(SimpleNamespace(id=story_id) for story_id in self.ids)

    def story(self, story_id):
        if story_id != STORY:
            raise FactoryError(ErrorCode.UNKNOWN_STORY, f"{story_id}: no such Story")
        return SimpleNamespace(title=STORY_TITLE)


class FakeCloseEscalation:
    """The runner's close of its own question: every call, and the fault the next one raises."""

    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure
        self.closed: list[tuple[str, str, str]] = []

    def close_resolved(self, opened_request_id, request_id, outcome):
        if self.failure is not None:
            raise self.failure
        self.closed.append((opened_request_id, request_id, outcome))


def _target(
    records, clock, sessions=(), health=None, bus=None, git=None, settings=None, close=None, plan=None
):
    return SweepObligationsUseCase(
        records,
        FakeRegistry(sessions),
        health or FakeHealth(),
        FakeConfig(settings),
        bus or FakeBus(),
        clock,
        git or FakeGit(),
        Path("/gate"),
        "acme-shop",
        plan or FakePlan(),
        close or FakeCloseEscalation(),
    )


def _overdue_records(records) -> list[Record]:
    return [record for path, record in records.appended if path == "obligations.jsonl"]


def _inbox(records, agent_id: str) -> list[Record]:
    return [record for path, record in records.appended if path == inbox_log(agent_id)]


def test_should_ring_the_dm_when_todo_cli_1_passed_at_d049ace_and_the_dm_recorded_no_outcome():
    # Arrange
    records = FakeRecords(_r10_ack_seed())
    clock = FakeClock(
        NOW,
        {
            datetime(2026, 12, 6, 2, 40, 23, 658000, tzinfo=UTC): timedelta(minutes=10, seconds=36),
        },
    )
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    answer = target.execute(SweepObligationsRequest())

    # Assert
    [overdue] = _overdue_records(records)
    assert overdue.fields["obligation"] == VALIDATING_KEY
    assert overdue.fields["owner"] == "delivery-manager"
    assert overdue.fields["action"] == "rering"
    assert overdue.fields["attempt"] == 1
    assert overdue.fields["deadline"] == "2026-12-06T02:50:45Z"
    [item] = _inbox(records, "delivery-manager")
    assert (item.fields["to"], item.fields["item"]) == ("delivery-manager", "notice")
    assert answer.to_data() == {"woken": ["delivery-manager"]}


def test_should_write_an_overdue_record_and_a_ring_item_for_each_rering():
    # Arrange
    state = _validating_logs()
    records = FakeRecords(state)
    opened = state[f"runs/{STORY}/state.jsonl"][1].time
    opened_at = datetime.fromisoformat(opened)
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30)})
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())

    # Assert
    assert [(record.fields["action"], record.fields["attempt"]) for record in _overdue_records(records)] == [
        ("rering", 1),
        ("rering", 2),
    ]
    assert [item.request_id for item in _inbox(records, "delivery-manager")] == [
        f"{OBLIGATION_KEY}{VALIDATING_KEY}:1",
        f"{OBLIGATION_KEY}{VALIDATING_KEY}:2",
    ]


def test_should_open_a_rescue_escalation_as_the_runner():
    # Arrange
    state = _validating_logs(deadline_minutes_ago=80)
    opened_at = NOW - timedelta(minutes=30)
    deadline = NOW - timedelta(minutes=80)
    done = [
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            f"{OBLIGATION_KEY}{VALIDATING_KEY}:{attempt}",
            {
                "obligation": VALIDATING_KEY,
                "owner": "delivery-manager",
                "opened_by": VALIDATING_ID,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "rering",
                "attempt": attempt,
                "story_id": STORY,
            },
            NOW - timedelta(minutes=3 - attempt),
        )
        for attempt in (1, 2)
    ]
    done.append(
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            f"{OBLIGATION_KEY}{VALIDATING_KEY}:health",
            {
                "obligation": VALIDATING_KEY,
                "owner": "delivery-manager",
                "opened_by": VALIDATING_ID,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "health",
                "attempt": 2,
                "story_id": STORY,
            },
            NOW - timedelta(minutes=1),
        )
    )
    records = FakeRecords(
        {
            **state,
            "obligations.jsonl": done,
        }
    )
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30), deadline: timedelta(minutes=80)})
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = bus.commands
    assert command.agent_id == "runner"
    assert command.role is Role.OPERATIONS_DIRECTOR
    assert command.escalation_kind == EscalationKind.RESCUE
    assert command.request_id.startswith("runner:obligation:owner:delivery-manager:")
    assert command.story_id == STORY
    assert [record.fields["action"] for record in _overdue_records(records)] == ["escalation"]


def test_should_write_nothing_twice_when_the_loop_replays():
    # Arrange
    state = _validating_logs()
    records = FakeRecords(state)
    opened_at = datetime.fromisoformat(state[f"runs/{STORY}/state.jsonl"][1].time)
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30)})
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)
    item = Record.create(
        "runner",
        "inbox.item",
        request_key(VALIDATING_KEY, "1"),
        {
            "to": "delivery-manager",
            "item": "notice",
            "ref": VALIDATING_ID,
            "summary": "Overdue",
        },
        NOW - timedelta(minutes=1),
    )
    records.seed(inbox_log("delivery-manager"), item)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert [record.fields["action"] for record in _overdue_records(records)] == ["rering"]
    assert records.append_calls.get(inbox_log("delivery-manager"), 0) == 0
    assert records.append_calls.get("obligations.jsonl", 0) == 1
    assert [command.agent_id for command in bus.commands] == ["delivery-manager"]


def test_should_write_one_overdue_record_when_two_loops_read_the_same_ledger():
    # Arrange
    state = _validating_logs()
    records = OverlappingRecords(state)
    opened_at = datetime.fromisoformat(state[f"runs/{STORY}/state.jsonl"][1].time)
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30)})
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)
    target = _target(records, clock, sessions=sessions)
    records.hold("obligations.jsonl")

    # Act
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())

    # Assert
    assert records.append_calls.get(inbox_log("delivery-manager"), 0) == 1
    assert records.append_calls.get("obligations.jsonl", 0) == 1


def test_should_go_on_with_other_rows_when_one_ring_fails():
    # Arrange
    dev_item = Record.create(
        "runner",
        "inbox.item",
        "item:dev",
        {"to": DEV, "item": "message", "ref": "r", "summary": "do"},
        NOW - timedelta(minutes=20),
    )
    other_item = Record.create(
        "runner",
        "inbox.item",
        "item:other",
        {"to": "lab-2-dev", "item": "message", "ref": "r", "summary": "do"},
        NOW - timedelta(minutes=20),
    )
    records = FakeRecords(
        {
            inbox_log(DEV): [dev_item],
            inbox_log("lab-2-dev"): [other_item],
        },
        append_errors={inbox_log(DEV): OSError("the disk is full")},
    )
    clock = FakeClock(NOW, {NOW - timedelta(minutes=20): timedelta(minutes=20)})
    sessions = (
        make_session(DEV, Role.DEV, "sid-1", 1, status=SessionStatus.IDLE),
        make_session("lab-2-dev", Role.DEV, "sid-2", 2, status=SessionStatus.IDLE),
    )
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert [record.fields["obligation"] for record in _overdue_records(records)] == [f"item:{other_item.id}"]
    assert [item.request_id for item in _inbox(records, "lab-2-dev")] == [
        f"{OBLIGATION_KEY}item:{other_item.id}:1"
    ]


def test_should_write_no_ring_after_a_late_outcome():
    # Arrange
    state = _validating_logs()
    ring = Record.create(
        "runner",
        OBLIGATION_RECORD,
        request_key(VALIDATING_KEY, "1"),
        {
            "obligation": VALIDATING_KEY,
            "owner": "delivery-manager",
            "opened_by": VALIDATING_ID,
            "deadline": (NOW - timedelta(minutes=10)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "rering",
            "attempt": 1,
            "story_id": STORY,
        },
        NOW - timedelta(minutes=5),
    )
    state["obligations.jsonl"] = [ring]
    state[f"runs/{STORY}/state.jsonl"].append(
        _move("reviewing", NOW - timedelta(minutes=2), _record_id("49bd", 9), SHA)
    )
    records = FakeRecords(state)
    clock = FakeClock(NOW, {NOW - timedelta(minutes=2): timedelta(minutes=2)})
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())
    target.execute(SweepObligationsRequest())

    # Assert
    assert [
        record
        for record in records.records("obligations.jsonl")
        if VALIDATING_KEY == record.fields["obligation"]
    ] == [ring]
    assert [
        record.fields["action"]
        for record in records.records("obligations.jsonl")
        if VALIDATING_KEY == record.fields["obligation"]
    ] == ["rering"]


def test_should_ring_the_dm_when_a_claimed_row_passes_claim_wait_min():
    # Arrange: J2's shape: a claim with no building move for 11 awake minutes, past the 10-minute wait.
    claim_at = NOW - timedelta(minutes=11)
    records = FakeRecords({f"runs/{STORY}/state.jsonl": [_move("claimed", claim_at, _record_id("c0d9", 1))]})
    clock = FakeClock(NOW, {claim_at: timedelta(minutes=11)})
    target = _target(records, clock)

    # Act
    answer = target.execute(SweepObligationsRequest())

    # Assert
    [overdue] = [record for record in _overdue_records(records) if ":claimed:" in record.fields["obligation"]]
    assert (overdue.fields["owner"], overdue.fields["action"], overdue.fields["attempt"]) == (
        "delivery-manager",
        "rering",
        1,
    )
    assert overdue.fields["deadline"] == "2026-12-06T02:50:00Z"
    [item] = _inbox(records, "delivery-manager")
    assert (item.fields["to"], item.fields["item"]) == ("delivery-manager", "notice")
    assert answer.to_data() == {"woken": ["delivery-manager"]}


def _po_session(at: datetime, session_id: str = "sid-po") -> Record:
    return Record.create(
        "po", "session.started", f"po:session:{at.isoformat()}", {"session_id": session_id}, at
    )


def _split_decision(at: datetime) -> Record:
    """A Plan approval record, as the PO's skill writes it after the User splits a unit."""
    return Record.create(
        "po", "decision.recorded", f"decision:split:{at.isoformat()}", {"subject": "split"}, at
    )


def test_should_settle_the_plan_row_when_the_sweep_reads_a_split_decision():
    # Arrange: no acked item waits, so only the loader's always-read decides whether the split is seen.
    records = FakeRecords(
        {
            "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
            "decisions.jsonl": [_split_decision(NOW - timedelta(minutes=5))],
        }
    )
    clock = FakeClock(NOW, {NOW - timedelta(minutes=20): timedelta(minutes=20)})
    target = _target(records, clock, git=FakeGit(tree=()))

    # Act
    answer = target.execute(SweepObligationsRequest())

    # Assert
    assert [record for record in _overdue_records(records) if record.fields["obligation"] == PLAN_KEY] == []
    assert _inbox(records, "po") == []
    assert answer.to_data() == {"woken": []}


def test_should_open_the_plan_row_when_the_staging_tree_holds_no_plan():
    # Arrange: no `factory-plan.yaml` at staging's head, no `plan/` push, and a PO session 20 min old.
    records = FakeRecords(
        {
            "agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))],
            f"runs/{STORY}/state.jsonl": [],
        }
    )
    clock = FakeClock(NOW, {NOW - timedelta(minutes=20): timedelta(minutes=20)})
    target = _target(records, clock, git=FakeGit(tree=()))

    # Act
    answer = target.execute(SweepObligationsRequest())

    # Assert
    [overdue] = [record for record in _overdue_records(records) if record.fields["obligation"] == PLAN_KEY]
    assert (overdue.fields["owner"], overdue.fields["action"]) == ("po", "rering")
    [item] = _inbox(records, "po")
    assert item.fields["item"] == "notice"
    assert answer.to_data() == {"woken": ["po"]}


def test_should_count_the_plan_as_present_when_the_tree_holds_the_file():
    # Arrange: the staging tree holds the plan, so no `plan:` row opens.
    records = FakeRecords({"agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))]})
    clock = FakeClock(NOW, {NOW - timedelta(minutes=20): timedelta(minutes=20)})
    target = _target(records, clock, git=FakeGit(tree=(PLAN_INDEX,)))

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert [record for record in _overdue_records(records) if record.fields["obligation"] == PLAN_KEY] == []
    assert _inbox(records, "po") == []


def test_should_count_the_plan_as_present_when_the_git_read_fails():
    # Arrange: `file_at` cannot tell a fault from absence, so `ls_tree` raises and the PO is not rung.
    records = FakeRecords({"agents/po/sessions.jsonl": [_po_session(NOW - timedelta(minutes=20))]})
    clock = FakeClock(NOW, {NOW - timedelta(minutes=20): timedelta(minutes=20)})
    fault = FactoryError(ErrorCode.UNKNOWN, "git ls-tree failed")
    target = _target(records, clock, git=FakeGit(error=fault))

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert [record for record in _overdue_records(records) if record.fields["obligation"] == PLAN_KEY] == []
    assert _inbox(records, "po") == []


def test_should_ring_the_po_when_the_po_restarted_after_the_plan_deadline():
    # Arrange: the row opens at the oldest start, so a later resume does not move its deadline.
    oldest = NOW - timedelta(minutes=40)
    records = FakeRecords(
        {
            "agents/po/sessions.jsonl": [
                _po_session(oldest),
                _po_session(NOW - timedelta(minutes=5)),
            ]
        }
    )
    clock = FakeClock(NOW, {oldest: timedelta(minutes=40)})
    target = _target(records, clock, git=FakeGit(tree=()))

    # Act
    answer = target.execute(SweepObligationsRequest())

    # Assert
    [overdue] = [record for record in _overdue_records(records) if record.fields["obligation"] == PLAN_KEY]
    assert (overdue.fields["owner"], overdue.fields["action"]) == ("po", "rering")
    assert answer.to_data() == {"woken": ["po"]}


def test_should_name_the_plan_pr_when_the_plan_row_reaches_its_health_record():
    # Arrange: the cap of two rings is spent, so the next pass writes the health problem naming the ask.
    start = NOW - timedelta(minutes=20)
    records = FakeRecords({"agents/po/sessions.jsonl": [_po_session(start)]})
    clock = FakeClock(NOW, {start: timedelta(minutes=20)})
    health = FakeHealth()
    target = _target(records, clock, health=health, git=FakeGit(tree=()))
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())
    clock.advance(60)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert "open the Plan PR for the next unit" in health.open[f"{OBLIGATION_KEY}{PLAN_KEY}"].message


def test_should_ring_a_reopened_plan_row_once_when_a_second_factory_run_starts():
    # Arrange: run 1 rang at S1; run 2 starts later with a new PO session id S2 and no plan.
    s1 = NOW - timedelta(minutes=50)
    records = FakeRecords({"agents/po/sessions.jsonl": [_po_session(s1, session_id="sid-a")]})
    clock1 = FakeClock(NOW, {s1: timedelta(minutes=50)})
    first = _target(records, clock1, git=FakeGit(tree=()))

    first.execute(SweepObligationsRequest())

    s2 = NOW + timedelta(minutes=10)
    records.paths["agents/po/sessions.jsonl"].append(_po_session(s2, session_id="sid-b"))
    clock2 = FakeClock(NOW + timedelta(minutes=26), {s2: timedelta(minutes=16)})
    second = _target(records, clock2, git=FakeGit(tree=()))

    # Act
    answer = second.execute(SweepObligationsRequest())

    # Assert
    rings = [
        record
        for record in _overdue_records(records)
        if record.fields["obligation"] == PLAN_KEY and record.fields["action"] == "rering"
    ]
    assert [record.fields["attempt"] for record in rings] == [1, 1]
    assert len(_inbox(records, "po")) == 2
    assert answer.to_data() == {"woken": ["po"]}


def test_should_remove_an_older_runs_plan_health_problem_on_a_new_opening():
    # Arrange: run 1 left a health record and problem at S1; run 2 opens a new window at S2.
    s1 = NOW - timedelta(minutes=50)
    health_record = Record.create(
        "runner",
        OBLIGATION_RECORD,
        "old:health",
        {
            "obligation": PLAN_KEY,
            "owner": "po",
            "opened_by": "old",
            "deadline": "2026-12-06T02:30:00Z",
            "action": "health",
            "attempt": 2,
        },
        NOW - timedelta(minutes=40),
    )
    records = FakeRecords(
        {
            "agents/po/sessions.jsonl": [_po_session(s1, session_id="sid-a")],
            "obligations.jsonl": [health_record],
        }
    )
    health = FakeHealth([HealthProblem(f"{OBLIGATION_KEY}{PLAN_KEY}", "run 1: the PO has not acted", NOW)])
    s2 = NOW + timedelta(minutes=10)
    records.paths["agents/po/sessions.jsonl"].append(_po_session(s2, session_id="sid-b"))
    clock = FakeClock(NOW + timedelta(minutes=26), {s2: timedelta(minutes=16)})
    target = _target(records, clock, health=health, git=FakeGit(tree=()))

    # Act
    target.execute(SweepObligationsRequest())

    # Assert: the earlier opening's problem is gone and the new row's own health is not due yet.
    assert health.open == {}


def test_should_open_a_second_plan_escalation_when_a_new_session_reopens_the_row():
    # Arrange: each opening spends its own cap, health and escalation.
    settings = TimeoutSettings(escalate_after_min=1)
    s1 = NOW - timedelta(minutes=50)
    deadline1 = s1 + timedelta(minutes=15)
    records = FakeRecords({"agents/po/sessions.jsonl": [_po_session(s1, session_id="sid-a")]})
    clock1 = FakeClock(NOW, {s1: timedelta(minutes=50), deadline1: timedelta(minutes=35)})
    bus1 = FakeBus()
    first = _target(records, clock1, bus=bus1, git=FakeGit(tree=()), settings=settings)
    for _ in range(4):
        first.execute(SweepObligationsRequest())
        clock1.advance(60)

    s2 = NOW + timedelta(minutes=240)
    deadline2 = s2 + timedelta(minutes=15)
    records.paths["agents/po/sessions.jsonl"].append(_po_session(s2, session_id="sid-b"))
    clock2 = FakeClock(
        s2 + timedelta(minutes=16), {s2: timedelta(minutes=16), deadline2: timedelta(minutes=11)}
    )
    bus2 = FakeBus()
    second = _target(records, clock2, bus=bus2, git=FakeGit(tree=()), settings=settings)
    for _ in range(4):
        second.execute(SweepObligationsRequest())
        clock2.advance(60)

    # Assert
    escalations = [
        record
        for record in _overdue_records(records)
        if record.fields["obligation"] == PLAN_KEY and record.fields["action"] == "escalation"
    ]
    commands = [
        command
        for bus in (bus1, bus2)
        for command in bus.commands
        if command.__class__.__name__ == "OpenEscalationCommand"
    ]
    assert len(escalations) == 2
    assert len(commands) == 2
    assert escalations[0].request_id != escalations[1].request_id
    assert commands[0].request_id != commands[1].request_id


def test_should_ring_the_po_when_a_clear_starts_a_new_session_id():
    # Arrange: the clear writes a start for the new id; only the pre-clear session pushed.
    old = NOW - timedelta(hours=3)
    clear = NOW - timedelta(minutes=20)
    pre_clear_push = Record.create(
        "po",
        "branch.pushed",
        "push:pre-clear",
        {"branch": "plan/epic-4", "sha": SHA},
        old + timedelta(hours=1),
    )
    clear_start = _po_session(clear, session_id="sid-b")
    records = FakeRecords(
        {
            "agents/po/sessions.jsonl": [_po_session(old, session_id="sid-a"), clear_start],
            "pushes.jsonl": [pre_clear_push],
        }
    )
    clock = FakeClock(NOW, {clear: timedelta(minutes=20)})
    target = _target(records, clock, git=FakeGit(tree=()))

    # Act
    answer = target.execute(SweepObligationsRequest())

    # Assert
    [overdue] = [record for record in _overdue_records(records) if record.fields["obligation"] == PLAN_KEY]
    assert (overdue.fields["owner"], overdue.fields["action"]) == ("po", "rering")
    assert overdue.fields["opened_by"] == clear_start.id
    assert len(_inbox(records, "po")) == 1
    assert answer.to_data() == {"woken": ["po"]}


def _unacked_item(at: datetime, item_id: str = "unacked", summary_text: str = "Work waits") -> Record:
    return Record.create(
        "runner",
        "inbox.item",
        f"item:{item_id}",
        {"to": "delivery-manager", "item": "message", "ref": "r", "summary": summary_text},
        at,
    )


def test_should_ring_an_unacked_item_only_rering_cap_times():
    # Arrange
    opened_at = NOW - timedelta(minutes=10)
    item = _unacked_item(opened_at)
    records = FakeRecords({inbox_log("delivery-manager"): [item]})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=10)})
    target = _target(records, clock, settings=TimeoutSettings(escalate_after_min=1))

    # Act
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())

    # Assert
    assert [record.fields["action"] for record in _overdue_records(records)] == [
        "rering",
        "rering",
        "health",
        "escalation",
    ]
    assert len(_inbox(records, "delivery-manager")) == 2
    assert {record.fields["obligation"] for record in _overdue_records(records)} == {f"item:{item.id}"}


def test_should_retry_the_escalation_when_the_first_open_fails():
    # Arrange
    opened_at = NOW - timedelta(minutes=30)
    item = _unacked_item(opened_at)
    deadline = opened_at + timedelta(minutes=10)
    done = [
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            request_key(f"item:{item.id}", f"{attempt}"),
            {
                "obligation": f"item:{item.id}",
                "owner": "delivery-manager",
                "opened_by": item.id,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "rering",
                "attempt": attempt,
            },
            NOW - timedelta(minutes=2),
        )
        for attempt in (1, 2)
    ]
    done.append(
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            request_key(f"item:{item.id}", "health"),
            {
                "obligation": f"item:{item.id}",
                "owner": "delivery-manager",
                "opened_by": item.id,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "health",
                "attempt": 2,
            },
            NOW - timedelta(minutes=1),
        )
    )
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): [item],
            "obligations.jsonl": done,
        }
    )
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30), deadline: timedelta(minutes=20)})
    bus = FakeBus()
    bus.failures = [FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "GitHub is down")]
    target = _target(records, clock, bus=bus, settings=TimeoutSettings(escalate_after_min=1))

    # Act
    target.execute(SweepObligationsRequest())
    after_failure = [
        record for record in _overdue_records(records) if record.fields["action"] == "escalation"
    ]
    target.execute(SweepObligationsRequest())

    # Assert
    assert after_failure == []
    assert [record.fields["action"] for record in _overdue_records(records)].count("escalation") == 1
    assert len(bus.commands) == 2
    assert bus.commands[0].request_id == bus.commands[1].request_id


def test_should_name_the_owner_display_name_in_the_ring_and_the_escalation():
    # Arrange
    opened_at = NOW - timedelta(minutes=10)
    item = _unacked_item(opened_at)
    records = FakeRecords({inbox_log("delivery-manager"): [item]})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=10)})
    sessions = (
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper"),
    )
    bus = FakeBus()
    target = _target(
        records, clock, sessions=sessions, bus=bus, settings=TimeoutSettings(escalate_after_min=1)
    )

    # Act
    target.execute(SweepObligationsRequest())
    first_summary = _inbox(records, "delivery-manager")[0].fields["summary"]
    clock.advance(60)
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())

    # Assert
    assert "Domain Keeper" in first_summary
    escalation = next(
        command for command in bus.commands if command.__class__.__name__ == "OpenEscalationCommand"
    )
    assert "Domain Keeper" in escalation.question


def test_should_name_the_item_summary_in_the_ring():
    # Arrange
    opened_at = NOW - timedelta(minutes=10)
    item = _unacked_item(opened_at, summary_text="Review the plan")
    records = FakeRecords({inbox_log("delivery-manager"): [item]})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=10)})
    target = _target(records, clock)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [ring] = _inbox(records, "delivery-manager")
    assert "Review the plan" in ring.fields["summary"]


def test_should_sweep_a_good_row_when_another_row_has_a_naive_time():
    # Arrange
    good_at = NOW - timedelta(minutes=20)
    good = _unacked_item(good_at, item_id="good")
    naive = Record(
        id="01a24930-0000-7000-8000-000000000099",
        time="2026-12-06T02:00:00",
        agent="runner",
        kind="inbox.item",
        request_id="item:naive",
        fields={"to": "delivery-manager", "item": "message", "ref": "r", "summary": "Naive"},
    )
    records = FakeRecords({inbox_log("delivery-manager"): [good, naive]})
    clock = StrictClock(NOW, {good_at: timedelta(minutes=20)})
    target = _target(records, clock)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    overdue = [record.fields["obligation"] for record in _overdue_records(records)]
    assert f"item:{good.id}" in overdue
    assert f"item:{naive.id}" in overdue


def test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates():
    # Arrange
    claim_at = NOW - timedelta(minutes=30)
    records = FakeRecords({f"runs/{STORY}/state.jsonl": [_move("claimed", claim_at, _record_id("c0d9", 1))]})
    clock = FakeClock(
        NOW,
        {
            claim_at: timedelta(minutes=30),
            claim_at + timedelta(minutes=10): timedelta(minutes=20),
        },
    )
    target = _target(records, clock, settings=TimeoutSettings(escalate_after_min=1))

    # Act
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())
    clock.advance(60)
    target.execute(SweepObligationsRequest())

    # Assert
    claimed = [record for record in _overdue_records(records) if ":claimed:" in record.fields["obligation"]]
    assert [record.fields["action"] for record in claimed] == ["rering", "rering", "health", "escalation"]
    assert claimed[0].fields["deadline"] == "2026-12-06T02:31:00Z"
    assert len({record.fields["deadline"] for record in claimed}) == 1


def _done_trio(key: str, opened_by: str, deadline: datetime) -> list[Record]:
    records = [
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            request_key(key, str(attempt)),
            {
                "obligation": key,
                "owner": "delivery-manager",
                "opened_by": opened_by,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "rering",
                "attempt": attempt,
            },
            NOW - timedelta(minutes=2),
        )
        for attempt in (1, 2)
    ]
    records.append(
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            request_key(key, "health"),
            {
                "obligation": key,
                "owner": "delivery-manager",
                "opened_by": opened_by,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "health",
                "attempt": 2,
            },
            NOW - timedelta(minutes=1),
        )
    )
    return records


def test_should_ask_the_escalation_question_in_plain_english_for_a_building_row():
    # Arrange
    push = _push(STORY, SHA, NOW - timedelta(minutes=40), _record_id("b001", 50))
    key = f"run:{STORY}:building:{push.id}"
    deadline = NOW - timedelta(minutes=30)
    records = FakeRecords(
        {
            f"runs/{STORY}/state.jsonl": [
                _move("claimed", NOW - timedelta(minutes=50), _record_id("c0d9", 51))
            ],
            "pushes.jsonl": [push],
            "obligations.jsonl": _done_trio(key, push.id, deadline),
        }
    )
    clock = FakeClock(
        NOW,
        {
            datetime.fromisoformat(push.time): timedelta(minutes=40),
            deadline: timedelta(minutes=30),
        },
    )
    sessions = (make_session(DEV, Role.DEV, "sid", 1, display_name="Albedo"),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = bus.commands
    assert command.question == "Albedo is late with one step. What should the Factory do?"
    assert "Albedo, the Dev Agent (writes the code), has the next step." in command.work
    assert f"“{STORY_TITLE}”" in command.work
    assert "to report the result of the build" in command.context
    assert machine_words(escalation_body(command, NOW)) == []
    assert "The Factory reminded Albedo" in command.context
    assert command.steps[command.current_step - 1] == "Write the code"
    assert key in command.details
    assert key not in command.context


def test_should_ask_the_escalation_question_in_plain_english_for_an_item_row():
    # Arrange
    item = _unacked_item(NOW - timedelta(minutes=40))
    key = f"item:{item.id}"
    deadline = NOW - timedelta(minutes=30)
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): [item],
            "obligations.jsonl": _done_trio(key, item.id, deadline),
        }
    )
    clock = FakeClock(
        NOW,
        {NOW - timedelta(minutes=40): timedelta(minutes=40), deadline: timedelta(minutes=30)},
    )
    sessions = (
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper"),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = bus.commands
    assert command.question == "Domain Keeper has not answered a message. What should the Factory do?"
    assert "Another Agent sent Domain Keeper a message" in command.context
    assert key in command.details


def test_should_name_the_sender_and_quote_the_message_when_a_message_is_overdue():
    # Arrange: the message is in the channel log, and only the sender's session names the Story.
    text = f"Please start {VALIDATOR} on {VALIDATING_ID} at {SHA}, due 2026-12-06T02:30:00Z"
    message = Record.create(
        "runner",
        "channel.message",
        "runner:dm:sid:1",
        {"channel": "dm-dev", "from": DEV, "to": ["delivery-manager"], "text": text},
        NOW - timedelta(minutes=40),
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:dm-item:1",
        {"to": "delivery-manager", "item": "message", "ref": message.id, "summary": "Direct message"},
        NOW - timedelta(minutes=40),
    )
    deadline = NOW - timedelta(minutes=30)
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): [item],
            "channels/dm-dev.jsonl": [message],
            "obligations.jsonl": _done_trio(f"item:{item.id}", item.id, deadline),
        }
    )
    clock = FakeClock(
        NOW,
        {NOW - timedelta(minutes=40): timedelta(minutes=40), deadline: timedelta(minutes=30)},
    )
    sessions = (
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper"),
        make_session(DEV, Role.DEV, "sid-2", 2, display_name="Albedo", story_id=STORY),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = bus.commands
    assert "Albedo, the Dev Agent (writes the code), sent Domain Keeper a message" in command.context
    assert "> Please start the App Validator on (an id) at (a commit), due " in command.context
    assert f"It is about “{STORY_TITLE}”." in command.context
    shown = command.work + command.context + command.question + command.recommendation
    assert not any(hidden in shown for hidden in (VALIDATING_ID, SHA, "02:30:00Z", DEV, VALIDATOR))
    assert machine_words(escalation_body(command, NOW)) == []
    assert text in command.details


def test_should_ask_the_dm_to_decide_the_next_step_when_a_validating_row_waits_after_its_results():
    # Arrange
    state = _validating_logs(deadline_minutes_ago=80)
    opened_at = NOW - timedelta(minutes=30)
    deadline = NOW - timedelta(minutes=80)
    records = FakeRecords({**state, "obligations.jsonl": _done_trio(VALIDATING_KEY, VALIDATING_ID, deadline)})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30), deadline: timedelta(minutes=80)})
    sessions = (
        make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE, display_name="Kaveh"),
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid-2", 2, display_name="Domain Keeper"),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = bus.commands
    assert command.question == "Domain Keeper is late with one step. What should the Factory do?"
    assert "to choose the next step after the tests" in command.context
    assert VALIDATING_KEY in command.details


def test_should_ask_the_validator_to_record_the_result_when_a_validating_row_has_none():
    # Arrange
    state = _validating_logs()
    state.pop(f"runs/{STORY}/holdouts.jsonl")
    opened_at = datetime.fromisoformat(state[f"runs/{STORY}/state.jsonl"][1].time)
    deadline = opened_at + timedelta(minutes=5)
    records = FakeRecords({**state, "obligations.jsonl": _done_trio(VALIDATING_KEY, VALIDATING_ID, deadline)})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30), deadline: timedelta(minutes=30)})
    sessions = (
        make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE, display_name="Kaveh"),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = bus.commands
    assert command.question == "Kaveh is late with one step. What should the Factory do?"
    assert "to report the test results" in command.context
    assert VALIDATING_KEY in command.details


def test_should_ask_the_owner_to_read_and_ack_a_notice_when_a_notice_item_is_overdue():
    # Arrange
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:help-escalation:lab-1-dev:1",
        {"to": "delivery-manager", "item": "notice", "ref": "r", "summary": "A help escalation waits"},
        NOW - timedelta(minutes=40),
    )
    key = f"item:{item.id}"
    deadline = NOW - timedelta(minutes=30)
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): [item],
            "obligations.jsonl": _done_trio(key, item.id, deadline),
        }
    )
    clock = FakeClock(
        NOW,
        {NOW - timedelta(minutes=40): timedelta(minutes=40), deadline: timedelta(minutes=30)},
    )
    sessions = (
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper"),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = bus.commands
    assert command.question == "Domain Keeper is late with one step. What should the Factory do?"
    assert "Domain Keeper got a notice" in command.context
    assert key in command.details


def test_should_keep_the_owner_and_the_summary_in_a_ring_with_a_long_summary():
    # Arrange
    opened_at = NOW - timedelta(minutes=10)
    item = _unacked_item(opened_at, summary_text="x" * 200)
    records = FakeRecords({inbox_log("delivery-manager"): [item]})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=10)})
    sessions = (
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper"),
    )
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [ring] = _inbox(records, "delivery-manager")
    assert ring.fields["summary"].startswith("Overdue for Domain Keeper: x")
    assert len(ring.fields["summary"]) == 200


def test_should_word_the_ring_for_a_run_row_when_it_has_no_summary():
    # Arrange
    push = _push(STORY, SHA, NOW - timedelta(minutes=40), _record_id("b001", 50))
    records = FakeRecords(
        {
            f"runs/{STORY}/state.jsonl": [
                _move("claimed", NOW - timedelta(minutes=50), _record_id("c0d9", 51))
            ],
            "pushes.jsonl": [push],
        }
    )
    clock = FakeClock(NOW, {datetime.fromisoformat(push.time): timedelta(minutes=40)})
    sessions = (make_session(DEV, Role.DEV, "sid", 1, display_name="Albedo"),)
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [ring] = _inbox(records, DEV)
    assert ring.fields["summary"] == (
        "Overdue for Albedo: get a build result at the pushed sha for todo-cli.1"
    )


def test_should_word_the_ring_for_an_item_row_when_it_has_a_summary():
    # Arrange
    opened_at = NOW - timedelta(minutes=10)
    item = _unacked_item(opened_at, summary_text="Work waits")
    records = FakeRecords({inbox_log("delivery-manager"): [item]})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=10)})
    sessions = (
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper"),
    )
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [ring] = _inbox(records, "delivery-manager")
    assert ring.fields["summary"] == "Overdue for Domain Keeper: Work waits"


def test_should_name_the_story_once_in_the_dm_ring_when_a_validating_row_has_no_summary():
    # Arrange
    state = _validating_logs()
    records = FakeRecords(state)
    opened_at = datetime.fromisoformat(state[f"runs/{STORY}/state.jsonl"][1].time)
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30)})
    sessions = (
        make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE, display_name="Kaveh"),
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid-2", 2, display_name="Domain Keeper"),
    )
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [ring] = _inbox(records, "delivery-manager")
    assert ring.fields["summary"] == (
        "Overdue for Domain Keeper: decide the next step after the holdout results for todo-cli.1"
    )
    assert ring.fields["summary"].count("decide the next step") == 1


def test_should_read_the_registry_once_when_actions_use_display_names():
    # Arrange
    opened_at = NOW - timedelta(minutes=10)
    item = _unacked_item(opened_at)
    records = FakeRecords({inbox_log("delivery-manager"): [item]})
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=10)})
    sessions = (
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper"),
    )
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert target._registry.calls == 1


def test_should_write_one_obligation_overdue_record_when_the_real_store_checks_the_kind(tmp_path):
    # Arrange
    records = record_repository(tmp_path, NOW)
    opened_at = NOW - timedelta(minutes=10)
    records.append(inbox_log("delivery-manager"), _unacked_item(opened_at))
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=10)})
    target = _target(records, clock)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [written] = records.records("obligations.jsonl")
    assert written.kind == "obligation.overdue"
    assert (written.fields["action"], written.fields["attempt"]) == ("rering", 1)


def test_should_name_todo_cli_4_once_in_the_dm_ring_when_the_validating_row_has_no_summary():
    # Arrange
    story = "todo-cli.4"
    record_id = "01a24cec-7abb-74fa-a7e2-beb486e7afd2"
    state = {
        f"runs/{story}/state.jsonl": [
            _move("building", NOW - timedelta(minutes=60), _record_id("34f7", 2), story=story),
            _move("validating", NOW - timedelta(minutes=30), record_id, SHA, story=story),
        ],
        f"runs/{story}/holdouts.jsonl": [_heldout(NOW - timedelta(minutes=11), story=story)],
    }
    records = FakeRecords(state)
    opened_at = datetime.fromisoformat(state[f"runs/{story}/state.jsonl"][1].time)
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30)})
    sessions = (
        make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE, display_name="Kaveh"),
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid-2", 2, display_name="Domain Keeper"),
    )
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [ring] = _inbox(records, "delivery-manager")
    assert ring.fields["summary"] == (
        "Overdue for Domain Keeper: decide the next step after the holdout results for todo-cli.4"
    )
    assert ring.fields["summary"].count("todo-cli.4") == 1


def _three_overdue_items():
    """Three overdue item rows of one owner, each past its own escalation deadline."""
    items = [_unacked_item(NOW - timedelta(minutes=40), item_id=f"asmoday-{number}") for number in (1, 2, 3)]
    deadline = NOW - timedelta(minutes=30)
    obligations = [record for item in items for record in _done_trio(f"item:{item.id}", item.id, deadline)]
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): items,
            "obligations.jsonl": obligations,
        }
    )
    clock = FakeClock(
        NOW,
        {
            NOW - timedelta(minutes=40): timedelta(minutes=40),
            deadline: timedelta(minutes=30),
        },
    )
    sessions = (
        make_session(
            "delivery-manager",
            Role.DELIVERY_MANAGER,
            "sid",
            1,
            display_name="ASMODAY",
            status=SessionStatus.IDLE,
            last_stop_at=NOW - timedelta(minutes=40),
        ),
    )
    return records, clock, sessions, items


def _owner_commands(bus):
    return [command for command in bus.commands if command.__class__.__name__ == "OpenEscalationCommand"]


def _opened(request_id, at, issue=161):
    return Record.create(
        "runner",
        "escalation.opened",
        request_id,
        {
            "issue": issue,
            "escalation_kind": "rescue",
            "question": "How should the Factory go on?",
            "context": "context",
            "options": ["Ring the owner again and keep waiting", "Park the Story"],
            "recommendation": "Ring again",
            "default": "The Story stays as it is",
            "default_safe": True,
        },
        at,
    )


def test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items():
    # Arrange
    records, clock, sessions, items = _three_overdue_items()
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    for item in items:
        assert f"item:{item.id}" in command.details
        assert item.id not in command.context
    assert command.question == "ASMODAY is late with 3 steps. What should the Factory do?"
    assert command.request_id.startswith("runner:obligation:owner:delivery-manager:")
    assert {record.fields["obligation"] for record in _overdue_records(records)} == {
        f"item:{item.id}" for item in items
    }


def test_should_name_deaf_session_as_the_cause_when_the_owner_is_deaf():
    # Arrange
    records, clock, sessions, _ = _three_overdue_items()
    health = FakeHealth([HealthProblem("deaf-session:delivery-manager", "deaf", NOW)])
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, health=health, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert "does not hear new messages" in command.context
    assert command.options[0] == "Wait for the automatic restart"
    assert "deaf-session" in command.details


def test_should_open_the_owner_escalation_when_the_restart_limit_is_reached():
    # Arrange
    records = FakeRecords()
    clock = FakeClock(NOW)
    health = FakeHealth(
        [
            HealthProblem(
                "session-restart-limit:delivery-manager",
                "delivery-manager: the runner restarted it 2 times; the last at 2026-12-06T02:00:00; "
                "the restart limit is reached (blocked-session)",
                NOW - timedelta(minutes=10),
            )
        ]
    )
    sessions = (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="ASMODAY"),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, health=health, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert command.request_id.startswith("runner:obligation:owner:delivery-manager:")
    assert "as often as its limit allows" in command.context
    assert "the restart limit is reached (blocked-session)" in command.details


def test_should_open_no_second_owner_escalation_when_another_row_is_overdue():
    # Arrange
    records, clock, sessions, _ = _three_overdue_items()
    records.seed(
        "escalations.jsonl",
        _opened(
            "runner:obligation:owner:delivery-manager:item:asmoday-1:escalation",
            NOW - timedelta(minutes=20),
        ),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert _owner_commands(bus) == []


def test_should_name_blocked_session_as_the_cause_when_the_owner_waits_on_a_prompt():
    # Arrange
    records, clock, _, _ = _three_overdue_items()
    sessions = (
        make_session(
            "delivery-manager",
            Role.DELIVERY_MANAGER,
            "sid",
            1,
            display_name="ASMODAY",
            status=SessionStatus.BLOCKED,
        ),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert "waits at a prompt" in command.context
    assert command.options[0] == "Wait for the automatic restart"
    assert "blocked-session" in command.details


def test_should_name_blocked_session_as_the_cause_when_a_waiting_session_has_a_deaf_key():
    # Arrange: a stale deaf key on a session that now waits on a prompt; the restart uses blocked.
    records, clock, _, _ = _three_overdue_items()
    sessions = (
        make_session(
            "delivery-manager",
            Role.DELIVERY_MANAGER,
            "sid",
            1,
            display_name="ASMODAY",
            status=SessionStatus.WAITING,
        ),
    )
    health = FakeHealth([HealthProblem("deaf-session:delivery-manager", "deaf", NOW)])
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, health=health, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert "waits at a prompt" in command.context


def test_should_name_every_overdue_row_when_one_is_not_due_to_escalate():
    # Arrange: row A is escalation-due; row B is overdue but still inside its first ring.
    item_a, item_b = (
        _unacked_item(NOW - timedelta(minutes=40), item_id="asmoday-a"),
        _unacked_item(NOW - timedelta(minutes=40), item_id="asmoday-b"),
    )
    key_a, key_b = f"item:{item_a.id}", f"item:{item_b.id}"
    deadline = NOW - timedelta(minutes=30)
    one_ring = Record.create(
        "runner",
        OBLIGATION_RECORD,
        request_key(key_b, "1"),
        {
            "obligation": key_b,
            "owner": "delivery-manager",
            "opened_by": item_b.id,
            "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "rering",
            "attempt": 1,
        },
        NOW - timedelta(minutes=2),
    )
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): [item_a, item_b],
            "obligations.jsonl": [*_done_trio(key_a, item_a.id, deadline), one_ring],
        }
    )
    clock = FakeClock(
        NOW,
        {NOW - timedelta(minutes=40): timedelta(minutes=40), deadline: timedelta(minutes=30)},
    )
    sessions = (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="ASMODAY"),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert key_a in command.details
    assert key_b in command.details


def test_should_go_on_with_the_next_marker_when_one_owner_open_fails():
    # Arrange
    records = FakeRecords()
    clock = FakeClock(NOW)
    health = FakeHealth(
        [
            HealthProblem("session-restart-limit:delivery-manager", "limit", NOW),
            HealthProblem("session-restart-limit:po", "limit", NOW),
        ]
    )
    bus = FakeBus()
    bus.failures = [FactoryError(ErrorCode.UNKNOWN, "the issue did not open")]
    target = _target(records, clock, health=health, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    commands = _owner_commands(bus)
    assert commands[-1].request_id.startswith("runner:obligation:owner:po:")


def test_should_offer_a_hand_restart_and_name_the_display_when_the_limit_is_reached():
    # Arrange
    records = FakeRecords()
    clock = FakeClock(NOW)
    health = FakeHealth(
        [
            HealthProblem(
                "session-restart-limit:delivery-manager",
                "delivery-manager: the runner restarted it 2 times; the last at 2026-12-06T02:00:00; "
                "the restart limit is reached (blocked-session)",
                NOW - timedelta(minutes=10),
            )
        ]
    )
    sessions = (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="ASMODAY"),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, health=health, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert "celestia stop" in command.options[0]
    assert command.question == "ASMODAY gets stuck again and again. What should the Factory do?"
    assert machine_words(escalation_body(command, NOW)) == []
    assert "delivery-manager" not in command.context + command.recommendation + command.work


def test_should_open_one_owner_escalation_when_a_limit_marker_and_rows_share_the_owner():
    # Arrange
    records, clock, sessions, _ = _three_overdue_items()
    health = FakeHealth(
        [
            HealthProblem(
                "session-restart-limit:delivery-manager",
                "delivery-manager: the runner restarted it 2 times; the restart limit is reached "
                "(blocked-session)",
                NOW,
            )
        ]
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, health=health, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert "is late with 3 steps" in command.question


def test_should_name_the_overdue_rows_when_the_restart_limit_opens_the_question():
    # Arrange: the owner has a marker and one overdue row still inside its first ring.
    item = _unacked_item(NOW - timedelta(minutes=40), item_id="asmoday-a")
    key = f"item:{item.id}"
    deadline = NOW - timedelta(minutes=30)
    one_ring = Record.create(
        "runner",
        OBLIGATION_RECORD,
        request_key(key, "1"),
        {
            "obligation": key,
            "owner": "delivery-manager",
            "opened_by": item.id,
            "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "rering",
            "attempt": 1,
        },
        NOW - timedelta(minutes=2),
    )
    records = FakeRecords({inbox_log("delivery-manager"): [item], "obligations.jsonl": [one_ring]})
    clock = FakeClock(
        NOW,
        {NOW - timedelta(minutes=40): timedelta(minutes=40), deadline: timedelta(minutes=30)},
    )
    health = FakeHealth(
        [
            HealthProblem(
                "session-restart-limit:delivery-manager",
                "delivery-manager: the runner restarted it 2 times; the restart limit is reached "
                "(blocked-session)",
                NOW,
            )
        ]
    )
    sessions = (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="ASMODAY"),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, health=health, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert key in command.details


def test_should_not_record_the_escalation_when_an_owner_question_is_already_open():
    # Arrange
    records, clock, sessions, _ = _three_overdue_items()
    records.seed(
        "escalations.jsonl",
        _opened("runner:obligation:owner:delivery-manager:old:escalation", NOW - timedelta(minutes=20)),
    )
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert _owner_commands(bus) == []
    assert [record for record in _overdue_records(records) if record.fields["action"] == "escalation"] == []


def test_should_ignore_a_damaged_escalation_line_when_the_owner_episode_is_read():
    # Arrange: an opening line whose time does not parse still carries a closed record.
    records = FakeRecords()
    damaged = Record(
        id="01a26000-0000-7000-8000-000000000001",
        time="not-a-time",
        agent="runner",
        kind="escalation.opened",
        request_id="runner:obligation:owner:delivery-manager:old:escalation",
        fields={
            "issue": 161,
            "escalation_kind": "rescue",
            "question": "How should the Factory go on?",
            "context": "context",
            "options": ["Ring the owner again and keep waiting", "Park the Story"],
            "recommendation": "Ring again",
            "default": "The Story stays as it is",
            "default_safe": True,
        },
    )
    records.seed("escalations.jsonl", damaged)
    records.seed(
        "escalations.jsonl",
        Record.create(
            "runner",
            "escalation.closed",
            "runner:escalation-closed:damaged:owner",
            {"escalation_id": damaged.id, "outcome": "kept"},
            NOW,
        ),
    )
    bus = FakeBus()
    target = _target(records, FakeClock(NOW), bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert bus.commands == []


def test_should_reopen_the_owner_question_when_the_closed_line_holds_no_time():
    # Arrange: the row already spent its escalation, and the closed line's time does not parse.
    item = _unacked_item(NOW - timedelta(minutes=40), item_id="asmoday-a")
    key = f"item:{item.id}"
    deadline = NOW - timedelta(minutes=30)
    done = _done_trio(key, item.id, deadline)
    done.append(
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            request_key(key, "escalation"),
            {
                "obligation": key,
                "owner": "delivery-manager",
                "opened_by": item.id,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "escalation",
                "attempt": 2,
            },
            NOW - timedelta(minutes=1),
        )
    )
    damaged = Record(
        id="01a26000-0000-7000-8000-000000000002",
        time="not-a-time",
        agent="runner",
        kind="escalation.opened",
        request_id="runner:obligation:owner:delivery-manager:old:escalation",
        fields={
            "issue": 161,
            "escalation_kind": "rescue",
            "question": "How should the Factory go on?",
            "context": "context",
            "options": ["Ring the owner again and keep waiting", "Park the Story"],
            "recommendation": "Ring again",
            "default": "The Story stays as it is",
            "default_safe": True,
        },
    )
    closed = Record.create(
        "runner",
        "escalation.closed",
        "runner:escalation-closed:damaged:owner",
        {"escalation_id": damaged.id, "outcome": "kept"},
        NOW,
    )
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): [item],
            "obligations.jsonl": done,
            "escalations.jsonl": [damaged, closed],
        }
    )
    clock = FakeClock(
        NOW,
        {NOW - timedelta(minutes=40): timedelta(minutes=40), deadline: timedelta(minutes=30)},
    )
    sessions = (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="ASMODAY"),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert command.request_id.startswith("runner:obligation:owner:delivery-manager:")
    assert command.request_id.endswith(f":{damaged.id}:escalation")


def test_should_use_the_damaged_close_when_it_is_the_newest():
    # Arrange: an older parsed close and a newer damaged one; the newest must seed the episode.
    item = _unacked_item(NOW - timedelta(minutes=40), item_id="asmoday-a")
    key = f"item:{item.id}"
    deadline = NOW - timedelta(minutes=30)
    done = _done_trio(key, item.id, deadline)
    done.append(
        Record.create(
            "runner",
            OBLIGATION_RECORD,
            request_key(key, "escalation"),
            {
                "obligation": key,
                "owner": "delivery-manager",
                "opened_by": item.id,
                "deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "action": "escalation",
                "attempt": 2,
            },
            NOW - timedelta(minutes=1),
        )
    )
    older = _opened("runner:obligation:owner:delivery-manager:old:escalation", NOW - timedelta(minutes=20))
    damaged = Record(
        id="01a26000-0000-7000-8000-000000000003",
        time="not-a-time",
        agent="runner",
        kind="escalation.opened",
        request_id="runner:obligation:owner:delivery-manager:new:escalation",
        fields={
            "issue": 162,
            "escalation_kind": "rescue",
            "question": "How should the Factory go on?",
            "context": "context",
            "options": ["Ring the owner again and keep waiting", "Park the Story"],
            "recommendation": "Ring again",
            "default": "The Story stays as it is",
            "default_safe": True,
        },
    )
    closings = [
        Record.create(
            "runner",
            "escalation.closed",
            f"runner:escalation-closed:{opened.id}:{number}",
            {"escalation_id": opened.id, "outcome": "kept"},
            NOW - timedelta(minutes=10) + timedelta(minutes=number),
        )
        for number, opened in enumerate((older, damaged))
    ]
    records = FakeRecords(
        {
            inbox_log("delivery-manager"): [item],
            "obligations.jsonl": done,
            "escalations.jsonl": [older, closings[0], damaged, closings[1]],
        }
    )
    clock = FakeClock(
        NOW,
        {NOW - timedelta(minutes=40): timedelta(minutes=40), deadline: timedelta(minutes=30)},
    )
    sessions = (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="ASMODAY"),)
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [command] = _owner_commands(bus)
    assert command.request_id.endswith(f":{damaged.id}:escalation")


def test_should_use_the_newest_close_when_a_second_episode_ends():
    # Arrange: two episodes ask and close; the third must not reuse either key.
    records, clock, sessions, _ = _three_overdue_items()
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)
    ids = []
    for number in range(2):
        target.execute(SweepObligationsRequest())
        [command] = _owner_commands(bus)
        ids.append(command.request_id)
        opened = _opened(command.request_id, clock.now())
        records.seed("escalations.jsonl", opened)
        records.seed(
            "escalations.jsonl",
            Record.create(
                "runner",
                "escalation.closed",
                f"runner:escalation-closed:{opened.id}:{number}",
                {"escalation_id": opened.id, "outcome": "the User kept it"},
                clock.now() + timedelta(minutes=1),
            ),
        )
        bus.commands.clear()
        clock.advance(60)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [third] = _owner_commands(bus)
    assert third.request_id not in ids


def test_should_open_a_new_owner_question_when_the_first_is_closed_and_the_rows_stay_overdue():
    # Arrange
    records, clock, sessions, _ = _three_overdue_items()
    bus = FakeBus()
    target = _target(records, clock, sessions=sessions, bus=bus)
    target.execute(SweepObligationsRequest())
    [first] = _owner_commands(bus)
    opened = _opened(first.request_id, NOW)
    records.seed("escalations.jsonl", opened)
    records.seed(
        "escalations.jsonl",
        Record.create(
            "runner",
            "escalation.closed",
            f"runner:escalation-closed:{opened.id}:owner",
            {"escalation_id": opened.id, "outcome": "the User kept it"},
            NOW + timedelta(minutes=1),
        ),
    )
    bus.commands.clear()

    # Act
    clock.advance(60)
    target.execute(SweepObligationsRequest())

    # Assert
    [second] = _owner_commands(bus)
    assert second.request_id != first.request_id
    assert "is late with" in second.question


class _BrokenChannels(FakeRecords):
    """A store whose channel logs do not read."""

    def records(self, path):
        if path.startswith("channels/"):
            raise OSError("the channel log is damaged")
        return super().records(path)


def _ask_about_a_message(session, *, story_seen=None, store=FakeRecords):
    """The one question the sweep asks when a message to the DM is late and `session` sent it."""
    opened_at = NOW - timedelta(minutes=40)
    deadline = NOW - timedelta(minutes=30)
    message = Record.create(
        "runner",
        "channel.message",
        "runner:dm:sid:1",
        {"channel": "dm-lab", "from": session.agent_id, "to": ["delivery-manager"], "text": "Please look"},
        opened_at,
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:dm-item:1",
        {"to": "delivery-manager", "item": "message", "ref": message.id, "summary": "Direct message"},
        opened_at,
    )
    records = store(
        {
            inbox_log("delivery-manager"): [item],
            "channels/dm-lab.jsonl": [message],
            "obligations.jsonl": _done_trio(f"item:{item.id}", item.id, deadline),
        }
    )
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=40), deadline: timedelta(minutes=30)})
    owner = make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 1, display_name="Domain Keeper")
    mates = (story_seen,) if story_seen is not None else ()
    bus = FakeBus()
    _target(records, clock, sessions=(owner, session, *mates), bus=bus).execute(SweepObligationsRequest())
    [command] = bus.commands
    return command


def test_should_still_ask_when_the_channel_log_does_not_read():
    # Arrange
    sender = make_session(DEV, Role.DEV, "sid-2", 2, display_name="Albedo", story_id=STORY)

    # Act
    command = _ask_about_a_message(sender, store=_BrokenChannels)

    # Assert
    assert "Another Agent sent Domain Keeper a message" in command.context
    assert "Please look" not in command.context


def test_should_name_no_story_when_the_plan_does_not_hold_it():
    # Arrange
    sender = make_session(DEV, Role.DEV, "sid-2", 2, display_name="Albedo", story_id="gone-1")

    # Act
    command = _ask_about_a_message(sender)

    # Assert
    assert "It is about" not in command.context
    assert "gone-1" not in command.context + command.work


def test_should_name_the_story_of_the_lab_when_the_validator_sent_the_message():
    # Arrange
    sender = make_session(VALIDATOR, Role.VALIDATOR, "sid-2", 2, display_name="Kaveh")
    dev = make_session(DEV, Role.DEV, "sid-3", 3, display_name="Albedo", story_id=STORY)

    # Act
    command = _ask_about_a_message(sender, story_seen=dev)

    # Assert
    assert f"It is about “{STORY_TITLE}”." in command.context


def test_should_name_no_story_when_the_session_started_after_the_message():
    # Arrange
    sender = make_session(DEV, Role.DEV, "sid-2", 2, display_name="Albedo", story_id=STORY, started_at=NOW)

    # Act
    command = _ask_about_a_message(sender)

    # Assert
    assert STORY_TITLE not in command.context + command.work


def test_should_give_the_reminder_count_and_the_minutes_when_the_steps_are_late():
    # Arrange
    sender = make_session(DEV, Role.DEV, "sid-2", 2, display_name="Albedo", story_id=STORY)

    # Act
    command = _ask_about_a_message(sender)

    # Assert
    [sentence] = [line for line in command.context.splitlines() if "The Factory reminded" in line]
    assert "2 times" in sentence
    assert "30 minutes" in sentence


OWNER_QUESTION = "runner:obligation:owner:delivery-manager:item:asmoday-1:escalation"


def _asked_about_the_dm(records=None):
    """A store that holds one open owner question about the Delivery Manager."""
    store = records or FakeRecords()
    store.seed("escalations.jsonl", _opened(OWNER_QUESTION, NOW - timedelta(minutes=20)))
    return store


def test_should_close_the_owner_question_when_the_owner_has_no_overdue_row_left():
    # Arrange
    close = FakeCloseEscalation()
    target = _target(_asked_about_the_dm(), FakeClock(NOW), close=close)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    [(opened, request_id, outcome)] = close.closed
    assert (opened, request_id) == (OWNER_QUESTION, f"{OWNER_QUESTION}:closed")
    assert "You do not need to answer this question any more." in outcome
    assert machine_words(outcome) == []


def test_should_keep_the_owner_question_open_when_a_row_of_that_owner_is_still_overdue():
    # Arrange
    records, clock, sessions, _ = _three_overdue_items()
    close = FakeCloseEscalation()
    target = _target(_asked_about_the_dm(records), clock, sessions=sessions, close=close)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert close.closed == []


def test_should_keep_the_owner_question_open_when_the_restart_limit_of_that_owner_stands():
    # Arrange
    close = FakeCloseEscalation()
    limit = HealthProblem("session-restart-limit:delivery-manager", "the restart limit is reached", NOW)
    target = _target(_asked_about_the_dm(), FakeClock(NOW), health=FakeHealth([limit]), close=close)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert close.closed == []


def test_should_keep_the_owner_question_open_when_a_record_file_does_not_read():
    # Arrange: a file that does not read hides its rows, so it cannot prove that the owner caught up.
    records = _asked_about_the_dm(_UnreadableInbox({inbox_log("delivery-manager"): []}))
    close = FakeCloseEscalation()
    target = _target(records, FakeClock(NOW), close=close)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert close.closed == []


def test_should_finish_the_sweep_when_the_settled_question_does_not_close():
    # Arrange
    close = FakeCloseEscalation(FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "GitHub is down"))
    target = _target(_asked_about_the_dm(), FakeClock(NOW), close=close)

    # Act
    answer = target.execute(SweepObligationsRequest())

    # Assert
    assert answer.to_data() == {"woken": []}


class _UnreadableInbox(FakeRecords):
    def records(self, path):
        if path == inbox_log("delivery-manager"):
            raise OSError("the inbox does not read")
        return super().records(path)


class _UnlistedPushes(FakeRecords):
    def log_paths(self, pattern):
        if "pushes" in pattern:
            raise OSError("the folder does not list")
        return super().log_paths(pattern)


class _UnreadableHealth(FakeHealth):
    def problems(self):
        raise OSError("health.json does not read")


class _UnreadableTree(FakeGit):
    def ls_tree(self, path, ref):
        raise OSError("git does not read")


@pytest.mark.parametrize(
    ("records", "health", "git"),
    [(_UnlistedPushes(), None, None), (None, _UnreadableHealth(), None), (None, None, _UnreadableTree())],
    ids=["records", "health", "plan"],
)
def test_should_keep_the_owner_question_open_when_a_source_does_not_read(records, health, git):
    # Arrange
    close = FakeCloseEscalation()
    target = _target(_asked_about_the_dm(records), FakeClock(NOW), health=health, git=git, close=close)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert close.closed == []


def test_should_close_the_owner_question_when_another_log_is_only_empty():
    # Arrange
    close = FakeCloseEscalation()
    records = _asked_about_the_dm(FakeRecords({inbox_log("po"): []}))
    target = _target(records, FakeClock(NOW), close=close)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert [opened for opened, _, _ in close.closed] == [OWNER_QUESTION]


def test_should_keep_the_owner_question_open_when_it_names_the_story_that_is_still_parked():
    # Arrange: the question carries the Story of the late row, so it must not settle that same row.
    since = NOW - timedelta(hours=5)
    parked = Record.create(
        "delivery-manager",
        "run.state-changed",
        "seed:parked",
        {"story_id": "1-2", "from": "building", "to": "parked", "lab_id": "lab-1", "sha": "a" * 40},
        since,
    )
    question = _opened(OWNER_QUESTION, NOW - timedelta(minutes=20))
    question = replace(question, fields={**question.fields, "story_id": "1-2"})
    records = FakeRecords({"runs/1-2/state.jsonl": [parked], "escalations.jsonl": [question]})
    close = FakeCloseEscalation()
    target = _target(records, FakeClock(NOW, {since: timedelta(hours=5)}), close=close)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert close.closed == []


def test_should_drop_the_health_problem_of_an_earlier_session_when_a_lab_agent_starts_again():
    # Arrange
    arrived, started = NOW - timedelta(hours=2), NOW - timedelta(minutes=5)
    item = Record.create(
        "runner",
        "inbox.item",
        "item:dev",
        {"to": DEV, "item": "message", "ref": "r", "summary": "do"},
        arrived,
    )
    key = f"item:{item.id}"
    told = Record.create(
        "runner",
        "obligation.overdue",
        f"{OBLIGATION_KEY}{key}:health",
        {"obligation": key, "owner": DEV, "opened_by": item.id, "action": "health", "attempt": 2},
        NOW - timedelta(hours=1),
    )
    health = FakeHealth([HealthProblem(f"{OBLIGATION_KEY}{key}", "late", NOW - timedelta(hours=1))])
    session = make_session(DEV, Role.DEV, "sid-2", 1, status=SessionStatus.IDLE, started_at=started)
    clock = FakeClock(NOW, {arrived: timedelta(hours=2), started: timedelta(minutes=5)})
    records = FakeRecords({inbox_log(DEV): [item], "obligations.jsonl": [told]})
    target = _target(records, clock, sessions=(session,), health=health)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert list(health.problems()) == []


def _parked_long_ago(story: str = "1-2"):
    """A Story that is parked for five hours, so its owner is late, and a clock that was awake since."""
    since = NOW - timedelta(hours=5)
    parked = Record.create(
        "delivery-manager",
        "run.state-changed",
        f"seed:parked:{story}",
        {"story_id": story, "from": "building", "to": "parked", "lab_id": "lab-1", "sha": "a" * 40},
        since,
    )
    return FakeRecords({f"runs/{story}/state.jsonl": [parked]}), FakeClock(NOW, {since: timedelta(hours=5)})


@pytest.mark.parametrize(
    ("ids", "late"),
    [(("1-2", "1-3"), True), (("1-3",), False), ((), True)],
    ids=["planned", "dropped", "empty"],
)
def test_should_report_a_parked_story_late_only_while_the_plan_holds_it(ids, late):
    # Arrange
    records, clock = _parked_long_ago()
    target = _target(records, clock, plan=FakePlan(ids))

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert bool(_overdue_records(records)) is late


def test_should_keep_a_dropped_story_silent_when_the_plan_does_not_read_later():
    # Arrange
    records, clock = _parked_long_ago()
    plan = FakePlan(("1-3",))
    target = _target(records, clock, plan=plan)
    target.execute(SweepObligationsRequest())
    plan.failure = FactoryError(ErrorCode.UNKNOWN, "the plan did not read")

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert _overdue_records(records) == []
