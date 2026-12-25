from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.merge_proposal_usecase import MergeProposalUseCase
from celestia.shared.domain.apis.fakes import finding_thread
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.change_issue import CHANGE_ISSUES
from celestia.shared.domain.rules.review_verdict import verdict_path
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import CheckRun, PullRequestState
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
PR = 141
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
SKILL = ".claude/skills/factory-dev/SKILL.md"
CODE = ".factory-runtime/celestia/modules/talk/talk_controller.py"
DESIGN = f"{DEFAULT_LAYOUT.planning_artifacts}/architecture/ARCHITECTURE-SPINE.md"
OPEN = PullRequestState(
    PR, "https://github.com/acme/shop/pull/141", SHA, "proposal/names", "trunk", "OPEN", None, "Names"
)
MERGED = replace(OPEN, state="MERGED", merged_at="2026-12-24T08:59:00Z")
GREEN = (CheckRun("factory/unit", "completed", "success"),)
GRADED = (*GREEN, CheckRun("factory/graded", "completed", "success"))


@dataclass
class FakeGitHub:
    state: PullRequestState = OPEN
    checks: tuple = GREEN
    repo_checks: tuple = ()
    other_checks: tuple = ()
    merge_error: FactoryError | None = None
    after_error: PullRequestState | None = None
    events: list = field(default_factory=list)
    threads: tuple = ()

    def review_threads(self, number):
        return self.threads

    def bot_login(self):
        return "celestia-factory[bot]"

    def read_pr(self, number):
        return self.state

    def check_runs(self, sha):
        return self.checks

    def repo_check_runs(self, sha):
        return self.repo_checks

    def other_check_runs(self, sha):
        return self.other_checks

    def post_check_run(self, name, sha, external_id, title, summary):
        self.events.append(("check", name, sha))

    def merge_pr(self, number, sha, subject=None):
        if self.merge_error is not None:
            self.state = self.after_error or self.state
            raise self.merge_error
        self.events.append(("merge", number, sha))
        self.state = replace(self.state, state="MERGED", merged_at="2026-12-24T09:00:00Z")


@dataclass
class FakeGit:
    changed: tuple = (SKILL,)
    asked: list = field(default_factory=list)

    def fetch(self, path, token):
        pass

    def changed_paths(self, path, base, head):
        self.asked.append((base, head))
        return self.changed


class FakeSnapshots:
    def __init__(self, documents):
        self.documents = documents

    def read(self, name):
        return self.documents.get(name)

    def replace(self, name, document):
        self.documents[name] = document


class World:
    def __init__(self, github=None, changed=(SKILL,), switch=True, verdict="approve", start_error=None):
        self.github = github or FakeGitHub()
        self.git = FakeGit(changed)
        self.snapshots = FakeSnapshots({})
        if verdict is not None:
            self.snapshots.documents[verdict_path(PR, SHA)] = {"verdict": verdict}
        self.tried = []

        def try_runtime(sha):
            self.tried.append(sha)
            if start_error is not None:
                raise start_error

        settings = SimpleNamespace(factory=SimpleNamespace(director_merges_proposals=switch))
        self.target = MergeProposalUseCase(
            self.github,
            self.git,
            SimpleNamespace(current=lambda: "token"),
            SimpleNamespace(load=lambda: settings),
            self.snapshots,
            Path("/gate"),
            try_runtime,
            main_branch=MainBranch("trunk"),
            layout=DEFAULT_LAYOUT,
        )

    @property
    def rows(self):
        issues = self.snapshots.documents.get(CHANGE_ISSUES, {"issues": []})["issues"]
        return [change for issue in issues for change in issue["changes"]]


def _request(pr=PR, **changes):
    params = {
        "request_id": f"operations-director:request:merge-proposal:{pr}",
        "action": "merge-proposal",
        "pr": pr,
        "sha": SHA,
        "change": "A Dev Agent keeps its own name.",
        "reason": "You saw two Agents with the same name.",
    }
    caller = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
    return ExecuteRequestRequest.from_params(params | changes, caller)


@pytest.mark.parametrize(
    ("branch", "changed", "tried"),
    [
        ("proposal/names", (SKILL,), []),
        ("proposal/names", (SKILL, CODE), [SHA]),
        ("blueprint/names", (DESIGN,), []),
    ],
    ids=["a skill", "the runtime", "the design"],
)
def test_should_merge_the_head_and_keep_one_row_when_every_check_passes(branch, changed, tried):
    # Arrange
    world = World(FakeGitHub(replace(OPEN, head_branch=branch)), changed)

    # Act
    outcome, key = world.target.execute(_request(), NOW)

    # Assert
    assert (outcome, key) == (f"PR {PR} squash-merged to trunk", f"merge:{PR}:{SHA}")
    assert world.github.events == [("check", "factory/graded", SHA), ("merge", PR, SHA)]
    assert world.tried == tried
    assert world.git.asked == [("refs/remotes/origin/trunk", SHA)]
    assert world.rows == [
        {
            "pr": PR,
            "change": "A Dev Agent keeps its own name.",
            "reason": "You saw two Agents with the same name.",
            "merged_at": "2026-12-24T09:00:00Z",
        }
    ]


@pytest.mark.parametrize(
    "repo_checks",
    [
        (),
        (CheckRun("deploy", "completed", "skipped"),),
        (CheckRun("test", "completed", "failure", 1), CheckRun("test", "completed", "success", 2)),
    ],
    ids=["no check", "a skipped job", "a green retry"],
)
def test_should_merge_when_no_check_is_red(repo_checks):
    # Arrange
    world = World(FakeGitHub(checks=(), repo_checks=repo_checks))

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    assert ("merge", PR, SHA) in world.github.events


START_ERROR = FactoryError(ErrorCode.UNKNOWN, "the new Factory runtime does not start: no module")
RED = (CheckRun("factory/unit", "completed", "failure"),)
RUNNING = (CheckRun("ci", "in_progress", None),)


@pytest.mark.parametrize(
    ("world", "code", "words"),
    [
        (World(switch=False), "CF401", "director_merges_proposals"),
        (World(FakeGitHub(replace(OPEN, state="CLOSED"))), "CF101", "closed"),
        (World(FakeGitHub(replace(OPEN, is_draft=True))), "CF101", "a draft"),
        (World(FakeGitHub(replace(OPEN, base_branch="staging"))), "CF101", "staging"),
        (World(FakeGitHub(replace(OPEN, head_branch="setup/ci"))), "CF101", "setup/ci"),
        (World(FakeGitHub(replace(OPEN, head_sha="b" * 40))), "CF101", "bbbbbbbbbbbb"),
        (World(FakeGitHub(replace(OPEN, labels=("manual",)))), "CF401", "Manual"),
        (World(changed=(SKILL, ".mcp.json")), "CF202", ".mcp.json"),
        (World(FakeGitHub(checks=RED)), "CF304", "factory/unit: failure"),
        (World(FakeGitHub(repo_checks=RUNNING)), "CF304", "ci: in_progress"),
        (World(FakeGitHub(other_checks=RED)), "CF304", "factory/unit: failure"),
        (World(FakeGitHub(threads=(finding_thread(1001),))), "CF415", "#discussion_r1001"),
        (World(verdict=None), "CF304", "no verdict"),
        (World(verdict="send-back"), "CF304", "send-back"),
        (World(changed=(CODE,), start_error=START_ERROR), "CF999", "does not start"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_should_refuse_with_the_reason_and_merge_nothing_when_a_check_fails(world, code, words):
    # Arrange
    target = world.target

    # Act
    act = lambda: target.execute(_request(), NOW)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code.code == code
    assert words in raised.value.message
    assert (world.github.events, world.rows) == ([], [])


@pytest.mark.parametrize(("checks", "rows"), [(GRADED, 1), (GREEN, 0)], ids=["by the gate", "by the User"])
def test_should_answer_done_and_keep_a_row_only_for_its_own_merge_when_the_pr_is_merged(checks, rows):
    # Arrange
    world = World(FakeGitHub(MERGED, checks))

    # Act
    outcome, _ = world.target.execute(_request(), NOW)
    world.target.execute(_request(), NOW)

    # Assert
    assert outcome == f"PR {PR} was already merged"
    assert (world.github.events, len(world.rows)) == ([], rows)


def test_should_merge_when_the_finding_that_stopped_it_is_settled():
    # Arrange
    github = FakeGitHub(threads=(finding_thread(1001),))
    world = World(github)
    with pytest.raises(FactoryError, match="1001"):
        world.target.execute(_request(), NOW)
    github.threads = (finding_thread(1001, settled=True),)

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    assert [event[0] for event in github.events] == ["check", "merge"]


def test_should_keep_the_row_when_only_the_answer_of_the_merge_was_lost():
    # Arrange
    lost = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the call was cut")
    world = World(FakeGitHub(merge_error=lost, after_error=MERGED))

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    assert len(world.rows) == 1


def test_should_keep_no_row_when_github_refuses_the_merge():
    # Arrange
    world = World(FakeGitHub(merge_error=FactoryError(ErrorCode.GITHUB_REJECTED, "merge conflict")))

    # Act
    act = lambda: world.target.execute(_request(), NOW)

    # Assert
    with pytest.raises(FactoryError, match="merge conflict; the Operations Director decides"):
        act()
    assert world.rows == []
