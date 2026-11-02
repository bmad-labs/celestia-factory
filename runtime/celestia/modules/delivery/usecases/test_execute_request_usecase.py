from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases import execute_request_usecase
from celestia.modules.delivery.usecases.execute_request_usecase import ExecuteRequestUseCase
from celestia.modules.publishing.commands.sync_board_command import SyncBoardCommand
from celestia.modules.publishing.usecases.fakes import FakeAppToken
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.branches import IMPLEMENTATION_ARTIFACTS, PLANNING_ARTIFACTS
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.decision import DECISION, DECISIONS_LOG
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PR = 51
UNIT = "epic-3"
TOKEN = "ghs_secret"
PLAN_INDEX = ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SPRINT = ".ai-aftifacts/implementation-artifacts/sprint-status.yaml"
EPICS = ".ai-aftifacts/planning-artifacts/epics.md"
PLAN_TEXT = (
    "version: 1\n"
    "work_units:\n"
    "  - id: epic-3\n"
    "    flow: project\n"
    "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
    "    reason: Several Stories share one design.\n"
    "stories: []\n"
)


class _Journal:
    def note(self, path):
        pass


@dataclass
class FakeGitHub:
    """The PR the merge reads, and the writes it makes in the order AD-16 step 7 states them."""

    state: PullRequestState
    error: FactoryError | None = None
    events: list[tuple] = field(default_factory=list)
    reads: int = 0

    def read_pr(self, number: int) -> PullRequestState:
        self.reads += 1
        return self.state

    def post_check_run(self, name, sha, external_id, title, summary) -> None:
        self.events.append(("check", name, sha, external_id, title, summary))

    def merge_pr(self, number: int, sha: str) -> None:
        # The gate's push already moved the PR head; a refusal leaves it there, a merge records it.
        self.state = replace(self.state, head_sha=sha)
        if self.error is not None:
            raise self.error
        self.events.append(("merge", number, sha))


@dataclass
class FakeConfig:
    wiki: str = "docs/wiki/"

    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(factory_wiki_path=self.wiki))


@dataclass
class FakeSnapshots:
    document: dict | None = None
    writes: int = 0

    def read(self, name):
        return None if self.document is None else dict(self.document)

    def replace(self, name, document):
        self.document = dict(document)
        self.writes += 1


@dataclass
class World:
    origin: Path
    gate: Path
    head: str
    github: FakeGitHub
    records: JsonlRecordRepository
    snapshots: FakeSnapshots
    target: ExecuteRequestUseCase
    woken: list = field(default_factory=list)
    synced: list = field(default_factory=list)


def _world(tmp_path, *, plan_text=PLAN_TEXT, seed_staging=None, make_github=None, paused=False) -> World:
    origin = make_origin(tmp_path)
    # The Factory's own working branch exists on every installed product repo (AD-7).
    run_git("branch", "staging", "main", cwd=origin)
    if seed_staging is not None:
        push_change(origin, "staging", seed_staging[0], seed_staging[1], tmp_path / "seeded")
    head = push_change(origin, "plan/epic-3", PLAN_INDEX, plan_text, tmp_path / "po", start="staging")
    gate = tmp_path / "gate"
    git = GitCliApi()
    git.clone(str(origin), gate, TOKEN)
    git.fetch(gate, TOKEN)
    records = JsonlRecordRepository(tmp_path / "factory", _Journal(), JsonschemaValidator(), lambda: NOW)
    snapshots = FakeSnapshots({"paused": True} if paused else None)
    state = PullRequestState(
        PR, "https://github.com/acme/shop/pull/51", head, "plan/epic-3", "staging", "OPEN", None
    )
    github = (make_github or FakeGitHub)(state)
    woken = []
    synced = []
    bus = CommandBus()
    bus.register(WakeAgentCommand, lambda command: woken.append(command))
    bus.register(SyncBoardCommand, lambda command: synced.append(command))
    target = ExecuteRequestUseCase(
        github,
        git,
        FakeAppToken(),
        FakeConfig(),
        records,
        snapshots,
        bus,
        gate,
        gate / "approve",
        lambda: NOW,
    )
    return World(origin, gate, head, github, records, snapshots, target, woken, synced)


def _seed_decision(records, *, pr=PR, sha=None, unit=UNIT, subject="split") -> Record:
    fields = {
        "subject": subject,
        "question": "Approve the Epic 3 plan?",
        "user_words": "yes",
        "where": "https://github.com/acme/shop/pull/51",
        "pr": pr,
        "sha": sha,
        "work_unit": unit,
        "copy_url": "https://github.com/acme/shop/pull/51#issuecomment-2002",
    }
    return records.append(DECISIONS_LOG, Record.create("po", DECISION, "po:decision:plan", fields, NOW))


def _request(**changes) -> ExecuteRequestRequest:
    params = {
        "request_id": "delivery-manager:request:merge:51:3f9a1c2b7d4e",
        "action": "merge",
        "pr": PR,
        "sha": None,
        "work_unit": UNIT,
    }
    params.update(changes)
    return ExecuteRequestRequest.from_params(params, DM)


def _branch_plan(origin: Path, branch: str = "plan/epic-3") -> str:
    return run_git("show", f"{branch}:{PLAN_INDEX}", cwd=origin)


def _records_of(records, kind):
    return [record for record in records.records("requests.jsonl") if record.kind == kind]


def _events(github, name):
    return [event for event in github.events if event[0] == name]


def test_should_accept_then_merge_when_the_decision_record_approves_the_plan(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    submitted, done = (
        _records_of(world.records, "request.submitted")[0],
        _records_of(world.records, "request.done")[0],
    )
    assert result.to_data()["state"] == "accepted"
    assert result.to_data()["request_record_id"] == submitted.id
    assert (submitted.agent, submitted.fields["pr"], submitted.fields["work_unit"]) == (
        "delivery-manager",
        PR,
        UNIT,
    )
    assert done.fields["request_ref"] == submitted.id
    assert done.fields["outside_key"] == f"merge:{PR}:{world.head}"
    assert [event[0] for event in world.github.events] == ["check", "merge"]
    check, merge = world.github.events
    assert (check[1], check[2], check[3]) == ("factory/graded", merge[2], f"merge:{PR}:{merge[2]}")
    assert merge[1] == PR


def test_should_stamp_only_the_approved_by_line_when_the_commit_lands(tmp_path):
    # Arrange
    world = _world(tmp_path)
    decision = _seed_decision(world.records, sha=world.head)

    # Act
    world.target.execute(_request(sha=world.head))

    # Assert
    approved = run_git("show", "--format=", "--unified=0", "plan/epic-3", cwd=world.origin)
    added = [line for line in approved.splitlines() if line.startswith("+") and not line.startswith("+++")]
    removed = [line for line in approved.splitlines() if line.startswith("-") and not line.startswith("---")]
    assert added == [f"+    approved_by: {decision.id}"]
    assert removed == []
    plan = _branch_plan(world.origin)
    assert plan.count("approved_by:") == 1
    assert plan.startswith("version: 1\nwork_units:\n  - id: epic-3\n")
    assert f"    approved_by: {decision.id}" in plan


def test_should_refuse_cf401_and_merge_nothing_when_no_decision_record_names_the_pr(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], refused.fields["code"]) == ("CF401", "CF401")
    assert world.github.events == []


def test_should_refuse_cf401_when_the_record_names_another_sha(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha="8" * 40)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _events(world.github, "merge") == []


def test_should_refuse_cf401_when_the_record_names_another_unit(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head, unit="epic-4")

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _events(world.github, "merge") == []


def test_should_refuse_cf401_when_the_plan_has_no_such_unit(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head, unit="epic-9")

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-9"))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _events(world.github, "merge") == []


def test_should_refuse_cf412_naming_the_path_when_the_pr_changes_code(tmp_path):
    # Arrange
    world = _world(tmp_path)
    head = push_change(world.origin, "plan/epic-3", "src/auth/login.py", "x = 1\n", tmp_path / "code")
    world.github.state = replace(world.github.state, head_sha=head)
    _seed_decision(world.records, sha=head)

    # Act
    result = world.target.execute(_request(sha=head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF412"
    assert "src/auth/login.py" in refused.fields["message"]
    assert world.github.events == []


def test_should_refuse_cf402_when_staging_moved_since_the_branch_point(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)
    push_change(world.origin, "staging", EPICS, "## Epic 4: more\n", tmp_path / "moved")

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert "branch point" in refused.fields["message"]
    assert world.github.events == []


def test_should_merge_when_staging_moved_only_by_a_done_status_line(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(SPRINT, "1-1-one: ready-for-dev\n"))
    _seed_decision(world.records, sha=world.head)
    push_change(world.origin, "staging", SPRINT, "1-1-one: done\n", tmp_path / "moved")

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_events(world.github, "merge")) == 1


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("main", "into main"),
        ("story/1-2-login", "not from a `plan/<slug>` branch"),
        ("3" * 40, "not at the approved"),
    ],
)
def test_should_refuse_cf101_when_the_pr_is_not_a_plan_pr_at_the_asked_sha(tmp_path, state, expected):
    # Arrange
    world = _world(tmp_path)
    changes = {"base_branch": state} if state == "main" else {"head_branch": state}
    if state.startswith("3"):
        changes = {"head_sha": state}
    world.github.state = replace(world.github.state, **changes)
    _seed_decision(world.records, sha=world.head)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF101"
    assert expected in refused.fields["message"]
    assert world.github.events == []


def test_should_refuse_cf401_and_leave_the_pr_open_when_github_refuses_the_merge(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.github.error = FactoryError(ErrorCode.GITHUB_REJECTED, "gh pr merge: pull request is not mergeable")
    _seed_decision(world.records, sha=world.head)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _events(world.github, "merge") == []


def test_should_refuse_cf402_when_the_pr_moved_after_the_approval_commit(tmp_path):
    # Arrange
    class MovingGitHub(FakeGitHub):
        def merge_pr(self, number, sha):
            self.state = replace(self.state, head_sha="9" * 40)
            raise FactoryError(ErrorCode.GITHUB_REJECTED, "gh pr merge: Head branch was modified")

    world = _world(tmp_path, make_github=MovingGitHub)
    _seed_decision(world.records, sha=world.head)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["code"] == "CF402"


def test_should_answer_done_without_a_second_merge_when_the_pr_is_already_merged(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T08:00:00Z")

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["outcome"] == f"PR {PR} was already merged"
    assert world.github.events == []
    assert len(_records_of(world.records, "request.done")) == 1


def test_should_answer_the_first_outcome_when_the_same_request_id_comes_again(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)
    first = world.target.execute(_request(sha=world.head))

    # Act
    second = world.target.execute(_request(sha=world.head))

    # Assert
    assert second.to_data() == first.to_data()
    assert len(_events(world.github, "merge")) == 1
    assert len(_records_of(world.records, "request.done")) == 1


def test_should_ring_the_dm_with_one_request_outcome_item_when_the_merge_is_done(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)

    # Act
    world.target.execute(_request(sha=world.head))

    # Assert
    [item] = [record for record in world.records.records("agents/delivery-manager/inbox.jsonl")]
    assert (item.fields["to"], item.fields["item"]) == ("delivery-manager", "request-outcome")
    assert item.fields["ref"] == _records_of(world.records, "request.done")[0].id
    assert [command.agent_id for command in world.woken] == ["delivery-manager"]


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"action": "grade", "story_id": "1-2"}, "CF611"),
        ({"story_id": "1-2"}, "CF611"),
    ],
)
def test_should_refuse_cf611_when_the_action_is_not_built(tmp_path, params, code):
    # Arrange
    world = _world(tmp_path)

    # Act
    act = lambda: world.target.execute(_request(sha=world.head, **params))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code.code == code
    assert world.records.records("requests.jsonl") == []


def test_should_refuse_cf410_when_the_factory_is_paused(tmp_path):
    # Arrange
    world = _world(tmp_path, paused=True)

    # Act
    act = lambda: world.target.execute(_request(sha=world.head))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PAUSED
    assert world.records.records("requests.jsonl") == []


def test_should_refuse_cf201_when_the_caller_is_not_the_delivery_manager(tmp_path):
    # Arrange
    world = _world(tmp_path)
    po = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
    request = ExecuteRequestRequest.from_params(
        {"request_id": "po:request:1", "action": "merge", "pr": PR, "sha": world.head, "work_unit": UNIT}, po
    )

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert world.records.records("requests.jsonl") == []


class LostAnswerGitHub(FakeGitHub):
    """The merge lands and only its answer is lost: the PR is merged while `gh` reports a cut call."""

    def merge_pr(self, number: int, sha: str) -> None:
        self.state = replace(self.state, head_sha=sha, state="MERGED", merged_at="2026-11-02T08:59:00Z")
        self.events.append(("merge", number, sha))
        raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "gh pr merge timed out")


def test_should_answer_done_when_the_merge_landed_and_its_answer_was_lost(tmp_path):
    # Arrange
    world = _world(tmp_path, make_github=LostAnswerGitHub)
    _seed_decision(world.records, sha=world.head)

    # Act
    first = world.target.execute(_request(sha=world.head))
    second = world.target.execute(_request(sha=world.head))

    # Assert
    assert first.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert second.to_data() == first.to_data()
    assert _records_of(world.records, "request.refused") == []
    assert len(_records_of(world.records, "request.done")) == 1
    assert [event[0] for event in world.github.events] == ["check", "merge"]
    assert run_git("rev-list", "--count", f"{world.head}..plan/epic-3", cwd=world.origin).strip() == "1"


def test_should_refuse_cf402_when_the_plan_head_shares_no_history_with_staging(tmp_path):
    # Arrange
    world = _world(tmp_path)
    orphan = tmp_path / "orphan"
    run_git("init", "--quiet", "--initial-branch=plan/epic-9", str(orphan))
    (orphan / PLAN_INDEX).parent.mkdir(parents=True)
    (orphan / PLAN_INDEX).write_text(PLAN_TEXT.replace("epic-3", "epic-9"))
    run_git("add", PLAN_INDEX, cwd=orphan)
    run_git("commit", "--quiet", "-m", "an orphan plan", cwd=orphan)
    head = run_git("rev-parse", "HEAD", cwd=orphan).strip()
    run_git("push", "--quiet", str(world.origin), "plan/epic-9", cwd=orphan)
    world.github.state = replace(world.github.state, head_sha=head, head_branch="plan/epic-9")
    _seed_decision(world.records, sha=head, unit="epic-9")

    # Act
    result = world.target.execute(_request(sha=head, work_unit="epic-9"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert "shares no history" in refused.fields["message"]
    assert world.github.events == []
    assert run_git("rev-parse", "plan/epic-9", cwd=world.origin).strip() == head


def test_should_pass_the_bmad_roots_it_read_when_the_plan_paths_are_checked(tmp_path, monkeypatch):
    # Arrange
    seen: dict = {}

    def spy(paths, planning_root, implementation_root):
        seen.update(paths=tuple(paths), planning=planning_root, implementation=implementation_root)

    monkeypatch.setattr(execute_request_usecase, "plan_pr_only", spy)
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)

    # Act
    world.target.execute(_request(sha=world.head))

    # Assert
    assert seen == {
        "paths": (PLAN_INDEX,),
        "planning": PLANNING_ARTIFACTS,
        "implementation": IMPLEMENTATION_ARTIFACTS,
    }
    assert (PLANNING_ARTIFACTS, IMPLEMENTATION_ARTIFACTS) == (
        ".ai-aftifacts/planning-artifacts",
        ".ai-aftifacts/implementation-artifacts",
    )


def test_should_send_no_board_sync_when_the_plan_pr_merges(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)

    # Act
    world.target.execute(_request(sha=world.head))

    # Assert
    assert world.synced == []


def test_should_send_no_board_sync_when_the_merge_is_refused(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_request(sha=world.head))

    # Assert
    assert world.synced == []
