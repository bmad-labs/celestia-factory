import hashlib
import json
import logging
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator
from celestia.modules.control.usecases.fakes import FakeLocks
from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases import execute_request_usecase
from celestia.modules.delivery.usecases.execute_request_usecase import ExecuteRequestUseCase
from celestia.modules.delivery.usecases.reconcile_runs_usecase import _request_from
from celestia.modules.help.commands.handlers.open_escalation_handler import OpenEscalationHandler
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.help.usecases.fakes import machine_words
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.metering.commands.summarize_story_cost_command import (
    SummarizeStoryCostCommand,
)
from celestia.modules.observing.usecases.fakes import FakeHealth
from celestia.modules.publishing.commands.publish_wiki_command import PublishWikiCommand
from celestia.modules.publishing.commands.sync_board_command import SyncBoardCommand
from celestia.modules.publishing.usecases.fakes import FakeAppToken
from celestia.modules.sessions.commands.epic_restart_command import EpicRestartCommand
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeEpicRestarts, FakeProcess, FakeStops
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.usecases.set_run_state_usecase import SetRunStateUseCase
from celestia.modules.talk.commands.ensure_lab_channel_command import EnsureLabChannelCommand
from celestia.modules.talk.commands.handlers.ensure_lab_channel_handler import (
    EnsureLabChannelHandler,
)
from celestia.modules.talk.usecases.ensure_lab_channel_usecase import EnsureLabChannelUseCase
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.fakes import FakeQuestionThread, finding_thread
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import (
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.blueprint_section import section_hash
from celestia.shared.domain.rules.decision import DECISION, DECISIONS_LOG
from celestia.shared.domain.rules.escalation import NO_APPROVAL_NEEDED, closed_record, escalations_from
from celestia.shared.domain.rules.github_writes import outside_action_key, question_marker
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.review_verdict import verdict_path
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_objects import CheckRun, Comment, Issue, PullRequestState
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout
from celestia.shared.files.repositories.json_health_problem_repository import (
    JsonHealthProblemRepository,
)
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PR = 51
UNIT = "epic-3"
TOKEN = "ghs_secret"
REPO = GitHubRepo("acme", "shop")
PLAN_INDEX = DEFAULT_LAYOUT.plan_index
IMPLEMENTATION_ARTIFACTS = DEFAULT_LAYOUT.implementation_artifacts
SPRINT = ".ai-aftifacts/implementation-artifacts/sprint-status.yaml"
EPICS = ".ai-aftifacts/planning-artifacts/epics.md"
STAGING_PLAN = "# the plan already on staging\n" + (
    "version: 1\n"
    "work_units:\n"
    "  - id: epic-3\n"
    "    flow: project\n"
    "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
    "    reason: Several Stories share one design.\n"
    "stories: []\n"
)
PLAN_TEXT = STAGING_PLAN.removeprefix("# the plan already on staging\n")


class _Journal:
    def note(self, path):
        pass


@dataclass
class FakeGitHub(FakeQuestionThread):
    """The PR the merge reads, the checks the grade reads, and the writes in the order they are made."""

    state: PullRequestState
    error: FactoryError | None = None
    labels: list[tuple[int, str]] = field(default_factory=list)
    label_error: FactoryError | None = None
    events: list[tuple] = field(default_factory=list)
    issue_bodies: list[str] = field(default_factory=list)
    reads: int = 0
    checks: tuple = ()
    checked_shas: list[str] = field(default_factory=list)
    posted: list[tuple] = field(default_factory=list)
    written: dict[str, Comment] = field(default_factory=dict)
    closed: list[int] = field(default_factory=list)
    close_error: FactoryError | None = None
    ready_error: FactoryError | None = None

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        return self.written.get(key)

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        self.posted.append((number, body, in_reply_to))
        self.write(number, body)
        comment = Comment(
            len(self.posted), f"https://github.com/acme/shop/pull/{number}#issuecomment-{len(self.posted)}"
        )
        key = _comment_key(body)
        if key is not None:
            self.written.setdefault(key, comment)
        return comment

    def set_grade_label(self, number: int, grade: str) -> None:
        if self.label_error is not None:
            raise self.label_error
        self.labels.append((number, grade))

    def read_pr(self, number: int) -> PullRequestState:
        self.reads += 1
        return self.state

    def check_runs(self, sha: str) -> tuple:
        self.checked_shas.append(sha)
        return self.checks

    def find_issue(self, key: str) -> Issue | None:
        return None

    def open_issue(self, request) -> Issue:
        number = 77 + len([event for event in self.events if event[0] == "issue"])
        self.events.append(("issue", request.title, request.assignee))
        self.issue_bodies.append(request.body)
        return Issue(number, f"https://github.com/acme/shop/issues/{number}")

    def close_issue(self, number: int) -> None:
        if self.close_error is not None:
            raise self.close_error
        self.closed.append(number)

    def post_check_run(self, name, sha, external_id, title, summary) -> None:
        self.events.append(("check", name, sha, external_id, title, summary))

    def board_set(self, item: str, project_id: str, field_id: str, value: str | int) -> None:
        self.events.append(("board_set", item, project_id, field_id, value))

    def board_set_single_select(self, item: str, project_id: str, field_id: str, option_id: str) -> None:
        self.events.append(("board_set_single_select", item, project_id, field_id, option_id))

    def ready_pr(self, number: int) -> None:
        self.events.append(("ready", number))
        if self.ready_error is not None:
            error, self.ready_error = self.ready_error, None
            raise error
        self.state = replace(self.state, is_draft=False)

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        if self.state.is_draft:
            raise FactoryError(ErrorCode.GRADE_BLOCKS_MERGE, f"PR {number} is still a draft")
        # The gate's push already moved the PR head; a refusal leaves it there, a merge records it.
        self.state = replace(self.state, head_sha=sha)
        if self.error is not None:
            raise self.error
        self.state = replace(self.state, state="MERGED", merged_at="2026-11-02T08:59:00Z")
        self.events.append(("merge", number, sha, subject))


class PlanPushingGitHub(FakeGitHub):
    """The merge lands the PR's plan on `staging`, as GitHub's squash merge does."""

    def __init__(self, state, origin, plan_text, scratch):
        super().__init__(state)
        self.origin = origin
        self.plan_text = plan_text
        self.scratch = scratch

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        super().merge_pr(number, sha, subject)
        push_change(self.origin, "staging", PLAN_INDEX, self.plan_text, self.scratch)


class LandingGitHub(FakeGitHub):
    """The merge lands every head file on `staging` in one commit, as GitHub's squash merge does."""

    def __init__(self, state, origin, files, scratch):
        super().__init__(state)
        self.origin = origin
        self.files = tuple(files)
        self.scratch = scratch

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        super().merge_pr(number, sha, subject)
        run_git("clone", "--quiet", str(self.origin), str(self.scratch))
        run_git("checkout", "--quiet", "staging", cwd=self.scratch)
        for path, text in self.files:
            (self.scratch / path).parent.mkdir(parents=True, exist_ok=True)
            (self.scratch / path).write_text(text, encoding="utf-8")
        run_git("add", "--all", cwd=self.scratch)
        run_git("commit", "--quiet", "-m", "merge the plan PR", cwd=self.scratch)
        run_git("push", "--quiet", "origin", "staging", cwd=self.scratch)


def _comment_key(body: str) -> str | None:
    """The key an Agent body carries in its AD-16 marker, so a second lookup finds the comment."""
    marker = body.rsplit("key=", 1)
    return marker[1].split(" -->")[0].strip() if len(marker) == 2 else None


@dataclass
class FakeConfig:
    wiki: str = "docs/wiki/"
    max_labs: int = 5
    term_set: str = "teyvat"
    owner: str = "octocat"
    board_project: int = 4
    always_review: tuple = ()
    priorities: str = "docs/priorities.md"
    names: dict = field(default_factory=lambda: {"po": "Nahida", "delivery-manager": "Domain Keeper"})
    gold_approver: str = "factory"
    silver_approver: str = "user"
    bronze_approver: str = "user"

    def load(self):
        return SimpleNamespace(
            factory=SimpleNamespace(
                factory_wiki_path=self.wiki,
                max_labs=self.max_labs,
                user_github_login=self.owner,
                board_project_number=self.board_project,
                board_owner=None,
                always_review=self.always_review,
                user_priorities_path=self.priorities,
                gold_approver=self.gold_approver,
                silver_approver=self.silver_approver,
                bronze_approver=self.bronze_approver,
            ),
            term_set=TermSet(name=self.term_set, lab_naming_prompt="Name this Domain.", names=self.names),
        )


@dataclass
class FakeSnapshots:
    """The snapshot files, one document per name, as the runner reads and writes them."""

    documents: dict = field(default_factory=dict)
    writes: int = 0

    def read(self, name):
        document = self.documents.get(name)
        return dict(document) if isinstance(document, dict) else document

    def replace(self, name, document):
        self.documents[name] = dict(document)
        self.writes += 1


@dataclass
class FakeWorktrees:
    """The `worktrees.json` writer as the request use case sees it: one entry per path.

    `error` makes the next `record` raise it, so a test can make the write fail.
    """

    entries: dict = field(default_factory=dict)
    calls: int = 0
    error: Exception | None = None

    def record(self, entry):
        self.calls += 1
        if self.error is not None:
            raise self.error
        self.entries[entry["path"]] = dict(entry)

    def execute(self):
        raise AssertionError("a request never runs the loop's refresh")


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
    home: FactoryHome | None = None
    commands: list = field(default_factory=list)
    registry: JsonRegistryRepository | None = None
    locks: FakeLocks | None = None
    stop: FakeStops | None = None
    process: FakeProcess | None = None
    git: GitSpy | None = None
    health: FakeHealth | None = None
    worktrees: FakeWorktrees | None = None
    bus: CommandBus | None = None


@dataclass
class FakePlan:
    """The plan the board status write reads: one Story per entry, parsed by the real repository."""

    stories: tuple = ()

    def __post_init__(self) -> None:
        self._plan = YamlPlanRepository(Path("/nonexistent"), PyYamlParser(), JsonschemaValidator())

    def entries(self, text):
        return self._plan.entries(text)

    def story(self, story_id):
        found = next((story for story in self.stories if story.id == story_id), None)
        if found is None:
            raise FactoryError(ErrorCode.UNKNOWN_STORY, f"{story_id} is not a Story in {PLAN_INDEX}")
        return found


class GitSpy:
    """The real git API with the calls that decide a worktree's HEAD recorded in order."""

    def __init__(self, git: GitCliApi) -> None:
        self._git = git
        self.calls: list[tuple] = []

    def fetch(self, path: Path, token: str) -> None:
        self.calls.append(("fetch", path))
        self._git.fetch(path, token)

    def worktree_add_detached(self, path: Path, worktree: Path, ref: str) -> None:
        self.calls.append(("worktree_add_detached", path, ref))
        self._git.worktree_add_detached(path, worktree, ref)

    def __getattr__(self, name):
        return getattr(self._git, name)


class NullPlanGit:
    """The real git, except the plan at `staging` reads as None while the tree still lists it."""

    def __init__(self, git) -> None:
        self._git = git

    def __getattr__(self, name):
        return getattr(self._git, name)

    def file_at(self, path, ref, file):
        if file == PLAN_INDEX and ref == REMOTE_STAGING_BRANCH:
            return None
        return self._git.file_at(path, ref, file)


class BrokenDependencyHealth(FakeHealth):
    """A health store whose dependency writes fail, as a full disk does."""

    def add(self, key, message, now):
        if key.startswith("plan:depends-on:"):
            raise OSError("the health file is full")
        super().add(key, message, now)


class BrokenDriftHealth(FakeHealth):
    """A health store whose Blueprint writes fail, as a full disk does."""

    def remove(self, key):
        if key.startswith("blueprint:"):
            raise OSError("the health file is full")
        super().remove(key)

    def add(self, key, message, now):
        if key.startswith("blueprint:"):
            raise OSError("the health file is full")
        super().add(key, message, now)


class StaleRemoveHealth(FakeHealth):
    """A health store that cannot remove one named stale key, as a torn write does."""

    def __init__(self, stale):
        super().__init__()
        self.stale = stale

    def remove(self, key):
        if key == self.stale:
            raise OSError("the old key did not clear")
        super().remove(key)


class NullDocGit:
    """The real git, except one Blueprint document reads as None while the tree still lists it."""

    def __init__(self, git, doc) -> None:
        self._git = git
        self._doc = doc

    def __getattr__(self, name):
        return getattr(self._git, name)

    def file_at(self, path, ref, file):
        if file == self._doc and ref == REMOTE_STAGING_BRANCH:
            return None
        return self._git.file_at(path, ref, file)


class StubMergeProposal:
    """The merge of a Proposal as the request use case sees it: an outcome and its key, or a refusal."""

    def __init__(self, error=None):
        self.requests = []
        self.error = error

    def execute(self, request, now):
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return f"PR {request.pr} squash-merged to main", f"merge:{request.pr}:{request.sha}"


class StubRefreshRefs:
    """The hash write as the request use case sees it: an outcome and its key."""

    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return "the hashes of 1-1 now match", "refresh-refs:abc"


def _world(
    tmp_path,
    *,
    plan_text=PLAN_TEXT,
    seed_staging=None,
    make_github=None,
    paused=False,
    fail_stop=False,
    fail_launch=False,
    fail_launch_with: Exception | None = None,
    plan=None,
    config=None,
    head_branch="plan/epic-3",
    head_files=None,
    records_wrapper=None,
    main_branch=None,
    layout=DEFAULT_LAYOUT,
    merge_proposal=None,
    refresh_refs=None,
) -> World:
    origin = make_origin(tmp_path)
    # The Factory's own working branch exists on every installed product repo (AD-7).
    run_git("branch", "staging", "main", cwd=origin)
    seeds = (
        [(PLAN_INDEX, STAGING_PLAN)]
        if seed_staging is None
        else seed_staging
        if isinstance(seed_staging, list)
        else [seed_staging]
    )
    for index, (path, text) in enumerate(seeds):
        push_change(origin, "staging", path, text, tmp_path / f"seeded-{index}")
    changes = list(head_files if head_files is not None else [(PLAN_INDEX, plan_text)])
    head = ""
    for index, (path, text) in enumerate(changes):
        head = push_change(origin, head_branch, path, text, tmp_path / f"po-{index}", start="staging")
    gate = tmp_path / "gate"
    git = GitSpy(GitCliApi())
    git.clone(str(origin), gate, TOKEN)
    git.fetch(gate, TOKEN)
    records = JsonlRecordRepository(tmp_path / "factory", _Journal(), JsonschemaValidator(), lambda: NOW)
    if records_wrapper is not None:
        records = records_wrapper(records)
    snapshots = FakeSnapshots({"control.json": {"paused": True}} if paused else {})
    state = PullRequestState(
        PR,
        "https://github.com/acme/shop/pull/51",
        head,
        head_branch,
        "staging",
        "OPEN",
        None,
        "3: the plan",
    )
    github = (make_github or FakeGitHub)(state)
    settings = config or FakeConfig()
    woken = []
    synced = []
    commands = []
    bus = CommandBus()
    bus.register(WakeAgentCommand, lambda command: woken.append(command))
    # Every Story merge asks for the retrospective declaration; a test that proves the item registers the
    # real handler over it with `_retro_notice`.
    bus.register(AnnounceRetroCommand, lambda command: None)
    bus.register(SyncBoardCommand, lambda command: synced.append(command))
    bus.register(EnsureLabChannelCommand, EnsureLabChannelHandler(EnsureLabChannelUseCase(records)).execute)

    launch_failures = [1 if fail_launch else 0]

    def launch_session(command):
        commands.append(command)
        if launch_failures[0] > 0:
            launch_failures[0] -= 1
            raise fail_launch_with or FactoryError(
                ErrorCode.NAME_TAKEN, "Another live session is named Ganyu"
            )

    bus.register(LaunchSessionCommand, launch_session)

    def stop_session(command):
        commands.append(command)
        if fail_stop:
            raise FactoryError(ErrorCode.UNKNOWN, "the tmux server did not answer")

    bus.register(StopSessionCommand, stop_session)
    bus.register(EpicRestartCommand, lambda command: commands.append(command))
    bus.register(PublishWikiCommand, lambda command: commands.append(command))
    home = FactoryHome(tmp_path / "home")
    registry = JsonRegistryRepository(home.sessions_file)
    bus.register(
        OpenEscalationCommand,
        OpenEscalationHandler(OpenEscalationUseCase(github, records, registry, settings, REPO)).execute,
    )
    locks = FakeLocks()
    stop = FakeStops()
    process = FakeProcess()
    # AD-8: every Agent worktree lives under the work clone, never inside the gate. Its remote is the
    # local origin, so the Lab's fetch reaches no network.
    git.clone_local(origin, home.work, "https://github.com/acme/shop")
    run_git("remote", "set-url", "origin", str(origin), cwd=home.work)
    health = FakeHealth()
    worktrees = FakeWorktrees()
    target = ExecuteRequestUseCase(
        github,
        git,
        FakeAppToken(),
        settings,
        records,
        snapshots,
        registry,
        locks,
        stop,
        process,
        bus,
        gate,
        gate / "approve",
        home,
        plan or FakePlan(),
        health,
        worktrees,
        merge_proposal or StubMergeProposal(),
        refresh_refs or StubRefreshRefs(),
        lambda: NOW,
        main_branch=main_branch or MainBranch(),
        layout=layout,
    )
    return World(
        origin,
        gate,
        head,
        github,
        records,
        snapshots,
        target,
        woken,
        synced,
        home,
        commands,
        registry,
        locks,
        stop,
        process,
        git,
        health,
        worktrees,
        bus,
    )


def _seed_decision(records, *, pr=PR, sha=None, unit=UNIT, subject="split", approves=True) -> Record:
    fields = {
        "approves": approves,
        "subject": subject,
        "question": "Approve the Epic 3 plan?",
        "user_words": "yes",
        "where": "https://github.com/acme/shop/pull/51",
        "pr": pr,
        "sha": sha,
        "work_unit": unit,
        "copy_url": "https://github.com/acme/shop/pull/51#issuecomment-2002",
    }
    request_id = "po:decision:plan" if approves else "po:decision:plan:no"
    return records.append(DECISIONS_LOG, Record.create("po", DECISION, request_id, fields, NOW))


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


def test_should_mark_a_draft_pr_ready_before_the_merge_when_a_plan_pr_merges(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)
    world.github.state = replace(world.github.state, is_draft=True)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    kinds = [event[0] for event in world.github.events]
    assert kinds.index("ready") < kinds.index("merge")


def test_should_leave_the_head_at_the_record_when_ready_fails_so_a_retry_merges(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)
    world.github.state = replace(world.github.state, is_draft=True)
    approved = run_git("rev-parse", world.github.state.head_branch, cwd=world.origin).strip()
    world.github.ready_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the ready call was cut")

    # Act
    first = world.target.execute(_request(sha=world.head))
    after_fault = run_git("rev-parse", world.github.state.head_branch, cwd=world.origin).strip()
    second = world.target.execute(_request(sha=world.head))

    # Assert
    assert first.to_data()["code"] == "CF501"
    assert after_fault == approved
    assert approved == world.head
    assert second.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    kinds = [event[0] for event in world.github.events]
    assert kinds.count("ready") == 2
    assert kinds.index("ready") < kinds.index("merge")


def test_should_refuse_a_draft_story_pr_and_name_the_kind_when_the_merge_asks(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.github.state = replace(world.github.state, is_draft=True)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert _story_merge_events(world)[1] == []
    assert run_git("rev-parse", world.github.state.head_branch, cwd=world.origin).strip() == world.head
    assert _states(world)[-1].fields["to"] == "claimed"
    [refused] = _records_of(world.records, "request.refused")
    assert "draft" in refused.fields["message"] and "Story" in refused.fields["message"]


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
        def merge_pr(self, number, sha, subject=None):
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


def test_should_refuse_cf611_when_the_action_is_not_built(tmp_path):
    # Arrange
    world = _world(tmp_path)
    request = ExecuteRequestRequest.from_params(
        {"request_id": "delivery-manager:request:watch:1", "action": "announce-release"}, DM
    )

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code.code == "CF611"
    assert "`request announce-release`" in raised.value.message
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

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        self.state = replace(self.state, head_sha=sha, state="MERGED", merged_at="2026-11-02T08:59:00Z")
        self.events.append(("merge", number, sha, subject))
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


def test_should_pass_the_injected_layout_when_the_plan_paths_are_checked(tmp_path, monkeypatch):
    # Arrange
    seen: dict = {}

    def spy(paths, layout):
        seen.update(paths=tuple(paths), layout=layout)

    monkeypatch.setattr(execute_request_usecase, "plan_pr_only", spy)
    layout = ProductLayout(specs="docs/work/specs")
    world = _world(tmp_path, layout=layout)
    _seed_decision(world.records, sha=world.head)

    # Act
    world.target.execute(_request(sha=world.head))

    # Assert
    assert seen["paths"] == (PLAN_INDEX,)
    assert seen["layout"] is layout


RENAMED = ProductLayout(
    planning_artifacts=".ai-artifacts/planning-artifacts",
    implementation_artifacts=".ai-artifacts/implementation-artifacts",
    specs=".ai-artifacts/specs",
)


def test_should_merge_a_plan_pr_that_changes_the_moved_epics_file_when_the_layout_renames_the_folders(
    tmp_path,
):
    # Arrange
    world = _world(
        tmp_path,
        layout=RENAMED,
        seed_staging=[(RENAMED.plan_index, STAGING_PLAN)],
        head_files=[(RENAMED.plan_index, PLAN_TEXT), (RENAMED.epics, "# Epics\n\nOne more sentence.\n")],
    )
    _seed_decision(world.records, sha=world.head)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert [event[0] for event in world.github.events] == ["check", "merge"]
    assert _records_of(world.records, "request.refused") == []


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


DECISION_IN_PLAN = "0199a6f0-0530-7000-8000-000000000053"
REF = (
    "    blueprint_refs:\n"
    "      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md\n"
    "        anchor: FR-1\n"
    "        sha256: " + "a" * 64 + "\n"
)
APPROVED_PLAN = (
    "version: 1\n"
    "work_units:\n"
    "  - id: epic-3\n"
    "    flow: project\n"
    "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
    "    reason: Several Stories share one design.\n"
    f"    approved_by: {DECISION_IN_PLAN}\n"
    "stories:\n"
    "  - id: 3-1\n"
    "    unit: epic-3\n"
    "    title: The first Story\n"
    "    kind: feature\n"
    "    depends_on: []\n"
    "    touches:\n"
    "      - src/**\n" + REF
)
REVISED_PLAN = APPROVED_PLAN.replace("The first Story", "The first Story, revised")
DEPENDENCY_BASE_PLAN = APPROVED_PLAN.replace(
    "stories:\n",
    "stories:\n"
    "  - id: 3-2\n"
    "    unit: epic-3\n"
    "    title: The Story before\n"
    "    kind: feature\n"
    "    depends_on: []\n"
    "    touches:\n"
    "      - src/**\n" + REF,
)
DEPENDENCY_HEAD_PLAN = DEPENDENCY_BASE_PLAN.replace(
    "  - id: 3-1\n    unit: epic-3\n    title: The first Story\n    kind: feature\n    depends_on: []\n",
    "  - id: 3-1\n"
    "    unit: epic-3\n"
    "    title: The first Story\n"
    "    kind: feature\n"
    "    depends_on:\n"
    "      - 3-2\n",
)
EMPTY_STORIES_PLAN = APPROVED_PLAN[: APPROVED_PLAN.index("stories:")] + "stories: []\n"


def _story_yaml(story_id: str, depends_on=()) -> str:
    needs = "".join(f"      - {needed}\n" for needed in depends_on)
    deps = "    depends_on:\n" + needs if depends_on else "    depends_on: []\n"
    return (
        f"  - id: {story_id}\n"
        "    unit: epic-3\n"
        "    title: A Story\n"
        "    kind: feature\n" + deps + "    touches:\n"
        "      - src/**\n" + REF
    )


def _dependency_plan(depends_on=()) -> str:
    """One approved unit whose 3-1 Story depends on the given earlier Stories."""
    return (
        "version: 1\n"
        "work_units:\n"
        "  - id: epic-3\n"
        "    flow: project\n"
        "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
        "    reason: Several Stories share one design.\n"
        f"    approved_by: {DECISION_IN_PLAN}\n"
        "stories:\n" + _story_yaml("3-2") + _story_yaml("3-3") + _story_yaml("3-1", depends_on)
    )


def _depends_key(story_id: str, dependencies=()) -> str:
    text = "\n".join(sorted(dependencies)) if dependencies else "none"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return f"plan:depends-on:{story_id}:{digest}"


DEPENDENCY_LIVE_BASE = (
    APPROVED_PLAN + "  - id: 3-2\n"
    "    unit: epic-3\n"
    "    title: The dependent Story\n"
    "    kind: feature\n"
    "    depends_on:\n"
    "      - 3-1\n"
    "    touches:\n"
    "      - docs/**\n" + REF
)
DEPENDENCY_LIVE_HEAD = DEPENDENCY_LIVE_BASE.replace("The first Story", "The first Story, revised")
DEPENDENCY_UNAPPROVED_BASE = DEPENDENCY_BASE_PLAN.replace(f"    approved_by: {DECISION_IN_PLAN}\n", "")
DEPENDENCY_UNAPPROVED_HEAD = DEPENDENCY_HEAD_PLAN.replace(f"    approved_by: {DECISION_IN_PLAN}\n", "")
NEW_UNIT_PLAN = APPROVED_PLAN.replace(
    "stories:\n",
    "  - id: epic-4\n"
    "    flow: project\n"
    "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
    "    reason: A new Epic.\n"
    "stories:\n"
    "  - id: 4-1\n"
    "    unit: epic-4\n"
    "    title: The new Epic's first Story\n"
    "    kind: feature\n"
    "    depends_on: []\n"
    "    touches:\n"
    "      - docs/**\n" + REF,
)
QUICK_PLAN = (
    "version: 1\n"
    "work_units:\n"
    "  - id: spec-billing\n"
    "    flow: quick\n"
    "    path: .ai-aftifacts/specs/spec-billing/SPEC.md\n"
    "    reason: One spec folder.\n"
    f"    approved_by: {DECISION_IN_PLAN}\n"
    "stories:\n"
    "  - id: billing.3\n"
    "    unit: spec-billing\n"
    "    title: Export invoices\n"
    "    kind: feature\n"
    "    depends_on: []\n"
    "    touches:\n"
    "      - src/billing/**\n" + REF
)
REVISED_QUICK_PLAN = QUICK_PLAN.replace("Export invoices", "Export invoices, revised")
EMPTY_QUICK_PLAN = QUICK_PLAN[: QUICK_PLAN.index("stories:")] + "stories: []\n"
MIXED_NEW_UNIT_PLAN = QUICK_PLAN.replace(
    "stories:\n",
    "  - id: epic-6\n"
    "    flow: project\n"
    "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
    "    reason: The next Epic.\n"
    "stories:\n"
    "  - id: 6-1\n"
    "    unit: epic-6\n"
    "    title: The new Epic's first Story\n"
    "    kind: feature\n"
    "    depends_on: []\n"
    "    touches:\n"
    "      - docs/**\n" + REF,
)
QUICK_SPEC = ".ai-aftifacts/specs/spec-billing/stories/3-export.md"


def _seed_plan_verdict(world, sha, verdict="approve"):
    world.snapshots.documents[verdict_path(PR, sha)] = {
        "pr": PR,
        "sha": sha,
        "verdict": verdict,
        "review_url": "https://github.com/acme/shop/pull/51#pullrequestreview-1000",
        "findings": [],
    }


def _merge_inside_plan(tmp_path, plan_text=REVISED_PLAN):
    return _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, APPROVED_PLAN),
        plan_text=plan_text,
    )


def test_should_merge_with_no_decision_record_when_the_verdict_approves_a_change_inside_a_unit(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    [check] = _events(world.github, "check")
    assert result.to_data()["outcome"] == (
        f"PR {PR} squash-merged to staging with epic-3 reviewed by the Review Lead"
    )
    assert len(_events(world.github, "merge")) == 1
    assert check[4:] == (
        "epic-3 reviewed",
        f"Review Lead approved {world.head[:12]}; every path is a Ticket Tree file",
    )
    assert _records_of(world.records, "request.refused") == []
    assert world.records.records(DECISIONS_LOG) == []
    assert run_git("rev-list", "--count", f"{world.head}..plan/epic-3", cwd=world.origin).strip() == "0"


def _open_finding_worlds():
    """Each kind of merge the runner makes, ready to merge: its world and its request."""

    def story(tmp_path):
        world = _story_merge_world(tmp_path)
        return world, _merge_request(world.head)

    def retro(tmp_path):
        world = _retro_world(tmp_path)
        _seed_plan_verdict(world, world.head)
        return world, _retro_request(world.head)

    def plan_inside(tmp_path):
        world = _merge_inside_plan(tmp_path)
        _seed_plan_verdict(world, world.head)
        return world, _request(sha=world.head, work_unit="epic-3")

    def plan_new_unit(tmp_path):
        world = _world(tmp_path, seed_staging=(PLAN_INDEX, APPROVED_PLAN), plan_text=NEW_UNIT_PLAN)
        _seed_decision(world.records, sha=world.head, unit="epic-4")
        return world, _request(sha=world.head, work_unit="epic-4")

    return [story, retro, plan_inside, plan_new_unit]


@pytest.mark.parametrize("make", _open_finding_worlds(), ids=lambda make: make.__name__)
def test_should_refuse_cf415_then_merge_on_the_same_request_when_the_finding_is_settled(tmp_path, make):
    # Arrange
    world, request = make(tmp_path)
    world.github.threads = (finding_thread(1001),)

    # Act
    refused = world.target.execute(request)
    merges_while_open = len(_events(world.github, "merge"))
    world.github.threads = (finding_thread(1001, settled=True),)
    merged = world.target.execute(request)

    # Assert
    assert (refused.to_data()["code"], merges_while_open) == ("CF415", 0)
    assert "#discussion_r1001" in _records_of(world.records, "request.refused")[0].fields["message"]
    assert merged.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_events(world.github, "merge")) == 1


def test_should_grade_and_ask_the_user_only_when_every_finding_is_settled(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(gold_approver="user"))
    world.github.threads = (finding_thread(1001),)

    # Act
    refused = world.target.execute(_grade_request(world.head))
    before = (len(_grades(world)), len(world.github.posted))
    world.github.threads = (finding_thread(1001, settled=True),)
    world.target.execute(_grade_request(world.head))

    # Assert
    assert (refused.to_data()["code"], before) == ("CF415", (0, 0))
    assert (len(_grades(world)), len(world.github.posted)) == (1, 1)


def test_should_finish_a_started_merge_when_a_finding_is_open(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, state="merging")
    world.github.threads = (finding_thread(1001),)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert len(_events(world.github, "merge")) == 1


def test_should_refresh_the_plan_tree_when_a_plan_pr_merges(tmp_path):
    # Arrange: J5's claim read `gate/merge`, which only the board sync refreshed.
    spec_text = "---\ntitle: Export invoices\nstatus: ready-for-dev\n---\n"
    files = [(PLAN_INDEX, REVISED_PLAN), (QUICK_SPEC, spec_text)]
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, APPROVED_PLAN),
        head_files=files,
        make_github=lambda state: LandingGitHub(state, tmp_path / "origin.git", files, tmp_path / "landed"),
    )
    _seed_plan_verdict(world, world.head)
    handler = SyncStagingHandler(
        world.git,
        FakeAppToken(),
        str(world.origin),
        world.gate,
        world.records,
        world.snapshots,
        world.health,
        world.bus,
        YamlPlanRepository(world.gate / "merge", PyYamlParser(), JsonschemaValidator()),
        main_branch=MainBranch(),
    )
    world.bus.register(SyncStagingCommand, handler.execute)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert world.git.file_at(world.gate / "merge", "HEAD", QUICK_SPEC) == spec_text


def test_should_refuse_cf401_when_the_newest_answer_at_the_plan_head_is_a_no(tmp_path):
    # Arrange: the User said yes, then changed the answer at the same head.
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)
    _seed_decision(world.records, sha=world.head, approves=False)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _events(world.github, "merge") == []


def test_should_send_no_plan_tree_refresh_when_the_merge_is_refused(tmp_path):
    # Arrange: a refused merge changed nothing, so the tree is not touched.
    world = _world(tmp_path)
    _seed_decision(world.records, sha="8" * 40)
    refreshes = []
    world.bus.register(SyncStagingCommand, refreshes.append)

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert refreshes == []


def test_should_log_and_keep_the_merge_when_the_plan_tree_refresh_is_refused(tmp_path, caplog):
    # Arrange: a refresh fault is maintenance, so the merge still answers accepted.
    files = [(PLAN_INDEX, REVISED_PLAN)]
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, APPROVED_PLAN),
        head_files=files,
        make_github=lambda state: LandingGitHub(state, tmp_path / "origin.git", files, tmp_path / "landed"),
    )
    _seed_plan_verdict(world, world.head)

    def refuse(command):
        raise FactoryError(ErrorCode.UNKNOWN, "the fetch was refused")

    world.bus.register(SyncStagingCommand, refuse)

    # Act
    with caplog.at_level(logging.WARNING):
        result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert "the fetch was refused" in caplog.text


def test_should_claim_the_merged_story_after_the_plan_pr_merge(tmp_path):
    # Arrange: J5's first claim reads gate/merge, which the merge must have refreshed.
    spec_text = "---\ntitle: Export invoices\nstatus: ready-for-dev\n---\n"
    files = [(PLAN_INDEX, REVISED_PLAN), (QUICK_SPEC, spec_text)]
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, APPROVED_PLAN),
        head_files=files,
        make_github=lambda state: LandingGitHub(state, tmp_path / "origin.git", files, tmp_path / "landed"),
    )
    _seed_plan_verdict(world, world.head)
    handler = SyncStagingHandler(
        world.git,
        FakeAppToken(),
        str(world.origin),
        world.gate,
        world.records,
        world.snapshots,
        world.health,
        world.bus,
        YamlPlanRepository(world.gate / "merge", PyYamlParser(), JsonschemaValidator()),
        main_branch=MainBranch(),
    )
    world.bus.register(SyncStagingCommand, handler.execute)
    target = SetRunStateUseCase(
        world.git,
        world.gate,
        YamlPlanRepository(world.gate / "merge", PyYamlParser(), JsonschemaValidator()),
        world.records,
        world.snapshots,
        world.bus,
        world.github,
        FakeEpicRestarts(),
        lambda: NOW,
        main_branch=MainBranch(),
    )
    claim = SetRunStateRequest.from_params(
        {
            "request_id": "delivery-manager:run:3-1:claimed",
            "story_id": "3-1",
            "to": "claimed",
            "lab_id": "lab-1",
        },
        Caller("delivery-manager", Role.DELIVERY_MANAGER),
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))
    presented = target.execute(claim)

    # Assert
    assert presented.to_data()["to"] == "claimed"
    [move] = world.records.records("runs/3-1/state.jsonl")
    assert move.fields["sha"]


def test_should_open_one_health_problem_when_a_storys_depends_on_changed_in_the_plan(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    [problem] = [entry for key, entry in world.health.open.items() if key.startswith("plan:depends-on:3-1:")]
    assert "3-2" in problem.message


def test_should_write_no_dependency_problem_when_a_new_story_lists_its_depends_on(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, _dependency_plan(())),
        plan_text=_dependency_plan(()) + _story_yaml("3-4", ("3-1",)),
    )
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert not any(key.startswith("plan:depends-on:3-4:") for key in world.health.open)


def test_should_write_the_previous_list_when_an_existing_story_moves_a_dependency(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, _dependency_plan(("3-2",))),
        plan_text=_dependency_plan(("3-3",)),
    )
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    [problem] = [entry for key, entry in world.health.open.items() if key.startswith("plan:depends-on:3-1:")]
    assert problem.message == "Story 3-1 depends_on changed from 3-2 to 3-3"


def test_should_write_one_dependency_row_when_an_existing_story_gains_a_depends_on(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    [problem] = [entry for key, entry in world.health.open.items() if key.startswith("plan:depends-on:3-1:")]
    assert problem.message == "Story 3-1 depends_on gained 3-2"


def test_should_keep_the_health_problem_when_a_later_plan_leaves_depends_on_unchanged(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)
    world.health.add(
        "plan:depends-on:3-1:bbbbbbbbbbbb",
        "free text that is not machine readable",
        NOW,
    )
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert "plan:depends-on:3-1:bbbbbbbbbbbb" in world.health.open


def test_should_keep_another_plans_dependency_problem_when_this_plan_does_not_touch_the_story(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_LIVE_BASE),
        plan_text=DEPENDENCY_LIVE_HEAD,
    )
    world.health.add(
        "plan:depends-on:3-2:aaaaaaaaaaaa",
        "another Plan PR opened this",
        NOW,
    )
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert "plan:depends-on:3-2:aaaaaaaaaaaa" in world.health.open


def test_should_remove_the_health_problem_when_the_story_leaves_the_plan(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path, plan_text=EMPTY_STORIES_PLAN)
    world.health.add(
        "plan:depends-on:3-1:aaaaaaaaaaaa",
        "Story 3-1 depends_on changed",
        NOW,
    )
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert "plan:depends-on:3-1:aaaaaaaaaaaa" not in world.health.open


def test_should_open_one_health_problem_when_an_approved_plan_pr_changes_a_dependency(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_UNAPPROVED_BASE),
        plan_text=DEPENDENCY_UNAPPROVED_HEAD,
    )
    _seed_decision(world.records, sha=world.head)
    world.health.open.clear()

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert any(key.startswith("plan:depends-on:3-1:") for key in world.health.open)


def test_should_clear_the_blueprint_drift_when_a_merged_plan_refreshes_the_hashes(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=[
            (PLAN_INDEX, _grade_plan("a" * 64)),
            (BLUEPRINT, BLUEPRINT_TEXT),
        ],
        plan_text=_grade_plan(section_hash(BLUEPRINT_TEXT, "login")),
        make_github=lambda state: PlanPushingGitHub(
            state,
            tmp_path / "origin.git",
            _grade_plan(section_hash(BLUEPRINT_TEXT, "login")),
            tmp_path / "merged-plan",
        ),
    )
    world.health.add("blueprint:drift", f"{GRADE_STORY} {BLUEPRINT}#login", NOW)
    _seed_decision(world.records, sha=world.head, unit="epic-5")
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-5"))

    # Assert
    assert "blueprint:drift" not in world.health.open


def test_should_write_the_dependency_problem_when_the_merge_already_happened_and_the_write_was_lost(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T08:59:00Z",
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert any(key.startswith("plan:depends-on:3-1:") for key in world.health.open)


def test_should_not_remove_a_key_whose_message_is_not_machine_readable(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)
    world.health.add("plan:depends-on:3-1:ffffffffffff", "free text only", NOW)
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert "plan:depends-on:3-1:ffffffffffff" in world.health.open


def test_should_keep_the_new_key_when_the_old_removal_fails(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    stale = "plan:depends-on:3-1:ffffffffffff"
    health = StaleRemoveHealth(stale)
    health.add(stale, "an older key", NOW)
    world.target._health = health
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert _depends_key("3-1", ()) in health.open


def test_should_keep_the_unreadable_flag_for_a_story_no_later_report_covers(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.health.add("plan:depends-on-unreadable:3-2", "another Story's report failed", NOW)
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert "plan:depends-on-unreadable:3-2" in world.health.open


def test_should_clear_the_unreadable_flag_for_the_story_the_later_report_writes(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.health.add("plan:depends-on-unreadable:3-1", "this Story's report failed", NOW)
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert "plan:depends-on-unreadable:3-1" not in world.health.open


def test_should_keep_one_key_when_the_same_story_changes_twice(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, _dependency_plan()),
        plan_text=_dependency_plan(("3-2",)),
    )
    _seed_plan_verdict(world, world.head)
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))
    push_change(world.origin, "staging", PLAN_INDEX, _dependency_plan(("3-2",)), tmp_path / "merged")
    second = push_change(
        world.origin,
        "plan/second",
        PLAN_INDEX,
        _dependency_plan(("3-3",)),
        tmp_path / "second-plan",
        start="staging",
    )
    world.github.state = replace(
        world.github.state,
        head_sha=second,
        head_branch="plan/second",
        state="OPEN",
        merged_at=None,
    )
    _seed_plan_verdict(world, second)

    # Act
    world.target.execute(
        _request(sha=second, work_unit="epic-3", request_id="delivery-manager:request:merge:51:second")
    )

    # Assert
    keys = [key for key in world.health.open if key.startswith("plan:depends-on:3-1:")]
    assert keys == [_depends_key("3-1", ("3-2",))]


def test_should_remove_a_key_written_by_an_older_runner(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.health.add("plan:depends-on:3-1", "an older key with no digest segment", NOW)
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert "plan:depends-on:3-1" not in world.health.open
    assert _depends_key("3-1", ()) in world.health.open


def test_should_write_the_dependency_problem_to_a_real_health_file(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    health = JsonHealthProblemRepository(tmp_path / "health.json", lambda: NOW)
    world.target._health = health
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    [problem] = [entry for entry in health.problems() if entry.key.startswith("plan:depends-on:")]
    assert problem.key == _depends_key("3-1", ())


def test_should_land_the_done_when_the_dependency_report_cannot_be_written(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.target._health = BrokenDependencyHealth()
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert _records_of(world.records, "request.done")


def test_should_land_the_done_when_the_drift_report_cannot_be_written(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.target._health = BrokenDriftHealth()
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert _records_of(world.records, "request.done")


def test_should_not_re_add_a_dependency_consumed_after_the_merge_on_a_replay(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T08:00:00Z",
    )
    world.records.append(
        "health.jsonl",
        Record.create(
            "runner",
            "health.digest",
            "runner:health:consumed",
            {
                "ok": True,
                "problems": [{"check": "dependency-changed", "subject": "3-1", "detail": "changed"}],
            },
            NOW,
        ),
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert not any(key.startswith("plan:depends-on:3-1") for key in world.health.open)


def test_should_treat_a_digest_in_the_same_second_as_newer_than_the_merge(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T09:00:00Z",
    )
    world.records.append(
        "health.jsonl",
        Record.create(
            "runner",
            "health.digest",
            "runner:health:same-second",
            {
                "ok": True,
                "problems": [{"check": "dependency-changed", "subject": "3-1", "detail": "changed"}],
            },
            NOW.replace(microsecond=500000),
        ),
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert not any(key.startswith("plan:depends-on:3-1") for key in world.health.open)


def test_should_re_add_the_dependency_when_the_only_digest_predates_the_merge(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T09:00:00Z",
    )
    world.records.append(
        "health.jsonl",
        Record.create(
            "runner",
            "health.digest",
            "runner:health:older",
            {
                "ok": True,
                "problems": [{"check": "dependency-changed", "subject": "3-1", "detail": "changed"}],
            },
            NOW - timedelta(hours=1),
        ),
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert any(key.startswith("plan:depends-on:3-1:") for key in world.health.open)


def test_should_re_add_the_dependency_when_the_digest_names_another_check(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T08:00:00Z",
    )
    world.records.append(
        "health.jsonl",
        Record.create(
            "runner",
            "health.digest",
            "runner:health:other-check",
            {"ok": True, "problems": [{"check": "stuck-lab", "subject": "3-1", "detail": "stalled"}]},
            NOW,
        ),
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert any(key.startswith("plan:depends-on:3-1:") for key in world.health.open)


def test_should_not_remove_a_later_plans_dependency_problem_on_a_replay(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, DEPENDENCY_BASE_PLAN),
        plan_text=DEPENDENCY_HEAD_PLAN,
    )
    key = _depends_key("3-2", ())
    world.health.add(key, "another Plan PR opened this", NOW)
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T08:59:00Z",
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert key in world.health.open


def test_should_reconcile_the_blueprint_drift_when_the_plan_merge_is_replayed(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=[
            (PLAN_INDEX, _grade_plan("a" * 64)),
            (BLUEPRINT, BLUEPRINT_TEXT),
        ],
        plan_text=_grade_plan(section_hash(BLUEPRINT_TEXT, "login")),
    )
    world.health.add("blueprint:drift", f"{GRADE_STORY} {BLUEPRINT}#login", NOW)
    push_change(
        world.origin,
        "staging",
        PLAN_INDEX,
        _grade_plan(section_hash(BLUEPRINT_TEXT, "login")),
        tmp_path / "refreshed-plan",
    )
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T08:59:00Z",
    )
    handler = SyncStagingHandler(
        world.git,
        FakeAppToken(),
        str(world.origin),
        world.gate,
        world.records,
        world.snapshots,
        world.health,
        world.bus,
        YamlPlanRepository(world.gate / "merge", PyYamlParser(), JsonschemaValidator()),
        main_branch=MainBranch(),
    )
    world.bus.register(SyncStagingCommand, handler.execute)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-5"))

    # Assert
    assert "blueprint:drift" not in world.health.open
    # The replay heals a crash between the merge and the refresh: the new tree holds the merged plan.
    assert world.git.file_at(world.gate / "merge", "HEAD", PLAN_INDEX) == _grade_plan(
        section_hash(BLUEPRINT_TEXT, "login")
    )


def test_should_keep_the_live_drift_when_a_replay_names_an_older_sha(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=[
            (PLAN_INDEX, _grade_plan("a" * 64)),
            (BLUEPRINT, BLUEPRINT_TEXT),
        ],
        plan_text=_grade_plan(section_hash(BLUEPRINT_TEXT, "login")),
    )
    live = f"{GRADE_STORY} {BLUEPRINT}#login"
    world.health.add("blueprint:drift", live, NOW)
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T08:59:00Z",
    )

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-5"))

    # Assert
    assert world.health.open["blueprint:drift"].message == live


def test_should_stamp_no_approved_by_when_a_revised_story_merges_inside_the_unit(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    plan = _branch_plan(world.origin)
    assert len(_events(world.github, "merge")) == 1
    assert plan.count("approved_by:") == 1
    assert f"approved_by: {DECISION_IN_PLAN}" in plan


def test_should_refuse_cf304_and_merge_nothing_when_the_plan_pr_has_no_verdict(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF304"
    assert "Review Lead" in refused.fields["message"]
    assert world.github.events == []


def test_should_refuse_cf304_when_the_verdict_sends_the_plan_pr_back(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)
    _seed_plan_verdict(world, world.head, verdict="send-back")

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    assert result.to_data()["code"] == "CF304"
    assert world.github.events == []


def test_should_refuse_cf401_when_a_plan_pr_adds_a_unit_and_no_decision_record_names_it(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, APPROVED_PLAN), plan_text=NEW_UNIT_PLAN)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-4"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF401"
    assert "Decision Record" in refused.fields["message"]
    assert "adds work unit epic-4" in refused.fields["message"]
    assert world.github.events == []


def test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, APPROVED_PLAN), plan_text=NEW_UNIT_PLAN)
    decision = _seed_decision(world.records, sha=world.head, unit="epic-4")

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-4"))

    # Assert
    plan = _branch_plan(world.origin)
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_events(world.github, "merge")) == 1
    assert f"approved_by: {decision.id}" in plan
    assert plan.count("approved_by:") == 2
    [merge] = _events(world.github, "merge")
    approval = run_git("rev-parse", "plan/epic-3", cwd=world.origin).strip()
    assert merge[2] == approval
    assert approval != world.head
    assert f"approved_by: {decision.id}" in run_git("show", f"{approval}:{PLAN_INDEX}", cwd=world.origin)


def test_should_refuse_cf401_naming_bronze_when_a_running_story_spec_changes(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, QUICK_PLAN), plan_text=REVISED_QUICK_PLAN)
    head = push_change(world.origin, "plan/epic-3", QUICK_SPEC, "# build it\n", tmp_path / "spec")
    world.github.state = replace(world.github.state, head_sha=head)
    _seed_run(world.records, to="building", story_id="billing.3")
    _seed_plan_verdict(world, head)

    # Act
    result = world.target.execute(_request(sha=head, work_unit="spec-billing"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF401"
    assert "Bronze" in refused.fields["message"]
    assert "billing.3" in refused.fields["message"]
    assert QUICK_SPEC in refused.fields["message"]
    assert world.github.events == []
    assert world.records.records(record_source("grades", story_id="billing.3")) == []


def test_should_merge_the_spec_change_when_that_story_is_parked(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, QUICK_PLAN), plan_text=REVISED_QUICK_PLAN)
    head = push_change(world.origin, "plan/epic-3", QUICK_SPEC, "# build it\n", tmp_path / "spec")
    world.github.state = replace(world.github.state, head_sha=head)
    _seed_run(world.records, to="parked", story_id="billing.3")
    _seed_plan_verdict(world, head)

    # Act
    result = world.target.execute(_request(sha=head, work_unit="spec-billing"))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_events(world.github, "merge")) == 1


def test_should_refuse_cf402_when_staging_moved_since_the_branch_point_inside_a_unit(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)
    _seed_plan_verdict(world, world.head)
    push_change(world.origin, "staging", EPICS, "## Epic 6: more\n", tmp_path / "moved")

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert "branch point" in refused.fields["message"]
    assert _events(world.github, "merge") == []


def test_should_refuse_cf412_when_a_plan_pr_changes_a_project_flow_story_spec(tmp_path):
    # Arrange
    world = _merge_inside_plan(tmp_path)
    head = push_change(
        world.origin,
        "plan/epic-3",
        f"{IMPLEMENTATION_ARTIFACTS}/spec-3-1-login.md",
        "---\nstatus: 'ready-for-dev'\n---\n",
        tmp_path / "spec",
    )
    world.github.state = replace(world.github.state, head_sha=head)
    _seed_plan_verdict(world, head)

    # Act
    result = world.target.execute(_request(sha=head, work_unit="epic-3"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF412"
    assert "spec-3-1-login.md" in refused.fields["message"]
    assert _events(world.github, "merge") == []


def test_should_refuse_cf401_naming_bronze_when_a_new_unit_carries_a_running_storys_spec(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, QUICK_PLAN), plan_text=MIXED_NEW_UNIT_PLAN)
    head = push_change(world.origin, "plan/epic-3", QUICK_SPEC, "# build it\n", tmp_path / "spec")
    world.github.state = replace(world.github.state, head_sha=head)
    _seed_run(world.records, to="building", story_id="billing.3")
    _seed_plan_verdict(world, head)

    # Act
    result = world.target.execute(_request(sha=head, work_unit="epic-6"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF401"
    assert "Bronze" in refused.fields["message"]
    assert "billing.3" in refused.fields["message"]
    assert world.github.events == []


def test_should_refuse_cf401_naming_bronze_when_the_plan_removes_a_running_story(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, QUICK_PLAN), plan_text=EMPTY_QUICK_PLAN)
    _seed_run(world.records, to="building", story_id="billing.3")
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="spec-billing"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF401"
    assert "removes Story billing.3" in refused.fields["message"]
    assert "Bronze" in refused.fields["message"]
    assert world.github.events == []


def test_should_merge_when_the_plan_removes_a_parked_story(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, QUICK_PLAN), plan_text=EMPTY_QUICK_PLAN)
    _seed_run(world.records, to="parked", story_id="billing.3")
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="spec-billing"))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_events(world.github, "merge")) == 1


def test_should_refuse_cf101_before_reading_the_plan_when_the_pr_is_not_at_the_asked_sha(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, "not: [a plan\n"), plan_text=APPROVED_PLAN)

    # Act
    result = world.target.execute(_request(sha="8" * 40, work_unit="epic-3"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF101"
    assert "not at the approved" in refused.fields["message"]
    assert world.github.events == []


def test_should_refuse_cf401_when_the_named_unit_has_no_approved_by(tmp_path):
    # Arrange
    plan = APPROVED_PLAN.replace(f"    approved_by: {DECISION_IN_PLAN}\n", "")
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, plan), plan_text=plan.replace("first", "revised"))
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_request(sha=world.head, work_unit="epic-3"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF401"
    assert "approved_by" in refused.fields["message"]
    assert world.github.events == []


LAB_NAMES = {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}
LABS_LOG = "labs.jsonl"


def _lab_request(action="lab-create", request_id="delivery-manager:request:lab-create:epic-3", **changes):
    params = {
        "request_id": request_id,
        "action": action,
        "lab_id": "lab-1",
        "work_unit": UNIT,
        "names": LAB_NAMES,
    }
    params.update(changes)
    return ExecuteRequestRequest.from_params(params, DM)


def _seed_lab(records, lab_id="lab-1", names=None):
    names = names or LAB_NAMES
    fields = {
        "lab_id": lab_id,
        "work_unit": UNIT,
        "term_set": "teyvat",
        "lab_name": names["lab"],
        "dev_name": names["dev"],
        "validator_name": names["validator"],
        "port_base": 4100,
    }
    return records.append(
        LABS_LOG, Record.create("runner", "lab.created", f"runner:lab-create:{lab_id}", fields, NOW)
    )


def _seed_run(records, lab_id="lab-1", to="claimed", story_id="1-2", after=None):
    fields = {"story_id": story_id, "from": None, "to": to}
    if to == "claimed":
        fields.update(lab_id=lab_id, sha="3" * 40)
    records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create(
            "delivery-manager", "run.state-changed", f"delivery-manager:run:{story_id}:{to}", fields, NOW
        ),
    )
    if after is not None:
        records.append(
            f"runs/{story_id}/state.jsonl",
            Record.create(
                "delivery-manager",
                "run.state-changed",
                f"delivery-manager:run:{story_id}:{after}",
                {"story_id": story_id, "from": to, "to": after},
                NOW,
            ),
        )


def _lab_records(world, kind):
    return [record for record in world.records.records(LABS_LOG) if record.kind == kind]


def _sent_launches(world):
    return [command for command in world.commands if isinstance(command, LaunchSessionCommand)]


def _sent_stops(world):
    return [command for command in world.commands if isinstance(command, StopSessionCommand)]


def _assert_nothing_created(world, lab_id):
    """A refused create leaves no folder, no Channel and no worktree behind."""
    assert not (world.home.factory_root / "labs" / lab_id).exists()
    assert not (world.home.factory_root / "labs" / lab_id / "channels").exists()
    assert not (world.home.work / lab_id).exists()


def test_should_open_the_lab_with_its_record_folder_worktree_channel_and_session_when_the_slot_is_free(
    tmp_path,
):
    # Arrange
    world = _world(tmp_path)

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    [created] = _lab_records(world, "lab.created")
    [done] = _records_of(world.records, "request.done")
    assert result.to_data()["state"] == "accepted"
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert created.fields == {
        "lab_id": "lab-1",
        "work_unit": UNIT,
        "term_set": "teyvat",
        "lab_name": "Liyue",
        "dev_name": "Keqing",
        "dev_pronouns": "they/them",
        "validator_name": "Ganyu",
        "validator_pronouns": "they/them",
        "port_base": 4100,
    }
    assert done.fields["outside_key"] == "lab-create:lab-1"
    assert (world.home.factory_root / "labs" / "lab-1").is_dir()
    worktree = world.home.work / "lab-1" / "validator"
    assert (worktree / ".git").is_file()
    assert not (world.gate / "lab-1").exists(), "AD-8: a Lab worktree is never inside the gate clone"
    assert run_git("rev-parse", "--abbrev-ref", "HEAD", cwd=worktree).strip() == "HEAD"
    assert run_git("rev-parse", "HEAD", cwd=worktree) == run_git("rev-parse", "staging", cwd=world.origin)
    [header] = world.records.records("labs/lab-1/channels/general.jsonl")
    assert header.fields["members"] == ["lab-1-dev", "lab-1-validator", "delivery-manager"]
    [launch] = _sent_launches(world)
    assert (launch.agent_id, launch.role, launch.cwd, launch.display_name) == (
        "lab-1-validator",
        Role.VALIDATOR,
        worktree,
        "Ganyu",
    )


def test_should_record_both_pronouns_when_a_lab_is_created(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "she/her"},
        "validator": {"name": "Ganyu", "pronouns": "he/him"},
    }

    # Act
    world.target.execute(_lab_request(names=names))

    # Assert
    [created] = _lab_records(world, "lab.created")
    assert (
        created.fields["dev_name"],
        created.fields["dev_pronouns"],
        created.fields["validator_name"],
        created.fields["validator_pronouns"],
    ) == ("Keqing", "she/her", "Ganyu", "he/him")


def test_should_record_the_names_bare_and_the_pronouns_beside_them_when_a_lab_is_created(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "she/her"},
        "validator": {"name": "Ganyu", "pronouns": "he/him"},
    }

    # Act
    world.target.execute(_lab_request(names=names))

    # Assert
    [submitted] = _records_of(world.records, "request.submitted")
    assert submitted.fields["names"] == {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}
    assert (
        submitted.fields["dev_pronouns"],
        submitted.fields["validator_pronouns"],
    ) == ("she/her", "he/him")


def test_should_refuse_cf104_when_a_retry_changes_a_pronoun(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_lab_request())
    changed = {"lab": "Liyue", "dev": {"name": "Keqing", "pronouns": "she/her"}, "validator": "Ganyu"}

    # Act
    with pytest.raises(FactoryError) as caught:
        world.target.execute(_lab_request(names=changed))

    # Assert
    assert caught.value.error_code is ErrorCode.REQUEST_ID_REUSED


def test_should_refuse_cf101_when_a_replay_changes_a_pronoun(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_lab_request())
    changed = {"lab": "Liyue", "dev": {"name": "Keqing", "pronouns": "she/her"}, "validator": "Ganyu"}

    # Act
    result = world.target.execute(
        _lab_request(request_id="delivery-manager:request:lab-create:again", names=changed)
    )

    # Assert
    assert result.to_data()["code"] == "CF101"
    [refused] = _records_of(world.records, "request.refused")
    assert "(she/her)" in refused.fields["message"]
    assert "(they/them)" in refused.fields["message"]


def test_should_accept_a_lab_create_when_its_submitted_record_is_replayed(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "she/her"},
        "validator": {"name": "Ganyu", "pronouns": "he/him"},
    }
    world.target.execute(_lab_request(names=names))
    [submitted] = _records_of(world.records, "request.submitted")

    # Act
    result = world.target.execute(_request_from(submitted))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert "code" not in result.to_data()
    assert len(_lab_records(world, "lab.created")) == 1


def test_should_accept_an_old_submitted_lab_create_without_pronoun_fields_when_it_is_replayed(tmp_path):
    # Arrange
    world = _world(tmp_path)
    fields = {"action": "lab-create", "lab_id": "lab-1", "work_unit": UNIT, "names": dict(LAB_NAMES)}
    record = Record.create(
        "delivery-manager", "request.submitted", "delivery-manager:request:lab-create:old", fields, NOW
    )
    world.records.append("requests.jsonl", record)

    # Act
    result = world.target.execute(_request_from(record))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert "code" not in result.to_data()
    [created] = _lab_records(world, "lab.created")
    assert (created.fields["dev_pronouns"], created.fields["validator_pronouns"]) == (
        "they/them",
        "they/them",
    )


def test_should_refuse_a_previous_name_pronouns_row_when_it_is_rebuilt():
    # Arrange
    record = Record.create(
        "delivery-manager",
        "request.submitted",
        "delivery-manager:request:lab-create:round2",
        {
            "action": "lab-create",
            "lab_id": "lab-1",
            "work_unit": UNIT,
            "names": {"lab": "Liyue", "dev": "Keqing (she/her)", "validator": "Ganyu (he/him)"},
        },
        NOW,
    )

    # Act
    with pytest.raises(FactoryError) as caught:
        _request_from(record)

    # Assert
    assert caught.value.error_code is ErrorCode.INPUT_INVALID
    assert "names.dev holds the old `Name (pronouns)` shape" in caught.value.message


def test_should_refuse_a_row_with_one_pronoun_field_when_it_is_rebuilt():
    # Arrange
    record = Record.create(
        "delivery-manager",
        "request.submitted",
        "delivery-manager:request:lab-create:partial",
        {
            "action": "lab-create",
            "lab_id": "lab-1",
            "work_unit": UNIT,
            "names": dict(LAB_NAMES),
            "dev_pronouns": "she/her",
        },
        NOW,
    )

    # Act
    with pytest.raises(FactoryError) as caught:
        _request_from(record)

    # Assert
    assert caught.value.error_code is ErrorCode.INPUT_INVALID
    assert "one pronoun field" in caught.value.message


def test_should_accept_a_replay_when_each_members_pronouns_match_their_own_name(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "she/her"},
        "validator": {"name": "Ganyu", "pronouns": "he/him"},
    }
    world.target.execute(_lab_request(names=names))

    # Act
    result = world.target.execute(
        _lab_request(request_id="delivery-manager:request:lab-create:same", names=names)
    )

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert "code" not in result.to_data()
    assert len(_lab_records(world, "lab.created")) == 1


def test_should_strip_a_padded_pronoun_when_a_lab_is_created(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "  she/her  "},
        "validator": "Ganyu",
    }

    # Act
    world.target.execute(_lab_request(names=names))

    # Assert
    [created] = _lab_records(world, "lab.created")
    [submitted] = _records_of(world.records, "request.submitted")
    assert created.fields["dev_pronouns"] == "she/her"
    assert submitted.fields["dev_pronouns"] == "she/her"


def test_should_refuse_cf101_when_a_member_name_holds_the_prose_form(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Ganyu (he/him)", "pronouns": "he/him"},
        "validator": "Ganyu",
    }

    # Act
    with pytest.raises(FactoryError) as caught:
        world.target.execute(_lab_request(names=names))

    # Assert
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def test_should_record_a_pronoun_the_prompt_allows_when_it_is_not_a_pair(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "she/her (preferred)"},
        "validator": "Ganyu",
    }

    # Act
    world.target.execute(_lab_request(names=names))

    # Assert
    [created] = _lab_records(world, "lab.created")
    assert created.fields["dev_pronouns"] == "she/her (preferred)"


def test_should_record_they_them_when_a_lab_member_has_no_pronouns(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_lab_request())

    # Assert
    [created] = _lab_records(world, "lab.created")
    assert (created.fields["dev_pronouns"], created.fields["validator_pronouns"]) == (
        "they/them",
        "they/them",
    )


def test_should_refuse_cf101_when_a_lab_pronoun_is_longer_than_forty_characters(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {
        "lab": "Liyue",
        "dev": {"name": "Keqing", "pronouns": "a" * 20 + "/" + "b" * 21},
        "validator": "Ganyu",
    }

    # Act
    with pytest.raises(FactoryError) as caught:
        world.target.execute(_lab_request(names=names))

    # Assert
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def test_should_add_the_lab_members_and_the_dm_to_contacts_when_a_lab_is_created(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_lab_request())

    # Assert
    contacts = world.snapshots.documents["contacts.json"]
    assert contacts["updated_by"] == "runner"
    assert contacts["may_message"] == {
        "delivery-manager": ["lab-1-dev", "lab-1-validator"],
        "lab-1-dev": ["lab-1-validator", "delivery-manager"],
        "lab-1-validator": ["lab-1-dev", "delivery-manager"],
    }


def test_should_keep_an_existing_contact_list_whole_when_a_lab_is_created(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.snapshots.documents["contacts.json"] = {
        "updated_at": "2026-11-01T08:00:00Z",
        "updated_by": "delivery-manager",
        "may_message": {"delivery-manager": ["review-lead"], "lab-1-dev": ["lab-1-validator"]},
    }

    # Act
    world.target.execute(_lab_request())

    # Assert
    lists = world.snapshots.documents["contacts.json"]["may_message"]
    assert lists["delivery-manager"] == ["review-lead", "lab-1-dev", "lab-1-validator"]
    assert lists["lab-1-dev"] == ["lab-1-validator", "delivery-manager"]


def test_should_record_the_validator_worktree_when_the_lab_is_created(tmp_path):
    # Arrange
    world = _world(tmp_path)
    staging = run_git("rev-parse", "staging", cwd=world.origin).strip()

    # Act
    world.target.execute(_lab_request())

    # Assert
    worktree = world.home.work / "lab-1" / "validator"
    assert world.worktrees.entries == {
        str(worktree): {
            "path": str(worktree),
            "kind": "validator",
            "owner": "lab-1-validator",
            "lab_id": "lab-1",
            "branch": "origin/staging",
            "head": staging,
            "dirty": False,
        }
    }
    assert world.worktrees.calls == 1


def test_should_accept_the_lab_create_and_log_a_warning_when_the_worktree_record_fails(tmp_path, caplog):
    # Arrange
    world = _world(tmp_path)
    world.worktrees.error = OSError("the disk is full")

    # Act
    with caplog.at_level(logging.WARNING):
        result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    [created] = _lab_records(world, "lab.created")
    assert created.fields["lab_id"] == "lab-1"
    assert world.worktrees.entries == {}
    assert "the validator worktree was not recorded" in caplog.text


def test_should_keep_one_validator_entry_when_the_lab_create_replays(tmp_path):
    # Arrange
    world = _world(tmp_path)
    worktree = world.home.work / "lab-1" / "validator"
    world.target.execute(_lab_request())

    # Act
    world.target.execute(_lab_request(request_id="delivery-manager:request:lab-create:epic-3:again"))

    # Assert
    assert [entry["path"] for entry in world.worktrees.entries.values()] == [str(worktree)]


def test_should_refuse_cf406_and_create_nothing_when_the_live_labs_reach_max_labs(tmp_path):
    # Arrange
    world = _world(tmp_path)
    for number in range(1, 6):
        _seed_lab(world.records, f"lab-{number}")

    # Act
    result = world.target.execute(_lab_request(lab_id="lab-6"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], refused.fields["code"]) == ("CF406", "CF406")
    assert (len(_lab_records(world, "lab.created")), len(_sent_launches(world))) == (5, 0)
    _assert_nothing_created(world, "lab-6")


def test_should_refuse_cf407_and_create_nothing_when_a_generated_name_was_used_before(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records, "lab-1", {"lab": "Inazuma", "dev": "Ayaka", "validator": "Sara"})

    # Act
    result = world.target.execute(
        _lab_request(
            request_id="delivery-manager:request:lab-create:lab-2",
            lab_id="lab-2",
            names={"lab": "inazuma", "dev": "Kokomi", "validator": "Gorou"},
        )
    )

    # Assert
    assert result.to_data()["code"] == "CF407"
    assert [record.fields["lab_id"] for record in _lab_records(world, "lab.created")] == ["lab-1"]
    assert world.commands == []
    _assert_nothing_created(world, "lab-2")


def test_should_refuse_cf101_naming_the_free_slot_when_the_lab_id_is_not_the_next_one(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    result = world.target.execute(_lab_request(lab_id="lab-3"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF101"
    assert "lab-3" in refused.fields["message"]
    assert "lab-1" in refused.fields["message"]
    assert (world.commands, _lab_records(world, "lab.created")) == ([], [])
    _assert_nothing_created(world, "lab-3")


def test_should_refuse_cf405_and_keep_the_validator_running_when_a_story_holds_the_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    _seed_run(world.records)

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1")
    )

    # Assert
    assert result.to_data()["code"] == "CF405"
    assert (_lab_records(world, "lab.destroyed"), _sent_stops(world)) == ([], [])


def test_should_refuse_cf405_when_a_claimed_story_is_parked_in_the_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    _seed_run(world.records, to="claimed", after="parked")

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1")
    )

    # Assert
    assert result.to_data()["code"] == "CF405"
    assert (_lab_records(world, "lab.destroyed"), _sent_stops(world)) == ([], [])


def test_should_close_the_lab_when_its_story_claimed_and_merged(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    _seed_run(world.records, to="claimed", after="merged")

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1")
    )

    # Assert
    assert result.to_data()["outcome"] == "Lab lab-1 closed"
    assert len(_lab_records(world, "lab.destroyed")) == 1


def test_should_stop_the_validator_and_write_lab_destroyed_when_no_story_holds_the_lab(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_lab_request())

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1")
    )

    # Assert
    [destroyed] = _lab_records(world, "lab.destroyed")
    [stop] = _sent_stops(world)
    assert result.to_data()["outcome"] == "Lab lab-1 closed"
    assert destroyed.fields == {"lab_id": "lab-1", "work_unit": UNIT}
    assert (stop.agent_id, stop.end_reason) == ("lab-1-validator", "lab-destroyed")
    assert (world.home.factory_root / "labs" / "lab-1").is_dir()
    assert len(world.records.records("labs/lab-1/channels/general.jsonl")) == 1


def test_should_refuse_cf101_when_the_lab_was_already_closed(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(_lab_request())
    world.target.execute(_lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1"))

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1:again")
    )

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert len(_lab_records(world, "lab.destroyed")) == 1


def test_should_write_no_lab_destroyed_when_the_stop_order_is_refused(tmp_path):
    # Arrange
    world = _world(tmp_path, fail_stop=True)
    _seed_lab(world.records)

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1")
    )

    # Assert
    assert result.to_data()["code"] == "CF999"
    assert (_lab_records(world, "lab.destroyed"), len(_sent_stops(world))) == ([], 1)


def test_should_answer_the_first_outcome_and_create_nothing_when_the_same_lab_create_comes_again(tmp_path):
    # Arrange
    world = _world(tmp_path)
    first = world.target.execute(_lab_request())

    # Act
    second = world.target.execute(_lab_request())

    # Assert
    assert second.to_data() == first.to_data()
    assert (len(_lab_records(world, "lab.created")), len(_sent_launches(world))) == (1, 1)
    assert len(world.records.records("labs/lab-1/channels/general.jsonl")) == 1


def test_should_refuse_cf410_and_create_nothing_when_a_lab_create_arrives_while_paused(tmp_path):
    # Arrange
    world = _world(tmp_path, paused=True)

    # Act
    act = lambda: world.target.execute(_lab_request())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PAUSED
    assert (world.records.records("requests.jsonl"), world.commands) == ([], [])


def test_should_refuse_cf101_when_names_is_not_an_object(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    act = lambda: world.target.execute(_lab_request(names="Liyue, Keqing, Ganyu"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (world.commands, _lab_records(world, "lab.created")) == ([], [])
    _assert_nothing_created(world, "lab-1")


@pytest.mark.parametrize("names", [{"lab": "Liyue"}, {"lab": "Liyue", "dev": "Keqing"}])
def test_should_refuse_cf101_when_one_generated_name_is_missing(tmp_path, names):
    # Arrange
    world = _world(tmp_path)

    # Act
    act = lambda: world.target.execute(_lab_request(names=names))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (world.records.records("requests.jsonl"), world.commands) == ([], [])
    _assert_nothing_created(world, "lab-1")


def test_should_refuse_cf407_when_two_generated_names_are_the_same(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    with pytest.raises(FactoryError) as raised:
        world.target.execute(_lab_request(names={"lab": "Liyue", "dev": "Ganyu", "validator": "ganyu "}))

    # Assert
    assert raised.value.error_code is ErrorCode.LAB_NAME_USED
    assert (world.records.records("requests.jsonl"), world.commands) == ([], [])
    _assert_nothing_created(world, "lab-1")


def test_should_refuse_cf101_and_write_nothing_when_the_create_names_no_work_unit(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    with pytest.raises(FactoryError) as raised:
        world.target.execute(_lab_request(work_unit=None))

    # Assert
    assert (raised.value.error_code, raised.value.message.startswith("work_unit")) == (
        ErrorCode.INPUT_INVALID,
        True,
    )
    assert (world.records.records("requests.jsonl"), _sent_launches(world)) == ([], [])


@pytest.mark.parametrize("action", ["lab-create", "lab-destroy"])
def test_should_refuse_cf101_and_write_nothing_when_the_action_names_no_lab(tmp_path, action):
    # Arrange
    world = _world(tmp_path)
    request = _lab_request(action, request_id=f"delivery-manager:request:{action}:none", lab_id=None)

    # Act
    with pytest.raises(FactoryError) as raised:
        world.target.execute(request)

    # Assert
    assert (raised.value.error_code, raised.value.message.startswith("lab_id")) == (
        ErrorCode.INPUT_INVALID,
        True,
    )
    assert (world.records.records("requests.jsonl"), _lab_records(world, "lab.created")) == ([], [])


def test_should_refuse_cf101_when_the_destroy_names_a_lab_that_was_never_created(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-9", lab_id="lab-9")
    )

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF101"
    assert "lab-9" in refused.fields["message"]
    assert (_lab_records(world, "lab.destroyed"), _sent_stops(world)) == ([], [])


def test_should_answer_done_without_creating_again_when_lab_created_already_holds_the_slot(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    world.registry.save(make_session("lab-1-validator", Role.VALIDATOR, "s-val", 48211))
    world.locks.held.add("s-val")

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert (len(_lab_records(world, "lab.created")), world.commands) == (1, [])
    assert not (world.home.factory_root / "labs" / "lab-1").exists()


def test_should_start_the_missing_validator_when_the_replay_finds_no_session(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    [launch] = _sent_launches(world)
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert (launch.agent_id, launch.cwd, launch.display_name) == (
        "lab-1-validator",
        world.home.work / "lab-1" / "validator",
        "Ganyu",
    )
    assert (world.home.work / "lab-1" / "validator" / ".git").is_file()


def test_should_close_the_slot_when_the_validator_launch_is_refused(tmp_path):
    # Arrange
    world = _world(tmp_path, fail_launch=True)

    # Act
    result = world.target.execute(_lab_request(request_id="delivery-manager:request:lab-create:one"))

    # Assert
    [destroyed] = _lab_records(world, "lab.destroyed")
    assert (result.to_data()["code"], destroyed.fields["lab_id"]) == ("CF603", "lab-1")


def test_should_open_the_next_slot_when_the_dm_retries_after_a_refused_launch(tmp_path):
    # Arrange
    world = _world(tmp_path, fail_launch=True)
    world.target.execute(_lab_request(request_id="delivery-manager:request:lab-create:one"))

    # Act
    result = world.target.execute(
        _lab_request(
            request_id="delivery-manager:request:lab-create:two",
            lab_id="lab-2",
            names={"lab": "Inazuma", "dev": "Ayaka", "validator": "Sara"},
        )
    )

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-2 opened for {UNIT}"
    assert [record.fields["lab_id"] for record in _lab_records(world, "lab.created")] == ["lab-1", "lab-2"]


def test_should_refuse_cf101_when_a_replay_reuses_a_closed_lab(tmp_path):
    # Arrange
    world = _world(tmp_path, fail_launch=True)
    world.target.execute(_lab_request(request_id="delivery-manager:request:lab-create:one"))

    # Act
    result = world.target.execute(_lab_request(request_id="delivery-manager:request:lab-create:three"))

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert len(_lab_records(world, "lab.created")) == 1


def test_should_replace_a_stale_validator_folder_when_it_is_not_a_worktree(tmp_path):
    # Arrange
    world = _world(tmp_path)
    stale = world.home.work / "lab-1" / "validator"
    stale.mkdir(parents=True)
    (stale / "left-behind.txt").write_text("a crash left this\n")

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert (stale / ".git").is_file()
    assert not (stale / "left-behind.txt").exists()


def test_should_store_the_names_without_their_surrounding_space(tmp_path):
    # Arrange
    world = _world(tmp_path)
    names = {"lab": "  Liyue ", "dev": "Keqing\t", "validator": " Ganyu  "}

    # Act
    world.target.execute(_lab_request(names=names))

    # Assert
    [created] = _lab_records(world, "lab.created")
    [launch] = _sent_launches(world)
    assert (created.fields["lab_name"], created.fields["dev_name"], created.fields["validator_name"]) == (
        "Liyue",
        "Keqing",
        "Ganyu",
    )
    assert launch.display_name == "Ganyu"


@pytest.mark.parametrize(
    ("names", "reserved"),
    [
        ({"lab": "Nahida", "dev": "Keqing", "validator": "Ganyu"}, "a shared Agent's display name"),
        ({"lab": "Domain Keeper", "dev": "Keqing", "validator": "Ganyu"}, "the DM's display name"),
        ({"lab": "lab-1", "dev": "Ayaka", "validator": "Sara"}, "the first Lab id"),
    ],
)
def test_should_refuse_cf407_when_a_name_would_shadow_a_reserved_name(tmp_path, names, reserved):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)

    # Act
    result = world.target.execute(_lab_request(lab_id="lab-2", names=names))

    # Assert
    assert (result.to_data()["code"], reserved) == ("CF407", reserved)
    assert [record.fields["lab_id"] for record in _lab_records(world, "lab.created")] == ["lab-1"]


def test_should_refuse_cf407_when_a_name_would_shadow_an_object_form_term_set_name(tmp_path):
    # Arrange
    config = FakeConfig(names={"po": {"name": "Nahida", "pronouns": "she/her"}})
    world = _world(tmp_path, config=config)
    _seed_lab(world.records)

    # Act
    result = world.target.execute(
        _lab_request(lab_id="lab-2", names={"lab": "Nahida", "dev": "Keqing", "validator": "Ganyu"})
    )

    # Assert
    assert result.to_data()["code"] == "CF407"


def test_should_skip_a_lab_created_record_with_no_string_lab_id_when_names_are_reserved(tmp_path):
    # Arrange
    world = _world(tmp_path)
    labs = tmp_path / "factory" / "labs.jsonl"
    labs.parent.mkdir(parents=True, exist_ok=True)
    labs.write_text(
        json.dumps(
            {
                "id": "old",
                "time": NOW.isoformat(),
                "agent": "runner",
                "kind": "lab.created",
                "request_id": "runner:lab-create:old",
                "work_unit": UNIT,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert [record.fields.get("lab_id") for record in _lab_records(world, "lab.created")] == [
        None,
        "lab-1",
    ]


def test_should_refuse_cf101_when_the_replay_names_another_work_unit(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)

    # Act
    result = world.target.execute(_lab_request(work_unit="epic-9"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF101"
    assert "epic-9" in refused.fields["message"]
    assert len(_lab_records(world, "lab.created")) == 1


def test_should_refuse_cf101_when_the_replay_names_other_names(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)

    # Act
    result = world.target.execute(
        _lab_request(names={"lab": "Inazuma", "dev": "Keqing", "validator": "Ganyu"})
    )

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert len(_lab_records(world, "lab.created")) == 1


def test_should_refuse_cf405_when_the_claimed_state_log_was_rolled_to_the_archive(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    archived = tmp_path / "factory" / "archive" / "runs" / "1-2" / "state" / "20261101T090000000000Z.jsonl"
    archived.parent.mkdir(parents=True)
    fields = {"story_id": "1-2", "from": None, "to": "claimed", "lab_id": "lab-1", "sha": "3" * 40}
    record = Record.create(
        "delivery-manager", "run.state-changed", "delivery-manager:run:1-2:claimed", fields, NOW
    )
    archived.write_text(json.dumps(record.to_dict()) + "\n", encoding="utf-8")

    # Act
    result = world.target.execute(
        _lab_request("lab-destroy", request_id="delivery-manager:request:lab-destroy:lab-1")
    )

    # Assert
    assert result.to_data()["code"] == "CF405"
    assert (_lab_records(world, "lab.destroyed"), _sent_stops(world)) == ([], [])


def test_should_accept_a_lab_create_that_carries_a_story_id(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    result = world.target.execute(_lab_request(story_id="1-2"))

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert len(_lab_records(world, "lab.created")) == 1


def test_should_replace_a_validator_path_that_is_a_file_when_the_create_retries(tmp_path):
    # Arrange
    world = _world(tmp_path)
    (world.home.work / "lab-1").mkdir(parents=True)
    (world.home.work / "lab-1" / "validator").write_text("a crash left a file here\n")

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert (world.home.work / "lab-1" / "validator" / ".git").is_file()


def test_should_answer_cf999_when_the_lab_folder_cannot_be_made(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.home.factory_root.mkdir(parents=True)
    (world.home.factory_root / "labs").write_text("not a folder\n")

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["code"] == "CF999"
    assert _lab_records(world, "lab.created") == []


def test_should_start_the_validator_when_the_replay_finds_a_dead_registry_entry(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    world.registry.save(make_session("lab-1-validator", Role.VALIDATOR, "s-dead", 48211))

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    [launch] = _sent_launches(world)
    assert (result.to_data()["outcome"], launch.agent_id) == (
        f"Lab lab-1 opened for {UNIT}",
        "lab-1-validator",
    )


def test_should_refuse_cf410_when_a_factory_stop_is_still_running(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.stop.shutdown = Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP)

    # Act
    act = lambda: world.target.execute(_lab_request())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PAUSED
    assert (world.records.records("requests.jsonl"), world.commands, _lab_records(world, "lab.created")) == (
        [],
        [],
        [],
    )


@pytest.mark.parametrize("document", [[], {"paused": "true"}], ids=["not-an-object", "text-paused"])
@pytest.mark.parametrize("request_factory", [_request, _lab_request], ids=["merge", "lab-create"])
def test_should_refuse_cf410_when_a_control_document_it_cannot_read_would_let_work_start(
    tmp_path, request_factory, document
):
    # Arrange
    world = _world(tmp_path)
    world.snapshots.documents["control.json"] = document

    # Act
    act = lambda: world.target.execute(request_factory())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert (raised.value.error_code, "control.json" in raised.value.message) == (ErrorCode.PAUSED, True)
    assert world.records.records("requests.jsonl") == []


def test_should_refuse_cf410_naming_the_restart_when_sessions_are_restarting(tmp_path):
    # Arrange
    world = _world(tmp_path)
    step = SessionShutdown("po", ShutdownPhase.TERM, NOW, end_reason="runtime-update")
    world.stop.shutdown = Shutdown(True, NOW, (step,), mode=ShutdownMode.RESTART)

    # Act
    with pytest.raises(FactoryError) as raised:
        world.target.execute(_lab_request())

    # Assert
    assert (raised.value.error_code, "runtime-update" in raised.value.message) == (ErrorCode.PAUSED, True)


def test_should_open_a_lab_when_one_session_is_being_destroyed(tmp_path):
    # Arrange
    world = _world(tmp_path)
    step = SessionShutdown("lab-2-validator", ShutdownPhase.NOTICE, NOW, end_reason="lab-destroyed")
    world.stop.shutdown = Shutdown(True, NOW, (step,), mode=ShutdownMode.SESSION)

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"


def test_should_close_the_slot_when_the_launch_raises_an_os_error(tmp_path):
    # Arrange
    world = _world(tmp_path, fail_launch=1, fail_launch_with=OSError("the tmux socket is gone"))

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    [destroyed] = _lab_records(world, "lab.destroyed")
    assert (result.to_data()["code"], destroyed.fields["lab_id"]) == ("CF999", "lab-1")


def test_should_keep_the_sign_in_url_out_of_every_record_and_log_when_a_launch_is_refused_for_the_login(
    tmp_path, caplog
):
    # Arrange
    auth = FakeAuth(logged_in=False)
    coordinator = LoginCoordinator(
        SimpleNamespace(
            load=lambda: SimpleNamespace(
                factory=SimpleNamespace(claude_code_version="2.1.308", login_timeout_min=10)
            )
        ),
        auth,
        tmp_path / "registry" / "login.json",
    )
    with pytest.raises(FactoryError) as gate:
        coordinator.require_login()
    world = _world(tmp_path, fail_launch=1, fail_launch_with=gate.value)

    # Act
    with caplog.at_level(logging.INFO):
        result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["code"] == "CF612"
    assert auth.starts == 0
    assert "oauth/authorize" not in caplog.text
    for path in tmp_path.rglob("*"):
        if path.is_file() and ".git" not in path.parts:
            assert "oauth/authorize" not in path.read_text(errors="ignore"), path


@pytest.mark.parametrize("field", ["dev", "validator"])
def test_should_refuse_cf101_when_the_replay_names_another_member(tmp_path, field):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    names = {**LAB_NAMES, field: "Inazuma"}

    # Act
    result = world.target.execute(_lab_request(names=names))

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert len(_lab_records(world, "lab.created")) == 1


def test_should_refuse_cf407_when_the_lab_name_shadows_this_slots_member_ids(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    result = world.target.execute(
        _lab_request(names={"lab": "lab-1-validator", "dev": "Keqing", "validator": "Ganyu"})
    )

    # Assert
    assert result.to_data()["code"] == "CF407"
    assert _lab_records(world, "lab.created") == []


def test_should_refuse_cf407_when_a_name_is_a_fixed_role_id(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    result = world.target.execute(_lab_request(names={"lab": "Keqing", "dev": "po", "validator": "Ganyu"}))

    # Assert
    assert result.to_data()["code"] == "CF407"
    assert _lab_records(world, "lab.created") == []


def test_should_finish_a_create_whose_crash_left_only_the_lab_folder(tmp_path):
    # Arrange
    world = _world(tmp_path)
    (world.home.factory_root / "labs" / "lab-1").mkdir(parents=True)

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["outcome"] == f"Lab lab-1 opened for {UNIT}"
    assert len(world.records.records("labs/lab-1/channels/general.jsonl")) == 1
    assert len(_sent_launches(world)) == 1


def test_should_leave_no_worktree_when_the_channel_refuses_the_create(tmp_path):
    # Arrange
    world = _world(tmp_path)
    path = "labs/lab-1/channels/general.jsonl"
    message = Record.create(
        "runner",
        "channel.message",
        "runner:channel-post:lab-1-dev",
        {
            "channel": "lab-1-general",
            "from": "lab-1-dev",
            "to": ["lab-1-validator"],
            "topic": "hello",
            "status": "open",
            "text": "hello",
            "via": "channel-post",
        },
        NOW,
    )
    world.records.append(path, message)

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert (_lab_records(world, "lab.created"), _sent_launches(world)) == ([], [])
    assert not (world.home.work / "lab-1").exists()


def test_should_not_launch_again_when_the_validators_lock_is_held(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    world.registry.save(make_session("lab-1-validator", Role.VALIDATOR, "s-live", 48211))
    world.locks.held.add("s-live")

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert (result.to_data()["outcome"], _sent_launches(world)) == (f"Lab lab-1 opened for {UNIT}", [])


def test_should_not_launch_again_when_the_validators_lock_is_missing_but_its_pid_names_it(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    world.registry.save(make_session("lab-1-validator", Role.VALIDATOR, "s-gone", 48211))
    world.process.commands[48211] = "claude --session-id s-gone --name Ganyu"

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert (result.to_data()["outcome"], _sent_launches(world)) == (f"Lab lab-1 opened for {UNIT}", [])


def test_should_refuse_cf101_when_a_generated_name_is_only_format_characters(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    with pytest.raises(FactoryError) as raised:
        world.target.execute(_lab_request(names={"lab": "\u200b", "dev": "Keqing", "validator": "Ganyu"}))

    # Assert
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert _lab_records(world, "lab.created") == []


def test_should_not_launch_again_when_the_validators_lock_cannot_be_read(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    world.registry.save(make_session("lab-1-validator", Role.VALIDATOR, "s-locked", 48211))
    world.locks.error = PermissionError("the lock file refuses to open")

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert (result.to_data()["outcome"], _sent_launches(world)) == (f"Lab lab-1 opened for {UNIT}", [])


def test_should_start_the_validator_when_its_live_pid_belongs_to_another_process(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_lab(world.records)
    world.registry.save(make_session("lab-1-validator", Role.VALIDATOR, "s-gone", 48211))
    world.process.commands[48211] = "claude --session-id s-other --name Someone"

    # Act
    result = world.target.execute(_lab_request())

    # Assert
    assert (result.to_data()["outcome"], len(_sent_launches(world))) == (f"Lab lab-1 opened for {UNIT}", 1)


def test_should_start_the_validator_worktree_at_the_staging_head_it_fetched(tmp_path):
    # Arrange
    world = _world(tmp_path)
    moved = push_change(world.origin, "staging", "docs/after-the-start.md", "text\n", tmp_path / "moved")
    stale = run_git("rev-parse", "origin/staging", cwd=world.home.work).strip()
    # Only `control.start` fetches the work clone, so its `origin/staging` is behind the gate's.
    assert stale != moved

    # Act
    world.target.execute(_lab_request())

    # Assert
    worktree = world.home.work / "lab-1" / "validator"
    assert run_git("rev-parse", "HEAD", cwd=worktree).strip() == moved
    adds = [index for index, call in enumerate(world.git.calls) if call[0] == "worktree_add_detached"]
    fetches = [index for index, call in enumerate(world.git.calls) if call == ("fetch", world.home.work)]
    assert (len(adds), len(fetches)) == (1, 1)
    assert fetches[0] < adds[0]


BOARD_DOCUMENT = {
    "owner": "octocat",
    "project_number": 4,
    "project_id": "PVT_board",
    "status_field_id": "PVTSSF_status",
    "status_options": {"Backlog": "opt-backlog", "In review": "opt-review", "Done": "opt-done"},
    "items": [{"story_id": "1-2", "issue": 60, "item_id": "PVTI_item"}],
    "synced_at": "2026-11-02T08:00:00Z",
}
BOARD_STORY = Story(
    id="1-2",
    unit=UNIT,
    title="Lock the account",
    kind="fix",
    depends_on=(),
    touches=("src/auth/**",),
    blueprint_refs=(),
    order=1,
    spec_file=None,
    status="ready-for-dev",
)


def _board_world(tmp_path, *, document=None, stories=(BOARD_STORY,)):
    world = _world(tmp_path, plan=FakePlan(stories))
    world.snapshots.documents["board.json"] = dict(BOARD_DOCUMENT if document is None else document)
    return world


def _board_request(**changes):
    params = {
        "request_id": "delivery-manager:board:1-2:in-review",
        "story_id": "1-2",
        "board_status": "In review",
    }
    params.update(changes)
    return ExecuteRequestRequest.from_params({**params, "action": "board-status"}, DM)


def test_should_set_the_status_column_and_answer_done_when_the_board_has_the_story(tmp_path):
    # Arrange
    world = _board_world(tmp_path)

    # Act
    result = world.target.execute(_board_request())

    # Assert
    [done] = _records_of(world.records, "request.done")
    assert result.to_data()["outcome"] == "Story 1-2 is In review on the board"
    assert done.fields["action"] == "board-status"
    assert done.fields["outside_key"] == "board-status:1-2:In review"
    assert _events(world.github, "board_set_single_select") == [
        ("board_set_single_select", "PVTI_item", "PVT_board", "PVTSSF_status", "opt-review")
    ]


def test_should_answer_done_with_no_gh_call_when_board_status_runs_with_no_board(tmp_path):
    # Arrange
    world = _world(tmp_path, plan=FakePlan((BOARD_STORY,)), config=FakeConfig(board_project=0))
    world.snapshots.documents["board.json"] = {**BOARD_DOCUMENT, "project_number": 0}
    world.health.add("board:sync", "an earlier refusal", NOW)

    # Act
    result = world.target.execute(_board_request())

    # Assert
    [done] = _records_of(world.records, "request.done")
    assert result.to_data()["outcome"] == "no board is set"
    assert done.fields["outside_key"] == "board-status:1-2:off"
    assert _events(world.github, "board_set_single_select") == []
    assert list(world.health.open) == []


def test_should_refuse_cf101_naming_the_columns_when_the_board_has_no_such_column(tmp_path):
    # Arrange
    world = _board_world(tmp_path)

    # Act
    result = world.target.execute(_board_request(board_status="In testing"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF101"
    assert "In testing" in refused.fields["message"]
    assert all(name in refused.fields["message"] for name in ("Backlog", "Done", "In review"))
    assert _events(world.github, "board_set_single_select") == []


def test_should_refuse_cf411_and_open_the_sync_problem_when_the_cache_names_another_board(tmp_path):
    # Arrange
    world = _board_world(tmp_path, document={**BOARD_DOCUMENT, "owner": "someone-else"})

    # Act
    result = world.target.execute(_board_request())

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], "1-2" in refused.fields["message"]) == ("CF411", True)
    assert list(world.health.open) == ["board:sync"]
    assert _events(world.github, "board_set_single_select") == []


def test_should_refuse_cf101_naming_the_columns_when_the_plan_lacks_the_story(tmp_path):
    # Arrange
    world = _board_world(tmp_path, stories=())

    # Act
    result = world.target.execute(_board_request(board_status="In testing"))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], "In review" in refused.fields["message"]) == ("CF101", True)


def test_should_refuse_cf411_and_open_the_sync_problem_when_the_cache_has_no_item(tmp_path):
    # Arrange
    world = _board_world(tmp_path, document={**BOARD_DOCUMENT, "items": []})

    # Act
    result = world.target.execute(_board_request())

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], "1-2" in refused.fields["message"]) == ("CF411", True)
    assert list(world.health.open) == ["board:sync"]
    assert _events(world.github, "board_set_single_select") == []


def test_should_refuse_cf411_and_write_nothing_when_the_plan_lacks_the_story(tmp_path):
    # Arrange
    world = _board_world(tmp_path, stories=())

    # Act
    result = world.target.execute(_board_request())

    # Assert
    assert (result.to_data()["code"], _events(world.github, "board_set_single_select")) == ("CF411", [])


def test_should_set_the_column_when_the_factory_is_paused(tmp_path):
    # Arrange
    world = _board_world(tmp_path)
    world.snapshots.documents["board.json"] = {**BOARD_DOCUMENT, "paused": True}

    # Act
    result = world.target.execute(_board_request())

    # Assert
    assert result.to_data()["outcome"] == "Story 1-2 is In review on the board"
    assert len(_events(world.github, "board_set_single_select")) == 1


def test_should_refuse_cf410_and_write_nothing_when_the_factory_is_stopping(tmp_path):
    # Arrange
    world = _board_world(tmp_path)
    world.stop.shutdown = Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP)

    # Act
    act = lambda: world.target.execute(_board_request())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert (raised.value.error_code, _events(world.github, "board_set_single_select")) == (
        ErrorCode.PAUSED,
        [],
    )


GRADE_STORY = "5-6"
HOLDOUTS = f"runs/{GRADE_STORY}/holdouts.jsonl"
GRADES = f"runs/{GRADE_STORY}/grades.jsonl"
STATE = f"runs/{GRADE_STORY}/state.jsonl"
GREEN_CHECKS = (
    CheckRun("factory-quality", "completed", "success"),
    CheckRun("factory-quality/tests", "completed", "success"),
    CheckRun("quality-weakened", "completed", "success"),
)


def _seed_reviewing(records, sha, *, story_id=GRADE_STORY, lab_id="lab-1", review_cycle=0):
    """A Story parked at `reviewing`, which is the only state a grade starts from."""
    fields = {
        "story_id": story_id,
        "from": "validating",
        "to": "reviewing",
        "lab_id": lab_id,
        "sha": sha,
        "pr": PR,
        "lab_loop": 0,
        "review_cycle": review_cycle,
    }
    records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create(
            "review-lead",
            "run.state-changed",
            f"review-lead:run:{story_id}:reviewing:{sha[:12]}",
            fields,
            NOW,
        ),
    )


def _seed_holdout(records, sha, *, scenario="HS-01", result="pass", story_id=GRADE_STORY):
    fields = {
        "target": "story",
        "scenario_id": scenario,
        "sha": sha,
        "result": result,
        "story_id": story_id,
    }
    records.append(
        HOLDOUTS if story_id == GRADE_STORY else f"runs/{story_id}/holdouts.jsonl",
        Record.create(
            "lab-1-validator",
            "holdout.result",
            f"lab-1-validator:holdout:{scenario}:{sha}",
            fields,
            NOW,
        ),
    )


def _seed_verdict(snapshots, sha, *, verdict="approve", findings=(), pr=PR):
    snapshots.documents[f"reviews/{pr}/{sha}.json"] = {
        "story_id": GRADE_STORY,
        "pr": pr,
        "sha": sha,
        "verdict": verdict,
        "review_url": f"https://github.com/acme/shop/pull/{pr}#pullrequestreview-1000",
        "findings": list(findings),
        "request_id": "review-lead:verdict:1",
    }


def _grade_request(sha, request_id=None, **changes):
    params = {
        "request_id": request_id or f"delivery-manager:request:grade:{PR}:{sha[:12]}",
        "action": "grade",
        "story_id": GRADE_STORY,
        "pr": PR,
        "sha": sha,
    }
    params.update(changes)
    return ExecuteRequestRequest.from_params(params, DM)


def _story_head(
    world,
    tmp_path,
    path="src/app.py",
    text="APP = True\n",
    name="story",
    branch="story/5-6-pr-grade",
    start="staging",
):
    """A Story branch from `staging`, so the PR changes a product path and not a Ticket Tree file."""
    head = push_change(world.origin, branch, path, text, tmp_path / name, start=start)
    world.github.state = replace(world.github.state, head_sha=head, head_branch=branch)
    world.head = head
    return head


def _push(world, tmp_path, path, text, name, branch="story/5-6-pr-grade"):
    """One commit on the PR's branch, and the PR state moved to it."""
    head = push_change(world.origin, branch, path, text, tmp_path / name)
    world.github.state = replace(world.github.state, head_sha=head)
    return head


def _branch_scratch(world, tmp_path, name, branch="story/5-6-pr-grade"):
    """A clone on the Story branch, ready for a git operation the single-file helper cannot make."""
    scratch = tmp_path / name
    run_git("clone", "--quiet", str(world.origin), str(scratch))
    run_git("checkout", "--quiet", branch, cwd=scratch)
    return scratch


def _commit_and_push(world, scratch, message, branch="story/5-6-pr-grade"):
    run_git("add", "--all", cwd=scratch)
    run_git("commit", "--quiet", "-m", message, cwd=scratch)
    run_git("push", "--quiet", "origin", branch, cwd=scratch)
    head = run_git("rev-parse", "HEAD", cwd=scratch).strip()
    world.github.state = replace(world.github.state, head_sha=head)
    world.head = head
    return head


def _push_many(world, tmp_path, files, name):
    """One commit with many files, so a large diff is one push."""
    scratch = _branch_scratch(world, tmp_path, name)
    for path, text in files.items():
        target = scratch / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return _commit_and_push(world, scratch, "many files")


def _rename(world, tmp_path, source, target, name, text=None):
    """`git mv` on the Story branch; `text` rewrites the destination in the same commit."""
    scratch = _branch_scratch(world, tmp_path, name)
    (scratch / target).parent.mkdir(parents=True, exist_ok=True)
    run_git("mv", source, target, cwd=scratch)
    if text is not None:
        (scratch / target).write_text(text, encoding="utf-8")
    return _commit_and_push(world, scratch, f"rename {source}")


def _gold_world(
    tmp_path, *, config=None, review_cycle=0, plan=None, records_wrapper=None, layout=DEFAULT_LAYOUT
):
    world = _world(tmp_path, config=config, plan=plan, records_wrapper=records_wrapper, layout=layout)
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head, review_cycle=review_cycle)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    return world


BLUEPRINT = ".ai-aftifacts/planning-artifacts/prds/prd.md"
BLUEPRINT_TEXT = "## Login\n\nOnly one rule.\n"


def _grade_plan(section_sha: str, anchor: str = "login") -> str:
    return (
        "version: 1\n"
        "work_units:\n"
        "  - id: epic-5\n"
        "    flow: project\n"
        "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
        "    reason: Several Stories share one design.\n"
        "stories:\n"
        f"  - id: {GRADE_STORY}\n"
        "    unit: epic-5\n"
        "    title: The graded Story\n"
        "    kind: feature\n"
        "    depends_on: []\n"
        "    touches:\n"
        "      - src/**\n"
        "    blueprint_refs:\n"
        f"      - doc: {BLUEPRINT}\n"
        f"        anchor: {anchor}\n"
        f"        sha256: {section_sha}\n"
    )


def _blueprint_world(tmp_path, *, section_sha: str, anchor="login", config=None):
    """A gradeable Story whose plan at `staging` records `section_sha` for one section."""
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, _grade_plan(section_sha, anchor)),
        config=config,
    )
    push_change(world.origin, "staging", BLUEPRINT, BLUEPRINT_TEXT, tmp_path / "blueprint")
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    return world


def _grades(world):
    return [record for record in world.records.records(GRADES) if record.kind == "grade.pr"]


def _states(world):
    return [record for record in world.records.records(STATE) if record.kind == "run.state-changed"]


def test_should_write_one_gold_grade_and_move_the_run_to_grading_when_every_result_is_green(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    [grade] = _grades(world)
    [moved] = _states(world)[1:]
    assert result.to_data()["state"] == "accepted"
    assert result.to_data()["outcome"] == f"PR {PR} graded gold at {world.head[:12]}"
    assert grade.fields == {
        "story_id": GRADE_STORY,
        "pr": PR,
        "sha": world.head,
        "base_sha": run_git("rev-parse", "staging", cwd=world.origin).strip(),
        "grade": "gold",
        "failed_checks": [],
        "risk_flags": [],
    }
    assert (moved.fields["from"], moved.fields["to"]) == ("reviewing", "grading")
    assert (moved.fields["sha"], moved.fields["pr"], moved.fields["lab_id"]) == (
        world.head,
        PR,
        "lab-1",
    )
    assert _records_of(world.records, "request.done")[0].fields["outside_key"] == (f"grade:{PR}:{world.head}")


def test_should_grade_bronze_with_stale_blueprint_when_a_recorded_ref_hash_differs_at_staging(tmp_path):
    # Arrange
    world = _blueprint_world(tmp_path, section_sha="a" * 64)

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "bronze"
    assert grade.fields["failed_checks"] == ["stale-blueprint"]


def test_should_grade_bronze_with_stale_blueprint_when_the_referenced_section_is_gone(tmp_path):
    # Arrange
    world = _blueprint_world(tmp_path, section_sha="a" * 64, anchor="signup")

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "bronze"
    assert grade.fields["failed_checks"] == ["stale-blueprint"]


def test_should_grade_gold_when_every_recorded_ref_hash_matches_staging(tmp_path):
    # Arrange
    world = _blueprint_world(tmp_path, section_sha=section_hash(BLUEPRINT_TEXT, "login"))

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "gold"


def test_should_name_stale_blueprint_in_the_grade_record_when_the_story_drifted(tmp_path):
    # Arrange
    world = _blueprint_world(tmp_path, section_sha="a" * 64)

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert "stale-blueprint" in grade.fields["failed_checks"]


def test_should_flip_silver_to_bronze_when_only_the_recorded_hash_drifts(tmp_path):
    # Arrange
    world = _blueprint_world(
        tmp_path,
        section_sha=section_hash(BLUEPRINT_TEXT, "login"),
        config=FakeConfig(always_review=("src/**",)),
    )
    world.target.execute(_grade_request(world.head))
    silver = _grades(world)[-1]
    push_change(world.origin, "staging", PLAN_INDEX, _grade_plan("a" * 64), tmp_path / "stale-plan")
    head = _story_head(world, tmp_path, path="src/other.py", name="story-2")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    bronze = _grades(world)[-1]
    assert (silver.fields["grade"], [flag["path"] for flag in silver.fields["risk_flags"]]) == (
        "silver",
        ["src/app.py"],
    )
    assert bronze.fields["grade"] == "bronze"
    assert bronze.fields["failed_checks"] == ["stale-blueprint"]
    assert bronze.fields["risk_flags"] == []


def test_should_write_no_grade_when_the_plan_at_staging_cannot_be_read(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, "version: ["))
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF610"
    assert _grades(world) == []


def test_should_retry_the_same_request_id_when_the_first_answer_was_plan_invalid(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, "version: ["))
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    first = world.target.execute(_grade_request(world.head))
    push_change(world.origin, "staging", PLAN_INDEX, STAGING_PLAN, tmp_path / "fixed-plan")

    # Act
    second = world.target.execute(_grade_request(world.head))

    # Assert
    assert first.to_data()["code"] == "CF610"
    assert [grade.fields["grade"] for grade in _grades(world)] == ["gold"]
    assert second.to_data()["outcome"] == f"PR {PR} graded gold at {world.head[:12]}"


def test_should_refuse_the_grade_when_the_plan_is_listed_but_unreadable(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    world.target._git = NullPlanGit(world.target._git)

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF610"
    assert _grades(world) == []


def test_should_refuse_cf610_when_a_listed_blueprint_document_cannot_be_read(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=[
            (PLAN_INDEX, _grade_plan("a" * 64)),
            (BLUEPRINT, BLUEPRINT_TEXT),
        ],
    )
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    world.target._git = NullDocGit(world.target._git, BLUEPRINT)

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF610"
    assert _grades(world) == []


def test_should_grade_gold_when_the_story_branch_changes_the_plan_but_staging_did_not(tmp_path, monkeypatch):
    # Arrange
    matching = section_hash(BLUEPRINT_TEXT, "login")
    world = _world(
        tmp_path,
        seed_staging=[
            (PLAN_INDEX, _grade_plan(matching)),
            (BLUEPRINT, BLUEPRINT_TEXT),
        ],
    )
    _story_head(world, tmp_path)
    head = _push(world, tmp_path, PLAN_INDEX, _grade_plan("a" * 64), "branch-plan")
    # A Dev Agent may not write the plan; the protected-path rule is not what this test proves.
    monkeypatch.setattr(execute_request_usecase, "story_pr_offenders", lambda *args, **kwargs: ())
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    assert _grades(world)[-1].fields["grade"] == "gold"


def test_should_open_the_same_key_when_the_same_dependencies_are_listed_in_the_other_order(tmp_path):
    # Arrange
    keys = []
    for order in (("3-2", "3-3"), ("3-3", "3-2")):
        world = _world(
            tmp_path / f"order-{order[0]}",
            seed_staging=(PLAN_INDEX, _dependency_plan(order)),
            plan_text=_dependency_plan(("3-3",)),
        )
        _seed_plan_verdict(world, world.head)

        # Act
        world.target.execute(_request(sha=world.head, work_unit="epic-3"))
        keys.append([key for key in world.health.open if key.startswith("plan:depends-on:3-1:")])

    # Assert
    assert keys[0] == keys[1] == [_depends_key("3-1", ("3-2", "3-3"))]


def test_should_record_the_second_refusal_when_a_retry_refuses_with_another_code(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, "version: ["))
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    first = world.target.execute(_grade_request(world.head))
    push_change(world.origin, "staging", PLAN_INDEX, STAGING_PLAN, tmp_path / "fixed-plan")
    world.snapshots.documents.pop(verdict_path(PR, world.head))

    # Act
    second = world.target.execute(_grade_request(world.head))

    # Assert
    assert (first.to_data()["code"], second.to_data()["code"]) == ("CF610", "CF304")
    assert [record.fields["code"] for record in _records_of(world.records, "request.refused")] == [
        "CF610",
        "CF304",
    ]


def test_should_answer_the_first_refusal_when_a_retry_is_refused_again_with_the_same_code(tmp_path):
    # Arrange
    world = _world(tmp_path, seed_staging=(PLAN_INDEX, "version: ["))
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    first = world.target.execute(_grade_request(world.head))

    # Act
    second = world.target.execute(_grade_request(world.head))

    # Assert
    assert (first.to_data()["code"], second.to_data()["code"]) == ("CF610", "CF610")
    assert len(_records_of(world.records, "request.refused")) == 1


def test_should_grade_bronze_with_stale_blueprint_when_a_document_is_gone(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=(PLAN_INDEX, _grade_plan("a" * 64)),
    )
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "bronze"
    assert grade.fields["failed_checks"] == ["stale-blueprint"]


def test_should_write_silver_naming_the_path_when_a_changed_path_is_in_always_review(tmp_path):
    # Arrange
    world = _gold_world(
        tmp_path,
        config=FakeConfig(always_review=("src/payments/**",)),
    )
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "silver"
    assert grade.fields["failed_checks"] == []
    assert grade.fields["risk_flags"] == [{"flag": "always-review", "path": "src/payments/refund.py"}]


def test_should_ask_nobody_when_the_user_approves_bronze_and_a_story_pr_is_graded_twice(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(gold_approver="user", bronze_approver="user"))
    world.github.checks = (CheckRun("factory-quality/tests", "completed", "failure"),)

    # Act
    world.target.execute(_grade_request(world.head))
    world.target.execute(_grade_request(world.head, request_id="delivery-manager:grade:again"))

    # Assert
    assert _grades(world)[-1].fields["grade"] == "bronze"
    assert (_silver_opened(world), world.github.posted, world.github.assigned) == ([], [], [])


def test_should_write_bronze_naming_the_check_when_a_check_failed(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    world.github.checks = (
        GREEN_CHECKS[0],
        CheckRun("factory-quality/tests", "completed", "failure"),
    )

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "bronze"
    assert grade.fields["failed_checks"] == ["factory-quality/tests"]
    assert grade.fields["risk_flags"] == []


def test_should_write_bronze_naming_the_protected_row_when_the_pr_changes_a_workflow(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    head = _push(world, tmp_path, ".github/workflows/ci.yml", "on: push\n", "workflow")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "bronze"
    assert grade.fields["failed_checks"] == ["protected-paths"]


def test_should_refuse_cf304_and_write_nothing_when_no_verdict_exists(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    world.github.checks = GREEN_CHECKS

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF304"
    assert _grades(world) == []
    assert len(_states(world)) == 1


def test_should_refuse_cf304_naming_the_verdict_when_the_review_sent_the_pr_back(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    _seed_verdict(world.snapshots, world.head, verdict="send-back")

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], "send-back" in refused.fields["message"]) == ("CF304", True)
    assert _grades(world) == []


def test_should_refuse_cf302_and_write_nothing_when_the_run_is_not_reviewing(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_run(world.records, to="claimed", story_id=GRADE_STORY)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    before = len(_states(world))

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF302"
    assert _grades(world) == []
    assert len(_states(world)) == before


def test_should_answer_the_existing_grade_when_a_second_grade_asks_for_the_same_sha(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    first = world.target.execute(_grade_request(world.head))

    # Act
    second = world.target.execute(_grade_request(world.head, request_id="delivery-manager:grade:again"))

    # Assert
    assert second.to_data()["outcome"] == first.to_data()["outcome"]
    assert len(_grades(world)) == 1
    assert len(_states(world)) == 2


def test_should_refuse_cf101_when_the_pr_head_is_another_sha(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    world.github.state = replace(world.github.state, head_sha="9" * 40)

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], "9" * 7 in refused.fields["message"]) == ("CF101", True)
    assert _grades(world) == []


def test_should_answer_the_first_outcome_and_write_one_grade_when_the_request_is_retried(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    first = world.target.execute(_grade_request(world.head))

    # Act
    second = world.target.execute(_grade_request(world.head))

    # Assert
    assert second.to_data() == first.to_data()
    assert len(_grades(world)) == 1
    assert len(_states(world)) == 2
    assert len(_records_of(world.records, "request.done")) == 1


def test_should_grade_gold_when_the_run_already_spent_four_review_cycles(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, review_cycle=4)

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    moved = _states(world)[-1]
    assert (grade.fields["grade"], moved.fields["review_cycle"]) == ("gold", 4)


def test_should_refuse_cf304_when_the_verdict_sits_at_another_sha(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _story_head(world, tmp_path)
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, "9" * 40)
    world.github.checks = GREEN_CHECKS

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF304"
    assert _grades(world) == []


def test_should_name_the_weakening_from_the_diff_when_the_carrier_reports_success(tmp_path):
    # Arrange -- the carrier is stale: it says `success` while the head contract lowered its threshold.
    world = _world(tmp_path)
    contract = ".factory-runtime/config/quality.toml"
    base = '[checks.types]\ncommand = "true"\nrule = "min"\nthreshold = 80\n'
    head = '[checks.types]\ncommand = "true"\nrule = "min"\nthreshold = 60\n'
    push_change(world.origin, "staging", contract, base, tmp_path / "base-contract")
    _story_head(world, tmp_path, path=contract, text=head, name="contract", branch="setup/5-6-contract")
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "silver"
    assert grade.fields["risk_flags"] == [{"flag": "loosened-quality", "path": contract}]


def test_should_answer_the_first_grade_when_staging_moved_before_the_second_call(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    first = world.target.execute(_grade_request(world.head))
    push_change(world.origin, "staging", "src/other.py", "OTHER = True\n", tmp_path / "moved")

    # Act
    second = world.target.execute(_grade_request(world.head, request_id="delivery-manager:grade:after-move"))

    # Assert
    assert second.to_data()["outcome"] == first.to_data()["outcome"]
    assert len(_grades(world)) == 1
    assert len(_states(world)) == 2


def test_should_refuse_cf304_and_write_nothing_when_a_check_has_not_finished(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    world.github.checks = (
        GREEN_CHECKS[0],
        CheckRun("factory-quality/tests", "in_progress", None),
    )

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF304"
    assert _grades(world) == []
    assert len(_states(world)) == 1


@pytest.mark.parametrize(
    ("state", "merged_at"),
    [("CLOSED", None), ("MERGED", "2026-11-05T09:30:00Z")],
)
def test_should_refuse_cf101_and_write_nothing_when_the_pr_is_not_open(tmp_path, state, merged_at):
    # Arrange
    world = _gold_world(tmp_path)
    world.github.state = replace(world.github.state, state=state, merged_at=merged_at)

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert _grades(world) == []


@pytest.mark.parametrize(
    ("breaking", "expected", "flags"),
    [
        (True, "silver", [{"flag": "breaking-api", "path": "src/app.py"}]),
        (False, "gold", []),
    ],
)
def test_should_write_silver_only_for_a_breaking_finding_when_the_verdict_approves_with_one(
    tmp_path, breaking, expected, flags
):
    # Arrange
    world = _gold_world(tmp_path)
    _seed_verdict(
        world.snapshots,
        world.head,
        findings=({"severity": "should-fix", "path": "src/app.py", "breaking": breaking},),
    )

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == expected
    assert grade.fields["risk_flags"] == flags


def test_should_open_one_silver_review_escalation_when_the_grade_is_silver(tmp_path):
    # Arrange
    world = _gold_world(
        tmp_path,
        config=FakeConfig(always_review=("src/payments",)),
    )
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    [escalation] = [
        record for record in world.records.records("escalations.jsonl") if record.kind == "escalation.opened"
    ]
    assert escalation.fields["escalation_kind"] == "silver-review"
    assert (escalation.fields["pr"], escalation.fields["sha"]) == (PR, head)
    assert "1. `src/payments/refund.py`: you asked to see every change" in escalation.fields["context"]
    assert head not in escalation.fields["context"]
    assert escalation.fields["current_step"] == 4
    assert len(escalation.fields["option_effects"]) == 2
    assert escalation.fields["issue"] == PR
    [(number, body, _)] = world.github.posted
    assert number == PR
    assert machine_words(body) == []
    assert "silver" not in body.casefold()
    assert head in body.partition("<details>")[2]
    assert "+REFUND = True" in escalation.fields["context"]
    assert "Read the changed lines before you approve" in escalation.fields["context"]
    assert (
        "Read every flag; approve only when its risk is acceptable" not in escalation.fields["recommendation"]
    )
    assert f"May the Factory merge pull request #{PR}?" in body
    assert _events(world.github, "issue") == []
    assert world.github.assigned == [(PR, "octocat")]
    assert world.github.labels == [(PR, "silver")]


def test_should_explain_the_change_and_close_the_code_when_the_reviewer_explained_it(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.snapshots.documents[verdict_path(PR, head)]["explanation"] = {
        "headline": "A buyer gets the money back in one step.",
        "before": ["The buyer writes a mail"],
        "after": ["The buyer presses Refund"],
        "changes": [{"what": "A Refund button", "why": "A mail took two days"}],
    }

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    [(_, body, _)] = world.github.posted
    shown = body.partition("<details>")[0]
    assert "**What this change does**\n\n**A buyer gets the money back in one step.**" in shown
    assert "| A Refund button | A mail took two days |" in shown
    assert "REFUND = True" not in shown
    assert "src/payments/refund.py" not in shown
    assert machine_words(body) == []


def test_should_ask_one_question_with_no_risk_when_the_user_approves_gold(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(gold_approver="user"))

    # Act
    result = world.target.execute(_grade_request(world.head))

    # Assert
    assert result.to_data()["outcome"].endswith("; it waits for the approval of the User")
    [grade] = _grades(world)
    [question] = _silver_opened(world)
    [(number, body, _)] = world.github.posted
    assert (grade.fields["grade"], number, question.fields["sha"]) == ("gold", PR, world.head)
    assert "nothing in it needs a special look" in question.fields["context"]
    assert "each change above" not in question.fields["recommendation"]
    assert f"May the Factory merge pull request #{PR}?" in body
    assert machine_words(body) == []


def _silver_by_the_factory(tmp_path):
    """A Silver PR graded while the Factory approves Silver, so nobody asked the User."""
    config = FakeConfig(always_review=("src/payments",), silver_approver="factory")
    world = _gold_world(tmp_path, config=config)
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.target.execute(_grade_request(head))
    return world, config, head


def test_should_ask_nothing_when_the_factory_approves_silver(tmp_path):
    # Arrange
    target = _silver_by_the_factory

    # Act
    world, _, _ = target(tmp_path)

    # Assert
    assert [record.fields["grade"] for record in _grades(world)] == ["silver"]
    assert (_silver_opened(world), world.github.posted, world.github.assigned) == ([], [], [])
    assert world.github.labels == [(PR, "silver")]


def test_should_still_ask_nothing_when_the_factory_approves_silver_and_the_grade_repeats(tmp_path):
    # Arrange
    world, _, head = _silver_by_the_factory(tmp_path)

    # Act
    result = world.target.execute(_grade_request(head, request_id="delivery-manager:grade:again"))

    # Assert
    assert (_silver_opened(world), world.github.posted) == ([], [])
    assert result.to_data()["outcome"] == f"PR {PR} graded silver at {head[:12]}"


def test_should_close_the_question_of_the_old_head_when_the_factory_approves_the_new_one(tmp_path):
    # Arrange
    config = FakeConfig(gold_approver="user")
    world = _gold_world(tmp_path, config=config)
    world.target.execute(_grade_request(world.head))
    config.gold_approver = "factory"
    head = _push(world, tmp_path, "src/shop.py", "OPEN = True\n", "open")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    result = world.target.execute(_grade_request(head))

    # Assert
    [question] = escalations_from(world.records.records("escalations.jsonl"))
    assert question.closed.fields["outcome"] == f"superseded by {head[:12]}"
    assert result.to_data()["outcome"] == f"PR {PR} graded gold at {head[:12]}"


def test_should_ask_at_the_same_sha_when_the_user_took_the_approval_back(tmp_path):
    # Arrange
    world, config, head = _silver_by_the_factory(tmp_path)
    config.silver_approver = "user"

    # Act
    world.target.execute(_grade_request(head, request_id="delivery-manager:grade:again"))

    # Assert
    [question] = _silver_opened(world)
    assert (question.fields["sha"], len(world.github.posted), len(_grades(world))) == (head, 1, 1)
    assert "`src/payments/refund.py`: you asked to see every change" in question.fields["context"]
    assert "+REFUND = True" in question.fields["context"]


def test_should_name_the_package_when_the_first_question_comes_after_the_grade(tmp_path):
    # Arrange
    world, config, _ = _silver_by_the_factory(tmp_path)
    head = _push(world, tmp_path, "package.json", '{"dependencies": {"left-pad": "1.0.0"}}\n', "package")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.target.execute(_grade_request(head, request_id="delivery-manager:grade:package"))
    config.silver_approver = "user"

    # Act
    world.target.execute(_grade_request(head, request_id="delivery-manager:grade:package:ask:1"))

    # Assert
    [question] = _silver_opened(world)
    assert "left-pad" in question.fields["context"]


@pytest.mark.parametrize("ended", [NO_APPROVAL_NEEDED, f"PR {PR} closed"])
def test_should_ask_again_when_the_question_ended_and_the_pr_is_open(tmp_path, ended):
    # Arrange
    config = FakeConfig(gold_approver="user")
    world = _gold_world(tmp_path, config=config)
    world.target.execute(_grade_request(world.head))
    [first] = _silver_opened(world)
    [escalation] = escalations_from(world.records.records("escalations.jsonl"))
    world.records.append(
        "escalations.jsonl",
        closed_record(escalation, "runner", ended, "runner:needless", NOW),
    )

    # Act
    result = world.target.execute(_grade_request(world.head, request_id="delivery-manager:grade:ask:1"))

    # Assert
    [_, second] = _silver_opened(world)
    assert (second.fields["question"], second.fields["sha"]) == (first.fields["question"], world.head)
    assert result.to_data()["outcome"].endswith("; it waits for the approval of the User")


@pytest.mark.parametrize(("approves", "ending"), [(True, ""), (False, "; the User did not approve it")])
def test_should_say_what_the_user_answered_when_an_answered_pr_is_graded_again(tmp_path, approves, ending):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(gold_approver="user"))
    world.target.execute(_grade_request(world.head))
    _seed_decision(world.records, subject="silver-pr", sha=world.head, approves=approves)

    # Act
    result = world.target.execute(_grade_request(world.head, request_id="delivery-manager:grade:again"))

    # Assert
    assert result.to_data()["outcome"] == f"PR {PR} graded gold at {world.head[:12]}{ending}"


def _first_silver_grade(tmp_path, records_wrapper=None):
    """A Silver grade on one PR, then a second head and its evidence: the state a re-grade starts from."""
    world = _gold_world(
        tmp_path,
        config=FakeConfig(always_review=("src/payments",)),
        records_wrapper=records_wrapper,
    )
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.target.execute(_grade_request(head))
    second = _push(world, tmp_path, "src/payments/refund.py", "REFUND = False\n", "payments-again")
    _seed_reviewing(world.records, second)
    _seed_holdout(world.records, second)
    _seed_verdict(world.snapshots, second)
    return world, second


def _silver_opened(world):
    return [
        record for record in world.records.records("escalations.jsonl") if record.kind == "escalation.opened"
    ]


def _silver_closed(world):
    return [
        record for record in world.records.records("escalations.jsonl") if record.kind == "escalation.closed"
    ]


def test_should_edit_the_silver_question_when_the_pr_is_graded_at_a_new_sha_without_an_answer(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)

    # Act
    world.target.execute(_grade_request(second))

    # Assert
    assert _events(world.github, "issue") == []
    assert (len(world.github.posted), len(world.github.edited)) == (1, 1)
    [comment] = world.github.issue_comments(PR)
    assert second[:12] in comment.body
    assert world.github.closed == []


def test_should_post_a_new_silver_question_when_the_user_answered_before_the_new_sha(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    world.github.write(PR, "2: change X", author="octocat")

    # Act
    world.target.execute(_grade_request(second))

    # Assert
    assert (len(world.github.posted), world.github.edited) == (2, [])


def test_should_close_the_earlier_escalation_as_superseded_when_a_new_sha_is_graded(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    [first] = _silver_opened(world)

    # Act
    world.target.execute(_grade_request(second))

    # Assert
    [closed] = _silver_closed(world)
    assert closed.fields["outcome"] == f"superseded by {second[:12]}"
    assert closed.request_id == f"runner:escalation-superseded:{first.id}:{second[:12]}"
    assert len(_silver_opened(world)) == 2


def test_should_write_no_second_comment_or_close_when_the_same_sha_is_graded_twice(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.target.execute(_grade_request(head))
    comments = len(world.github.posted)
    opened = len(_silver_opened(world))

    # Act
    world.target.execute(_grade_request(head, request_id=f"delivery-manager:request:grade:again:{head[:12]}"))

    # Assert
    assert (len(world.github.posted), world.github.edited) == (comments, [])
    assert len(_silver_opened(world)) == opened
    assert _silver_closed(world) == []


def _append_silver(world, issue: int, *, opener: str = "runner", outcome: str | None = None):
    """One Silver Escalation at its own issue, closed with `outcome` when the test seeds a legacy record."""
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    opened = Record.create(
        opener,
        "escalation.opened",
        f"{opener}:grade-escalation:{PR}:{sha[:12]}:{issue}",
        {
            "issue": issue,
            "escalation_kind": "silver-review",
            "question": f"Approve merging PR {PR}? It is Silver.",
            "context": "One flag.",
            "options": ["Approve the merge", "Send it back to the Lab"],
            "recommendation": "Read every flag.",
            "default": "The PR waits; no merge runs.",
            "default_safe": True,
            "deadline": "2026-11-03T09:00:00Z",
            "pr": PR,
            "sha": sha,
        },
        NOW,
    )
    world.records.append("escalations.jsonl", opened)
    if outcome is not None:
        world.records.append(
            "escalations.jsonl",
            Record.create(
                opener,
                "escalation.closed",
                f"{opener}:silver-closed:{opened.id}:legacy",
                {"escalation_id": opened.id, "outcome": outcome},
                NOW,
            ),
        )
    return opened


def test_should_close_every_silver_issue_of_the_pr_when_it_merges(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    _append_silver(world, 84, outcome="superseded by ea3d02b")
    _append_silver(world, 89)
    sha = world.head

    # Act
    world.target.execute(_merge_request(sha))

    # Assert
    assert world.github.closed == [84, 89]
    assert [record.fields["outcome"] for record in _silver_closed(world)] == [
        "superseded by ea3d02b",
        f"PR {PR} merged at {sha[:12]}",
    ]


def test_should_leave_an_agents_silver_escalation_open_when_the_pr_merges(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    agents_silver = _append_silver(world, 88, opener="delivery-manager")
    _append_silver(world, 89)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert world.github.closed == [89]
    assert [record.fields["escalation_id"] for record in _silver_closed(world)] == [
        _silver_opened_at(world, 89).id
    ]
    assert agents_silver.id not in [record.fields["escalation_id"] for record in _silver_closed(world)]


def _close_silver(world, issue: int, outcome: str) -> None:
    """Close the runner Silver record at `issue`, as the watch does when the User closes the issue."""
    opened = _silver_opened_at(world, issue)
    world.records.append(
        "escalations.jsonl",
        Record.create(
            "runner",
            "escalation.closed",
            f"runner:silver-closed:{opened.id}:seed",
            {"escalation_id": opened.id, "outcome": outcome},
            NOW,
        ),
    )


class FailFirstClose:
    """The record store whose first `escalation.closed` append fails, as a full disk does."""

    def __init__(self, records):
        self._records = records
        self.failed = False

    def __getattr__(self, name):
        return getattr(self._records, name)

    def append(self, path, record):
        if record.kind == "escalation.closed" and not self.failed:
            self.failed = True
            raise OSError("the record store is full")
        return self._records.append(path, record)


def _silver_opened_at(world, issue: int) -> Record:
    return next(
        record
        for record in _silver_opened(world)
        if record.fields["issue"] == issue and record.agent == "runner"
    )


def test_should_close_nothing_and_edit_once_when_the_silver_edit_fails_and_is_retried(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    world.github.edit_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the edit was cut")

    # Act
    refused = world.target.execute(_grade_request(second))
    closed_after_refusal = _silver_closed(world)
    world.github.edit_error = None
    world.target.execute(
        _grade_request(second, request_id=f"delivery-manager:request:grade:retry:{second[:12]}")
    )

    # Assert
    assert refused.to_data()["code"] == ErrorCode.GITHUB_UNAVAILABLE.code
    assert closed_after_refusal == []
    assert (len(world.github.posted), len(world.github.edited)) == (1, 1)
    assert [record.fields["outcome"] for record in _silver_closed(world)] == [f"superseded by {second[:12]}"]
    assert len(_silver_opened(world)) == 2


def test_should_open_a_new_record_on_the_pr_when_a_superseded_sha_is_graded_again(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    world.target.execute(_grade_request(second))
    first = _silver_opened(world)[0].fields["sha"]
    world.github.state = replace(world.github.state, head_sha=first)
    _seed_reviewing(world.records, first)

    # Act
    world.target.execute(
        _grade_request(first, request_id=f"delivery-manager:request:grade:back:{first[:12]}")
    )

    # Assert
    opened = _silver_opened(world)
    assert len(opened) == 3
    assert _events(world.github, "issue") == []
    newest = opened[-1]
    assert (newest.fields["issue"], newest.fields["sha"]) == (PR, first)
    layout = ("work", "steps", "current_step", "option_effects", "recommended_option", "question", "options")
    assert [newest.fields[name] for name in layout] == [opened[0].fields[name] for name in layout]
    [ask] = [comment.body for comment in world.github.issue_comments(PR)]
    assert first in ask.partition("<details>")[2]
    assert machine_words(ask) == []
    assert "**Why we recommend reply 1**" in ask
    assert [record.fields["outcome"] for record in _silver_closed(world)] == [
        f"superseded by {second[:12]}",
        f"superseded by {first[:12]}",
    ]


def test_should_ask_on_the_pr_and_close_the_old_issue_when_an_older_runner_asked_in_an_issue(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    legacy = _append_silver(world, 89)
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    assert [number for number, _, _ in world.github.posted] == [PR]
    assert world.github.closed == [89]
    [closed] = _silver_closed(world)
    assert closed.fields == {"escalation_id": legacy.id, "outcome": f"superseded by {head[:12]}"}


def test_should_close_the_record_and_never_the_pr_when_its_silver_pr_merges(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    _append_silver(world, PR)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert world.github.closed == []
    assert [record.fields["outcome"] for record in _silver_closed(world)] == [
        f"PR {PR} merged at {world.head[:12]}"
    ]


def test_should_ask_nothing_when_a_superseded_sha_is_graded_again_after_the_pr_merged(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    world.target.execute(_grade_request(second))
    first = _silver_opened(world)[0].fields["sha"]
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T08:59:00Z")

    # Act
    result = world.target.execute(
        _grade_request(first, request_id=f"delivery-manager:request:grade:back:{first[:12]}")
    )

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert len(_silver_opened(world)) == 2


def test_should_keep_an_agents_open_question_when_the_silver_question_joins_it_on_the_pr(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    rescue = _append_silver(world, PR, opener="review-lead")
    key = outside_action_key("comment", f"pr-{PR}", rescue.request_id)
    world.github.write(PR, f"Which rule?\n\n{question_marker('review-lead', (key,))}")
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    [theirs, ours] = [comment.body for comment in world.github.issue_comments(PR)]
    assert theirs.startswith("Which rule?")
    assert f"May the Factory merge pull request #{PR}?" in ours
    assert _grades(world)[-1].fields["grade"] == "silver"


def test_should_replace_the_label_and_answer_a_repeat_when_the_grade_moves_to_gold(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    world.target._config.always_review = ()

    # Act
    world.target.execute(_grade_request(second))
    world.target.execute(_grade_request(second, request_id="delivery-manager:request:grade:again"))

    # Assert
    assert world.github.labels == [(PR, "silver"), (PR, "gold"), (PR, "gold")]


def test_should_keep_the_grade_and_the_question_when_the_label_and_the_assignment_fail(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    world.github.label_error = FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403")
    world.github.assign_error = FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 422")
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    result = world.target.execute(_grade_request(head))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert (_grades(world)[-1].fields["grade"], len(world.github.posted)) == ("silver", 1)


@pytest.mark.parametrize(
    ("main_branch", "approver"), [("main", "user"), ("idea/x", "user"), ("main", "factory")]
)
def test_should_tell_the_user_to_press_merge_when_the_silver_pr_is_a_setup_pr(
    tmp_path, main_branch, approver
):
    # Arrange
    config = FakeConfig(always_review=("src",), silver_approver=approver)
    world = _world(tmp_path, config=config, main_branch=MainBranch(main_branch))
    if main_branch != "main":
        run_git("branch", main_branch, "main", cwd=world.origin)
    head = _story_head(world, tmp_path, start=main_branch)
    world.github.state = replace(world.github.state, base_branch=main_branch, head_branch="setup/ci-workflow")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    [(_, body, _)] = world.github.posted
    assert f"Do you approve pull request #{PR}?" in body
    assert "you press **Merge**" in body
    assert f"`{main_branch}`" in body
    assert "The Factory merges" not in body
    assert "May the Factory merge" not in body
    assert "`staging`" not in body


def test_should_close_the_superseded_record_when_the_close_failed_and_the_grade_is_retried(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path, records_wrapper=FailFirstClose)
    refused = world.target.execute(_grade_request(second))
    assert refused.to_data()["code"] == ErrorCode.UNKNOWN.code

    # Act
    world.target.execute(
        _grade_request(second, request_id=f"delivery-manager:request:grade:retry:{second[:12]}")
    )

    # Assert
    assert [record.fields["outcome"] for record in _silver_closed(world)] == [f"superseded by {second[:12]}"]
    assert len(_silver_opened(world)) == 2
    assert (len(world.github.posted), len(world.github.edited)) == (1, 1)


def test_should_not_reopen_a_silver_question_when_the_user_ended_it(tmp_path):
    # Arrange
    world, _ = _first_silver_grade(tmp_path)
    [first] = _silver_opened(world)
    _close_silver(world, PR, "issue closed on GitHub")
    _seed_reviewing(world.records, first.fields["sha"])

    # Act
    world.target.execute(
        _grade_request(
            first.fields["sha"], request_id=f"delivery-manager:request:grade:back:{first.fields['sha'][:12]}"
        )
    )

    # Assert
    assert len(_silver_opened(world)) == 1
    assert (len(world.github.posted), world.github.edited) == (1, [])


def test_should_write_silver_naming_the_dependency_when_the_pr_adds_one(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    head = _push(
        world,
        tmp_path,
        "package.json",
        '{"dependencies": {"left-pad": "^1.3.0"}}\n',
        "dependency",
    )
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["risk_flags"] == [{"flag": "unplanned-dependency", "path": "package.json"}]


GRADED_STORY = Story(
    id=GRADE_STORY,
    unit=UNIT,
    title="The graded Story",
    kind="feature",
    depends_on=(),
    touches=("src/**",),
    blueprint_refs=(),
    order=1,
    spec_file=None,
    dependencies=("httpx",),
)


def test_should_raise_no_dependency_flag_when_the_plans_dependencies_name_the_package(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, plan=FakePlan((GRADED_STORY,)))
    head = _push(
        world,
        tmp_path,
        "package.json",
        '{"dependencies": {"httpx": "^0.27.0"}}\n',
        "planned-dependency",
    )
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert (grade.fields["grade"], grade.fields["risk_flags"]) == ("gold", [])


def test_should_raise_the_dependency_flag_when_the_plan_does_not_name_the_package(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, plan=FakePlan((replace(GRADED_STORY, dependencies=("requests",)),)))
    head = _push(
        world,
        tmp_path,
        "package.json",
        '{"dependencies": {"httpx": "^0.27.0"}}\n',
        "unplanned-dependency",
    )
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["risk_flags"] == [{"flag": "unplanned-dependency", "path": "package.json"}]


def test_should_quote_two_flags_codes_and_two_recommendations_when_the_escalation_opens(tmp_path):
    # Arrange
    world = _world(tmp_path)
    base_manifest = '[project]\ndependencies = ["requests==2.31.0"]\n'
    head_manifest = '[project]\ndependencies = ["requests==2.31.0", "httpx==0.27.0"]\n'
    base_lock = '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
    head_lock = base_lock + '\n[[package]]\nname = "httpx"\nversion = "0.27.0"\n'
    push_change(world.origin, "staging", "pyproject.toml", base_manifest, tmp_path / "base-manifest")
    push_change(world.origin, "staging", "uv.lock", base_lock, tmp_path / "base-lock")
    _story_head(world, tmp_path)
    head = _push_many(
        world,
        tmp_path,
        {"pyproject.toml": head_manifest, "uv.lock": head_lock},
        "two-manifests",
    )
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert [flag["path"] for flag in grade.fields["risk_flags"]] == ["pyproject.toml", "uv.lock"]
    [escalation] = [
        record for record in world.records.records("escalations.jsonl") if record.kind == "escalation.opened"
    ]
    context = escalation.fields["context"]
    assert "1. `pyproject.toml`: a new package that the plan does not name" in context
    assert "2. `uv.lock`: a new package that the plan does not name" in context
    assert "httpx==0.27.0" in context
    assert '+name = "httpx"' in context
    assert context.count("Approve if httpx 0.27.0 is a package you want in this product") == 2


def test_should_write_silver_naming_the_blocking_finding_when_the_verdict_holds_one(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    _seed_verdict(
        world.snapshots,
        world.head,
        findings=({"severity": "blocking", "path": "db/migrations/0001_add.sql"},),
    )

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["risk_flags"] == [{"flag": "breaking-schema", "path": "db/migrations/0001_add.sql"}]


def test_should_write_silver_naming_the_test_file_when_the_pr_shrinks_it(tmp_path):
    # Arrange
    world = _world(tmp_path)
    contract = ".factory-runtime/config/quality.toml"
    contract_text = '[checks.types]\ncommand = "true"\nrule = "min"\nthreshold = 80\n'
    tests = "tests/test_app.py"
    two_cases = "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n"
    one_case = "def test_one():\n    pass\n"
    push_change(world.origin, "staging", contract, contract_text, tmp_path / "base-contract")
    push_change(world.origin, "staging", tests, two_cases, tmp_path / "base-test")
    _story_head(world, tmp_path, path=tests, text=one_case, name="weakened")
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["risk_flags"] == [{"flag": "weakened-test", "path": tests}]


def test_should_write_one_grade_for_each_sha_when_two_shas_are_graded(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    first_head = world.head
    world.target.execute(_grade_request(first_head))
    head = _push(world, tmp_path, "src/second.py", "SECOND = True\n", "second")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    assert [record.fields["sha"] for record in _grades(world)] == [first_head, head]


def test_should_read_the_checks_of_the_graded_sha(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    head = world.head

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    assert world.github.checked_shas == [head]


def test_should_write_the_state_move_when_a_crash_left_only_the_grade(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    fields = {
        "story_id": GRADE_STORY,
        "pr": PR,
        "sha": world.head,
        "base_sha": run_git("rev-parse", "staging", cwd=world.origin).strip(),
        "grade": "gold",
        "failed_checks": [],
        "risk_flags": [],
    }
    world.records.append(
        GRADES,
        Record.create(
            "runner",
            "grade.pr",
            f"runner:grade:{PR}:{world.head[:12]}",
            fields,
            NOW,
        ),
    )

    # Act
    result = world.target.execute(_grade_request(world.head, request_id="delivery-manager:grade:converge"))

    # Assert
    assert result.to_data()["outcome"] == f"PR {PR} graded gold at {world.head[:12]}"
    assert len(_grades(world)) == 1
    assert (_states(world)[-1].fields["from"], _states(world)[-1].fields["to"]) == (
        "reviewing",
        "grading",
    )


def test_should_write_silver_naming_the_lockfile_when_only_uv_lock_changes(tmp_path):
    # Arrange
    world = _world(tmp_path)
    base = '[[package]]\nname = "left-pad"\nversion = "1.2.0"\n'
    head = base + '\n[[package]]\nname = "is-even"\nversion = "1.0.0"\n'
    push_change(world.origin, "staging", "uv.lock", base, tmp_path / "base-uv-lock")
    _story_head(world, tmp_path)
    head_sha = _push(world, tmp_path, "uv.lock", head, "uv-lock")
    _seed_reviewing(world.records, head_sha)
    _seed_holdout(world.records, head_sha)
    _seed_verdict(world.snapshots, head_sha)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head_sha))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "silver"
    assert grade.fields["risk_flags"] == [{"flag": "unplanned-dependency", "path": "uv.lock"}]


def test_should_write_silver_naming_the_lockfile_when_only_package_lock_changes(tmp_path):
    # Arrange
    world = _world(tmp_path)
    base = '{"packages": {"node_modules/left-pad": {"version": "1.2.0"}}}'
    head = (
        '{"packages": {"node_modules/left-pad": {"version": "1.2.0"}, '
        '"node_modules/is-even": {"version": "1.0.0"}}}'
    )
    push_change(world.origin, "staging", "package-lock.json", base, tmp_path / "base-package-lock")
    _story_head(world, tmp_path)
    head_sha = _push(world, tmp_path, "package-lock.json", head, "package-lock")
    _seed_reviewing(world.records, head_sha)
    _seed_holdout(world.records, head_sha)
    _seed_verdict(world.snapshots, head_sha)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head_sha))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "silver"
    assert grade.fields["risk_flags"] == [{"flag": "unplanned-dependency", "path": "package-lock.json"}]


def test_should_answer_bronze_when_the_pr_renames_a_protected_file_out_of_its_row(tmp_path):
    # Arrange
    world = _world(tmp_path)
    push_change(world.origin, "staging", ".github/workflows/ci.yml", "on: push\n", tmp_path / "base-workflow")
    _story_head(world, tmp_path)
    head = _rename(world, tmp_path, ".github/workflows/ci.yml", "src/ci.yml", "rename-workflow")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "bronze"
    assert grade.fields["failed_checks"] == ["protected-paths"]


def test_should_write_silver_when_the_pr_renames_a_file_out_of_always_review(tmp_path):
    # Arrange
    world = _world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    push_change(
        world.origin, "staging", "src/payments/refund.py", "REFUND = True\n", tmp_path / "base-refund"
    )
    _story_head(world, tmp_path)
    head = _rename(world, tmp_path, "src/payments/refund.py", "src/refund.py", "rename-refund")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "silver"
    assert grade.fields["risk_flags"] == [{"flag": "always-review", "path": "src/payments/refund.py"}]


def test_should_write_silver_when_the_pr_renames_a_manifest_and_adds_a_dependency(tmp_path):
    # Arrange
    world = _world(tmp_path)
    base = '{"dependencies": {"left-pad": "^1.2.0"}}\n'
    head = '{"dependencies": {"left-pad": "^1.2.0", "is-even": "^1.0.0"}}\n'
    push_change(world.origin, "staging", "package.json", base, tmp_path / "base-manifest")
    _story_head(world, tmp_path)
    head_sha = _rename(world, tmp_path, "package.json", "deps/package.json", "rename-manifest", text=head)
    _seed_reviewing(world.records, head_sha)
    _seed_holdout(world.records, head_sha)
    _seed_verdict(world.snapshots, head_sha)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head_sha))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "silver"
    assert grade.fields["risk_flags"] == [{"flag": "unplanned-dependency", "path": "deps/package.json"}]


def test_should_answer_gold_when_the_diff_is_large_and_everything_else_is_green(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    files = {f"src/feature_{index}.py": f"VALUE = {index}\n" for index in range(40)}
    head = _push_many(world, tmp_path, files, "large-diff")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert (grade.fields["grade"], grade.fields["risk_flags"]) == ("gold", [])


MERGE_SPEC = f"{IMPLEMENTATION_ARTIFACTS}/spec-5-6-pr-grade.md"
MERGE_SPEC_TEXT = "---\ntitle: '5.6 PR Grade before any merge'\nstatus: 'in-review'\n---\n\n## Tasks\n"
MERGE_SPRINT = (
    "last_updated: 11-05-2026 12:10\n"
    "development_status:\n"
    "  epic-5: in-progress\n"
    "  5-6-pr-grade-before-any-merge: in-review  # the graded Story\n"
    "  5-7-gold-prs-merge-to-staging-with-no-user-action: backlog\n"
    "  epic-5-retrospective: optional\n"
)
MERGE_TITLE = "Add the PR grade"


def _no_merge_state(world) -> bool:
    """True when the refusals before the commit left the run at `grading`: the order the Design Notes fix."""
    return [record.fields["to"] for record in _states(world)] == ["grading"]


def _merge_request(sha, request_id=None, **changes) -> ExecuteRequestRequest:
    params = {
        "request_id": request_id or f"delivery-manager:request:merge:{PR}:{sha[:12]}",
        "action": "merge",
        "story_id": GRADE_STORY,
        "pr": PR,
        "sha": sha,
    }
    params.update(changes)
    return ExecuteRequestRequest.from_params(params, DM)


def _seed_graded(
    world,
    sha,
    *,
    grade="gold",
    grade_sha=None,
    story_id=GRADE_STORY,
    lab_id="lab-1",
    state="grading",
    review_cycle=0,
):
    """The run at `state` and the `grade.pr` a merge reads; `grade` None leaves the SHA ungraded."""
    fields = {
        "story_id": story_id,
        "from": "reviewing" if state == "grading" else "grading",
        "to": state,
        "lab_id": lab_id,
        "sha": sha,
        "pr": PR,
        "lab_loop": 0,
        "review_cycle": review_cycle,
    }
    world.records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create("runner", "run.state-changed", f"runner:grade-state:{PR}:{sha[:12]}", fields, NOW),
    )
    if grade is None:
        return
    world.records.append(
        f"runs/{story_id}/grades.jsonl",
        Record.create(
            "runner",
            "grade.pr",
            f"runner:grade:{PR}:{sha[:12]}",
            {
                "story_id": story_id,
                "pr": PR,
                "sha": grade_sha or sha,
                "base_sha": run_git("rev-parse", "staging", cwd=world.origin).strip(),
                "grade": grade,
                "failed_checks": [],
                "risk_flags": [],
            },
            NOW,
        ),
    )


def _story_merge_world(
    tmp_path,
    *,
    spec=MERGE_SPEC_TEXT,
    sprint=None,
    files=None,
    seed_staging=None,
    make_github=None,
    plan=None,
    records_wrapper=None,
    config=None,
    **graded,
):
    """A Story PR from `staging` that holds its spec, its run at `grading`, and the grade of that SHA."""
    world = _world(
        tmp_path,
        make_github=make_github,
        seed_staging=seed_staging,
        plan=plan,
        records_wrapper=records_wrapper,
        config=config,
    )
    _story_head(world, tmp_path)
    pushed = {} if spec is None else {MERGE_SPEC: spec}
    if sprint is not None:
        pushed[SPRINT] = sprint
    pushed.update(files or {})
    head = _push_many(world, tmp_path, pushed, "spec") if pushed else world.head
    _seed_graded(world, head, **graded)
    world.github.state = replace(world.github.state, head_sha=head, title=MERGE_TITLE)
    world.head = head
    return world


def _story_merge_events(world):
    return (_events(world.github, "check"), _events(world.github, "merge"))


def test_should_merge_at_the_new_head_when_the_grade_is_gold(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    sha = world.head

    # Act
    result = world.target.execute(_merge_request(sha))

    # Assert
    [check], [merge] = _story_merge_events(world)
    new_head = merge[2]
    assert result.to_data()["outcome"] == f"PR {PR} squash-merged to staging at {sha[:12]}"
    assert new_head != sha
    assert (check[1], check[2], check[3], check[4]) == (
        "factory/graded",
        new_head,
        f"merge:{PR}:{new_head}",
        "gold",
    )
    assert merge[3] == f"{GRADE_STORY}: {MERGE_TITLE} (#{PR})"


def test_should_move_grading_to_merging_to_merged_when_the_merge_lands(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    sha = world.head

    # Act
    world.target.execute(_merge_request(sha))

    # Assert
    moves = [(record.fields["from"], record.fields["to"]) for record in _states(world)]
    assert moves == [("reviewing", "grading"), ("grading", "merging"), ("merging", "merged")]
    assert {(record.fields["sha"], record.fields["pr"]) for record in _states(world)[1:]} == {(sha, PR)}


def test_should_commit_the_spec_status_and_the_sprint_line_when_the_pr_is_a_project_story(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, sprint=MERGE_SPRINT)
    sha = world.head

    # Act
    world.target.execute(_merge_request(sha))

    # Assert
    new_head = _events(world.github, "merge")[0][2]
    shown = run_git("show", "--unified=0", "--format=", new_head, cwd=world.origin)
    changed = [
        line[1:] for line in shown.splitlines() if line[:1] in "+-" and not line.startswith(("+++", "---"))
    ]
    assert sorted(changed) == [
        "  5-6-pr-grade-before-any-merge: done  # the graded Story",
        "  5-6-pr-grade-before-any-merge: in-review  # the graded Story",
        "status: 'done'",
        "status: 'in-review'",
    ]
    assert "Factory-Agent: runner" in run_git("show", "--format=%B", new_head, cwd=world.origin)


def test_should_remove_the_clean_worktree_when_the_merge_lands(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.git.fetch(world.home.work, TOKEN)
    worktree = world.home.work / "lab-1" / "story-5-6"
    world.git.worktree_add(world.home.work, worktree, "story/5-6-pr-grade", None)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert worktree.exists() is False


def test_should_keep_a_dirty_worktree_when_the_merge_lands(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.git.fetch(world.home.work, TOKEN)
    worktree = world.home.work / "lab-1" / "story-5-6"
    world.git.worktree_add(world.home.work, worktree, "story/5-6-pr-grade", None)
    (worktree / "src/half-written.py").write_text("HALF = True\n")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert (worktree.exists(), result.to_data()["outcome"].startswith("PR 51 squash-merged")) == (True, True)


def test_should_answer_done_without_a_merge_when_the_pr_is_already_merged(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-05T09:30:00Z")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["outcome"] == f"PR {PR} was already merged"
    assert _story_merge_events(world) == ([], [])


def test_should_start_the_staging_sync_when_the_user_merged_the_story_pr_by_hand(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-05T09:30:00Z")
    syncs = []
    world.bus.register(SyncStagingCommand, syncs.append)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert syncs == [SyncStagingCommand()]


def test_should_refuse_cf403_when_the_sha_has_no_grade(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, grade=None)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], world.head[:12] in refused.fields["message"]) == ("CF403", True)
    assert _story_merge_events(world) == ([], [])
    assert _no_merge_state(world)


def test_should_refuse_cf403_when_the_only_grade_names_another_sha(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, grade_sha="9" * 40)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF403"
    assert _story_merge_events(world) == ([], [])


@pytest.mark.parametrize("grade", ["silver", "bronze"])
def test_should_refuse_cf401_naming_the_grade_when_it_is_not_gold(tmp_path, grade):
    # Arrange
    world = _story_merge_world(tmp_path, grade=grade)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], grade in refused.fields["message"]) == ("CF401", True)
    assert _story_merge_events(world) == ([], [])
    assert _no_merge_state(world)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"state": "CLOSED"}, "story/5-6-pr-grade"),
        ({"base_branch": "main"}, "into main"),
        ({"head_branch": "story/5-8-silver"}, "story/5-8-silver"),
    ],
)
def test_should_refuse_cf101_naming_the_branch_and_the_base_when_the_pr_is_not_a_story_pr(
    tmp_path, changes, expected
):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.github.state = replace(world.github.state, **changes)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], expected in refused.fields["message"]) == ("CF101", True)
    assert _story_merge_events(world) == ([], [])


def test_should_refuse_cf101_and_merge_nothing_when_the_pr_base_is_main(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.github.state = replace(world.github.state, base_branch="main")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert (result.to_data()["code"], _story_merge_events(world)) == ("CF101", ([], []))


def test_should_refuse_cf101_when_the_pr_holds_no_spec(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, spec=None)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert _story_merge_events(world) == ([], [])


def test_should_refuse_cf402_naming_both_shas_when_the_pr_head_moved(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.github.state = replace(world.github.state, head_sha="9" * 40)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert ("9" * 12 in refused.fields["message"], world.head[:12] in refused.fields["message"]) == (
        True,
        True,
    )
    assert _story_merge_events(world) == ([], [])
    assert _no_merge_state(world)


def test_should_refuse_cf402_and_stop_at_merging_when_staging_moved_by_a_product_file(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    push_change(world.origin, "staging", "src/late.py", "LATE = True\n", tmp_path / "late")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert (result.to_data()["code"], _states(world)[-1].fields["to"]) == ("CF402", "merging")
    assert _story_merge_events(world) == ([], [])


def test_should_merge_a_story_pr_when_staging_moved_only_by_a_plan_pr(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    push_change(world.origin, "staging", PLAN_INDEX, STAGING_PLAN + "# a later Plan PR\n", tmp_path / "moved")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_events(world.github, "merge")) == 1


def test_should_refuse_cf402_naming_the_path_when_staging_moved_by_a_product_file(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    push_change(world.origin, "staging", "src/late.py", "LATE = True\n", tmp_path / "late")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert "src/late.py" in refused.fields["message"]
    assert "which is not a `done` line or a Ticket Tree file" in refused.fields["message"]
    assert _story_merge_events(world) == ([], [])


def test_should_refuse_a_plan_pr_when_staging_moved_by_another_plan_pr(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _seed_decision(world.records, sha=world.head)
    push_change(world.origin, "staging", PLAN_INDEX, STAGING_PLAN + "# another Plan PR\n", tmp_path / "moved")

    # Act
    result = world.target.execute(_request(sha=world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert "with more than `done` status lines" in refused.fields["message"]
    assert world.github.events == []


def test_should_merge_when_staging_moved_only_by_another_storys_done_line_and_a_wiki_path(tmp_path):
    # Arrange
    sprint_base = (
        "development_status:\n  5-6-pr-grade-before-any-merge: in-review\n  5-7-gold-prs: in-review\n"
    )
    world = _story_merge_world(tmp_path, seed_staging=(SPRINT, sprint_base))
    push_change(
        world.origin,
        "staging",
        SPRINT,
        "development_status:\n  5-6-pr-grade-before-any-merge: in-review\n  5-7-gold-prs: done\n",
        tmp_path / "moved",
    )
    push_change(world.origin, "staging", "docs/wiki/Home.md", "# Home\n", tmp_path / "wiki")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_events(world.github, "merge")) == 1


def test_should_refuse_cf404_when_the_spec_holds_no_status_line(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, spec="---\ntitle: '5.6'\n---\n\n## Tasks\n")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF404"
    assert _story_merge_events(world) == ([], [])
    assert run_git("rev-parse", "story/5-6-pr-grade", cwd=world.origin).strip() == world.head


def test_should_refuse_cf404_and_push_nothing_when_the_commit_also_carries_a_source_file(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.git.fetch(world.gate, TOKEN)
    world.git.worktree_add_detached(world.gate, world.gate / "approve", world.head)
    (world.gate / "approve" / "src").mkdir(parents=True, exist_ok=True)
    (world.gate / "approve" / "src/stray.py").write_text("STRAY = True\n")

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert (result.to_data()["code"], _story_merge_events(world)) == ("CF404", ([], []))
    assert run_git("rev-parse", "story/5-6-pr-grade", cwd=world.origin).strip() == world.head


@dataclass
class CrashBeforeMergeGitHub(FakeGitHub):
    """The process dies after the `done` commit is pushed and before GitHub sees the merge.

    `crash` is cleared for the replay the next loop makes, which finds the pushed head.
    """

    crash: bool = True

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        self.state = replace(self.state, head_sha=sha)
        if self.crash:
            raise KeyboardInterrupt
        self.events.append(("merge", number, sha, subject))


def test_should_merge_once_when_a_cut_request_replays_after_its_commit_was_pushed(tmp_path):
    # Arrange -- the crash pushed the `done` commit and died before the merge.
    world = _story_merge_world(tmp_path, make_github=CrashBeforeMergeGitHub)
    sha = world.head
    with pytest.raises(KeyboardInterrupt):
        world.target.execute(_merge_request(sha))
    pushed = run_git("rev-parse", "story/5-6-pr-grade", cwd=world.origin).strip()
    world.github.crash = False

    # Act
    result = world.target.execute(_merge_request(sha))

    # Assert
    [merge] = _events(world.github, "merge")
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert merge[2] == pushed
    assert run_git("rev-list", "--count", f"{sha}..story/5-6-pr-grade", cwd=world.origin).strip() == "1"
    assert run_git("rev-parse", "story/5-6-pr-grade", cwd=world.origin).strip() == pushed
    assert _states(world)[-1].fields["to"] == "merged"


def test_should_refuse_cf401_when_github_refuses_the_merge(tmp_path):
    # Arrange
    class RefusingGitHub(FakeGitHub):
        def merge_pr(self, number, sha, subject=None):
            self.state = replace(self.state, head_sha=sha)
            raise FactoryError(ErrorCode.GITHUB_REJECTED, "gh pr merge: pull request is not mergeable")

    world = _story_merge_world(tmp_path, make_github=RefusingGitHub)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _events(world.github, "merge") == []


def test_should_refuse_cf101_when_the_pr_holds_two_specs_for_the_story(tmp_path):
    # Arrange
    world = _story_merge_world(
        tmp_path, files={f"{IMPLEMENTATION_ARTIFACTS}/spec-5-6-a-second-spec.md": MERGE_SPEC_TEXT}
    )

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF101"
    assert _story_merge_events(world) == ([], [])


def test_should_answer_done_without_a_second_merge_when_a_new_request_finds_it_merged(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.target.execute(_merge_request(world.head))

    # Act
    result = world.target.execute(
        _merge_request(world.head, request_id=f"delivery-manager:request:merge:{PR}:after")
    )

    # Assert
    assert result.to_data()["outcome"] == f"PR {PR} was already merged"
    assert len(_events(world.github, "merge")) == 1


class MergedAnswerGitHub(FakeGitHub):
    """GitHub merges the PR and then reports a refused call, so only a re-read tells the truth."""

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        self.state = replace(self.state, head_sha=sha, state="MERGED", merged_at="2026-11-05T09:31:00Z")
        raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "gh pr merge timed out")


def test_should_answer_done_when_a_refused_merge_turns_out_to_have_landed(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, make_github=MergedAnswerGitHub)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert _states(world)[-1].fields["to"] == "merged"


class MovedHeadGitHub(FakeGitHub):
    """GitHub refuses the merge because someone pushed to the PR after the `done` commit."""

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        self.state = replace(self.state, head_sha="9" * 40)
        raise FactoryError(ErrorCode.GITHUB_REJECTED, "gh pr merge: Head branch was modified")


def test_should_refuse_cf402_when_a_refused_merge_finds_the_head_moved(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, make_github=MovedHeadGitHub)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF402"
    assert _states(world)[-1].fields["to"] == "merging"


def _seed_merging(world, sha, *, story_id=GRADE_STORY, lab_id="lab-1", review_cycle=0):
    """A run a crash left at `merging`, after the grade and before the merge."""
    fields = {
        "story_id": story_id,
        "from": "grading",
        "to": "merging",
        "lab_id": lab_id,
        "sha": sha,
        "pr": PR,
        "lab_loop": 0,
        "review_cycle": review_cycle,
    }
    world.records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create("runner", "run.state-changed", f"runner:merge-state:{PR}:{sha[:12]}", fields, NOW),
    )


def test_should_write_merged_and_remove_the_worktree_when_a_crashed_merge_replays(tmp_path):
    # Arrange -- the crash landed the merge but never wrote `merged` or removed the worktree.
    world = _story_merge_world(tmp_path)
    _seed_merging(world, world.head)
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-05T09:30:00Z")
    world.git.fetch(world.home.work, TOKEN)
    worktree = world.home.work / "lab-1" / "story-5-6"
    world.git.worktree_add(world.home.work, worktree, "story/5-6-pr-grade", None)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["outcome"] == f"PR {PR} was already merged"
    assert _states(world)[-1].fields["to"] == "merged"
    assert worktree.exists() is False
    assert len(_records_of(world.records, "request.done")) == 1


def test_should_refuse_cf402_when_a_merging_run_finds_a_head_past_the_graded_sha(tmp_path):
    # Arrange -- a routine refusal left `merging`, then someone pushed to the PR.
    world = _story_merge_world(tmp_path)
    _seed_merging(world, world.head)
    world.github.state = replace(world.github.state, head_sha="9" * 40)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF402"
    assert _events(world.github, "merge") == []
    assert _states(world)[-1].fields["to"] == "merging"


class RetargetGitHub(FakeGitHub):
    """The PR targets `staging` on the first read and `main` on every later one."""

    retargeted: bool = False

    def read_pr(self, number: int) -> PullRequestState:
        self.reads += 1
        if self.reads > 1:
            self.state = replace(self.state, base_branch="main")
        return self.state


def test_should_refuse_cf101_when_the_pr_is_retargeted_to_main_before_the_merge(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, make_github=RetargetGitHub)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], "main" in refused.fields["message"]) == ("CF101", True)
    assert _events(world.github, "merge") == []


BOARD = "board.json"


def _seed_board(world, *, story_id=GRADE_STORY, column="Merged"):
    world.snapshots.documents[BOARD] = {
        "owner": "octocat",
        "project_number": 4,
        "project_id": "PVT_board",
        "status_field_id": "PVTF_status",
        "status_options": {column: "opt-merged", "In review": "opt-review"},
        "items": [{"story_id": story_id, "item_id": "PVTI_item"}],
    }


def test_should_write_the_merged_column_once_when_the_merge_lands(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    _seed_board(world)

    # Act
    world.target.execute(_merge_request(world.head))
    world.target.execute(_merge_request(world.head, request_id=f"delivery-manager:request:merge:{PR}:again"))

    # Assert
    assert _events(world.github, "board_set_single_select") == [
        ("board_set_single_select", "PVTI_item", "PVT_board", "PVTF_status", "opt-merged")
    ]


def test_should_keep_a_worktree_that_holds_only_ignored_files_when_the_merge_lands(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.git.fetch(world.home.work, TOKEN)
    worktree = world.home.work / "lab-1" / "story-5-6"
    world.git.worktree_add(world.home.work, worktree, "story/5-6-pr-grade", None)
    world.git.exclude(world.home.work, "ignored.tmp")
    (worktree / "ignored.tmp").write_text("IGNORED = True\n")

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert (worktree / "ignored.tmp").exists() is True


def test_should_keep_a_worktree_that_a_live_dev_session_holds_when_the_merge_lands(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    world.git.fetch(world.home.work, TOKEN)
    worktree = world.home.work / "lab-1" / "story-5-6"
    world.git.worktree_add(world.home.work, worktree, "story/5-6-pr-grade", None)
    session = make_session(
        "lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", 48211, story_id=GRADE_STORY
    )
    world.registry.save(session)
    world.locks.held.add(session.session_id)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert worktree.exists() is True


def test_should_flip_the_epic_line_when_another_story_of_it_merged_first(tmp_path):
    # Arrange -- two Stories of one Epic, and the sibling's `done` line lands on `staging` first.
    sprint_base = (
        "development_status:\n"
        "  epic-5: in-progress\n"
        "  5-6-pr-grade-before-any-merge: in-review\n"
        "  5-7-gold-prs: in-review\n"
    )
    world = _story_merge_world(tmp_path, seed_staging=(SPRINT, sprint_base))
    push_change(
        world.origin,
        "staging",
        SPRINT,
        "development_status:\n"
        "  epic-5: in-progress\n"
        "  5-6-pr-grade-before-any-merge: in-review\n"
        "  5-7-gold-prs: done\n",
        tmp_path / "sibling",
    )

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    new_head = _events(world.github, "merge")[0][2]
    sprint = run_git("show", f"{new_head}:{SPRINT}", cwd=world.origin)
    assert ("  5-7-gold-prs: done" in sprint, "  epic-5: done" in sprint) == (True, True)


def test_should_hand_the_story_back_to_the_lab_when_github_refuses_the_merge(tmp_path):
    # Arrange
    class RefusingGitHub(FakeGitHub):
        def merge_pr(self, number, sha, subject=None):
            self.state = replace(self.state, head_sha=sha)
            raise FactoryError(ErrorCode.GITHUB_REJECTED, "gh pr merge: HTTP 405")

    world = _story_merge_world(tmp_path, make_github=RefusingGitHub)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    last = _states(world)[-1]
    assert (result.to_data()["code"], "back with the Lab" in refused.fields["message"]) == ("CF401", True)
    assert (last.fields["from"], last.fields["to"], last.fields["review_cycle"]) == ("merging", "claimed", 0)


def test_should_refuse_cf404_when_the_sprint_file_has_no_line_for_the_story(tmp_path):
    # Arrange
    world = _story_merge_world(
        tmp_path, seed_staging=(SPRINT, "development_status:\n  epic-5: in-progress\n  5-9-other: done\n")
    )

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF404"
    assert _story_merge_events(world) == ([], [])


def test_should_post_one_comment_with_the_code_when_the_grade_is_silver(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    [(number, body, in_reply_to)] = world.github.posted
    assert (number, in_reply_to) == (PR, None)
    assert body.splitlines()[0] == "**[runner · Delivery Manager]**"
    assert "May the Factory merge pull request #51?" in body
    assert machine_words(body) == []
    assert "1. `src/payments/refund.py`: you asked to see every change" in body
    assert "+REFUND = True" in body
    assert "<!-- factory-agent=runner; question=true;" in body
    assert f"key=comment:pr-{PR}:" in body
    assert _grades(world)[-1].fields["grade"] == "silver"
    assert _states(world)[-1].fields["to"] == "grading"


def test_should_post_no_ask_when_the_grade_is_gold(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)

    # Act
    world.target.execute(_grade_request(world.head))

    # Assert
    assert (world.github.posted, _grades(world)[-1].fields["grade"]) == ([], "gold")


def test_should_post_no_second_ask_when_a_crash_left_the_comment_and_no_grade_record(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    key = outside_action_key("comment", f"pr-{PR}", f"runner:grade-escalation:{PR}:{head[:12]}")
    world.github.write(PR, f"May the Factory merge it?\n\n{question_marker('runner', (key,))}")

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    assert world.github.posted == []
    assert len(_grades(world)) == 1


def test_should_post_no_second_comment_when_the_grade_runs_again_at_the_same_sha(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.target.execute(_grade_request(head))

    # Act
    world.target.execute(_grade_request(head, request_id=f"delivery-manager:request:grade:{PR}:again"))

    # Assert
    assert len(world.github.posted) == 1


def _silver_merge_world(tmp_path, **graded):
    """A Silver grade of the Story PR, its run at `parked`, and no Decision Record yet."""
    world = _story_merge_world(tmp_path, grade="silver", state="parked", **graded)
    return world


def test_should_merge_from_parked_and_name_silver_when_the_decision_approves_it(tmp_path):
    # Arrange
    world = _silver_merge_world(tmp_path)
    sha = world.head
    _seed_decision(world.records, subject="silver-pr", sha=sha)

    # Act
    result = world.target.execute(_merge_request(sha))

    # Assert
    [check], merges = _story_merge_events(world)
    assert result.to_data()["outcome"] == f"PR {PR} squash-merged to staging at {sha[:12]}"
    assert (check[1], check[4], len(merges)) == ("factory/graded", "silver", 1)
    assert "graded silver" in check[5]
    assert [record.fields["to"] for record in _states(world)] == ["parked", "merging", "merged"]


def test_should_refuse_cf401_naming_the_silver_record_when_no_decision_approves_it(tmp_path):
    # Arrange
    world = _silver_merge_world(tmp_path)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    message = refused.fields["message"]
    assert (result.to_data()["code"], "silver-pr" in message) == ("CF401", True)
    assert f"PR {PR}" in message and world.head[:12] in message
    assert _story_merge_events(world) == ([], [])
    assert [record.fields["to"] for record in _states(world)] == ["parked"]


def test_should_refuse_cf401_when_the_users_answer_on_the_silver_pr_is_a_no(tmp_path):
    # Arrange
    world = _silver_merge_world(tmp_path)
    _seed_decision(world.records, subject="silver-pr", sha=world.head, approves=False)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _story_merge_events(world) == ([], [])


def test_should_merge_gold_when_a_stray_approval_names_it(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    _seed_decision(world.records, subject="silver-pr", sha=world.head)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert len(_events(world.github, "merge")) == 1


def test_should_merge_silver_without_a_decision_when_the_factory_approves_silver(tmp_path):
    # Arrange
    world = _silver_merge_world(tmp_path, config=FakeConfig(silver_approver="factory"))

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert len(_events(world.github, "merge")) == 1


@pytest.mark.parametrize(("approves", "merges"), [(None, 0), (False, 0), (True, 1)])
def test_should_merge_gold_only_after_the_users_yes_when_the_user_approves_gold(tmp_path, approves, merges):
    # Arrange
    world = _story_merge_world(tmp_path, config=FakeConfig(gold_approver="user"))
    if approves is not None:
        _seed_decision(world.records, subject="silver-pr", sha=world.head, approves=approves)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert len(_events(world.github, "merge")) == merges
    assert result.to_data().get("code") == (None if merges else "CF401")


def test_should_finish_a_started_merge_when_the_user_took_the_approval_back(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, state="merging", config=FakeConfig(gold_approver="user"))

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert len(_events(world.github, "merge")) == 1


def test_should_refuse_the_merge_when_the_user_said_no_and_the_factory_approves_silver(tmp_path):
    # Arrange
    world = _silver_merge_world(tmp_path, config=FakeConfig(silver_approver="factory"))
    _seed_decision(world.records, subject="silver-pr", sha=world.head, approves=False)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _story_merge_events(world) == ([], [])


def test_should_merge_on_the_same_request_when_the_user_approved_after_the_refusal(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, config=FakeConfig(gold_approver="user"))
    refused = world.target.execute(_merge_request(world.head))
    _seed_decision(world.records, subject="silver-pr", sha=world.head)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert refused.to_data()["code"] == "CF401"
    assert "code" not in result.to_data()
    assert len(_events(world.github, "merge")) == 1


@pytest.mark.parametrize("approver", ["factory", "user"])
def test_should_never_merge_bronze_whoever_approves(tmp_path, approver):
    # Arrange
    config = FakeConfig(gold_approver=approver, silver_approver=approver, bronze_approver=approver)
    world = _story_merge_world(tmp_path, config=config, grade="bronze")
    _seed_decision(world.records, subject="silver-pr", sha=world.head)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["code"] == "CF401"
    assert _story_merge_events(world) == ([], [])


def test_should_merge_the_parked_silver_pr_when_five_review_cycles_were_spent(tmp_path):
    # Arrange
    world = _silver_merge_world(tmp_path, review_cycle=5)
    _seed_decision(world.records, subject="silver-pr", sha=world.head)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert len(_events(world.github, "merge")) == 1


RETRO_DOC = ".ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
RETRO_UNIT = WorkUnit("epic-6", "project", ".ai-aftifacts/planning-artifacts/epics.md", "The Epic.")
RETRO_STORY = GRADE_STORY


@dataclass
class RetroPlan:
    """The plan the retrospective read needs: one unit, its Stories, or the read that refused."""

    units: tuple = ()
    stories: tuple = ()
    error: Exception | None = None

    def index(self):
        if self.error is not None:
            raise self.error
        return list(self.units), list(self.stories)


def _retro_story(story_id: str, order: int) -> Story:
    return Story(
        id=story_id,
        unit=RETRO_UNIT.id,
        title=f"Story {story_id}",
        kind="feature",
        depends_on=(),
        touches=(),
        blueprint_refs=(),
        order=order,
        spec_file=None,
    )


class BrokenDmInbox:
    """The record store whose retrospective notice never lands, as a full disk leaves it."""

    def __init__(self, inner) -> None:
        self.inner = inner

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def append(self, path, record):
        if path == "agents/delivery-manager/inbox.jsonl" and record.request_id.startswith("runner:retro:"):
            raise OSError("the disk is full")
        return self.inner.append(path, record)


def _retro_notice(world, plan=None) -> None:
    """Register the real notice chain over the world's records, so a merge edge writes its item."""
    from celestia.modules.delivery.commands.handlers.announce_retro_handler import AnnounceRetroHandler
    from celestia.modules.delivery.usecases.announce_retro_usecase import AnnounceRetroUseCase

    announce = AnnounceRetroUseCase(
        world.records, plan or RetroPlan(), world.gate, world.git, world.bus, lambda: NOW
    )
    # `_world` registers a no-op for the merge edge; this test replaces it with the real chain.
    world.bus._handlers[AnnounceRetroCommand] = AnnounceRetroHandler(announce).execute


def _dm_notices(world):
    return [
        record
        for record in world.records.records("agents/delivery-manager/inbox.jsonl")
        if record.fields.get("item") == "notice"
    ]


def _retro_world(tmp_path, *, files=None):
    """A Retro PR from `staging` that carries only retrospective outputs."""
    return _world(
        tmp_path,
        head_branch="retro/epic-6",
        seed_staging=[(PLAN_INDEX, STAGING_PLAN), (SPRINT, "epic-6: review\n")],
        head_files=files or [(RETRO_DOC, "# Epic 6 Context: the retrospective\n")],
    )


def _retro_request(sha, **changes) -> ExecuteRequestRequest:
    params = {
        "request_id": f"delivery-manager:request:merge:{PR}:{sha[:12]}:retro",
        "action": "merge",
        "pr": PR,
        "sha": sha,
        "work_unit": RETRO_UNIT.id,
    }
    params.update(changes)
    return ExecuteRequestRequest.from_params(params, DM)


def test_should_write_one_dm_notice_when_the_last_story_merge_lands(tmp_path):
    # Arrange
    plan = RetroPlan(units=(RETRO_UNIT,), stories=(_retro_story(RETRO_STORY, 1),))
    world = _story_merge_world(tmp_path)
    _retro_notice(world, plan)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    [item] = _dm_notices(world)
    assert item.fields["to"] == "delivery-manager"


def test_should_write_no_second_notice_when_the_merge_is_replayed(tmp_path):
    # Arrange
    plan = RetroPlan(units=(RETRO_UNIT,), stories=(_retro_story(RETRO_STORY, 1),))
    world = _story_merge_world(tmp_path, state="merging")
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T08:59:00Z")
    _retro_notice(world, plan)
    world.target.execute(_merge_request(world.head, request_id="replay:first"))

    # Act
    world.target.execute(_merge_request(world.head, request_id="replay:second"))

    # Assert
    assert len(_dm_notices(world)) == 1


def test_should_write_the_notice_when_a_merged_run_is_replayed(tmp_path):
    # Arrange
    plan = RetroPlan(units=(RETRO_UNIT,), stories=(_retro_story(RETRO_STORY, 1),))
    world = _story_merge_world(tmp_path, state="merged")
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T08:59:00Z")
    _retro_notice(world, plan)

    # Act
    world.target.execute(_merge_request(world.head, request_id="merged:first"))
    world.target.execute(_merge_request(world.head, request_id="merged:second"))

    # Assert
    [item] = _dm_notices(world)
    assert item.fields["summary"].startswith("The last Story of epic-6 is merged")


def test_should_refuse_cf101_when_a_merged_pr_belongs_to_another_story(tmp_path):
    # Arrange
    plan = RetroPlan(units=(RETRO_UNIT,), stories=(_retro_story(RETRO_STORY, 1),))
    world = _story_merge_world(tmp_path, state="merged")
    world.github.state = replace(
        world.github.state,
        state="MERGED",
        merged_at="2026-11-02T08:59:00Z",
        head_branch="story/5-7-another-story",
    )
    _retro_notice(world, plan)

    # Act
    result = world.target.execute(_merge_request(world.head))

    # Assert
    assert (result.to_data()["code"], _dm_notices(world)) == ("CF101", [])


JOIN_PLAN = (
    "version: 1\n"
    "work_units:\n"
    "  - id: epic-5\n"
    "    flow: project\n"
    "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
    "    reason: The unit that ends.\n"
    "stories:\n"
    "  - id: '5-6'\n"
    "    unit: epic-5\n"
    "    title: The last Story\n"
    "    kind: feature\n"
    "    depends_on: []\n"
    "    touches:\n"
    "      - src/**\n"
    "    blueprint_refs:\n"
    "      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md\n"
    "        anchor: story-5-6\n"
    "        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e\n"
)


def test_should_write_the_retro_notice_when_the_real_plan_reads_the_gate_tree(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    plan_file = world.gate / PLAN_INDEX
    plan_file.parent.mkdir(parents=True, exist_ok=True)
    plan_file.write_text(JOIN_PLAN, encoding="utf-8")
    plan = YamlPlanRepository(world.gate, PyYamlParser(), JsonschemaValidator())
    _retro_notice(world, plan)

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    [item] = _dm_notices(world)
    assert item.fields["summary"] == (
        "The last Story of epic-5 is merged; run `bmad-retrospective -H 5`, with no previous retrospective."
    )


def test_should_log_and_leave_the_merge_done_when_the_retro_notice_cannot_be_written(tmp_path, caplog):
    # Arrange
    plan = RetroPlan(units=(RETRO_UNIT,), stories=(_retro_story(RETRO_STORY, 1),))
    world = _story_merge_world(tmp_path, records_wrapper=BrokenDmInbox)
    _retro_notice(world, plan)

    # Act
    with caplog.at_level(logging.WARNING):
        result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert "the disk is full" in caplog.text


def test_should_merge_on_the_verdict_when_the_retro_pr_is_open_at_the_head(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    [check], [merge] = _story_merge_events(world)
    assert result.to_data()["outcome"] == (
        f"PR {PR} squash-merged to staging with the epic-6 retrospective reviewed by the Review Lead"
    )
    assert (check[4], check[5]) == (
        "epic-6 retrospective",
        f"Review Lead approved {world.head[:12]}; every path is a Retro output",
    )
    assert merge[2] == world.head
    assert run_git("rev-list", "--count", f"{world.head}..retro/epic-6", cwd=world.origin).strip() == "0"


def test_should_refuse_cf304_when_the_retro_pr_has_no_approve_verdict(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert (result.to_data()["code"], _events(world.github, "merge")) == ("CF304", [])


def test_should_refuse_cf304_when_the_retro_pr_verdict_sends_it_back(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head, verdict="send-back")

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert (result.to_data()["code"], _events(world.github, "merge")) == ("CF304", [])


def test_should_refuse_cf412_naming_the_path_when_the_retro_pr_changes_a_non_retro_file(tmp_path):
    # Arrange
    world = _retro_world(
        tmp_path,
        files=[(RETRO_DOC, "# The retrospective\n"), ("src/app.py", "APP = True\n")],
    )
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert (result.to_data()["code"], "src/app.py" in refused.fields["message"]) == ("CF412", True)


@pytest.mark.parametrize(
    ("state", "base"),
    [("CLOSED", "staging"), ("OPEN", "main")],
)
def test_should_refuse_cf101_when_the_retro_pr_is_closed_or_names_another_base(tmp_path, state, base):
    # Arrange
    world = _retro_world(tmp_path)
    world.github.state = replace(world.github.state, state=state, base_branch=base)
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert (result.to_data()["code"], _events(world.github, "merge")) == ("CF101", [])


def test_should_refuse_when_a_retro_pr_changes_only_sprint_status(tmp_path):
    # Arrange
    world = _retro_world(tmp_path, files=[(SPRINT, "epic-6: retrospective\n")])
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF412"
    assert "retrospective document" in refused.fields["message"]
    assert _events(world.github, "merge") == []


def test_should_accept_when_a_retro_pr_changes_a_retro_document_and_sprint_status(tmp_path):
    # Arrange
    world = _retro_world(
        tmp_path,
        files=[(RETRO_DOC, "# The retrospective\n"), (SPRINT, "epic-6: retrospective\n")],
    )
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert result.to_data()["outcome"] == (
        f"PR {PR} squash-merged to staging with the epic-6 retrospective reviewed by the Review Lead"
    )
    assert len(_events(world.github, "merge")) == 1


def test_should_answer_cf402_before_cf304_when_the_retro_pr_is_stale_and_unapproved(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    push_change(world.origin, "staging", PLAN_INDEX, APPROVED_PLAN, tmp_path / "later", start="staging")

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert (result.to_data()["code"], _events(world.github, "merge")) == ("CF402", [])


def test_should_refuse_cf101_when_a_merge_names_neither_a_story_nor_a_retro_branch(tmp_path):
    # Arrange
    world = _world(tmp_path, head_branch="feature/not-a-pr", head_files=[(PLAN_INDEX, PLAN_TEXT)])

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert (result.to_data()["code"], _events(world.github, "merge")) == ("CF101", [])


def test_should_answer_cf402_with_the_rerun_remedy_when_the_retro_pr_conflicts(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)
    world.github.error = FactoryError(ErrorCode.GITHUB_REJECTED, "the branch has a merge conflict")

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert "re-run `bmad-retrospective` on the new `staging`" in refused.fields["message"]


def test_should_answer_done_without_a_second_merge_when_the_retro_pr_is_already_merged(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T08:59:00Z")

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert (result.to_data()["outcome"], _events(world.github, "merge")) == (
        f"PR {PR} was already merged",
        [],
    )


def test_should_refuse_cf402_naming_the_rerun_when_staging_moved_since_the_retro_branch_point(
    tmp_path,
):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)
    push_change(world.origin, "staging", PLAN_INDEX, APPROVED_PLAN, tmp_path / "later", start="staging")

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF402"
    assert "re-run `bmad-retrospective` on the new `staging`" in refused.fields["message"]


def _epic_restarts(world):
    return [command for command in world.commands if isinstance(command, EpicRestartCommand)]


def _wiki_publishes(world):
    return [command for command in world.commands if isinstance(command, PublishWikiCommand)]


def test_should_send_no_wiki_publish_when_the_retro_pr_merges(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged to staging")
    assert _wiki_publishes(world) == []


def test_should_send_no_wiki_publish_when_a_merged_retro_pr_is_replayed(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T08:59:00Z")

    # Act
    world.target.execute(_retro_request(world.head))

    # Assert
    assert _wiki_publishes(world) == []


def test_should_send_the_epic_restart_when_the_retro_pr_merges(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)

    # Act
    world.target.execute(_retro_request(world.head))

    # Assert
    assert _epic_restarts(world) == [EpicRestartCommand(RETRO_UNIT.id)]


def test_should_send_the_epic_restart_when_a_merged_retro_pr_is_replayed(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T08:59:00Z")

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert result.to_data()["outcome"] == f"PR {PR} was already merged"
    assert _epic_restarts(world) == [EpicRestartCommand(RETRO_UNIT.id)]


def test_should_send_no_epic_restart_when_the_retro_merge_is_refused(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)

    # Act
    result = world.target.execute(_retro_request(world.head))

    # Assert
    assert (result.to_data()["code"], _epic_restarts(world)) == ("CF304", [])


def test_should_derive_the_unit_from_the_retro_branch_when_the_request_names_none(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head, work_unit=None))

    # Assert
    assert _epic_restarts(world) == [EpicRestartCommand(RETRO_UNIT.id)]
    assert result.to_data()["outcome"] == (
        f"PR {PR} squash-merged to staging with the {RETRO_UNIT.id} retrospective reviewed by the Review Lead"
    )


def test_should_land_the_done_when_the_restart_raises_an_unexpected_error(tmp_path, caplog):
    # Arrange
    world = _retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)

    def refused(command):
        raise KeyError("relaunch")

    world.bus._handlers[EpicRestartCommand] = refused

    # Act
    with caplog.at_level(logging.WARNING):
        result = world.target.execute(_retro_request(world.head))

    # Assert
    assert result.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
    assert len(_records_of(world.records, "request.done")) == 1
    assert "was refused" in caplog.text


def test_should_write_a_reading_for_grading_merging_and_merged_when_the_runner_moves_the_state(tmp_path):
    # Arrange
    world = _world(tmp_path)
    _story_head(world, tmp_path)
    world.head = _push(world, tmp_path, MERGE_SPEC, MERGE_SPEC_TEXT, "spec")
    _seed_reviewing(world.records, world.head)
    _seed_holdout(world.records, world.head)
    _seed_verdict(world.snapshots, world.head)
    world.github.checks = GREEN_CHECKS
    asked = []
    world.bus.register(RecordRunCostCommand, asked.append)
    sha = world.head

    # Act
    world.target.execute(_grade_request(sha))
    world.target.execute(_merge_request(sha))

    # Assert
    assert [(command.story_id, command.state) for command in asked] == [
        (GRADE_STORY, "grading"),
        (GRADE_STORY, "merging"),
        (GRADE_STORY, "merged"),
    ]
    assert [command.request_id for command in asked] == [
        f"runner:grade-state:{PR}:{sha[:12]}",
        f"runner:merge-state:{PR}:{sha[:12]}",
        f"runner:merged-state:{PR}:{sha[:12]}",
    ]


def test_should_write_one_cost_summary_when_the_story_merges(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    summarized = []
    world.bus.register(SummarizeStoryCostCommand, summarized.append)
    sha = world.head

    # Act
    world.target.execute(_merge_request(sha))

    # Assert
    assert summarized == [SummarizeStoryCostCommand(GRADE_STORY)]


def test_should_refresh_the_plan_tree_when_the_story_merges(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path)
    states = []
    world.bus.register(SyncStagingCommand, lambda command: states.append(_states(world)[-1].fields["to"]))

    # Act
    world.target.execute(_merge_request(world.head))

    # Assert
    assert states == ["merged"]


def test_should_answer_done_when_the_refresh_after_a_story_merge_breaks(tmp_path, caplog):
    # Arrange
    world = _story_merge_world(tmp_path)

    def broken(command):
        raise ValueError("the sync broke")

    world.bus.register(SyncStagingCommand, broken)

    # Act
    with caplog.at_level(logging.WARNING):
        result = world.target.execute(_merge_request(world.head))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert _states(world)[-1].fields["to"] == "merged"
    assert "the sync broke" in caplog.text


class RefusingGitHub(FakeGitHub):
    """The stand-in `gh` whose merge answers an error, so the Story goes back to its Lab."""

    def merge_pr(self, number, sha, subject=None):
        self.state = replace(self.state, head_sha=sha)
        raise FactoryError(ErrorCode.GITHUB_REJECTED, "gh pr merge: HTTP 405")


def test_should_write_a_reading_when_the_story_hands_back_to_the_lab(tmp_path):
    # Arrange
    world = _story_merge_world(tmp_path, make_github=RefusingGitHub)
    asked = []
    world.bus.register(RecordRunCostCommand, asked.append)
    sha = world.head

    # Act
    world.target.execute(_merge_request(sha))

    # Assert
    assert [(command.state, command.request_id) for command in asked] == [
        ("merging", f"runner:merge-state:{PR}:{sha[:12]}"),
        ("claimed", f"runner:merge-claim:{PR}:{sha[:12]}"),
    ]


def test_should_retake_the_grading_reading_when_the_replay_finds_it_missing(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    asked = []
    world.bus.register(RecordRunCostCommand, asked.append)
    world.target.execute(_grade_request(world.head))

    # Act
    world.target.execute(_grade_request(world.head, request_id="delivery-manager:request:grade:again"))

    # Assert
    assert [command.state for command in asked] == ["grading", "grading"]


def test_should_leave_a_grading_reading_alone_when_the_replay_finds_it(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    asked = []
    world.bus.register(RecordRunCostCommand, asked.append)
    world.target.execute(_grade_request(world.head))
    sha = world.head
    world.records.append(
        record_source("cost", story_id=GRADE_STORY),
        Record.create(
            "runner",
            "cost.reading",
            f"runner:cost:runner:grade-state:{PR}:{sha[:12]}",
            {
                "story_id": GRADE_STORY,
                "state": "grading",
                "readings": [
                    {
                        "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
                        "agent_id": "lab-1-dev",
                        "cost_usd": 1.0,
                    }
                ],
            },
            NOW,
        ),
    )

    # Act
    world.target.execute(_grade_request(sha, request_id="delivery-manager:request:grade:again"))

    # Assert
    assert [command.state for command in asked] == ["grading"]


QUICK_RETRO = ".ai-aftifacts/specs/spec-reset/RETROSPECTIVE.md"


def _quick_retro_world(tmp_path):
    """A quick unit's Retro PR: the head adds only `RETROSPECTIVE.md` and has no sprint-status line."""
    return _world(
        tmp_path,
        seed_staging=[(PLAN_INDEX, STAGING_PLAN)],
        head_branch="retro/spec-reset",
        head_files=[(QUICK_RETRO, "# The reset retrospective\n")],
    )


def test_should_merge_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document(tmp_path):
    # Arrange
    world = _quick_retro_world(tmp_path)
    _seed_plan_verdict(world, world.head)

    # Act
    result = world.target.execute(_retro_request(world.head, work_unit="spec-reset"))

    # Assert
    assert result.to_data()["outcome"] == (
        f"PR {PR} squash-merged to staging with the spec-reset retrospective reviewed by the Review Lead"
    )
    assert len(_events(world.github, "merge")) == 1


def test_should_say_the_head_drops_sprint_status_when_a_retro_pr_deletes_it(tmp_path):
    # Arrange
    world = _retro_world(tmp_path)
    scratch = tmp_path / "delete-sprint"
    run_git("clone", "--quiet", str(world.origin), str(scratch))
    run_git("checkout", "--quiet", "retro/epic-6", cwd=scratch)
    run_git("rm", SPRINT, cwd=scratch)
    run_git("commit", "--quiet", "-m", "drop the sprint status line", cwd=scratch)
    run_git("push", "--quiet", "origin", "retro/epic-6", cwd=scratch)
    head = run_git("rev-parse", "HEAD", cwd=scratch).strip()
    world.github.state = replace(world.github.state, head_sha=head)
    _seed_plan_verdict(world, head)

    # Act
    result = world.target.execute(_retro_request(head))

    # Assert
    refused = _records_of(world.records, "request.refused")[0]
    assert result.to_data()["code"] == "CF412"
    assert f"its head drops `{SPRINT}`" in refused.fields["message"]


def _sync_request(request_id="delivery-manager:sync:1"):
    return ExecuteRequestRequest.from_params({"request_id": request_id, "action": "sync-staging"}, DM)


def test_should_run_the_sync_again_when_the_delivery_manager_requests_sync_staging(tmp_path):
    # Arrange
    world = _world(tmp_path)
    calls = []
    world.bus.register(SyncStagingCommand, calls.append)

    # Act
    first = world.target.execute(_sync_request())
    retried = world.target.execute(_sync_request())
    again = world.target.execute(_sync_request("delivery-manager:sync:2"))

    # Assert
    assert len(calls) == 2
    done = _records_of(world.records, "request.done")
    assert [record.fields["action"] for record in done] == ["sync-staging", "sync-staging"]
    assert first.to_data()["outcome"].startswith("main at ")
    assert retried.to_data()["outcome"] == first.to_data()["outcome"]
    assert again.to_data()["outcome"].startswith("main at ")


def test_should_name_main_and_staging_heads_when_sync_staging_answers(tmp_path):
    # Arrange: J5 read a staging head the answer never named.
    world = _world(tmp_path)
    world.bus.register(SyncStagingCommand, lambda command: None)
    main = run_git("rev-parse", "main", cwd=world.origin).strip()
    staging = run_git("rev-parse", "staging", cwd=world.origin).strip()

    # Act
    outcome = world.target.execute(_sync_request()).to_data()["outcome"]

    # Assert
    assert outcome == f"main at {main[:12]}, staging at {staging[:12]}"


def test_should_grade_bronze_when_a_setup_pr_carries_sprint_status(tmp_path):
    # Arrange
    world = _gold_world(tmp_path)
    head = _story_head(
        world,
        tmp_path,
        path=SPRINT,
        text="development_status: {}\n",
        name="setup-sprint",
        branch="setup/ci-workflow",
    )
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "bronze"
    assert "protected-paths" in grade.fields["failed_checks"]


def test_should_grade_a_setup_pr_against_main_when_main_is_ahead_of_staging(tmp_path):
    # Arrange
    world = _world(tmp_path)
    push_change(world.origin, "main", SPRINT, "development_status: {}\n", tmp_path / "main-sprint")
    head = _story_head(world, tmp_path, start="main")
    world.github.state = replace(world.github.state, base_branch="main", head_branch="setup/ci-workflow")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "gold"
    assert grade.fields["failed_checks"] == []


def test_should_ask_nothing_on_a_gold_setup_pr_when_the_user_approves_gold(tmp_path):
    # Arrange
    world = _world(tmp_path, config=FakeConfig(gold_approver="user"))
    head = _story_head(world, tmp_path, start="main")
    world.github.state = replace(world.github.state, base_branch="main", head_branch="setup/ci-workflow")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    assert (_grades(world)[-1].fields["grade"], world.github.posted) == ("gold", [])


def test_should_grade_a_setup_pr_against_the_configured_branch_when_main_branch_is_set(tmp_path):
    # Arrange
    world = _world(tmp_path, main_branch=MainBranch("idea/x"))
    push_change(world.origin, "idea/x", SPRINT, "development_status: {}\n", tmp_path / "idea-sprint")
    head = _story_head(world, tmp_path, start="idea/x")
    world.github.state = replace(world.github.state, base_branch="idea/x", head_branch="setup/ci-workflow")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.checks = GREEN_CHECKS

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    grade = _grades(world)[-1]
    assert grade.fields["grade"] == "gold"
    assert grade.fields["failed_checks"] == []


def _seed_setup_branch(world, branch="setup/stack"):
    world.snapshots.documents["worktrees.json"] = {
        "worktrees": [
            {
                "path": "/home/work/lab-1/story-5-6",
                "kind": "setup",
                "story_id": GRADE_STORY,
                "branch": branch,
                "head": "0" * 40,
                "dirty": False,
            }
        ]
    }


def _seed_state(records, state, sha, story_id=GRADE_STORY):
    records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create(
            "review-lead",
            "run.state-changed",
            f"seed:{story_id}:{state}",
            {
                "story_id": story_id,
                "from": "building",
                "to": state,
                "lab_id": "lab-1",
                "sha": sha,
                "pr": PR,
                "lab_loop": 0,
                "review_cycle": 0,
            },
            NOW,
        ),
    )


def test_should_answer_done_when_a_merged_setup_pr_comes_from_the_recorded_setup_branch(tmp_path):
    # Arrange
    world = _world(tmp_path)
    head = _story_head(world, tmp_path, branch="setup/stack")
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T09:00:00Z")
    _seed_setup_branch(world)
    _seed_state(world.records, "validating", head)
    worktree = world.home.work / "lab-1" / f"story-{GRADE_STORY}"
    worktree.mkdir(parents=True)

    # Act
    result = world.target.execute(_merge_request(head))

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert [record.fields["to"] for record in _states(world)[1:]] == ["merged"]
    assert worktree.exists() is True


def test_should_refuse_cf101_when_an_open_setup_pr_is_asked_to_merge(tmp_path):
    # Arrange
    world = _world(tmp_path)
    head = _story_head(world, tmp_path, branch="setup/stack")
    _seed_setup_branch(world)
    _seed_state(world.records, "validating", head)

    # Act
    result = world.target.execute(_merge_request(head))

    # Assert
    assert result.to_data()["code"] == "CF101"
    refused = _records_of(world.records, "request.refused")[0]
    assert "setup branch" in refused.fields["message"]
    assert "only the User merges to `main`" in refused.fields["message"]


def test_should_name_the_closed_setup_pr_when_it_is_asked_to_merge(tmp_path):
    # Arrange
    world = _world(tmp_path)
    head = _story_head(world, tmp_path, branch="setup/stack")
    world.github.state = replace(world.github.state, state="CLOSED")
    _seed_setup_branch(world)
    _seed_state(world.records, "validating", head)

    # Act
    result = world.target.execute(_merge_request(head))

    # Assert
    assert result.to_data()["code"] == "CF101"
    refused = _records_of(world.records, "request.refused")[0]
    assert "closed" in refused.fields["message"]
    assert "only the User merges to `main`" not in refused.fields["message"]


def test_should_refuse_cf101_when_a_setup_branch_is_not_the_story_s_recorded_branch(tmp_path):
    # Arrange
    world = _world(tmp_path)
    head = _story_head(world, tmp_path, branch="setup/other")
    world.github.state = replace(world.github.state, state="MERGED", merged_at="2026-11-02T09:00:00Z")
    _seed_setup_branch(world, branch="setup/stack")
    _seed_state(world.records, "validating", head)

    # Act
    result = world.target.execute(_merge_request(head))

    # Assert
    assert result.to_data()["code"] == "CF101"


SETUP_REQUEST_PLAN = f"""\
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
stories:
  - id: 4-2
    unit: epic-4
    title: Set the stack commands
    kind: setup
    depends_on: []
    touches: ["config/**"]
    blueprint_refs:
      - doc: {BLUEPRINT}
        anchor: fr-1
        sha256: {"a" * 64}
"""
SETUP_REQUEST_SPEC = ".ai-aftifacts/implementation-artifacts/spec-4-2-set-the-stack-commands.md"


class _MergedSetupPull:
    """GitHub's answer for a squash merge whose head branch is the Story's setup branch."""

    def __init__(self, state):
        self.state = replace(
            state, state="MERGED", merged_at="2026-11-02T09:00:00Z", head_branch="setup/stack"
        )

    def pull_for_commit(self, sha, base="staging"):
        return 7

    def merged_pulls_for_commit(self, sha, base="staging"):
        return (7,)

    def read_pr(self, number):
        return self.state


def test_should_write_the_setup_done_when_the_delivery_manager_requests_sync_staging(tmp_path):
    # Arrange
    world = _world(
        tmp_path,
        seed_staging=[
            (PLAN_INDEX, SETUP_REQUEST_PLAN),
            (SETUP_REQUEST_SPEC, "---\ntitle: Set the stack commands\nstatus: ready-for-dev\n---\n"),
        ],
    )
    push_change(world.origin, "staging", "config/stack.toml", "staging\n", tmp_path / "conflict")
    start = run_git("rev-parse", "main", cwd=world.origin).strip()
    world.records.append(
        "runs/4-2/state.jsonl",
        Record.create(
            "delivery-manager",
            "run.state-changed",
            "seed:4-2",
            {"story_id": "4-2", "from": None, "to": "claimed", "lab_id": "lab-1", "sha": start},
            NOW,
        ),
    )
    scratch = tmp_path / "setup-pr"
    run_git("clone", "--quiet", str(world.origin), str(scratch))
    run_git("checkout", "--quiet", "-b", "setup/stack", "origin/main", cwd=scratch)
    (scratch / "config").mkdir()
    (scratch / "config" / "stack.toml").write_text("python\n")
    run_git("add", "config/stack.toml", cwd=scratch)
    run_git("commit", "--quiet", "-m", "4-2: Set the stack commands (#7)", cwd=scratch)
    run_git("push", "--quiet", "origin", "setup/stack", cwd=scratch)
    run_git("checkout", "--quiet", "main", cwd=scratch)
    run_git("merge", "--quiet", "--squash", "setup/stack", cwd=scratch)
    run_git("commit", "--quiet", "-m", "4-2: Set the stack commands (#7)", cwd=scratch)
    run_git("push", "--quiet", "origin", "main", cwd=scratch)
    world.snapshots.documents["worktrees.json"] = {
        "worktrees": [
            {
                "path": "/home/work/lab-1/story-4-2",
                "kind": "setup",
                "story_id": "4-2",
                "branch": "setup/stack",
                "head": "0" * 40,
                "dirty": False,
            }
        ]
    }
    handler = SyncStagingHandler(
        world.git,
        FakeAppToken(),
        str(world.origin),
        world.gate,
        world.records,
        world.snapshots,
        world.health,
        world.bus,
        YamlPlanRepository(world.gate / "merge", PyYamlParser(), JsonschemaValidator()),
        github=_MergedSetupPull(world.github.state),
        main_branch=MainBranch(),
    )
    world.bus.register(SyncStagingCommand, handler.execute)

    # Act
    refused = world.target.execute(_sync_request("delivery-manager:sync:setup:1"))
    hand = tmp_path / "hand"
    run_git("clone", "--quiet", str(world.origin), str(hand))
    run_git("checkout", "--quiet", "staging", cwd=hand)
    run_git("merge", "--quiet", "--no-edit", "-X", "ours", "origin/main", cwd=hand)
    run_git("push", "--quiet", "origin", "staging", cwd=hand)
    accepted = world.target.execute(_sync_request("delivery-manager:sync:setup:2"))

    # Assert
    assert refused.to_data()["code"] == "CF609"
    assert accepted.to_data()["state"] == "accepted"
    assert "status: done" in run_git("show", f"staging:{SETUP_REQUEST_SPEC}", cwd=world.origin)


def test_should_name_the_story_by_its_title_when_the_silver_question_opens(tmp_path):
    # Arrange
    plan = FakePlan((SimpleNamespace(id=GRADE_STORY, title="The graded Story", dependencies=(), touches=()),))

    # Act
    works = []
    for name, stories in (("known", plan), ("unknown", FakePlan())):
        world = _gold_world(tmp_path / name, config=FakeConfig(always_review=("src/payments",)), plan=stories)
        head = _push(world, tmp_path / name, "src/payments/refund.py", "REFUND = True\n", "payments")
        _seed_reviewing(world.records, head)
        _seed_holdout(world.records, head)
        _seed_verdict(world.snapshots, head)
        world.target.execute(_grade_request(head))
        works.append(_silver_opened(world)[0].fields["work"])

    # Assert
    assert "The Factory built “The graded Story”." in works[0]
    assert "The Factory built one piece of your product." in works[1]


def test_should_keep_the_newest_label_and_the_live_question_when_an_older_sha_is_graded_again(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    first = _silver_opened(world)[0].fields["sha"]
    world.target.execute(_grade_request(second))
    [live] = world.github.issue_comments(PR)
    _push(world, tmp_path, "src/payments/refund.py", "REFUND = None\n", "payments-third")

    # Act
    result = world.target.execute(
        _grade_request(first, request_id=f"delivery-manager:request:grade:back:{first[:12]}")
    )

    # Assert
    assert result.to_data()["state"] == "accepted"
    assert world.github.issue_comments(PR) == (live,)
    assert len(_silver_opened(world)) == 2


def test_should_label_the_newest_grade_when_an_older_sha_is_graded_again(tmp_path):
    # Arrange
    world, second = _first_silver_grade(tmp_path)
    first = _silver_opened(world)[0].fields["sha"]
    world.target._config.always_review = ()
    world.target.execute(_grade_request(second))

    # Act
    world.target.execute(
        _grade_request(first, request_id=f"delivery-manager:request:grade:back:{first[:12]}")
    )

    # Assert
    assert [label for _, label in world.github.labels] == ["silver", "gold", "gold"]


def test_should_keep_the_old_record_until_its_issue_closes_when_the_close_is_refused(tmp_path):
    # Arrange
    world = _gold_world(tmp_path, config=FakeConfig(always_review=("src/payments",)))
    legacy = _append_silver(world, 89)
    head = _push(world, tmp_path, "src/payments/refund.py", "REFUND = True\n", "payments")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    world.github.close_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut")

    # Act
    refused_close = world.target.execute(_grade_request(head))
    closed_then = _silver_closed(world)
    world.github.close_error = None
    world.target.execute(_grade_request(head, request_id="delivery-manager:request:grade:again"))

    # Assert
    assert (refused_close.to_data()["state"], closed_then) == ("accepted", [])
    assert world.github.closed == [89]
    [closed] = _silver_closed(world)
    assert closed.fields["escalation_id"] == legacy.id


DESIGN_FILE = ".ai-aftifacts/planning-artifacts/design/login.md"


@pytest.mark.parametrize(
    ("touches", "always_review", "grade", "flagged"),
    [
        ((DESIGN_FILE,), (), "gold", []),
        ((DESIGN_FILE,), (DESIGN_FILE,), "silver", [DESIGN_FILE]),
        ((), (), "bronze", []),
    ],
    ids=["named", "named-and-always-review", "not-named"],
)
def test_should_grade_a_story_pr_by_its_plan_entry_when_it_changes_a_design_file(
    tmp_path, touches, always_review, grade, flagged
):
    # Arrange
    plan = FakePlan(
        (SimpleNamespace(id=GRADE_STORY, title="The graded Story", dependencies=(), touches=touches),)
    )
    world = _gold_world(tmp_path, plan=plan, config=FakeConfig(always_review=always_review))
    head = _push(world, tmp_path, DESIGN_FILE, "# Login\n", "design")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    _seed_blueprint_review(world.snapshots, head)

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    record = world.records.records(record_source("grades", story_id=GRADE_STORY))[-1]
    assert record.fields["grade"] == grade
    assert [flag["path"] for flag in record.fields["risk_flags"]] == flagged


def _seed_blueprint_review(snapshots, sha, **changes) -> None:
    snapshots.documents[f"blueprint-reviews/{PR}/{sha}.json"] = {
        "result": "fits",
        "before": "The page had one field.",
        "after": "The page has two fields.",
        "why": "You asked for it.",
        "diagram": "flowchart LR\n    A --> B",
    } | changes


def _design_world(tmp_path, design_file=DESIGN_FILE, layout=DEFAULT_LAYOUT):
    """A world whose Story PR changes a design file its plan entry names, and the head of that PR."""
    entry = SimpleNamespace(id=GRADE_STORY, title="The graded Story", dependencies=(), touches=(design_file,))
    world = _gold_world(tmp_path, plan=FakePlan((entry,)), layout=layout)
    _seed_blueprint_review(world.snapshots, world.head)
    head = _push(world, tmp_path, design_file, "# Login\n", "design")
    _seed_reviewing(world.records, head)
    _seed_holdout(world.records, head)
    _seed_verdict(world.snapshots, head)
    return world, head


@pytest.mark.parametrize(
    ("design_file", "layout"),
    [
        (DESIGN_FILE, DEFAULT_LAYOUT),
        ("docs/designs/login.md", ProductLayout(blueprint=BlueprintGlobs(design=("docs/designs/**",)))),
    ],
    ids=["the default layout", "the product's own design folder"],
)
def test_should_refuse_cf304_and_write_no_grade_when_a_design_file_has_no_review_at_the_head(
    tmp_path, design_file, layout
):
    # Arrange
    world, head = _design_world(tmp_path, design_file, layout)

    # Act
    result = world.target.execute(_grade_request(head))

    # Assert
    [refused] = _records_of(world.records, "request.refused")
    assert result.to_data()["code"] == "CF304"
    assert f"PR {PR} changes the Blueprint" in refused.fields["message"]
    assert f"`{head[:12]}`" in refused.fields["message"]
    assert "`celestia blueprint review`" in refused.fields["message"]
    assert _grades(world) == []
    assert world.github.labels == []


def test_should_grade_bronze_and_name_the_conflict_when_the_design_change_conflicts(tmp_path):
    # Arrange
    world, head = _design_world(tmp_path)
    _seed_blueprint_review(world.snapshots, head, result="conflicts", conflicts_with="One sign-in page.")

    # Act
    world.target.execute(_grade_request(head))

    # Assert
    record = world.records.records(record_source("grades", story_id=GRADE_STORY))[-1]
    assert (record.fields["grade"], record.fields["failed_checks"]) == ("bronze", ["blueprint-conflict"])


DIRECTOR = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "7f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _proposal_request(caller=DIRECTOR, **changes) -> ExecuteRequestRequest:
    params = {
        "request_id": "operations-director:request:merge-proposal:141:3f9a1c2b7d4e",
        "action": "merge-proposal",
        "pr": 141,
        "sha": "a" * 40,
        "changes": [
            {"change": "A Dev Agent keeps its own name.", "reason": "You saw two Agents with the same name."}
        ],
    }
    return ExecuteRequestRequest.from_params(params | changes, caller)


def test_should_merge_a_proposal_once_and_tell_the_director_when_the_director_asks(tmp_path):
    # Arrange
    merge_proposal = StubMergeProposal()
    world = _world(tmp_path, merge_proposal=merge_proposal)

    # Act
    first = world.target.execute(_proposal_request())
    second = world.target.execute(_proposal_request())

    # Assert
    assert first == second
    assert len(merge_proposal.requests) == 1
    [submitted] = _records_of(world.records, "request.submitted")
    assert submitted.fields["changes"] == [
        {"change": "A Dev Agent keeps its own name.", "reason": "You saw two Agents with the same name."}
    ]
    [item] = world.records.records("agents/operations-director/inbox.jsonl")
    assert item.fields["summary"] == "PR 141 squash-merged to main"


def test_should_record_the_refusal_when_the_proposal_may_not_merge(tmp_path):
    # Arrange
    error = FactoryError(ErrorCode.PROTECTED_PATH, "PR 141 changes `.mcp.json`")
    world = _world(tmp_path, merge_proposal=StubMergeProposal(error))

    # Act
    result = world.target.execute(_proposal_request())

    # Assert
    assert result.to_data()["code"] == "CF202"
    [refused] = _records_of(world.records, "request.refused")
    assert refused.fields["message"] == "PR 141 changes `.mcp.json`"


@pytest.mark.parametrize(
    "request_",
    [
        _proposal_request(DM),
        _proposal_request(DIRECTOR, action="merge"),
        _proposal_request(DIRECTOR, action="sync-staging"),
    ],
    ids=["the Delivery Manager for a Proposal", "the Director for a Story", "the Director for a sync"],
)
def test_should_refuse_cf201_when_the_other_role_owns_the_action(tmp_path, request_):
    # Arrange
    merge_proposal = StubMergeProposal()
    world = _world(tmp_path, merge_proposal=merge_proposal)

    # Act
    act = lambda: world.target.execute(request_)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert (merge_proposal.requests, world.records.records("requests.jsonl")) == ([], [])


@pytest.mark.parametrize("name", ["change", "reason"])
def test_should_refuse_cf101_when_a_text_for_the_user_holds_a_record_id(name):
    # Arrange
    text = "See 0199a6f0-0402-7000-8000-000000000402."
    changes = [{"change": "New.", "reason": "Asked."}, {"change": "New.", "reason": "Asked."} | {name: text}]

    # Act
    act = lambda: _proposal_request(changes=changes)

    # Assert
    with pytest.raises(FactoryError, match=rf"changes\.1\.{name}: .*record id"):
        act()


PO = Caller("po", Role.PO, "8f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _refresh_request(caller=PO) -> ExecuteRequestRequest:
    params = {
        "request_id": "po:request:refresh-refs:1",
        "action": "refresh-refs",
        "story_ids": ["1-1", "1-2"],
        "sha": "a" * 40,
    }
    return ExecuteRequestRequest.from_params(params, caller)


def test_should_refresh_once_then_reread_the_plan_and_tell_the_po_when_the_po_asks(tmp_path):
    # Arrange
    refresh_refs = StubRefreshRefs()
    world = _world(tmp_path, refresh_refs=refresh_refs)
    refreshes = []
    world.bus.register(SyncStagingCommand, refreshes.append)

    # Act
    first = world.target.execute(_refresh_request())
    second = world.target.execute(_refresh_request())

    # Assert
    assert first == second
    assert len(refresh_refs.requests) == 1
    assert refreshes == [SyncStagingCommand()]
    [submitted] = _records_of(world.records, "request.submitted")
    assert submitted.fields["story_ids"] == ["1-1", "1-2"]
    [done] = _records_of(world.records, "request.done")
    assert done.fields["outside_key"] == "refresh-refs:abc"
    [item] = world.records.records("agents/po/inbox.jsonl")
    assert item.fields["summary"] == "the hashes of 1-1 now match"
    assert _request_from(submitted).submitted_fields() == submitted.fields
    assert _request_from(submitted).role is Role.PO


@pytest.mark.parametrize("caller", [DM, DIRECTOR], ids=["the Delivery Manager", "the Director"])
def test_should_refuse_cf201_when_another_role_asks_for_refresh_refs(tmp_path, caller):
    # Arrange
    refresh_refs = StubRefreshRefs()
    world = _world(tmp_path, refresh_refs=refresh_refs)

    # Act
    act = lambda: world.target.execute(_refresh_request(caller))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert (refresh_refs.requests, world.records.records("requests.jsonl")) == ([], [])


def test_should_clear_the_blueprint_drift_when_the_hashes_on_staging_are_renewed(tmp_path):
    # Arrange: origin's `staging` holds the hashes that the hash write left there.
    world = _world(
        tmp_path,
        seed_staging=[
            (PLAN_INDEX, _grade_plan(section_hash(BLUEPRINT_TEXT, "login"))),
            (BLUEPRINT, BLUEPRINT_TEXT),
        ],
    )
    world.health.add("blueprint:drift", f"{GRADE_STORY} {BLUEPRINT}#login", NOW)

    # Act
    world.target.execute(_refresh_request())

    # Assert
    assert "blueprint:drift" not in world.health.open
