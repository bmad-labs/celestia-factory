from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.merge_proposal_usecase import MergeProposalUseCase
from celestia.shared.domain.apis.fakes import finding_thread
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.blueprint_review import review_path
from celestia.shared.domain.rules.change_issue import CHANGE_ISSUES
from celestia.shared.domain.rules.review_verdict import verdict_path
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import CheckRun, PullRequestState
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
PR = 141
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
SKILL = ".claude/skills/factory-dev/SKILL.md"
CODE = ".factory-runtime/celestia/modules/talk/talk_controller.py"
DESIGN = f"{DEFAULT_LAYOUT.planning_artifacts}/architecture/shop/designs/api.md"
SPINE = f"{DEFAULT_LAYOUT.planning_artifacts}/architecture/ARCHITECTURE-SPINE.md"
INTENT = f"{DEFAULT_LAYOUT.planning_artifacts}/intent/intent.md"
OPEN = PullRequestState(
    PR,
    "https://github.com/acme/shop/pull/141",
    SHA,
    "proposal/names",
    "trunk",
    "OPEN",
    None,
    "Names",
    by_factory=True,
)
BLUEPRINT = replace(OPEN, head_branch="blueprint/names")
MERGED = replace(OPEN, state="MERGED", merged_at="2026-12-24T08:59:00Z")
FITS = {
    "result": "fits",
    "before": "Two Agents had one name.",
    "after": "Each Agent has its own name.",
    "why": "You asked for it.",
    "diagram": "flowchart LR\n    A --> B",
}
CONFLICTS = FITS | {"result": "conflicts", "conflicts_with": "The User keeps one sign-in page."}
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
    summaries: list = field(default_factory=list)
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
        self.summaries.append(summary)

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
    fetched: bool = False

    def fetch(self, path, token):
        self.fetched = True

    def changed_paths(self, path, base, head):
        assert self.fetched, "the gate may not hold this head yet"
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
    def __init__(
        self,
        github=None,
        changed=(SKILL,),
        switch=True,
        verdict="approve",
        start_error=None,
        gold="factory",
        silver="user",
        bronze="user",
        layout=DEFAULT_LAYOUT,
        review=FITS,
        reviewed=SHA,
    ):
        self.github = github or FakeGitHub()
        self.git = FakeGit(changed)
        self.snapshots = FakeSnapshots({})
        if verdict is not None:
            self.snapshots.documents[verdict_path(PR, SHA)] = {"verdict": verdict}
        if review is not None:
            self.snapshots.documents[review_path(PR, reviewed)] = review
        self.tried = []

        def try_runtime(sha):
            self.tried.append(sha)
            if start_error is not None:
                raise start_error

        settings = SimpleNamespace(
            factory=SimpleNamespace(
                director_merges_proposals=switch,
                gold_approver=gold,
                silver_approver=silver,
                bronze_approver=bronze,
            )
        )
        self.target = MergeProposalUseCase(
            self.github,
            self.git,
            SimpleNamespace(current=lambda: "token"),
            SimpleNamespace(load=lambda: settings),
            self.snapshots,
            Path("/gate"),
            try_runtime,
            main_branch=MainBranch("trunk"),
            layout=layout,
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
        "changes": [
            {"change": "A Dev Agent keeps its own name.", "reason": "You saw two Agents with the same name."}
        ],
    }
    caller = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
    return ExecuteRequestRequest.from_params(params | changes, caller)


@pytest.mark.parametrize(
    ("state", "changed", "tried", "reason"),
    [
        (OPEN, (SKILL,), [], "no path is kept for the User"),
        (OPEN, (SKILL, CODE), [SHA], "no path is kept for the User"),
        (BLUEPRINT, (DESIGN,), [], "the grade is gold; no path is kept for the User"),
    ],
    ids=["a skill", "the runtime", "the design"],
)
def test_should_merge_the_head_and_keep_one_row_when_every_check_passes(state, changed, tried, reason):
    # Arrange
    world = World(FakeGitHub(state), changed)

    # Act
    outcome, key = world.target.execute(_request(), NOW)

    # Assert
    assert (outcome, key) == (f"PR {PR} squash-merged to trunk", f"merge:{PR}:{SHA}")
    assert world.github.events == [("check", "factory/graded", SHA), ("merge", PR, SHA)]
    assert world.github.summaries == [f"Review Lead approved {SHA[:12]}; {reason}"]
    assert world.tried == tried
    assert world.git.asked == [("refs/remotes/origin/trunk", SHA)]
    assert world.rows == [
        {
            "pr": PR,
            "change": "A Dev Agent keeps its own name.",
            "reason": "You saw two Agents with the same name.",
            "merged_at": "2026-12-24T09:00:00Z",
            "review": FITS,
        }
    ]


TWO_CHANGES = [
    {"change": "A Dev Agent keeps its own name.", "reason": "You saw two Agents with the same name."},
    {"change": "A Lab keeps its own name.", "reason": "You asked."},
]


def test_should_keep_one_row_per_change_when_the_merged_pr_holds_several():
    # Arrange
    world = World(FakeGitHub(BLUEPRINT), (DESIGN,))

    # Act
    world.target.execute(_request(changes=TWO_CHANGES), NOW)

    # Assert
    assert [(row["change"], row["reason"]) for row in world.rows] == [
        (entry["change"], entry["reason"]) for entry in TWO_CHANGES
    ]
    assert ["review" in row for row in world.rows] == [True, False]


@pytest.mark.parametrize("changes", [None, []], ids=["no list", "an empty list"])
def test_should_refuse_cf101_when_a_merge_proposal_names_no_change(changes):
    # Arrange
    world = World()

    # Act
    act = lambda: world.target.execute(_request(changes=changes), NOW)

    # Assert
    with pytest.raises(FactoryError, match="changes") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert world.github.events == []


def test_should_keep_a_row_with_no_review_when_a_proposal_merges():
    # Arrange
    world = World(review=None)

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    [row] = world.rows
    assert "review" not in row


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


@pytest.mark.parametrize(
    ("changed", "keys"),
    [
        ((DESIGN,), {}),
        ((DESIGN, SPINE), {"silver": "factory"}),
        ((INTENT,), {"bronze": "factory"}),
    ],
    ids=["gold", "silver", "bronze"],
)
def test_should_merge_a_blueprint_change_when_the_key_of_its_grade_is_factory(changed, keys):
    # Arrange: the label of an older head says another grade, and the switch of the Proposals is off.
    state = replace(BLUEPRINT, labels=("silver",))
    world = World(FakeGitHub(state), changed, switch=False, **keys)

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    assert ("merge", PR, SHA) in world.github.events
    assert len(world.rows) == 1


def test_should_try_the_runtime_and_merge_when_a_bronze_blueprint_change_holds_factory_code():
    # Arrange
    world = World(FakeGitHub(BLUEPRINT), (INTENT, CODE), bronze="factory")

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    assert world.tried == [SHA]
    assert world.github.events == [("check", "factory/graded", SHA), ("merge", PR, SHA)]


def test_should_merge_a_conflict_when_the_factory_approves_bronze():
    # Arrange
    world = World(FakeGitHub(BLUEPRINT), (DESIGN,), bronze="factory", review=CONFLICTS)

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    assert ("merge", PR, SHA) in world.github.events
    assert world.rows[0]["review"] == CONFLICTS


def test_should_grade_with_the_layout_of_the_product_when_it_names_its_own_design_folder():
    # Arrange: the default layout makes this file Bronze.
    layout = ProductLayout(blueprint=BlueprintGlobs(design=("docs/designs/**",)))
    world = World(FakeGitHub(BLUEPRINT), ("docs/designs/api.md",), layout=layout)

    # Act
    world.target.execute(_request(), NOW)

    # Assert
    assert ("merge", PR, SHA) in world.github.events


START_ERROR = FactoryError(ErrorCode.UNKNOWN, "the new Factory runtime does not start: no module")
RED = (CheckRun("factory/unit", "completed", "failure"),)
RUNNING = (CheckRun("ci", "in_progress", None),)


def _ended(conclusion):
    return (CheckRun("ci", "completed", conclusion),)


def _blueprint(changed, labels=(), checks=GREEN, threads=(), **changes):
    """A world whose open PR is a Blueprint Change."""
    github = FakeGitHub(replace(BLUEPRINT, labels=labels), checks=checks, threads=threads)
    return World(github, changed, **changes)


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
        (World(FakeGitHub(replace(OPEN, by_factory=False))), "CF101", "did not open PR"),
        (World(FakeGitHub(replace(BLUEPRINT, by_factory=False)), (DESIGN,)), "CF101", "did not open PR"),
        (_blueprint((DESIGN,), gold="user"), "CF401", "gold and `gold_approver` is `user`"),
        (_blueprint((SPINE,)), "CF401", "silver and `silver_approver` is `user`"),
        (_blueprint((INTENT,), silver="factory"), "CF401", "bronze and `bronze_approver` is `user`"),
        (_blueprint((INTENT,), labels=("gold",)), "CF401", "bronze and `bronze_approver` is `user`"),
        (_blueprint((INTENT,), labels=("Manual",)), "CF401", "bronze and `bronze_approver` is `user`"),
        (_blueprint((DESIGN,), labels=("Manual",)), "CF401", "the label Manual"),
        (_blueprint((DESIGN,), review=None), "CF304", f"celestia blueprint review` for PR {PR}"),
        (_blueprint((DESIGN,), review=None), "CF304", SHA[:12]),
        (_blueprint((DESIGN,), reviewed="b" * 40), "CF304", "celestia blueprint review"),
        (_blueprint((DESIGN,), review=CONFLICTS), "CF401", "bronze and `bronze_approver` is `user`"),
        (_blueprint((DESIGN,), review=CONFLICTS), "CF401", "Blueprint review found a conflict"),
        (
            _blueprint((INTENT, ".factory-runtime/config/factory.toml"), bronze="factory"),
            "CF202",
            "factory.toml",
        ),
        (_blueprint((".github/workflows/ci.yml",), bronze="factory"), "CF202", "ci.yml"),
        (
            _blueprint((".factory-runtime/config/quality.toml",), bronze="factory"),
            "CF202",
            "quality.toml",
        ),
        (
            _blueprint((".factory-runtime/settings/dev.json",), bronze="factory"),
            "CF202",
            "settings/dev.json",
        ),
        (_blueprint((".claude/settings.json",), bronze="factory"), "CF202", ".claude/settings.json"),
        (_blueprint((".mcp.json",), bronze="factory"), "CF202", ".mcp.json"),
        (_blueprint((CODE,)), "CF401", "bronze and `bronze_approver` is `user`"),
        (_blueprint((CODE,), bronze="factory", start_error=START_ERROR), "CF999", "does not start"),
        (_blueprint((INTENT,), bronze="factory", checks=RED), "CF304", "factory/unit: failure"),
        (_blueprint((INTENT,), bronze="factory", checks=RUNNING), "CF304", "ci: in_progress"),
        (_blueprint((INTENT,), bronze="factory", verdict=None), "CF304", "no verdict"),
        (_blueprint((INTENT,), bronze="factory", threads=(finding_thread(1001),)), "CF415", "r1001"),
        (World(FakeGitHub(checks=RED)), "CF304", "factory/unit: failure"),
        (World(FakeGitHub(repo_checks=RUNNING)), "CF304", "ci: in_progress"),
        (World(FakeGitHub(repo_checks=_ended("cancelled"))), "CF304", "ci: cancelled"),
        (World(FakeGitHub(repo_checks=_ended("timed_out"))), "CF304", "ci: timed_out"),
        (World(FakeGitHub(repo_checks=_ended("action_required"))), "CF304", "ci: action_required"),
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


def test_should_answer_done_when_the_pr_is_merged_and_the_switch_is_off():
    # Arrange
    world = World(FakeGitHub(MERGED, GRADED), switch=False)

    # Act
    outcome, _ = world.target.execute(_request(), NOW)

    # Assert
    assert (outcome, len(world.rows)) == (f"PR {PR} was already merged", 1)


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
