from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.control.usecases.fakes import FakeBus, FakeLocks, FakeSnapshots
from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.delivery.usecases.reconcile_runs_usecase import ReconcileRunsUseCase
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRegistry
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


class DispatchBus(FakeBus):
    """A dispatch that passes answers its presenter, as the handler does; `None` is a refusal."""

    def execute(self, command):
        answer = super().execute(command)
        return answer if isinstance(answer, DispatchPresenter) else DispatchPresenter(command.story_id, True)


class WindowRecords(FakeRecords):
    """`FakeRecords` that answers the run logs `log_paths` names and the records of one path."""

    def __init__(self, runs=None):
        super().__init__()
        self.runs = dict(runs or {})

    def log_paths(self, pattern):
        return list(self.runs)

    def records(self, path):
        return list(self.runs.get(path, ()))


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
):
    records = WindowRecords(runs)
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
    return Case(
        records,
        registry,
        locks,
        process,
        snapshots,
        bus,
        ReconcileRunsUseCase(records, registry, git, locks, process, snapshots, bus, home),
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
