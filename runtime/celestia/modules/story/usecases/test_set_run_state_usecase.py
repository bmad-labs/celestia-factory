import json
import logging
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand
from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.commands.park_story_command import ParkStoryCommand
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.metering.models.requests.record_run_cost_request import RecordRunCostRequest
from celestia.modules.metering.usecases.fakes import FakeMeters
from celestia.modules.metering.usecases.record_run_cost_usecase import RecordRunCostUseCase
from celestia.modules.observing.usecases.fakes import FakeHealth
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeEpicRestarts
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.usecases.set_run_state_usecase import SetRunStateUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.entities.epic_restart_ask import EpicRestartAsk
from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.rules.plan_lookahead import next_unit_request_id
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN_PATH = DEFAULT_LAYOUT.plan_index

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DEV = Caller("lab-1-dev", Role.DEV, "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
REVIEW_LEAD = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "2c3d4e5f-6a7b-4c8d-9e0f-1a2b3c4d5e6f")
STAGING = "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"
APPROVED = "0199a6f0-0310-7000-8000-000000000310"
SHA = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e"
VALIDATED_SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
DOC = ".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
LAB = "lab-1"
STORY = "4-2"
LOCK = "4-1"
OTHER = "4-3"
PLAN = f"""\
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: {APPROVED}
stories:
  - id: 4-1
    unit: epic-4
    title: Create and close named Labs
    kind: feature
    depends_on: []
    touches: ["src/labs/**"]
    blueprint_refs:
      - doc: {DOC}
        anchor: story-4-1
        sha256: {SHA}
  - id: 4-2
    unit: epic-4
    title: Claim the next ready Story
    kind: feature
    depends_on: ["4-1"]
    touches: ["src/story/**"]
    blueprint_refs:
      - doc: {DOC}
        anchor: story-4-2
        sha256: {SHA}
  - id: 4-3
    unit: epic-4
    title: Dispatch a fresh Dev Agent
    kind: feature
    depends_on: []
    touches: ["src/**"]
    blueprint_refs:
      - doc: {DOC}
        anchor: story-4-3
        sha256: {SHA}
"""
SPECS = {
    ".ai-aftifacts/implementation-artifacts/spec-4-1-create-labs.md": "done",
    ".ai-aftifacts/implementation-artifacts/spec-4-2-claim.md": "ready-for-dev",
    ".ai-aftifacts/implementation-artifacts/spec-4-3-dispatch.md": "ready-for-dev",
}


@dataclass
class FakeSnapshots:
    """`control.json` and `budget.json` as the runner wrote them; a name the test leaves out is absent."""

    documents: dict = field(default_factory=dict)
    broken: dict = field(default_factory=dict)

    def read(self, name):
        if name in self.broken:
            raise self.broken[name]
        return self.documents.get(name)

    def replace(self, name, document):
        self.documents[name] = dict(document)


@dataclass
class FakeChecks:
    """`GitHubApi.check_runs`: the checks of the one SHA, and every SHA the move asked about."""

    checks: tuple = ()
    repo_checks: tuple = ()
    asked: list = field(default_factory=list)

    def check_runs(self, sha):
        self.asked.append(sha)
        return self.checks

    def repo_check_runs(self, sha):
        return self.repo_checks


class AnsweringBus(FakeBus):
    """A bus whose dispatch answers one presenter; every other command answers nothing."""

    def __init__(self, answer) -> None:
        super().__init__()
        self.answer = answer

    def execute(self, command):
        super().execute(command)
        return self.answer if isinstance(command, DispatchStoryCommand) else None


class RaisingDispatchBus(FakeBus):
    """A bus whose dispatch raises one error; every other command answers as `FakeBus` does."""

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    def execute(self, command):
        if isinstance(command, DispatchStoryCommand):
            self.commands.append(command)
            raise self.error
        return super().execute(command)


@dataclass
class World:
    records: JsonlRecordRepository
    snapshots: FakeSnapshots
    git: FakeGit
    bus: FakeBus
    github: FakeChecks
    target: SetRunStateUseCase


def _world(
    tmp_path,
    *,
    plan=PLAN,
    approved_by=APPROVED,
    lock_status="done",
    documents=None,
    broken=None,
    staging=STAGING,
    main=None,
    bus=None,
    checks=(),
    plan_repository=None,
    records=None,
    pending=None,
    main_branch=None,
) -> World:
    staging_tree = tmp_path / "merge"
    path = staging_tree / PLAN_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    text = plan.replace(
        f"    approved_by: {APPROVED}\n", "" if approved_by is None else f"    approved_by: {approved_by}\n"
    )
    path.write_text(text)
    for relative, status in SPECS.items():
        spec = staging_tree / relative
        spec.parent.mkdir(parents=True, exist_ok=True)
        named = lock_status if relative.endswith("spec-4-1-create-labs.md") else status
        spec.write_text(f"---\ntitle: A Story\nstatus: {named}\n---\n\n# A Story\n", encoding="utf-8")
    records = records or JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )
    snapshots = FakeSnapshots(dict(documents or {}), dict(broken or {}))
    git = FakeGit(refs={"origin/staging": staging} if staging is not None else {})
    main_branch = main_branch or MainBranch()
    if main is not None:
        git.refs[main_branch.remote] = main
    bus = bus or FakeBus()
    github = FakeChecks(tuple(checks))
    target = SetRunStateUseCase(
        git,
        tmp_path / "gate",
        plan_repository or YamlPlanRepository(staging_tree, PyYamlParser(), JsonschemaValidator()),
        records,
        snapshots,
        bus,
        github,
        pending if pending is not None else FakeEpicRestarts(),
        lambda: NOW,
        main_branch=main_branch,
    )
    return World(records, snapshots, git, bus, github, target)


def _request(**changes) -> SetRunStateRequest:
    params = {
        "request_id": "delivery-manager:run:4-2:claimed:1",
        "story_id": STORY,
        "to": "claimed",
        "lab_id": LAB,
    }
    params.update(changes)
    return SetRunStateRequest.from_params(params, DM)


def _cost(state, request_id) -> RecordRunCostCommand:
    """The reading each move asks for, keyed by the move's own request id."""
    return RecordRunCostCommand(STORY, state, request_id)


def _dev(to, request_id) -> SetRunStateRequest:
    """A Dev Agent's own move of the Story it builds."""
    return SetRunStateRequest.from_params({"request_id": request_id, "story_id": STORY, "to": to}, DEV)


def _state_records(world, story_id=STORY):
    return world.records.records(f"runs/{story_id}/state.jsonl")


def _seed_run(world, story_id, state, lab_id, **fields):
    """A Story already in a run state, as an earlier move wrote it."""
    content = {"story_id": story_id, "from": None, "to": state, **fields}
    if state == "claimed":
        content.update(lab_id=lab_id, sha=STAGING)
    record = Record.create("delivery-manager", "run.state-changed", f"seed:{story_id}:{state}", content, NOW)
    return world.records.append(f"runs/{story_id}/state.jsonl", record)


def _seed_escalation(world, story_id=STORY, kind="rescue", status="open"):
    """The Escalation a DM opened on a Story, as the help module writes it after the issue exists."""
    content = {
        "issue": 57,
        "escalation_kind": kind,
        "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?",
        "context": "PR 42 failed review 5 times.",
        "options": ["Unlock after 15 minutes", "Admin unlocks only"],
        "recommendation": "Unlock after 15 minutes",
        "default": f"Story {story_id} waits; other Stories go on",
        "default_safe": False,
        "deadline": "2026-11-03T09:00:00Z",
        "story_id": story_id,
        "pr": 42,
    }
    opened = Record.create(
        "delivery-manager", "escalation.opened", f"seed:escalation:{story_id}", content, NOW
    )
    world.records.append("escalations.jsonl", opened)
    if status == "answered":
        world.records.append(
            "escalations.jsonl",
            Record.create(
                "delivery-manager",
                "escalation.answered",
                f"seed:escalation:{story_id}:answer",
                {"escalation_id": opened.id, "decision_id": "0199a6f0-0410-7000-8000-000000000410"},
                NOW,
            ),
        )
    elif status == "default-used":
        world.records.append(
            "escalations.jsonl",
            Record.create(
                "runner",
                "escalation.default-used",
                f"seed:escalation:{story_id}:default",
                {"escalation_id": opened.id, "default": "Story 4-2 waits", "awake_hours": 24.0},
                NOW,
            ),
        )
    elif status == "closed":
        world.records.append(
            "escalations.jsonl",
            Record.create(
                "delivery-manager",
                "escalation.closed",
                f"seed:escalation:{story_id}:close",
                {"escalation_id": opened.id, "outcome": "the Lab resumed"},
                NOW,
            ),
        )
    return opened


def _seed_damaged_escalation(tmp_path):
    """One `escalation.opened` line the store would refuse, as a cut or older write leaves it."""
    log = tmp_path / "factory" / "escalations.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "id": "0199a6f0-0550-7000-8000-000000000599",
        "time": "2026-11-04T09:00:00.000Z",
        "agent": "delivery-manager",
        "kind": "escalation.opened",
        "request_id": "seed:escalation:broken",
        "issue": "not a number",
    }
    with log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(line) + "\n")


def _seed_holdout(world, scenario_id, result, sha=VALIDATED_SHA):
    """One Holdout Scenario result the App Validator recorded at `sha`."""
    content = {
        "target": "story",
        "scenario_id": scenario_id,
        "sha": sha,
        "result": result,
        "story_id": STORY,
    }
    record = Record.create(
        "lab-1-validator", "holdout.result", f"seed:holdout:{scenario_id}:{sha}:{result}", content, NOW
    )
    return world.records.append(f"runs/{STORY}/holdouts.jsonl", record)


def _reviewing(**changes) -> SetRunStateRequest:
    """The Review Lead's move of the Story it reviews at the SHA the Validator took."""
    params = {
        "request_id": "review-lead:run:4-2:reviewing",
        "story_id": STORY,
        "to": "reviewing",
        "sha": VALIDATED_SHA,
    }
    params.update(changes)
    return SetRunStateRequest.from_params(params, REVIEW_LEAD)


def test_should_write_one_claimed_move_when_every_check_passes(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    presented = world.target.execute(_request())

    # Assert
    [record] = _state_records(world)
    assert presented.to_data() == {"record_id": record.id, "from": None, "to": "claimed"}
    assert record.fields == {
        "story_id": STORY,
        "from": None,
        "to": "claimed",
        "lab_id": LAB,
        "sha": STAGING,
        "lab_loop": 0,
        "review_cycle": 0,
    }


def test_should_record_the_origin_main_commit_when_a_setup_story_is_claimed(tmp_path):
    # Arrange
    main = "d" * 40
    setup_plan = PLAN.replace(
        "    title: Claim the next ready Story\n    kind: feature",
        "    title: Claim the next ready Story\n    kind: setup",
    )
    world = _world(tmp_path, plan=setup_plan, main=main)

    # Act
    world.target.execute(_request())

    # Assert
    [record] = _state_records(world)
    assert record.fields["sha"] == main


def test_should_record_the_configured_branch_commit_when_a_setup_story_is_claimed(tmp_path):
    # Arrange
    idea = "e" * 40
    setup_plan = PLAN.replace(
        "    title: Claim the next ready Story\n    kind: feature",
        "    title: Claim the next ready Story\n    kind: setup",
    )
    world = _world(tmp_path, plan=setup_plan, main=idea, main_branch=MainBranch("idea/x"))
    world.git.refs["origin/main"] = "d" * 40

    # Act
    world.target.execute(_request())

    # Assert
    [record] = _state_records(world)
    assert record.fields["sha"] == idea


def test_should_stamp_the_move_with_the_caller_when_the_dm_claims(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_request())

    # Assert
    [record] = _state_records(world)
    assert (record.agent, record.request_id) == ("delivery-manager", "delivery-manager:run:4-2:claimed:1")


def test_should_send_the_dispatch_when_the_claim_is_written(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_request())

    # Assert
    assert world.bus.commands == [
        _cost("claimed", "delivery-manager:run:4-2:claimed:1"),
        DispatchStoryCommand(STORY, LAB),
    ]


def test_should_complete_the_dispatch_before_the_claim_answers(tmp_path):
    # Arrange
    finished = []

    class FinishingBus(FakeBus):
        def execute(self, command):
            answer = super().execute(command)
            finished.append(command)
            return answer

    world = _world(tmp_path, bus=FinishingBus())

    # Act
    presented = world.target.execute(_request())

    # Assert
    assert presented.to_data()["to"] == "claimed"
    assert finished == [
        _cost("claimed", "delivery-manager:run:4-2:claimed:1"),
        DispatchStoryCommand(STORY, LAB),
    ]


def test_should_keep_the_claim_and_not_raise_when_the_dispatch_is_refused(tmp_path, caplog):
    # Arrange
    world = _world(tmp_path)
    world.bus.failures = [FactoryError(ErrorCode.CONFIG_INVALID, "settings/dev.json is missing")]

    # Act
    presented = world.target.execute(_request())

    # Assert
    assert (presented.to_data()["to"], len(_state_records(world))) == ("claimed", 1)
    assert "settings/dev.json is missing" in caplog.text


def test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live(tmp_path):
    # Arrange: J3's shape: 4-2 is claimed while the Lab's Dev is live on another Story.
    refused = (
        "Lab lab-1 holds a live Dev Agent session sid-2 on Story todo-cli.2; "
        "wait for it to end before dispatching 4-2"
    )
    bus = AnsweringBus(DispatchPresenter(STORY, False, refused=refused))
    world = _world(tmp_path, bus=bus)

    # Act
    world.target.execute(_request())

    # Assert
    claim, park = _state_records(world)
    assert (park.agent, park.fields["from"], park.fields["to"]) == ("runner", "claimed", "parked")
    assert park.fields["reason"] == f"the dispatch was refused: {refused}"
    assert park.request_id == f"runner:park:{STORY}:{claim.id}"
    [item] = _dm_items(world)
    assert (item.request_id, item.fields["item"]) == (f"runner:park-item:{STORY}:{claim.id}", "notice")
    assert "todo-cli.2" in item.fields["summary"]
    assert ParkStoryCommand(STORY, LAB) in world.bus.commands
    assert WakeAgentCommand("delivery-manager", "notice") in world.bus.commands


def test_should_not_park_when_the_storys_own_dev_is_live(tmp_path, caplog):
    # Arrange: J2's CF602 is this Story's own Dev; the claim waits for the deadline, no park (D3).
    refused = FactoryError(ErrorCode.SESSION_RUNNING, "a live Dev Agent session sid-1 holds Story 4-2")
    world = _world(tmp_path, bus=RaisingDispatchBus(refused))

    # Act
    with caplog.at_level(logging.WARNING):
        world.target.execute(_request())

    # Assert
    assert len(_state_records(world)) == 1
    assert (_dm_items(world), _wakes(world)) == ([], [])
    assert "sid-1 holds Story 4-2" in caplog.text


class AnsweringFindStore:
    """The store whose park lookup answers a record the log does not hold, as a stale index may."""

    def __init__(self, inner, answer):
        self._inner = inner
        self._answer = answer
        self.find_calls = 0

    def append(self, path, record):
        return self._inner.append(path, record)

    def records(self, path):
        return self._inner.records(path)

    def tail(self, path, count):
        return self._inner.tail(path, count)

    def find_by_request_id(self, path, request_id):
        if path == f"runs/{STORY}/state.jsonl" and request_id.startswith("runner:park:"):
            self.find_calls += 1
            return self._answer
        return self._inner.find_by_request_id(path, request_id)

    def log_paths(self, pattern):
        return self._inner.log_paths(pattern)


def test_should_write_one_park_when_the_keyed_park_record_precedes_the_claim(tmp_path):
    # Arrange: the lookup answers an existing record, so the guard must skip the second append.
    refused = "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-3"
    inner = JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )
    answer = Record.create(
        "runner",
        "run.state-changed",
        "stale:park",
        {"story_id": STORY, "from": "claimed", "to": "parked", "lab_id": LAB},
        NOW,
    )
    records = AnsweringFindStore(inner, answer)
    world = _world(
        tmp_path, bus=AnsweringBus(DispatchPresenter(STORY, False, refused=refused)), records=records
    )
    claim = _seed_run(world, STORY, "claimed", LAB)

    # Act
    world.target._dispatch(_request(), claim.id)

    # Assert: the guard was reached, and no second state move was written.
    assert records.find_calls == 1
    assert [record.fields["to"] for record in _state_records(world)] == ["claimed"]
    assert len(_dm_items(world)) == 1


def test_should_not_park_when_the_dispatch_answers_a_done_spec(tmp_path):
    # Arrange: a `done` spec answers `dispatched=False` with no refusal, so nothing parks (contradiction 2).
    world = _world(tmp_path, bus=AnsweringBus(DispatchPresenter(STORY, False)))

    # Act
    world.target.execute(_request())

    # Assert
    assert len(_state_records(world)) == 1
    assert _dm_items(world) == []


class FaultyStore:
    """The store with selected lookups and appends refused once, as a torn store leaves it."""

    def __init__(self, inner, find_faults=None, append_faults=None):
        self._inner = inner
        self.find_faults = {path: list(errors) for path, errors in (find_faults or {}).items()}
        self.append_faults = {path: list(errors) for path, errors in (append_faults or {}).items()}

    def append(self, path, record):
        pending = self.append_faults.get(path)
        if pending:
            raise pending.pop(0)
        return self._inner.append(path, record)

    def records(self, path):
        return self._inner.records(path)

    def tail(self, path, count):
        return self._inner.tail(path, count)

    def find_by_request_id(self, path, request_id):
        pending = self.find_faults.get(path)
        if pending:
            raise pending.pop(0)
        return self._inner.find_by_request_id(path, request_id)

    def log_paths(self, pattern):
        return self._inner.log_paths(pattern)


def _faulty_world(tmp_path, refused, **faults):
    inner = JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )
    records = FaultyStore(inner, **faults)
    return _world(
        tmp_path, bus=AnsweringBus(DispatchPresenter(STORY, False, refused=refused)), records=records
    )


def test_should_leave_the_claim_for_the_retry_when_the_park_write_fails(tmp_path, caplog):
    # Arrange: the store refuses the park move once, after the DM notice was written.
    refused = "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-3"
    world = _faulty_world(tmp_path, refused)
    claim = _seed_run(world, STORY, "claimed", LAB)
    world.records.append_faults[f"runs/{STORY}/state.jsonl"] = [OSError("the store is full")]

    # Act
    with caplog.at_level(logging.WARNING):
        world.target._dispatch(_request(), claim.id)

    # Assert: no park command for a move that was not written, and the claim stays for the retry.
    assert [record.fields["to"] for record in _state_records(world)] == ["claimed"]
    assert len(_dm_items(world)) == 1
    assert ParkStoryCommand(STORY, LAB) not in world.bus.commands
    assert "the store is full" in caplog.text

    # Act: the next dispatch writes the move and sends the park once.
    world.target._dispatch(_request(), claim.id)

    # Assert
    assert [record.fields["to"] for record in _state_records(world)] == ["claimed", "parked"]
    assert world.bus.commands.count(ParkStoryCommand(STORY, LAB)) == 1


def test_should_leave_the_claim_when_the_park_record_cannot_be_read(tmp_path, caplog):
    # Arrange: the DM notice is written, then the state lookup fails; the retry parks once.
    refused = "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-3"
    world = _faulty_world(
        tmp_path, refused, find_faults={f"runs/{STORY}/state.jsonl": [OSError("the index is torn")]}
    )
    claim = _seed_run(world, STORY, "claimed", LAB)

    # Act
    with caplog.at_level(logging.WARNING):
        world.target._dispatch(_request(), claim.id)
    world.target._dispatch(_request(), claim.id)

    # Assert
    assert [record.fields["to"] for record in _state_records(world)] == ["claimed", "parked"]
    assert len(_dm_items(world)) == 1
    assert "the index is torn" in caplog.text


def test_should_leave_the_claim_when_the_park_notice_cannot_be_read(tmp_path, caplog):
    # Arrange: the DM inbox lookup fails; nothing is written, and the next dispatch writes both.
    refused = "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-3"
    world = _faulty_world(
        tmp_path,
        refused,
        find_faults={"agents/delivery-manager/inbox.jsonl": [OSError("the inbox is torn")]},
    )
    claim = _seed_run(world, STORY, "claimed", LAB)

    # Act
    with caplog.at_level(logging.WARNING):
        world.target._dispatch(_request(), claim.id)
    world.target._dispatch(_request(), claim.id)

    # Assert
    assert [record.fields["to"] for record in _state_records(world)] == ["claimed", "parked"]
    assert len(_dm_items(world)) == 1
    assert "the inbox is torn" in caplog.text


def test_should_leave_the_claim_when_the_park_notice_append_fails(tmp_path, caplog):
    # Arrange: the notice write fails once, so the move is not written and the claim stays.
    refused = "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-3"
    world = _faulty_world(tmp_path, refused)
    claim = _seed_run(world, STORY, "claimed", LAB)
    world.records.append_faults["agents/delivery-manager/inbox.jsonl"] = [OSError("the disk is full")]

    # Act
    with caplog.at_level(logging.WARNING):
        world.target._dispatch(_request(), claim.id)
    world.target._dispatch(_request(), claim.id)

    # Assert
    assert [record.fields["to"] for record in _state_records(world)] == ["claimed", "parked"]
    assert len(_dm_items(world)) == 1
    assert "the disk is full" in caplog.text


class FoldingNoticeStore:
    """The store whose notice lookup misses and whose append folds an existing record, as a retry does."""

    def __init__(self, inner, folded):
        self._inner = inner
        self._folded = folded

    def append(self, path, record):
        if path == "agents/delivery-manager/inbox.jsonl":
            return self._folded
        return self._inner.append(path, record)

    def records(self, path):
        return self._inner.records(path)

    def tail(self, path, count):
        return self._inner.tail(path, count)

    def find_by_request_id(self, path, request_id):
        if path == "agents/delivery-manager/inbox.jsonl":
            return None
        return self._inner.find_by_request_id(path, request_id)

    def log_paths(self, pattern):
        return self._inner.log_paths(pattern)


def test_should_park_when_the_notice_append_folds_an_existing_item(tmp_path):
    # Arrange: the lookup misses but the store folds the keyed notice, so it is already written.
    refused = "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-3"
    inner = JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )
    folded = Record.create(
        "runner",
        "inbox.item",
        "already:written",
        {"to": "delivery-manager", "item": "notice", "ref": "claim", "summary": "already rung"},
        NOW,
    )
    records = FoldingNoticeStore(inner, folded)
    world = _world(
        tmp_path, bus=AnsweringBus(DispatchPresenter(STORY, False, refused=refused)), records=records
    )
    claim = _seed_run(world, STORY, "claimed", LAB)

    # Act
    world.target._dispatch(_request(), claim.id)

    # Assert: the park proceeds and no second wake is sent for the folded notice.
    assert [record.fields["to"] for record in _state_records(world)] == ["claimed", "parked"]
    assert ParkStoryCommand(STORY, LAB) in world.bus.commands
    assert WakeAgentCommand("delivery-manager", "notice") not in world.bus.commands


def test_should_send_no_dispatch_when_a_later_move_follows_the_claim(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_request())
    building = SetRunStateRequest.from_params(
        {"request_id": "lab-1-dev:run:4-2:building", "story_id": STORY, "to": "building"}, DEV
    )

    # Act
    world.target.execute(building)

    # Assert
    assert [type(command) for command in world.bus.commands] == [
        RecordRunCostCommand,
        DispatchStoryCommand,
        RecordRunCostCommand,
    ]


def test_should_send_the_park_when_the_parked_move_is_written(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)

    # Act
    presented = world.target.execute(
        _request(request_id="delivery-manager:run:4-2:parked", to="parked", reason="Escalation 12")
    )

    # Assert
    [record] = _state_records(world)[-1:]
    assert (presented.to_data()["to"], record.fields["lab_loop"]) == ("parked", 0)
    assert world.bus.commands == [
        _cost("parked", "delivery-manager:run:4-2:parked"),
        ParkStoryCommand(STORY, LAB),
        AnnounceRetroCommand(STORY, "parked"),
    ]


def test_should_park_a_silver_grade_and_spend_no_review_cycle_when_the_dm_waits_for_the_user(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "grading", LAB, review_cycle=2)

    # Act
    presented = world.target.execute(
        _request(
            request_id="delivery-manager:run:4-2:parked:silver",
            to="parked",
            reason="Silver Escalation 12",
        )
    )

    # Assert
    [record] = _state_records(world)[-1:]
    assert presented.to_data()["to"] == "parked"
    assert (record.fields["review_cycle"], record.fields["lab_loop"]) == (2, 0)
    assert world.bus.commands == [
        _cost("parked", "delivery-manager:run:4-2:parked:silver"),
        ParkStoryCommand(STORY, LAB),
        AnnounceRetroCommand(STORY, "parked"),
    ]


@pytest.mark.parametrize("state", ["claimed", "reviewing"])
def test_should_send_the_park_when_an_earlier_state_moves_to_parked(tmp_path, state):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    if state != "claimed":
        _seed_run(world, STORY, state, LAB)

    # Act
    presented = world.target.execute(
        _request(request_id=f"delivery-manager:run:4-2:parked:{state}", to="parked")
    )

    # Assert
    [record] = _state_records(world)[-1:]
    assert presented.to_data()["to"] == "parked"
    assert (record.fields["lab_loop"], world.bus.commands) == (
        0,
        [
            _cost("parked", f"delivery-manager:run:4-2:parked:{state}"),
            ParkStoryCommand(STORY, LAB),
            AnnounceRetroCommand(STORY, "parked"),
        ],
    )


def test_should_park_a_third_story_when_the_lab_already_holds_two(tmp_path):
    # Arrange
    world = _world(tmp_path)
    for other in ("4-6", "4-7"):
        _seed_run(world, other, "claimed", LAB, sha=STAGING)
        _seed_run(world, other, "parked", LAB)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)

    # Act
    presented = world.target.execute(
        _request(request_id="delivery-manager:run:4-2:parked:third", to="parked")
    )

    # Assert
    assert (presented.to_data()["to"], world.bus.commands) == (
        "parked",
        [
            _cost("parked", "delivery-manager:run:4-2:parked:third"),
            ParkStoryCommand(STORY, LAB),
            AnnounceRetroCommand(STORY, "parked"),
        ],
    )


def test_should_send_no_park_when_the_run_names_no_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "building", None)

    # Act
    presented = world.target.execute(
        _request(request_id="delivery-manager:run:4-2:parked", to="parked", lab_id=None)
    )

    # Assert
    assert (presented.to_data()["to"], world.bus.commands) == (
        "parked",
        [
            _cost("parked", "delivery-manager:run:4-2:parked"),
            AnnounceRetroCommand(STORY, "parked"),
        ],
    )


def test_should_send_the_park_with_the_runs_lab_when_the_request_names_no_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)

    # Act
    presented = world.target.execute(
        _request(request_id="delivery-manager:run:4-2:parked:no-lab", to="parked", lab_id=None)
    )

    # Assert
    assert (presented.to_data()["to"], world.bus.commands) == (
        "parked",
        [
            _cost("parked", "delivery-manager:run:4-2:parked:no-lab"),
            ParkStoryCommand(STORY, LAB),
            AnnounceRetroCommand(STORY, "parked"),
        ],
    )


def test_should_send_the_retro_command_after_the_park_when_the_story_is_parked(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)

    # Act
    world.target.execute(_request(request_id="delivery-manager:run:4-2:parked:retro", to="parked"))

    # Assert
    assert world.bus.commands == [
        _cost("parked", "delivery-manager:run:4-2:parked:retro"),
        ParkStoryCommand(STORY, LAB),
        AnnounceRetroCommand(STORY, "parked"),
    ]


def test_should_keep_the_parked_record_and_not_raise_when_the_park_is_refused(tmp_path, caplog):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)
    world.bus.failures = [FactoryError(ErrorCode.UNKNOWN, "the worktrees file cannot be written")]

    # Act
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:parked", to="parked"))

    # Assert
    assert (presented.to_data()["to"], len(_state_records(world))) == ("parked", 3)
    assert "the worktrees file cannot be written" in caplog.text


def test_should_keep_the_parked_record_and_log_when_the_retro_command_is_refused(tmp_path, caplog):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)
    world.bus.failures = [None, FactoryError(ErrorCode.UNKNOWN, "the notice bus is closed")]

    # Act
    with caplog.at_level(logging.WARNING):
        presented = world.target.execute(
            _request(request_id="delivery-manager:run:4-2:parked:retro-refused", to="parked")
        )

    # Assert
    assert (presented.to_data()["to"], len(_state_records(world))) == ("parked", 3)
    assert "the notice bus is closed" in caplog.text


def test_should_refuse_cf411_and_write_nothing_when_the_plan_lacks_the_story(tmp_path):  # Arrange
    world = _world(tmp_path)

    # Act
    act = lambda: world.target.execute(_request(story_id="4-9"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world, "4-9")) == (ErrorCode.UNKNOWN_STORY, [])


def test_should_refuse_cf413_naming_approved_by_when_the_unit_has_none(tmp_path):
    # Arrange
    world = _world(tmp_path, approved_by=None)

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.STORY_NOT_READY
    assert "approved_by" in refused.value.message


def test_should_refuse_a_claim_when_an_epic_restart_is_pending(tmp_path):
    # Arrange
    pending = FakeEpicRestarts([EpicRestartAsk("epic-3", "3-4", NOW, 1)])
    world = _world(tmp_path, pending=pending)

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "`epic-restart`" in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )
    assert _state_records(world, STORY) == []


def test_should_claim_the_next_unit_when_the_restart_landed(tmp_path):
    # Arrange
    world = _world(tmp_path, pending=FakeEpicRestarts())

    # Act
    result = world.target.execute(_request())

    # Assert
    assert (result.to_data()["to"], len(_state_records(world, STORY))) == ("claimed", 1)


def test_should_refuse_cf413_naming_the_dependency_when_it_is_not_done(tmp_path):
    # Arrange
    world = _world(tmp_path, lock_status="in-review")

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, LOCK in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )


def test_should_refuse_cf413_naming_the_story_when_a_running_story_overlaps_it(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, OTHER, "claimed", "lab-2")

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, OTHER in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )


def test_should_refuse_cf413_when_another_lab_holds_the_parked_story(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", "lab-2")
    _seed_run(world, STORY, "parked", "lab-2")

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:again"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "lab-2" in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )


def test_should_refuse_cf410_when_the_factory_is_paused(tmp_path):
    # Arrange
    world = _world(tmp_path, documents={"control.json": {"paused": True}})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world)) == (ErrorCode.PAUSED, [])


def test_should_refuse_cf408_when_the_budget_is_at_90_percent(tmp_path):
    # Arrange
    budget = {
        "day": "2026-11-02",
        "budget_usd": 100.0,
        "spent_usd": 90.0,
        "updated_at": "2026-11-02T08:00:00Z",
    }
    world = _world(tmp_path, documents={"budget.json": budget})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world)) == (ErrorCode.BUDGET_LIMIT, [])


def test_should_refuse_cf408_when_the_budget_file_holds_no_budget(tmp_path):
    # Arrange
    world = _world(tmp_path, documents={"budget.json": {"day": "2026-11-02"}})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "budget.json" in refused.value.message) == (
        ErrorCode.BUDGET_LIMIT,
        True,
    )
    assert _state_records(world) == []


@pytest.mark.parametrize(
    "error",
    [
        ValueError("not JSON"),
        ValueError("budget.json holds no JSON object (NoneType)"),
        OSError("Is a directory"),
    ],
    ids=["not-json", "null-body", "directory"],
)
def test_should_refuse_cf408_when_the_budget_file_cannot_be_read(tmp_path, error):
    # Arrange
    world = _world(tmp_path, broken={"budget.json": error})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "budget.json" in refused.value.message) == (
        ErrorCode.BUDGET_LIMIT,
        True,
    )
    assert _state_records(world) == []


def test_should_refuse_cf413_when_a_readiness_check_fails_before_a_corrupt_budget(tmp_path):
    # Arrange
    world = _world(tmp_path, approved_by=None, broken={"budget.json": ValueError("not JSON")})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "approved_by" in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )


def test_should_refuse_cf410_when_the_factory_is_paused_and_the_budget_is_corrupt(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        documents={"control.json": {"paused": True}},
        broken={"budget.json": ValueError("not JSON")},
    )

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world)) == (ErrorCode.PAUSED, [])


def test_should_refuse_cf410_naming_the_file_when_control_json_cannot_be_read(tmp_path):
    # Arrange
    world = _world(tmp_path, broken={"control.json": OSError("Is a directory")})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "control.json" in refused.value.message) == (ErrorCode.PAUSED, True)
    assert _state_records(world) == []


def test_should_refuse_cf409_when_a_plan_window_is_at_90_percent(tmp_path):
    # Arrange
    budget = {
        "day": "2026-11-02",
        "budget_usd": 100.0,
        "spent_usd": 1.0,
        "updated_at": "2026-11-02T08:00:00Z",
        "five_hour": {"used_pct": 90, "resets_at": "2026-11-02T14:00:00Z"},
    }
    world = _world(tmp_path, documents={"budget.json": budget})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world)) == (ErrorCode.PLAN_LIMIT, [])


def test_should_claim_when_no_meter_pass_has_written_a_budget(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    presented = world.target.execute(_request())

    # Assert
    assert (presented.to_data()["to"], len(_state_records(world))) == ("claimed", 1)


def test_should_refuse_cf302_when_the_move_is_not_in_the_canon_table(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "merged", LAB)

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:merged"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (
        ErrorCode.STATE_MOVE_INVALID,
        2,
    )


def test_should_refuse_cf303_when_a_dev_agent_claims(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    act = lambda: world.target.execute(
        SetRunStateRequest.from_params(
            {"request_id": "lab-1-dev:run:4-2:claimed", "story_id": STORY, "to": "claimed", "lab_id": LAB},
            DEV,
        )
    )

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world)) == (ErrorCode.NOT_OWNER, [])


def test_should_write_one_reviewing_move_with_the_packet_when_ci_and_the_holdouts_pass(tmp_path):
    # Arrange
    checks = (
        CheckRun("factory-quality", "completed", "success"),
        CheckRun("factory-quality/tests", "completed", "success"),
    )
    world = _world(tmp_path, checks=checks)
    world.github.repo_checks = (CheckRun("unit", "completed", "failure"),)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)
    _seed_holdout(world, "HS-07", "pass")
    reviewing = _reviewing()

    # Act
    presented = world.target.execute(reviewing)

    # Assert
    [_, _, record] = _state_records(world)
    assert presented.to_data() == {
        "record_id": record.id,
        "from": "validating",
        "to": "reviewing",
        "review_packet": (
            "## CI at 3f9a1c2\n"
            "factory-quality: success\n"
            "factory-quality/tests: success\n"
            "\n"
            "## Repo checks at 3f9a1c2 (the gate does not read them)\n"
            "unit: failure\n"
            "\n"
            "## Holdout Scenarios at 3f9a1c2\n"
            "HS-07: pass"
        ),
    }
    assert record.fields == {
        "story_id": STORY,
        "from": "validating",
        "to": "reviewing",
        "sha": VALIDATED_SHA,
        "lab_loop": 0,
        "review_cycle": 0,
    }
    assert world.github.asked == [VALIDATED_SHA]


def test_should_refuse_cf304_and_write_nothing_when_a_check_failed(tmp_path):
    # Arrange
    checks = (
        CheckRun("factory-quality", "completed", "success"),
        CheckRun("factory-quality/tests", "completed", "failure"),
    )
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.REVIEW_NOT_READY, 2)
    assert "factory-quality is not green at `3f9a1c2`" in refused.value.message
    assert "factory-quality/tests: failure" in refused.value.message


def test_should_refuse_cf304_and_write_nothing_when_a_holdout_failed(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality", "completed", "success"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)
    _seed_holdout(world, "HS-07", "fail")

    # Act
    act = lambda: world.target.execute(_reviewing())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.REVIEW_NOT_READY, 2)
    assert refused.value.message == "Holdout Scenario HS-07 failed at `3f9a1c2`"


def test_should_refuse_cf304_and_write_nothing_when_the_validating_move_named_no_sha(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality", "completed", "success"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB)
    _seed_holdout(world, "HS-07", "pass")

    # Act
    act = lambda: world.target.execute(_reviewing())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.REVIEW_NOT_READY, 2)
    assert refused.value.message == (
        "the App Validator validated no SHA for this Story; take it to `validating` with the PR SHA"
    )


def test_should_refuse_cf304_and_write_nothing_when_the_story_has_no_holdout_at_the_sha(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality", "completed", "success"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.REVIEW_NOT_READY, 2)
    assert refused.value.message == (
        "no Holdout or criterion result ran at `3f9a1c2`; record the Holdout or criterion result your Story needs"
    )


def test_should_answer_the_packet_again_when_the_reviewing_move_comes_twice(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality", "completed", "success"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)
    _seed_holdout(world, "HS-07", "pass")
    first = world.target.execute(_reviewing())

    # Act
    second = world.target.execute(_reviewing())

    # Assert
    assert second.to_data() == first.to_data()
    assert len(_state_records(world)) == 3


def test_should_refuse_cf304_and_write_nothing_when_the_validator_took_another_sha(tmp_path):  # Arrange
    checks = (CheckRun("factory-quality", "completed", "success"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing(sha=STAGING))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.REVIEW_NOT_READY, 2)
    assert "validated `3f9a1c2`, not `c41f7a9`" in refused.value.message


def test_should_refuse_cf101_and_read_no_github_when_a_reviewing_move_names_no_sha(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing(sha=None))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.INPUT_INVALID, 2)
    assert refused.value.message == "sha: a `reviewing` move names the SHA under review"
    assert world.github.asked == []


def test_should_read_no_github_when_the_move_is_not_a_review(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)
    validating = SetRunStateRequest.from_params(
        {
            "request_id": "lab-1-validator:run:4-2:validating",
            "story_id": STORY,
            "to": "validating",
            "sha": VALIDATED_SHA,
        },
        VALIDATOR,
    )

    # Act
    presented = world.target.execute(validating)

    # Assert
    assert presented.to_data()["to"] == "validating"
    assert "review_packet" not in presented.to_data()
    assert world.github.asked == []


def test_should_write_one_validating_move_with_the_sha_and_lab_when_the_validator_takes_the_story(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)
    validating = SetRunStateRequest.from_params(
        {
            "request_id": "lab-1-validator:run:4-2:validating",
            "story_id": STORY,
            "to": "validating",
            "lab_id": LAB,
            "sha": VALIDATED_SHA,
        },
        VALIDATOR,
    )

    # Act
    presented = world.target.execute(validating)

    # Assert
    [_, _, record] = _state_records(world)
    assert presented.to_data() == {"record_id": record.id, "from": "building", "to": "validating"}
    assert record.fields == {
        "story_id": STORY,
        "from": "building",
        "to": "validating",
        "lab_id": LAB,
        "sha": VALIDATED_SHA,
        "lab_loop": 0,
        "review_cycle": 0,
    }


def test_should_keep_the_storys_lab_when_the_validating_move_names_none(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "building", LAB)
    validating = SetRunStateRequest.from_params(
        {
            "request_id": "lab-1-validator:run:4-2:validating",
            "story_id": STORY,
            "to": "validating",
            "sha": VALIDATED_SHA,
        },
        VALIDATOR,
    )

    # Act
    world.target.execute(validating)

    # Assert
    [_, _, record] = _state_records(world)
    assert record.fields["lab_id"] == LAB


def test_should_refuse_cf101_and_write_nothing_when_a_claim_names_no_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    act = lambda: world.target.execute(_request(lab_id=None))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world)) == (ErrorCode.INPUT_INVALID, [])


def test_should_answer_the_first_record_when_the_same_claim_comes_again(tmp_path):
    # Arrange
    world = _world(tmp_path)
    first = world.target.execute(_request())

    # Act
    second = world.target.execute(_request())

    # Assert
    assert second.to_data() == first.to_data()
    assert len(_state_records(world)) == 1


def test_should_refuse_cf104_when_the_same_request_id_names_another_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_request())

    # Act
    act = lambda: world.target.execute(_request(lab_id="lab-2"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (
        ErrorCode.REQUEST_ID_REUSED,
        1,
    )


def test_should_record_a_lab_loop_when_the_dm_reclaims_after_a_failed_build(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, lab_loop=0, review_cycle=0)
    _seed_run(world, STORY, "building", LAB, lab_loop=0, review_cycle=0)

    # Act
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:reclaim"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert presented.to_data()["from"] == "building"
    assert (record.fields["lab_loop"], record.fields["lab_id"]) == (1, LAB)


def test_should_record_two_lab_loops_when_the_dm_reclaims_twice(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, lab_loop=0, review_cycle=0)
    _seed_run(world, STORY, "building", LAB, lab_loop=0, review_cycle=0)
    world.target.execute(_request(request_id="delivery-manager:run:4-2:reclaim:1"))
    world.target.execute(_dev("building", "lab-1-dev:run:4-2:building:2"))

    # Act
    world.target.execute(_request(request_id="delivery-manager:run:4-2:reclaim:2"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert record.fields["lab_loop"] == 2


def test_should_record_the_fourth_loop_when_the_dm_claims_at_three(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "building", LAB, lab_loop=3, review_cycle=0)

    # Act
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:replan"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert (presented.to_data()["to"], record.fields["lab_loop"]) == ("claimed", 4)


def test_should_refuse_cf413_naming_the_rescue_and_write_nothing_when_the_cap_is_spent(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "building", LAB, lab_loop=4, review_cycle=0)

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:rescue"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "rescue" in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )
    assert len(_state_records(world)) == 1


def test_should_keep_both_counts_when_the_dev_moves_the_claim_to_building(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, lab_loop=2, review_cycle=1)

    # Act
    world.target.execute(_dev("building", "lab-1-dev:run:4-2:building"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert (record.fields["lab_loop"], record.fields["review_cycle"]) == (2, 1)


def test_should_allow_the_claim_and_keep_four_loops_when_the_story_is_parked(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "parked", LAB, lab_loop=4, review_cycle=0)

    # Act
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:resume"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert (presented.to_data()["from"], record.fields["lab_loop"]) == ("parked", 4)


def test_should_record_the_fifth_review_cycle_when_the_dm_sends_a_reviewing_story_back(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=4)
    _seed_run(world, STORY, "building", LAB, review_cycle=4)
    _seed_run(world, STORY, "validating", LAB, review_cycle=4)
    _seed_run(world, STORY, "reviewing", LAB, review_cycle=4)

    # Act
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:review:5"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert presented.to_data()["from"] == "reviewing"
    assert (record.fields["review_cycle"], record.fields["lab_loop"]) == (5, 0)


def test_should_refuse_cf413_naming_the_five_cycles_and_the_rescue_when_the_sixth_claim_comes(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "building", LAB, review_cycle=5)
    _seed_run(world, STORY, "validating", LAB, review_cycle=5)
    _seed_run(world, STORY, "reviewing", LAB, review_cycle=5)

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:review:6"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code == ErrorCode.STORY_NOT_READY
    assert "`review_cycle`" in refused.value.message
    assert "has spent 5 Review Cycles" in refused.value.message
    assert "`rescue`" in refused.value.message
    assert len(_state_records(world)) == 4


def test_should_refuse_the_sixth_claim_when_a_bronze_grade_left_five_cycles(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "grading", LAB, review_cycle=5)

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:bronze:6"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "Review Cycles" in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )
    assert len(_state_records(world)) == 2


@pytest.mark.parametrize("status", ["answered", "closed", "default-used"])
def test_should_keep_the_five_review_cycles_when_the_dm_resumes_the_answered_rescue(tmp_path, status):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "parked", LAB, review_cycle=5)
    _seed_escalation(world, status=status)

    # Act
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:resume:5"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert (presented.to_data()["from"], record.fields["review_cycle"], record.fields["lab_loop"]) == (
        "parked",
        5,
        0,
    )


def test_should_refuse_the_resume_while_the_rescue_is_still_open(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "parked", LAB, review_cycle=5)
    _seed_escalation(world, status="open")

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:resume:early"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code == ErrorCode.STORY_NOT_READY
    assert "`review_cycle`" in refused.value.message
    assert len(_state_records(world)) == 2


def test_should_keep_the_five_cycles_when_the_dm_parks_a_reviewing_story(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "reviewing", LAB, review_cycle=5, sha=VALIDATED_SHA)

    # Act
    presented = world.target.execute(
        _request(request_id="delivery-manager:run:4-2:parked:1", to="parked", lab_id=None)
    )

    # Assert
    [record] = _state_records(world)[-1:]
    assert (presented.to_data()["to"], record.fields["review_cycle"], record.fields["lab_loop"]) == (
        "parked",
        5,
        0,
    )


def test_should_refuse_cf413_naming_the_rescue_when_the_escalation_log_cannot_be_read(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "parked", LAB, review_cycle=5)
    (tmp_path / "factory" / "escalations.jsonl").mkdir()

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:resume:5"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code == ErrorCode.STORY_NOT_READY
    assert "cannot be read" in refused.value.message
    assert "`rescue` Escalation" in refused.value.message
    assert len(_state_records(world)) == 2


def test_should_allow_the_resume_when_a_damaged_line_sits_beside_the_rescue(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "parked", LAB, review_cycle=5)
    _seed_damaged_escalation(tmp_path)
    _seed_escalation(world, status="answered")

    # Act
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:resume:5"))

    # Assert
    [record] = _state_records(world)[-1:]
    assert (presented.to_data()["to"], record.fields["review_cycle"]) == ("claimed", 5)


def test_should_refuse_cf413_when_the_log_holds_only_damaged_lines(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "parked", LAB, review_cycle=5)
    _seed_damaged_escalation(tmp_path)

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:resume:5"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code == ErrorCode.STORY_NOT_READY
    assert "`rescue` Escalation" in refused.value.message
    assert len(_state_records(world)) == 2


def test_should_refuse_cf413_naming_the_rescue_when_a_parked_story_at_the_cap_has_none(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "parked", LAB, review_cycle=5)

    # Act
    act = lambda: world.target.execute(_request(request_id="delivery-manager:run:4-2:resume:escape"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code == ErrorCode.STORY_NOT_READY
    assert "`review_cycle`" in refused.value.message
    assert "`rescue` Escalation" in refused.value.message
    assert len(_state_records(world)) == 2


def test_should_write_the_reviews_move_when_the_story_already_spent_five_cycles(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality", "completed", "success"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING, review_cycle=5)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA, review_cycle=5)
    _seed_holdout(world, "HS-07", "pass")

    # Act
    presented = world.target.execute(_reviewing())

    # Assert
    [_, _, record] = _state_records(world)
    assert (presented.to_data()["to"], record.fields["review_cycle"]) == ("reviewing", 5)


def test_should_keep_the_lab_out_of_a_move_that_names_none(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_request())
    building = SetRunStateRequest.from_params(
        {"request_id": "lab-1-dev:run:4-2:building", "story_id": STORY, "to": "building"}, DEV
    )

    # Act
    presented = world.target.execute(building)

    # Assert
    [record] = _state_records(world)[-1:]
    assert presented.to_data()["from"] == "claimed"
    assert "lab_id" not in record.fields


def test_should_refuse_cf413_when_a_stale_run_log_names_a_story_the_plan_lacks(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, "9-9", "claimed", "lab-2")

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "9-9" in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )


def test_should_park_a_story_the_plan_does_not_hold_when_its_run_log_blocks_a_claim(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, "9-9", "claimed", "lab-2")

    # Act
    parked = world.target.execute(
        _request(request_id="delivery-manager:run:9-9:parked", story_id="9-9", to="parked", lab_id=None)
    )
    presented = world.target.execute(_request(request_id="delivery-manager:run:4-2:claimed:2"))

    # Assert
    assert (parked.to_data()["to"], presented.to_data()["to"]) == ("parked", "claimed")


def test_should_refuse_cf411_when_a_move_that_is_not_a_clearing_move_names_a_story_outside_the_plan(
    tmp_path,
):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, "9-9", "claimed", "lab-2")
    building = SetRunStateRequest.from_params(
        {"request_id": "lab-2-dev:run:9-9:building", "story_id": "9-9", "to": "building"}, DEV
    )

    # Act
    act = lambda: world.target.execute(building)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world, "9-9"))) == (
        ErrorCode.UNKNOWN_STORY,
        1,
    )


def test_should_park_a_story_while_the_factory_is_paused_and_the_budget_is_at_90_percent(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        documents={
            "control.json": {"paused": True},
            "budget.json": {
                "day": "2026-11-02",
                "budget_usd": 100.0,
                "spent_usd": 90.0,
                "updated_at": "2026-11-02T08:00:00Z",
            },
        },
    )
    _seed_run(world, "9-9", "claimed", "lab-2")

    # Act
    parked = world.target.execute(
        _request(request_id="delivery-manager:run:9-9:parked", story_id="9-9", to="parked", lab_id=None)
    )

    # Assert
    assert (parked.to_data()["to"], len(_state_records(world, "9-9"))) == ("parked", 2)


def test_should_refuse_cf413_when_a_readiness_check_fails_before_a_corrupt_control_json(tmp_path):
    # Arrange
    world = _world(tmp_path, approved_by=None, broken={"control.json": ValueError("not JSON")})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "approved_by" in refused.value.message) == (
        ErrorCode.STORY_NOT_READY,
        True,
    )


def test_should_refuse_cf410_naming_the_file_when_control_json_is_not_json(tmp_path):
    # Arrange
    world = _world(tmp_path, broken={"control.json": ValueError("not JSON")})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "control.json" in refused.value.message) == (ErrorCode.PAUSED, True)
    assert _state_records(world) == []


@pytest.mark.parametrize("document", [[], 5, "paused", {"paused": "true"}, {"paused": 1}])
def test_should_refuse_cf410_naming_the_file_when_control_json_is_not_a_control_document(tmp_path, document):
    # Arrange
    world = _world(tmp_path, documents={"control.json": document})

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "control.json" in refused.value.message) == (ErrorCode.PAUSED, True)
    assert _state_records(world) == []


def test_should_merge_a_story_the_plan_does_not_hold_when_the_runner_closes_it(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world, "9-9", "claimed", "lab-2")
    _seed_run(world, "9-9", "merging", "lab-2")
    # Only the runner writes `merged` (AD-11), and it asks as itself; no Agent Role owns the target state.
    merged = SetRunStateRequest(
        agent_id="runner",
        role="runner",
        request_id="runner:run:9-9:merged",
        story_id="9-9",
        to=RunState.MERGED,
    )

    # Act
    presented = world.target.execute(merged)

    # Assert
    assert (presented.to_data()["to"], len(_state_records(world, "9-9"))) == ("merged", 3)


def test_should_refuse_cf604_when_the_gate_has_no_origin_staging(tmp_path):
    # Arrange
    world = _world(tmp_path, staging=None)

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, _state_records(world)) == (ErrorCode.CONFIG_MISSING, [])


def test_should_refuse_cf104_when_another_caller_replays_the_request_id(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_request())
    replay = SetRunStateRequest.from_params(
        {
            "request_id": "delivery-manager:run:4-2:claimed:1",
            "story_id": STORY,
            "to": "claimed",
            "lab_id": LAB,
        },
        DEV,
    )

    # Act
    act = lambda: world.target.execute(replay)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.REQUEST_ID_REUSED, 1)


@pytest.mark.parametrize("field", ["request_id", "story_id"])
def test_should_refuse_cf101_naming_the_field_when_the_move_leaves_it_out(tmp_path, field):
    # Arrange
    params = {"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": STORY, "to": "claimed"}
    params.pop(field)

    # Act
    act = lambda: SetRunStateRequest.from_params(params, DM)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, field in refused.value.message) == (ErrorCode.INPUT_INVALID, True)


def test_should_refuse_cf101_when_a_move_other_than_a_claim_names_another_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_request())
    moved = SetRunStateRequest.from_params(
        {"request_id": "lab-1-dev:run:4-2:building", "story_id": STORY, "to": "building", "lab_id": "lab-2"},
        DEV,
    )

    # Act
    act = lambda: world.target.execute(moved)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_state_records(world))) == (ErrorCode.INPUT_INVALID, 1)


@dataclass
class HidingPlan:
    """The plan, whose one-snapshot read breaks after the claim's own checks used it."""

    inner: YamlPlanRepository

    def story(self, story_id):
        return self.inner.story(story_id)

    def work_units(self):
        return self.inner.work_units()

    def index(self):
        raise FactoryError(ErrorCode.PLAN_INVALID, f"{PLAN_PATH} could not be read")

    def entries(self, text):
        return self.inner.entries(text)

    def stories(self):
        return self.inner.stories()


@dataclass
class MovingUnitsPlan:
    """The plan whose work-unit read answers a unit-less plan after the claim's own check used it."""

    inner: YamlPlanRepository
    unit_reads: int = 0

    def story(self, story_id):
        return self.inner.story(story_id)

    def work_units(self):
        self.unit_reads += 1
        return self.inner.work_units() if self.unit_reads == 1 else []

    def index(self):
        return self.inner.index()

    def entries(self, text):
        return self.inner.entries(text)

    def stories(self):
        return self.inner.stories()


@dataclass
class DroppedUnitPlan:
    """The claim's own reads see the unit; the look-ahead's snapshot does not."""

    inner: YamlPlanRepository

    def story(self, story_id):
        return self.inner.story(story_id)

    def work_units(self):
        return self.inner.work_units()

    def index(self):
        units, stories = self.inner.index()
        return [unit for unit in units if unit.id != "epic-4"], stories

    def entries(self, text):
        return self.inner.entries(text)

    def stories(self):
        return self.inner.stories()


@dataclass
class RepathedPlan:
    """The plan after a re-plan: the same unit, a new path."""

    inner: YamlPlanRepository
    path: str

    def story(self, story_id):
        return self.inner.story(story_id)

    def work_units(self):
        return [replace(unit, path=self.path) for unit in self.inner.work_units()]

    def index(self):
        units, stories = self.inner.index()
        return [replace(unit, path=self.path) for unit in units], stories

    def entries(self, text):
        return self.inner.entries(text)

    def stories(self):
        return self.inner.stories()


@dataclass
class SpyingInbox:
    """The record store, counting the appends to the PO's log."""

    inner: JsonlRecordRepository
    appends: int = 0

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def append(self, path, record):
        if path == "agents/po/inbox.jsonl":
            self.appends += 1
        return self.inner.append(path, record)


@dataclass
class BrokenInbox:
    """The record store, whose append fails for the PO's log."""

    inner: JsonlRecordRepository

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def append(self, path, record):
        if path == "agents/po/inbox.jsonl":
            raise OSError("the disk is full")
        return self.inner.append(path, record)


def _key(unit_id="epic-4", path=".ai-aftifacts/planning-artifacts/epics.md"):
    """The look-ahead key of that unit and path, as the rule builds it."""
    return next_unit_request_id(WorkUnit(unit_id, "project", path, "Several Stories share one design."))


def _seed_notice(world, request_id, path=".ai-aftifacts/planning-artifacts/epics.md"):
    """One `notice` the PO already holds for that unit."""
    world.records.append(
        "agents/po/inbox.jsonl",
        Record.create(
            "runner",
            "inbox.item",
            request_id,
            {
                "to": "po",
                "item": "notice",
                "ref": path,
                "summary": (
                    "The last Story of epic-4 is claimed; the next unit's plan is due. "
                    "Read the plan and open its Plan PR."
                ),
            },
            NOW,
        ),
    )


def _claim(story_id, request_id="delivery-manager:run:4-3:claimed:1"):
    return SetRunStateRequest.from_params(
        {"request_id": request_id, "story_id": story_id, "to": "claimed", "lab_id": LAB}, DM
    )


def _po_items(world):
    return [
        record for record in world.records.records("agents/po/inbox.jsonl") if record.kind == "inbox.item"
    ]


def _dm_items(world):
    return [
        record
        for record in world.records.records("agents/delivery-manager/inbox.jsonl")
        if record.kind == "inbox.item"
    ]


def _wakes(world):
    return [command for command in world.bus.commands if isinstance(command, WakeAgentCommand)]


def test_should_write_one_notice_and_wake_the_po_when_the_last_story_of_the_unit_is_claimed(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    items = _po_items(world)
    assert [(item.request_id, item.fields["item"], item.fields["to"]) for item in items] == [
        (_key(), "notice", "po")
    ]


def test_should_ring_the_po_once_when_the_last_story_of_the_unit_is_claimed(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    assert [(wake.agent_id, wake.item) for wake in _wakes(world)] == [("po", "notice")]


def test_should_name_the_unit_and_the_due_plan_when_the_last_story_is_claimed(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    assert _po_items(world)[0].fields["summary"] == (
        "The last Story of epic-4 is claimed; the next unit's plan is due. "
        "Read the plan and open its Plan PR."
    )


def test_should_write_no_notice_when_another_story_of_the_unit_is_still_ahead(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_request())

    # Assert
    assert (_po_items(world), _wakes(world)) == ([], [])


def test_should_write_no_second_notice_when_the_unit_already_has_one(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_notice(world, _key())

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    assert (len(_po_items(world)), len(_wakes(world))) == (1, 0)


def test_should_look_the_key_up_before_the_append_when_the_unit_already_has_one(tmp_path):
    # Arrange
    inbox = SpyingInbox(
        JsonlRecordRepository(
            tmp_path / "factory",
            FileWriteJournal(tmp_path / "journal.txt"),
            JsonschemaValidator(),
            lambda: NOW,
        )
    )
    world = _world(tmp_path, records=inbox)
    _seed_notice(world, _key())

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    assert (inbox.appends, len(_po_items(world)), len(_wakes(world))) == (1, 1, 0)


def test_should_write_one_notice_from_one_plan_snapshot_when_the_units_move(tmp_path):
    # Arrange
    inner = YamlPlanRepository(tmp_path / "merge", PyYamlParser(), JsonschemaValidator())
    plan = MovingUnitsPlan(inner)
    world = _world(tmp_path, plan_repository=plan)

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    assert (plan.unit_reads, [item.request_id for item in _po_items(world)]) == (1, [_key()])


def test_should_write_nothing_and_still_dispatch_when_the_unit_leaves_the_snapshot(tmp_path):
    # Arrange
    inner = YamlPlanRepository(tmp_path / "merge", PyYamlParser(), JsonschemaValidator())
    world = _world(tmp_path, plan_repository=DroppedUnitPlan(inner))

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    dispatched = [command for command in world.bus.commands if isinstance(command, DispatchStoryCommand)]
    assert (len(_state_records(world, OTHER)), _po_items(world), _wakes(world), len(dispatched)) == (
        1,
        [],
        [],
        1,
    )


def test_should_write_a_second_notice_when_the_unit_is_replanned_with_a_new_path(tmp_path):
    # Arrange
    inner = YamlPlanRepository(tmp_path / "merge", PyYamlParser(), JsonschemaValidator())
    repathed = ".ai-aftifacts/planning-artifacts/epics-replanned.md"
    world = _world(tmp_path, plan_repository=RepathedPlan(inner, repathed))
    _seed_notice(world, _key())

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    assert [item.request_id for item in _po_items(world)] == [_key(), _key(path=repathed)]


def test_should_write_no_notice_and_raise_nothing_when_the_plan_cannot_be_read(tmp_path):
    # Arrange
    plan = HidingPlan(YamlPlanRepository(tmp_path / "merge", PyYamlParser(), JsonschemaValidator()))
    world = _world(tmp_path, plan_repository=plan)

    # Act
    world.target.execute(_claim(OTHER))

    # Assert
    assert (len(_state_records(world, OTHER)), _po_items(world), _wakes(world)) == (1, [], [])


def test_should_warn_that_the_notice_was_not_written_when_the_inbox_refuses(tmp_path, caplog):
    # Arrange
    inbox = BrokenInbox(
        JsonlRecordRepository(
            tmp_path / "factory",
            FileWriteJournal(tmp_path / "journal.txt"),
            JsonschemaValidator(),
            lambda: NOW,
        )
    )
    world = _world(tmp_path, records=inbox)

    # Act
    with caplog.at_level("WARNING"):
        world.target.execute(_claim(OTHER))

    # Assert
    warnings = [record.getMessage() for record in caplog.records if record.levelname == "WARNING"]
    assert (len(_state_records(world, OTHER)), len(warnings)) == (1, 1)
    assert ("was not written" in warnings[0], _key() in warnings[0]) == (True, True)


class CostBus(FakeBus):
    """The bus a claim uses when the metering module's reading handler is registered."""

    def __init__(self, cost):
        super().__init__()
        self._cost = cost

    def execute(self, command):
        answer = super().execute(command)
        if isinstance(command, RecordRunCostCommand):
            self._cost.execute(RecordRunCostRequest(command.story_id, command.state, command.request_id))
        return answer


def _started(session_id, story_id=STORY):
    fields = {
        "agent_id": f"{LAB}-dev",
        "session_id": session_id,
        "resumed": False,
        "display_name": "Ganyu",
        "cwd": "/home/work/lab-1/story-4-2",
        "model": "claude-sonnet-5-5",
        "effort": "high",
        "autocompact_window": 500000,
        "runtime_sha": STAGING,
        "transcript": f"/home/claude/projects/x/{session_id}.jsonl",
        "story_id": story_id,
    }
    return Record.create("runner", "session.started", f"runner:start:{session_id}", fields, NOW)


def test_should_write_no_second_reading_when_the_state_move_replays(tmp_path):
    # Arrange
    records = JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )
    session_id = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
    records.append(f"labs/{LAB}/agents/{LAB}-dev/sessions.jsonl", _started(session_id))
    cost = RecordRunCostUseCase(
        FakeMeters([MeterReading(session_id=session_id, cost_usd=1.5, written_at=NOW)]),
        records,
        FakeHealth(),
        lambda: NOW,
    )
    world = _world(tmp_path, records=records, bus=CostBus(cost))

    # Act
    world.target.execute(_request())
    world.target.execute(_request())

    # Assert
    assert [record.kind for record in records.records(f"runs/{STORY}/cost.jsonl")] == ["cost.reading"]


def _dm_items(world):
    return world.records.records("agents/delivery-manager/inbox.jsonl")


def test_should_write_one_detail_item_to_the_dm_when_the_review_gate_refuses(tmp_path):
    # Arrange
    gate = CheckRun("factory-quality", "completed", "success")
    failed = CheckRun(
        "factory-quality/tests",
        "completed",
        "failure",
        None,
        "3 tests failed\nE   assert 1 == 2",
    )
    checks = (gate, failed)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing(pr=51))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    [item] = _dm_items(world)
    assert item.fields["item"] == "health"
    assert item.fields["ref"] == f"pr:51:sha:{VALIDATED_SHA}"
    assert "factory-quality/tests: failure" in item.fields["detail"]
    assert "assert 1 == 2" in item.fields["detail"]
    assert VALIDATED_SHA in item.fields["detail"]
    assert "assert 1 == 2" in refused.value.message


def test_should_write_one_item_when_the_same_review_is_refused_twice(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality/tests", "completed", "failure"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    for _ in range(2):
        with pytest.raises(FactoryError):
            world.target.execute(_reviewing())

    # Assert
    assert len(_dm_items(world)) == 1


class UnreadableDmInbox:
    """A record store whose Delivery Manager inbox cannot be read, as a full disk leaves it."""

    def __init__(self, inner):
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def find_by_request_id(self, path, request_id):
        if path == "agents/delivery-manager/inbox.jsonl":
            raise OSError("the inbox is unreadable")
        return self._inner.find_by_request_id(path, request_id)


def _seed_criterion(world, criterion, result, sha=VALIDATED_SHA, token=None):
    """One proven acceptance criterion the App Validator recorded at `sha`."""
    content = {
        "target": "story",
        "criterion": criterion,
        "sha": sha,
        "result": result,
        "story_id": STORY,
    }
    key = token or criterion
    record = Record.create(
        "lab-1-validator", "holdout.result", f"seed:criterion:{key}:{sha}:{result}", content, NOW
    )
    return world.records.append(f"runs/{STORY}/holdouts.jsonl", record)


def _seed_validation(world, sha, token):
    """A later `validating` move that recorded another SHA."""
    record = Record.create(
        "lab-1-validator",
        "run.state-changed",
        f"seed:validating:{token}",
        {
            "story_id": STORY,
            "from": "building",
            "to": "validating",
            "lab_id": LAB,
            "lab_loop": 0,
            "review_cycle": 0,
            "sha": sha,
        },
        NOW,
    )
    world.records.append(f"runs/{STORY}/state.jsonl", record)


def test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality", "completed", "success"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)
    _seed_criterion(world, "1-2-3", "pass")

    # Act
    presented = world.target.execute(_reviewing())

    # Assert
    assert presented.to_data()["to"] == "reviewing"
    assert "criterion 1-2-3: pass" in presented.to_data()["review_packet"]


def test_should_answer_cf304_when_the_dm_inbox_cannot_be_read(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality/tests", "completed", "failure"),)
    inner = JsonlRecordRepository(
        tmp_path / "factory",
        FileWriteJournal(tmp_path / "journal.txt"),
        JsonschemaValidator(),
        lambda: NOW,
    )
    world = _world(tmp_path, checks=checks, records=UnreadableDmInbox(inner))
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.REVIEW_NOT_READY
    assert "factory-quality/tests: failure" in refused.value.message


def test_should_write_one_item_at_each_head_when_the_review_is_refused_twice(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality/tests", "completed", "failure"),)
    second_sha = "7d1c2b3a4e5f60718293a4b5c6d7e8f901234567"
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)
    with pytest.raises(FactoryError):
        world.target.execute(_reviewing())
    _seed_validation(world, second_sha, "second")

    # Act
    with pytest.raises(FactoryError):
        world.target.execute(_reviewing(sha=second_sha))

    # Assert
    [first, second] = _dm_items(world)
    assert first.request_id.startswith(f"runner:review-blocked:{STORY}:{VALIDATED_SHA}:")
    assert second.request_id.startswith(f"runner:review-blocked:{STORY}:{second_sha}:")
    assert first.request_id != second.request_id


def test_should_cap_the_dm_detail_when_the_check_summary_is_sixty_four_kilobytes(tmp_path):
    # Arrange
    summary = "".join(f"E   line {number} " + "x" * 190 + "\n" for number in range(1, 321))
    checks = (CheckRun("factory-quality/tests", "completed", "failure", None, summary),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing(pr=51))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    [item] = _dm_items(world)
    assert len(summary) >= 64_000
    assert len(refused.value.message) <= 4_000
    assert "factory-quality/tests: failure" in refused.value.message
    assert "E   line 1 " in refused.value.message
    assert "E   line 320" in refused.value.message
    assert len(item.fields["detail"]) <= 4_000
    assert item.fields["detail"].startswith(f"PR 51 at {VALIDATED_SHA}:")


def test_should_slice_the_dm_detail_at_the_item_limit_when_the_refusal_is_long(tmp_path):
    # Arrange
    world = _world(tmp_path, checks=(CheckRun("factory-quality", "completed", "success"),))
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)
    _seed_criterion(world, "x" * 5_000, "fail", token="long")

    # Act
    act = lambda: world.target.execute(_reviewing(pr=51))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    [item] = _dm_items(world)
    expected = (f"PR 51 at {VALIDATED_SHA}:\n" + refused.value.message)[:4_000]
    assert item.fields["detail"] == expected
    assert len(item.fields["detail"]) == 4_000


def test_should_keep_stdout_lines_when_stderr_lines_follow_them_in_cf304(tmp_path):
    # Arrange
    lines = [f"stdout-{number}" for number in range(1, 11)]
    lines += [f"stderr-{number}" for number in range(1, 11)]
    checks = (CheckRun("factory-quality/tests", "completed", "failure", 1, "\n".join(lines)),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing(pr=51))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    [item] = _dm_items(world)
    assert "stdout-1" in refused.value.message
    assert "stderr-10" in refused.value.message
    assert "stdout-1" in item.fields["detail"]


def test_should_write_a_second_item_when_the_refusal_changes_at_one_head(tmp_path):
    # Arrange
    checks = (CheckRun("factory-quality/tests", "completed", "failure"),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)
    with pytest.raises(FactoryError):
        world.target.execute(_reviewing())
    world.github.checks = (CheckRun("factory-quality", "completed", "success"),)

    # Act
    with pytest.raises(FactoryError):
        world.target.execute(_reviewing())

    # Assert
    [first, second] = _dm_items(world)
    assert first.request_id != second.request_id


def test_should_keep_the_check_name_and_both_ends_in_the_dm_detail_when_the_summary_is_one_line(tmp_path):
    # Arrange
    summary = "HEAD-FRAGMENT " + "x" * 64_000 + " TAIL-FRAGMENT"
    checks = (CheckRun("factory-quality/tests", "completed", "failure", 41, summary),)
    world = _world(tmp_path, checks=checks)
    _seed_run(world, STORY, "claimed", LAB, sha=STAGING)
    _seed_run(world, STORY, "validating", LAB, sha=VALIDATED_SHA)

    # Act
    act = lambda: world.target.execute(_reviewing(pr=51))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    [item] = _dm_items(world)
    for text in (refused.value.message, item.fields["detail"]):
        assert "factory-quality/tests: failure" in text
        assert "HEAD-FRAGMENT" in text
        assert "TAIL-FRAGMENT" in text
