"""Story 9.20: the obligation sweep (AD-26, FR-17, FR-27)."""

from datetime import UTC, datetime, timedelta
from fnmatch import fnmatch
from types import SimpleNamespace

from celestia.modules.clocks.models.requests.sweep_obligations_request import (
    SweepObligationsRequest,
)
from celestia.modules.clocks.usecases.sweep_obligations_usecase import SweepObligationsUseCase
from celestia.shared.common.utils.dispatch_refusals import DispatchRefusals
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.health_digest import OBLIGATION_KEY, OBLIGATION_OVERDUE
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 12, 6, 2, 51, tzinfo=UTC)
STORY = "todo-cli.1"
LAB = "lab-1"
DEV = "lab-1-dev"
VALIDATOR = "lab-1-validator"
SHA = "d049ace9091d7145527d80fae22c4fb1d1abad43"
VALIDATING_ID = "01a24939-546a-76a7-8299-9057865b81a1"
VALIDATING_KEY = f"run:{STORY}:validating:{VALIDATING_ID}"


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


class FakeRecords:
    """The record store with the real request-id contract and fnmatch over the live logs."""

    def __init__(self, seeded=None, append_errors=None) -> None:
        self.paths = {path: list(records) for path, records in (seeded or {}).items()}
        self.append_errors = dict(append_errors or {})
        self.appended: list[tuple[str, Record]] = []
        self._first: dict[tuple[str, str], Record] = {}

    def append(self, path, record):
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

    def records(self, path):
        return list(self.paths.get(path, ()))

    def tail(self, path, count):
        return self.records(path)[-count:]

    def log_paths(self, pattern):
        return tuple(path for path in self.paths if fnmatch(path, pattern))

    def find_by_request_id(self, path, request_id):
        return self._first.get((path, request_id))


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

    def execute(self, command):
        self.commands.append(command)


class FakeConfig:
    def __init__(self, settings: TimeoutSettings | None = None) -> None:
        self.settings = settings or TimeoutSettings()

    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(timeouts=self.settings))


class FakeRegistry:
    def __init__(self, sessions=()) -> None:
        self.registered = list(sessions)

    def sessions(self):
        return self.registered


def _record_id(prefix: str, number: int) -> str:
    return f"01a24930-{prefix}-7000-8000-{number:012d}"


def _move(to: str, at: datetime, record_id: str, sha: str | None = None) -> Record:
    fields: dict[str, object] = {"story_id": STORY, "to": to, "lab_id": LAB}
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


def _heldout(at: datetime) -> Record:
    return Record.create(
        VALIDATOR,
        "holdout.result",
        f"holdout:{at.isoformat()}",
        {"story_id": STORY, "target": "story", "scenario_id": "HS-1", "sha": SHA, "result": "pass"},
        at,
    )


def _r10_seed() -> dict[str, list[Record]]:
    """The R10 evidence: the validation pass, the Validator's message, and the DM's answer."""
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


def _target(records, clock, sessions=(), health=None, bus=None, refusals=None, settings=None):
    return SweepObligationsUseCase(
        records,
        FakeRegistry(sessions),
        health or FakeHealth(),
        FakeConfig(settings),
        bus or FakeBus(),
        clock,
        refusals or DispatchRefusals(),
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
            OBLIGATION_OVERDUE,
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
            OBLIGATION_OVERDUE,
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
    assert command.request_id == f"{OBLIGATION_KEY}{VALIDATING_KEY}:escalation"
    assert command.story_id == STORY
    assert [record.fields["action"] for record in _overdue_records(records)] == ["escalation"]


def test_should_write_nothing_twice_when_the_loop_replays():
    # Arrange
    state = _validating_logs()
    records = FakeRecords(state)
    opened_at = datetime.fromisoformat(state[f"runs/{STORY}/state.jsonl"][1].time)
    clock = FakeClock(NOW, {opened_at: timedelta(minutes=30)})
    sessions = (make_session(VALIDATOR, Role.VALIDATOR, "sid", 1, status=SessionStatus.IDLE),)
    target = _target(records, clock, sessions=sessions)

    # Act
    target.execute(SweepObligationsRequest())
    after_first = len(records.appended), len(_overdue_records(records))
    target.execute(SweepObligationsRequest())

    # Assert
    assert (len(records.appended), len(_overdue_records(records))) == after_first == (2, 1)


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
    target = _target(records, clock)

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
        record for record in _overdue_records(records) if VALIDATING_KEY == record.fields["obligation"]
    ] == []


def test_should_not_ring_a_claimed_row_when_a_restart_cleared_its_refusal_count():
    # Arrange
    records = FakeRecords(
        {f"runs/{STORY}/state.jsonl": [_move("claimed", NOW - timedelta(minutes=30), _record_id("c0d9", 1))]}
    )
    clock = FakeClock(NOW, {NOW - timedelta(minutes=30): timedelta(minutes=30)})
    refusals = DispatchRefusals()
    refusals.refused(STORY)
    refusals.refused(STORY)
    refusals.dispatched(STORY)
    target = _target(records, clock, refusals=refusals)

    # Act
    target.execute(SweepObligationsRequest())

    # Assert
    assert [
        record for record in _overdue_records(records) if ":claimed:" in record.fields["obligation"]
    ] == []
