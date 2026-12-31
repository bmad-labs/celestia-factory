import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.control.usecases.fakes import FakeBus, FakeLocks, FakeSnapshots
from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.commands.park_story_command import ParkStoryCommand
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.delivery.usecases.reconcile_runs_usecase import ReconcileRunsUseCase
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRegistry
from celestia.shared.domain.constants.requests import DONE, REQUESTS_LOG, SUBMITTED
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

STORY = "4-3"
OTHER = "4-4"
LAB = "lab-1"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
NOW_TEXT = "2026-11-03T08:00:00Z"
HEAD = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
LATER = "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
RESULT = "run.build-result"
PR_NUMBER = 51


class DispatchBus(FakeBus):
    """A dispatch that passes answers its presenter, as the handler does; `None` is a refusal."""

    def execute(self, command):
        answer = super().execute(command)
        return answer if isinstance(answer, DispatchPresenter) else DispatchPresenter(command.story_id, True)


REFUSED = "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-4"


class HoldingBus(DispatchBus):
    """A dispatch answered by a live Dev on another Story, as the handler answers `CF602`."""

    def execute(self, command):
        super().execute(command)
        if isinstance(command, DispatchStoryCommand):
            return DispatchPresenter(STORY, False, refused=REFUSED)


class WindowRecords(FakeRecords):
    """`FakeRecords` that answers the run logs `log_paths` names and the records of one path."""

    def __init__(self, runs=None):
        super().__init__()
        self.runs = dict(runs or {})
        self.record_faults: dict[str, list[Exception]] = {}
        self.find_faults: dict[str, list[Exception]] = {}

    def log_paths(self, pattern):
        return list(self.runs)

    def records(self, path):
        pending = self.record_faults.get(path)
        if pending:
            raise pending.pop(0)
        if path == REQUESTS_LOG:
            return super().records(path)
        return list(self.runs.get(path, ()))

    def find_by_request_id(self, path, request_id):
        pending = self.find_faults.get(path)
        if pending:
            raise pending.pop(0)
        return super().find_by_request_id(path, request_id)


@dataclass
class FakeExecuteRequest:
    """The request use case as the loop sees it: the requests it replays, in order."""

    requests: list = field(default_factory=list)
    error: Exception | None = None

    def execute(self, request):
        self.requests.append(request)
        if self.error is not None:
            raise self.error


def _run(story_id, state, lab_id=LAB):
    return Record.create(
        "delivery-manager",
        "run.state-changed",
        f"seed:{story_id}:{state}",
        {"story_id": story_id, "from": None, "to": state, "lab_id": lab_id},
        datetime(2026, 11, 3, 8, 0, tzinfo=UTC),
    )


def _result(story_id=STORY, head=HEAD):
    """A `run.build-result` naming the commit it was read from."""
    return Record.create(
        "runner",
        RESULT,
        f"runner:build:{story_id}:{head[:12]}",
        {"story_id": story_id, "status": "in-review", "head": head},
        datetime(2026, 11, 3, 8, 0, tzinfo=UTC),
    )


@dataclass
class Case:
    records: WindowRecords
    registry: FakeRegistry
    locks: FakeLocks
    process: FakeProcess
    snapshots: FakeSnapshots
    bus: FakeBus
    target: ReconcileRunsUseCase
    execute_request: FakeExecuteRequest

    def run(self):
        return self.target.execute()


def _case(
    runs,
    sessions=(),
    locks=None,
    process=None,
    registry_error=None,
    bus=None,
    snapshots=None,
    git=None,
    home=None,
    requests=(),
    execute_request=None,
    records=None,
):
    records = records or WindowRecords(runs)
    for record in requests:
        records.paths.setdefault(REQUESTS_LOG, []).append(record)
    if registry_error is not None:
        registry = FakeRegistry(sessions)
        registry.sessions = lambda: (_ for _ in ()).throw(registry_error)
    else:
        registry = FakeRegistry(sessions)
    locks = locks or FakeLocks()
    process = process or FakeProcess()
    snapshots = snapshots or FakeSnapshots()
    bus = bus or DispatchBus()
    git = git or FakeGit()
    home = home or FactoryHome(Path("/factory"))
    execute_request = execute_request or FakeExecuteRequest()
    return Case(
        records,
        registry,
        locks,
        process,
        snapshots,
        bus,
        ReconcileRunsUseCase(records, registry, git, locks, process, snapshots, bus, home, execute_request),
        execute_request,
    )


def test_should_dispatch_a_claimed_story_when_no_dev_session_lives():
    # Arrange
    case = _case({f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]})

    # Act
    answer = case.run()

    # Assert
    assert case.bus.commands == [DispatchStoryCommand(STORY, LAB)]
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_dispatch_nothing_when_the_dev_agents_lock_is_held():
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, SESSION, 48211, story_id=STORY)
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        sessions=[session],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_nothing_when_a_live_dev_with_no_story_id_lives():
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, SESSION, 48211)
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        sessions=[session],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_nothing_when_the_dev_agents_pid_names_it():
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, SESSION, 48211, story_id=STORY)
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        sessions=[session],
        process=FakeProcess(commands={48211: f"claude --session-id {SESSION}"}),
    )

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_again_when_the_dev_agents_pid_names_another_session():
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, SESSION, 48211, story_id=STORY)
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        sessions=[session],
        process=FakeProcess(commands={48211: "claude --session-id s-other"}),
    )

    # Act
    answer = case.run()

    # Assert
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_dispatch_nothing_when_the_story_is_past_claimed():
    # Arrange
    runs = {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed"), _run(STORY, "validating")]}
    case = _case(runs)

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_a_building_story_when_no_dev_session_lives():
    # Arrange
    runs = {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed"), _run(STORY, "building")]}
    case = _case(runs)

    # Act
    answer = case.run()

    # Assert
    assert case.bus.commands == [DispatchStoryCommand(STORY, LAB)]
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_dispatch_nothing_when_a_building_story_has_a_build_result():
    # Arrange
    runs = {
        f"runs/{STORY}/state.jsonl": [
            _run(STORY, "claimed"),
            _run(STORY, "building"),
            _result(),
        ]
    }
    case = _case(runs, git=FakeGit(refs={"HEAD": HEAD}))

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_the_story_when_the_worktree_head_moved_past_the_build_result():
    # Arrange
    runs = {
        f"runs/{STORY}/state.jsonl": [
            _run(STORY, "claimed"),
            _run(STORY, "building"),
            _result(head=LATER),
        ]
    }
    case = _case(runs, git=FakeGit(refs={"HEAD": HEAD}))

    # Act
    answer = case.run()

    # Assert
    assert case.bus.commands == [DispatchStoryCommand(STORY, LAB)]
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_dispatch_a_building_story_when_a_new_claim_follows_its_build_result():
    # Arrange
    runs = {
        f"runs/{STORY}/state.jsonl": [
            _run(STORY, "claimed"),
            _run(STORY, "building"),
            _result(),
            _run(STORY, "claimed", lab_id="lab-2"),
            _run(STORY, "building", lab_id="lab-2"),
        ]
    }
    case = _case(runs)

    # Act
    answer = case.run()

    # Assert
    assert case.bus.commands == [DispatchStoryCommand(STORY, "lab-2")]
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_dispatch_nothing_when_a_building_storys_dev_session_lives():
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, SESSION, 48211, story_id=STORY)
    runs = {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed"), _run(STORY, "building")]}
    case = _case(runs, sessions=[session], locks=FakeLocks(held={SESSION}))

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_the_story_while_another_storys_dev_lives():
    # Arrange
    other = make_session("lab-1-dev", Role.DEV, SESSION, 48211, story_id=OTHER)
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        sessions=[other],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    answer = case.run()

    # Assert
    assert case.bus.commands == [DispatchStoryCommand(STORY, LAB)]
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_dispatch_the_story_when_only_the_labs_validator_lives():
    # Arrange
    validator = make_session("lab-1-validator", Role.VALIDATOR, SESSION, 48211)
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        sessions=[validator],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    answer = case.run()

    # Assert
    assert case.bus.commands == [DispatchStoryCommand(STORY, LAB)]
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_count_nothing_when_the_handler_answers_none_for_a_refused_dispatch():
    # Arrange
    class RefusingBus(DispatchBus):
        def execute(self, command):
            super().execute(command)

    case = _case({f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]}, bus=RefusingBus())

    # Act
    answer = case.run()

    # Assert
    assert (len(case.bus.commands), answer.to_data()) == (1, {"dispatched": []})


def test_should_park_a_claimed_run_when_the_dispatch_answers_a_refusal():
    # Arrange: the reconcile retry sees the same refusal the claim path would have seen.
    seed = _run(STORY, "claimed")
    case = _case({f"runs/{STORY}/state.jsonl": [seed]}, bus=HoldingBus())

    # Act
    answer = case.run()

    # Assert
    parked = next(record for path, record in case.records.appended if path == f"runs/{STORY}/state.jsonl")
    item = next(record for path, record in case.records.appended if path.endswith("inbox.jsonl"))
    assert (parked.fields["from"], parked.fields["to"]) == ("claimed", "parked")
    assert parked.fields["reason"] == f"the dispatch was refused: {REFUSED}"
    assert parked.request_id == f"runner:park:{STORY}:{seed.id}"
    assert (item.request_id, item.fields["item"]) == (f"runner:park-item:{STORY}:{seed.id}", "notice")
    assert ParkStoryCommand(STORY, LAB) in case.bus.commands
    assert WakeAgentCommand("delivery-manager", "notice") in case.bus.commands
    assert answer.to_data() == {"dispatched": []}


def test_should_keep_the_next_story_when_a_run_log_does_not_read(caplog):
    # Arrange: one run log is torn; the other Story still dispatches in the same pass.
    runs = {
        f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")],
        f"runs/{OTHER}/state.jsonl": [_run(OTHER, "claimed")],
    }
    case = _case(runs)
    case.records.record_faults[f"runs/{STORY}/state.jsonl"] = [OSError("the log is torn")]

    # Act
    with caplog.at_level(logging.WARNING):
        answer = case.run()

    # Assert
    assert [command.story_id for command in case.bus.commands] == [OTHER]
    assert answer.to_data() == {"dispatched": [OTHER]}
    assert "the log is torn" in caplog.text


@pytest.mark.parametrize("fault", [KeyError("no such log"), ValueError("a bad index")])
def test_should_keep_the_next_story_when_the_run_log_raises_a_value_fault(fault, caplog):
    # Arrange: the store answers a non-OS fault; the pass skips that Story and keeps going.
    runs = {
        f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")],
        f"runs/{OTHER}/state.jsonl": [_run(OTHER, "claimed")],
    }
    case = _case(runs)
    case.records.record_faults[f"runs/{STORY}/state.jsonl"] = [fault]

    # Act
    with caplog.at_level(logging.WARNING):
        answer = case.run()

    # Assert
    assert [command.story_id for command in case.bus.commands] == [OTHER]
    assert answer.to_data() == {"dispatched": [OTHER]}


def test_should_park_on_the_next_pass_when_the_park_move_append_fails(caplog):
    # Arrange: the notice lands, the park move append fails once; the next pass writes the move.
    seed = _run(STORY, "claimed")
    case = _case({f"runs/{STORY}/state.jsonl": [seed]}, bus=HoldingBus())
    case.records.failures[f"runs/{STORY}/state.jsonl"] = [OSError("the disk is full")]

    # Act
    with caplog.at_level(logging.WARNING):
        case.run()

    # Assert: no park command for a move that was not written.
    assert ParkStoryCommand(STORY, LAB) not in case.bus.commands

    # Act: the next pass writes the move and sends the park once.
    case.run()

    # Assert
    moves = [
        record
        for path, record in case.records.appended
        if path == f"runs/{STORY}/state.jsonl" and record.fields.get("to") == "parked"
    ]
    items = [record for path, record in case.records.appended if path.endswith("inbox.jsonl")]
    assert (len(moves), len(items)) == (1, 1)
    assert case.bus.commands.count(ParkStoryCommand(STORY, LAB)) == 1
    assert "the disk is full" in caplog.text


class FoldingNoticeStore(WindowRecords):
    """The window store whose notice lookup misses and whose append folds an existing record."""

    def __init__(self, runs, folded):
        super().__init__(runs)
        self._folded = folded

    def append(self, path, record):
        if path == "agents/delivery-manager/inbox.jsonl":
            return self._folded
        return super().append(path, record)

    def find_by_request_id(self, path, request_id):
        if path == "agents/delivery-manager/inbox.jsonl":
            return None
        return super().find_by_request_id(path, request_id)


def test_should_park_when_the_notice_append_folds_an_existing_item():
    # Arrange: the lookup misses but the store folds the keyed notice, so it is already written.
    folded = Record.create(
        "runner",
        "inbox.item",
        "already:written",
        {"to": "delivery-manager", "item": "notice", "ref": "claim", "summary": "already rung"},
        datetime(2026, 11, 3, 8, 0, tzinfo=UTC),
    )
    runs = {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]}
    records = FoldingNoticeStore(runs, folded)
    case = _case(runs, bus=HoldingBus(), records=records)

    # Act
    case.run()

    # Assert: the park proceeds and no second wake is sent for the folded notice.
    moves = [
        record
        for path, record in records.appended
        if path == f"runs/{STORY}/state.jsonl" and record.fields.get("to") == "parked"
    ]
    assert len(moves) == 1
    assert ParkStoryCommand(STORY, LAB) in case.bus.commands
    assert WakeAgentCommand("delivery-manager", "notice") not in case.bus.commands


def test_should_leave_the_claim_when_the_park_record_cannot_be_read(caplog):
    # Arrange: the notice is written, then the state lookup fails; the next pass parks once.
    seed = _run(STORY, "claimed")
    case = _case({f"runs/{STORY}/state.jsonl": [seed]}, bus=HoldingBus())
    case.records.find_faults[f"runs/{STORY}/state.jsonl"] = [OSError("the index is torn")]

    # Act
    with caplog.at_level(logging.WARNING):
        first = case.run()
    second = case.run()

    # Assert
    moves = [
        record
        for path, record in case.records.appended
        if path == f"runs/{STORY}/state.jsonl" and record.fields.get("to") == "parked"
    ]
    items = [record for path, record in case.records.appended if path.endswith("inbox.jsonl")]
    assert first.to_data() == {"dispatched": []}
    assert (len(moves), len(items)) == (1, 1)
    assert second.to_data() == {"dispatched": []}
    assert "the index is torn" in caplog.text


def test_should_leave_the_claim_when_the_park_notice_cannot_be_read(caplog):
    # Arrange: the DM inbox lookup fails; nothing is written, and the next pass writes both.
    seed = _run(STORY, "claimed")
    case = _case({f"runs/{STORY}/state.jsonl": [seed]}, bus=HoldingBus())
    case.records.find_faults["agents/delivery-manager/inbox.jsonl"] = [OSError("the inbox is torn")]

    # Act
    with caplog.at_level(logging.WARNING):
        case.run()
    case.run()

    # Assert
    moves = [
        record
        for path, record in case.records.appended
        if path == f"runs/{STORY}/state.jsonl" and record.fields.get("to") == "parked"
    ]
    items = [record for path, record in case.records.appended if path.endswith("inbox.jsonl")]
    assert (len(moves), len(items)) == (1, 1)
    assert "the inbox is torn" in caplog.text


def test_should_park_on_the_next_pass_when_the_notice_append_fails(caplog):
    # Arrange: the notice write is the first park write; a failed write leaves the run claimed.
    seed = _run(STORY, "claimed")
    case = _case({f"runs/{STORY}/state.jsonl": [seed]}, bus=HoldingBus())
    case.records.failures["agents/delivery-manager/inbox.jsonl"] = [OSError("the disk is full")]

    # Act
    with caplog.at_level(logging.WARNING):
        case.run()
    case.run()

    # Assert
    moves = [
        record
        for path, record in case.records.appended
        if path == f"runs/{STORY}/state.jsonl" and record.fields.get("to") == "parked"
    ]
    items = [record for path, record in case.records.appended if path.endswith("inbox.jsonl")]
    assert (len(moves), len(items)) == (1, 1)
    assert "the disk is full" in caplog.text


def test_should_dispatch_every_claimed_story_when_two_hold_no_session():
    # Arrange
    runs = {
        f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")],
        f"runs/{OTHER}/state.jsonl": [_run(OTHER, "claimed")],
    }
    case = _case(runs)

    # Act
    answer = case.run()

    # Assert
    assert [command.story_id for command in case.bus.commands] == [STORY, OTHER]
    assert answer.to_data() == {"dispatched": [STORY, OTHER]}


def test_should_keep_the_next_story_when_one_dispatch_is_refused():
    # Arrange
    runs = {
        f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")],
        f"runs/{OTHER}/state.jsonl": [_run(OTHER, "claimed")],
    }
    case = _case(runs)
    case.bus.failures = [None, FactoryError(ErrorCode.UNKNOWN, "the work clone is locked")]

    # Act
    answer = case.run()

    # Assert
    assert (len(case.bus.commands), answer.to_data()) == (2, {"dispatched": [STORY]})


def test_should_dispatch_nothing_when_the_registry_does_not_read():
    # Arrange
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        registry_error=FactoryError(ErrorCode.UNKNOWN, "the registry is corrupt"),
    )

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_the_story_when_only_another_roles_session_names_it():
    # Arrange
    validator = make_session("lab-1-validator", Role.VALIDATOR, SESSION, 48211, story_id=STORY)
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        sessions=[validator],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    answer = case.run()

    # Assert
    assert case.bus.commands == [DispatchStoryCommand(STORY, LAB)]
    assert answer.to_data() == {"dispatched": [STORY]}


def test_should_dispatch_nothing_when_the_factory_is_paused():
    # Arrange
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        snapshots=FakeSnapshots({"control.json": {"paused": True, "holds": [], "updated_at": NOW_TEXT}}),
    )

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


def test_should_dispatch_nothing_when_the_control_file_does_not_read():
    # Arrange
    case = _case(
        {f"runs/{STORY}/state.jsonl": [_run(STORY, "claimed")]},
        snapshots=FakeSnapshots(error=OSError("the disk is unreadable")),
    )

    # Act
    answer = case.run()

    # Assert
    assert (case.bus.commands, answer.to_data()) == ([], {"dispatched": []})


MERGE_FIELDS = {
    "action": "merge",
    "story_id": "5-7",
    "pr": 51,
    "sha": HEAD,
    "work_unit": None,
}


def _submitted(request_id="delivery-manager:request:merge:51:3f9a1c2b7d4e", **changes):
    fields = dict(MERGE_FIELDS)
    fields.update(changes)
    return Record.create("delivery-manager", SUBMITTED, request_id, fields, _now())


def _outcome(kind, request_id, **changes):
    fields = {"request_ref": request_id, "action": "merge"}
    fields.update(changes)
    return Record.create("runner", kind, f"runner:{kind}:{request_id}", fields, _now())


def _now():
    return datetime(2026, 11, 5, 9, 0, tzinfo=UTC)


def test_should_replay_a_submitted_request_no_outcome_names():
    # Arrange
    request = _submitted()

    # Act
    case = _case({}, requests=[request])
    case.run()

    # Assert
    [replayed] = case.execute_request.requests
    assert (replayed.request_id, replayed.action, replayed.story_id, replayed.pr) == (
        request.request_id,
        "merge",
        "5-7",
        PR_NUMBER,
    )


def test_should_replay_a_lab_create_with_its_pronouns_when_no_outcome_names_it():
    # Arrange
    request = _submitted(
        request_id="delivery-manager:request:lab-create:epic-1",
        action="lab-create",
        story_id=None,
        pr=None,
        sha=None,
        lab_id="lab-1",
        work_unit="epic-1",
        names={"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"},
        dev_pronouns="she/her",
        validator_pronouns="he/him",
    )

    # Act
    case = _case({}, requests=[request])
    case.run()

    # Assert
    [replayed] = case.execute_request.requests
    assert replayed.names == {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "she/her"},
        "validator": {"name": "Ganyu", "pronouns": "he/him"},
    }
    assert replayed.carry_pronouns is True


def test_should_replay_an_old_lab_create_without_pronouns_when_no_outcome_names_it():
    # Arrange
    request = _submitted(
        request_id="delivery-manager:request:lab-create:epic-1",
        action="lab-create",
        story_id=None,
        pr=None,
        sha=None,
        lab_id="lab-1",
        work_unit="epic-1",
        names={"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"},
    )

    # Act
    case = _case({}, requests=[request])
    case.run()

    # Assert
    [replayed] = case.execute_request.requests
    assert replayed.names == {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}
    assert replayed.carry_pronouns is False


def test_should_name_the_action_when_a_replay_is_refused(caplog):
    # Arrange
    request = _submitted()
    execute_request = FakeExecuteRequest(error=FactoryError(ErrorCode.UNKNOWN, "nothing answered"))
    case = _case({}, requests=[request], execute_request=execute_request)

    # Act
    with caplog.at_level(logging.WARNING):
        case.run()

    # Assert
    assert request.id in caplog.text
    assert "merge" in caplog.text
    assert "nothing answered" in caplog.text


def test_should_replay_nothing_when_an_outcome_names_the_request():
    # Arrange
    request = _submitted()
    done = _outcome(DONE, request.id, outcome="merged")

    # Act
    case = _case({}, requests=[request, done])
    case.run()

    # Assert
    assert (case.execute_request.requests, done.fields["request_ref"]) == ([], request.id)


def test_should_replay_nothing_when_the_action_is_not_built():
    # Arrange
    request = _submitted(action="announce-release", story_id=None, pr=None, sha=None)

    # Act
    case = _case({}, requests=[request])
    case.run()

    # Assert
    assert case.execute_request.requests == []


def test_should_replay_nothing_when_the_factory_is_paused():
    # Arrange
    request = _submitted()

    # Act
    case = _case(
        {},
        requests=[request],
        snapshots=FakeSnapshots({"control.json": {"paused": True, "holds": [], "updated_at": NOW_TEXT}}),
    )
    case.run()

    # Assert
    assert case.execute_request.requests == []


def test_should_keep_the_next_request_when_one_replay_raises():
    # Arrange
    first = _submitted("delivery-manager:request:merge:51:aaaaaaaaaaaa")
    second = _submitted("delivery-manager:request:merge:52:bbbbbbbbbbbb", pr=52, sha=LATER)
    execute_request = FakeExecuteRequest()

    def execute(request):
        execute_request.requests.append(request)
        if len(execute_request.requests) == 1:
            raise FactoryError(ErrorCode.UNKNOWN, "the work clone is locked")

    execute_request.execute = execute

    # Act
    case = _case({}, requests=[first, second], execute_request=execute_request)
    case.run()

    # Assert
    assert [request.pr for request in execute_request.requests] == [51, 52]


def test_should_replay_a_merge_proposal_as_the_director_when_no_outcome_names_it():
    # Arrange
    fields = {"action": "merge-proposal", "pr": 141, "sha": "a" * 40, "change": "New", "reason": "Asked"}
    request = Record.create("operations-director", SUBMITTED, "operations-director:request:1", fields, _now())

    # Act
    case = _case({}, requests=[request])
    case.run()

    # Assert
    [replayed] = case.execute_request.requests
    assert (replayed.agent_id, replayed.role) == ("operations-director", Role.OPERATIONS_DIRECTOR)
    assert [(entry.change, entry.reason) for entry in replayed.changes] == [("New", "Asked")]
    assert replayed.submitted_fields() == fields


def test_should_replay_every_change_when_the_record_holds_a_list():
    # Arrange
    changes = [{"change": "New", "reason": "Asked"}, {"change": "Newer", "reason": "Asked again"}]
    fields = {"action": "merge-proposal", "pr": 141, "sha": "a" * 40, "changes": changes}
    request = Record.create("operations-director", SUBMITTED, "operations-director:request:2", fields, _now())

    # Act
    case = _case({}, requests=[request])
    case.run()

    # Assert
    [replayed] = case.execute_request.requests
    assert replayed.submitted_fields() == fields
