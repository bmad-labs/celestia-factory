from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.usecases.announce_setup_ready_usecase import AnnounceSetupReadyUseCase
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.help.usecases.fakes import machine_words
from celestia.modules.sessions.usecases.fakes import FakeRegistry
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.types.github_objects import IssueComment, PullRequest, PullRequestState
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 12, 6, 2, 35, tzinfo=UTC)
STORY = "todo-cli.setup-readme"
LAB = "lab-1"
BASELINE = "0496f85a1b2c3d4e5f60718293a4b5c6d7e8f901"
SHA = "42452415a1b2c3d4e5f60718293a4b5c6d7e8f90"
OTHER_SHA = "0f1e2d3c4b5a69788796a5b4c3d2e1f009182736"
BRANCH = "setup/add-readme"
LOGIN = "tannt"
PULL = 80
PULL_URL = f"https://github.com/acme/shop/pull/{PULL}"
RUN_LOG = f"runs/{STORY}/state.jsonl"
HOLDOUT_LOG = f"runs/{STORY}/holdouts.jsonl"
PUSHES_LOG = "pushes.jsonl"
VALIDATOR_ID = f"{LAB}-validator"


class StubPlan:
    """The plan port as the loop sees it: one read's units and Stories, or the read that refused."""

    def __init__(self, stories, error: Exception | None = None) -> None:
        self._stories = list(stories)
        self.error = error
        self.reads = 0

    def index(self):
        self.reads += 1
        if self.error is not None:
            raise self.error
        return [], list(self._stories)


class FakeConfig:
    """The one setting the announce reads."""

    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(user_github_login=LOGIN))


class FakeSetupGitHub:
    """The PR writes as the loop makes them, recording the branch, the call order and the bodies."""

    def __init__(
        self,
        pull: int | None = PULL,
        state: str = "OPEN",
        head: str = SHA,
        is_draft: bool = False,
        base: str = "main",
    ):
        self.pull = pull
        self.state = state
        self.head = head
        self.is_draft = is_draft
        self.base = base
        self.calls: list[str] = []
        self.bodies: list[str] = []
        self.assigned: list[tuple[int, str]] = []
        self.looked_up: list[str] = []
        self.read: list[int] = []
        self.find_pr_calls = 0
        self.assign_failure: Exception | None = None
        self.draft_failure: Exception | None = None

    def find_pr(self, branch: str) -> PullRequest | None:
        self.find_pr_calls += 1
        self.looked_up.append(branch)
        return None if self.pull is None else PullRequest(self.pull, PULL_URL)

    def read_pr(self, number: int) -> PullRequestState:
        self.read.append(number)
        return PullRequestState(
            number,
            PULL_URL,
            self.head,
            BRANCH,
            self.base,
            self.state,
            None,
            "The setup",
            self.is_draft,
        )

    def find_comment(self, number: int, key: str, review_thread: bool):
        return object() if any(key in body for body in self.bodies) else None

    def issue_comments(self, number: int) -> tuple[IssueComment, ...]:
        return tuple(IssueComment(1, "factory[bot]", NOW, PULL_URL, body) for body in self.bodies)

    def assign(self, number: int, login: str) -> None:
        if self.assign_failure is not None:
            raise self.assign_failure
        self.calls.append("assign")
        self.assigned.append((number, login))

    def draft_pr(self, number: int) -> None:
        if self.draft_failure is not None:
            raise self.draft_failure
        self.calls.append("draft")
        self.is_draft = True

    def ready_pr(self, number: int) -> None:
        self.calls.append("ready")
        self.is_draft = False

    def comment(self, number: int, body: str):
        self.calls.append("comment")
        self.bodies.append(body)

    def post_marker(self, key: str) -> None:
        self.bodies.append(f"<!-- factory-agent=runner; key={key} -->")


def _story(story_id=STORY, kind="setup") -> Story:
    return Story(
        id=story_id,
        unit="todo-cli",
        title=f"Story {story_id}",
        kind=kind,
        depends_on=(),
        touches=(),
        blueprint_refs=(),
        order=1,
        spec_file=None,
    )


def _move(state, sha=None, pr=None):
    fields = {"story_id": STORY, "from": None, "to": state, "lab_id": LAB}
    if sha is not None:
        fields["sha"] = sha
    if pr is not None:
        fields["pr"] = pr
    return Record.create("delivery-manager", "run.state-changed", f"seed:{state}", fields, NOW)


def _holdout(sha=SHA, result="pass"):
    return Record.create(
        VALIDATOR_ID,
        "holdout.result",
        f"holdout:{sha}",
        {"story_id": STORY, "sha": sha, "result": result, "scenario_id": "HS-01"},
        NOW,
    )


def _push(sha=SHA, branch=BRANCH, story_id=STORY):
    return Record.create(
        f"{LAB}-dev",
        "branch.pushed",
        f"push:{story_id}:{sha}",
        {"branch": branch, "sha": sha, "story_id": story_id},
        NOW,
    )


def _validated_run(extra=()):
    return [_move("claimed", BASELINE), _move("validating", SHA), *extra]


def _target(
    runs=None,
    stories=None,
    sessions=None,
    github=None,
    pushes=None,
    holdouts=None,
    main_branch=None,
):
    records = FakeRecords()
    records.paths[RUN_LOG] = list(_validated_run() if runs is None else runs)
    records.paths[HOLDOUT_LOG] = list([_holdout()] if holdouts is None else holdouts)
    records.paths[PUSHES_LOG] = list([_push()] if pushes is None else pushes)
    validator = make_session(
        VALIDATOR_ID,
        Role.VALIDATOR,
        "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        48211,
        status=SessionStatus.IDLE,
    )
    return AnnounceSetupReadyUseCase(
        records,
        FakeRegistry([validator] if sessions is None else sessions),
        StubPlan([_story()] if stories is None else stories),
        FakeConfig(),
        github or FakeSetupGitHub(),
        main_branch=main_branch or MainBranch(),
    )


def test_should_assign_the_user_and_comment_once_when_setup_readme_passed_at_42452415():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(github=github)

    # Act
    target.execute_loop()
    target.execute_loop()

    # Assert
    assert github.assigned == [(PULL, LOGIN)]
    assert set(github.looked_up) == {BRANCH}
    [body] = github.bodies
    visible, _, block = body.partition("<details>")
    assert "This pull request is ready. Please merge it." in visible
    assert "`main`, your main branch" in visible
    assert "(we are here)" in visible
    assert machine_words(body) == []
    assert f"- Tested commit: `{SHA}`" in block
    assert f"key=setup-ready:{STORY}:{SHA}" in body
    assert github.calls == ["assign", "comment"]


@pytest.mark.parametrize("state", ["parked", "reviewing"])
def test_should_announce_when_the_dm_moved_the_run_after_the_validation_passed(state):
    # Arrange: the Delivery Manager moves a validated setup Story before the next tick (R1-15-1).
    github = FakeSetupGitHub()
    target = _target(runs=_validated_run(extra=[_move(state)]), github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.assigned == [(PULL, LOGIN)]
    assert len(github.bodies) == 1


def test_should_do_nothing_when_the_story_is_not_setup():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(stories=[_story(kind="feature")], github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == []


def test_should_post_no_second_comment_when_the_marker_is_on_the_pr():
    # Arrange
    github = FakeSetupGitHub()
    github.post_marker(f"setup-ready:{STORY}:{SHA}")
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.assigned) == ([], [])


def test_should_do_nothing_when_the_pr_head_moved_after_the_validated_sha():
    # Arrange: a newer push needs its own validation, so the comment must not call that head ready.
    github = FakeSetupGitHub(head=OTHER_SHA)
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.bodies) == ([], [])


def test_should_do_nothing_when_the_setup_pr_is_a_draft():
    # Arrange: GitHub refuses to merge a draft, so "ready to merge" would be false (R1-15-4).
    github = FakeSetupGitHub(is_draft=True)
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.bodies) == ([], [])


def test_should_do_nothing_when_the_setup_pr_targets_another_base():
    # Arrange: only a PR into `main` is the Setup PR the User merges (R1-15-4).
    github = FakeSetupGitHub(base="staging")
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.bodies) == ([], [])


@pytest.mark.parametrize(("base", "announced"), [("idea/x", ["assign", "comment"]), ("main", [])])
def test_should_announce_only_a_setup_pr_into_the_configured_branch_when_main_branch_is_set(base, announced):
    # Arrange
    github = FakeSetupGitHub(base=base)
    target = _target(github=github, main_branch=MainBranch("idea/x"))

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == announced


@pytest.mark.parametrize("state", ["MERGED", "CLOSED"])
def test_should_stop_polling_when_the_setup_pr_is_merged_or_closed(state):
    # Arrange: the User merged or closed the PR; the run still holds its validated SHA until the sync.
    github = FakeSetupGitHub(pull=None, state=state)
    target = _target(runs=_validated_run(extra=[_move("validating", SHA, pr=PULL)]), github=github)

    # Act
    target.execute_loop()
    target.execute_loop()

    # Assert
    assert (github.find_pr_calls, github.calls) == (1, [])


def test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open():
    # Arrange: the run carries no `pr`; the loop saw the PR open and the next tick finds it gone (R2-15-3).
    github = FakeSetupGitHub()
    target = _target(github=github)

    # Act
    target.execute_loop()
    github.pull = None
    target.execute_loop()
    target.execute_loop()

    # Assert: the settle is the only barrier; a third tick adds no lookup.
    assert (github.find_pr_calls, github.calls) == (2, ["assign", "comment"])


def test_should_settle_on_the_marker_of_the_runs_pr_when_find_pr_answers_none():
    # Arrange: `read_pr` says OPEN but `find_pr` lists nothing; the marker on `run.pr` settles it (R3).
    github = FakeSetupGitHub(pull=None, state="OPEN")
    github.post_marker(f"setup-ready:{STORY}:{SHA}")
    target = _target(runs=_validated_run(extra=[_move("validating", SHA, pr=PULL)]), github=github)

    # Act
    target.execute_loop()
    target.execute_loop()

    # Assert
    assert (github.find_pr_calls, github.calls) == (1, [])


def test_should_settle_on_the_marker_when_a_restart_finds_the_pr_still_open():
    # Arrange: another process announced it; a fresh instance sees the marker and must not poll later.
    github = FakeSetupGitHub()
    github.post_marker(f"setup-ready:{STORY}:{SHA}")
    target = _target(github=github)

    # Act
    target.execute_loop()
    github.pull = None
    target.execute_loop()

    # Assert
    assert (github.find_pr_calls, github.calls) == (1, [])


def test_should_not_announce_again_when_a_settled_pr_reopens():
    # Arrange: the PR was announced, went away (settled), and came back (R2-15-6).
    github = FakeSetupGitHub()
    target = _target(github=github)

    # Act
    target.execute_loop()
    github.pull = None
    target.execute_loop()
    github.pull = PULL
    target.execute_loop()

    # Assert
    assert (github.calls, len(github.bodies), github.find_pr_calls) == (
        ["assign", "comment"],
        1,
        2,
    )


def test_should_do_nothing_when_the_newest_push_names_another_sha():
    # Arrange: only the push at the validated SHA names the PR head (R1-15-7).
    github = FakeSetupGitHub()
    target = _target(pushes=[_push(OTHER_SHA)], github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.looked_up, github.calls) == ([], [])


def test_should_assign_before_the_comment_when_the_pr_is_ready():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == ["assign", "comment"]


def test_should_retry_both_writes_when_the_assign_failed():
    # Arrange: nothing is commented after a failed assign, and the next loop posts once.
    github = FakeSetupGitHub()
    github.assign_failure = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the assign timed out")
    target = _target(github=github)

    # Act
    target.execute_loop()
    github.assign_failure = None
    target.execute_loop()

    # Assert
    assert github.calls == ["assign", "comment"]
    assert len(github.bodies) == 1


def test_should_skip_the_story_when_the_lab_holds_no_validator():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(sessions=[], github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == []


@pytest.mark.parametrize("state", ["claimed", "building"])
def test_should_hold_the_pr_as_a_draft_when_a_dev_repairs_the_story(state):
    # Arrange
    github = FakeSetupGitHub()
    target = _target(runs=_validated_run(extra=[_move(state)]), github=github)

    # Act
    target.execute_loop()
    target.execute_loop()

    # Assert
    [body] = github.bodies
    visible, _, _ = body.partition("<details>")
    assert "Please do not merge this pull request yet." in visible
    assert machine_words(body) == []
    assert f"key=setup-sent-back:{STORY}:{SHA}" in body
    assert (github.calls, github.assigned) == (["comment", "draft"], [])


def test_should_say_it_once_and_draft_again_when_the_first_draft_failed():
    # Arrange
    github = FakeSetupGitHub()
    github.draft_failure = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "GitHub is down")
    target = _target(runs=_validated_run(extra=[_move("claimed")]), github=github)
    target.execute_loop()
    github.draft_failure = None

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == ["comment", "draft"]


def test_should_lift_its_own_draft_and_announce_when_the_repaired_head_passed():
    # Arrange: the comment names the version that was sent back; the run is validated at a new one.
    github = FakeSetupGitHub(is_draft=True)
    github.post_marker(f"setup-sent-back:{STORY}:{BASELINE}")
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == ["ready", "assign", "comment"]
    assert "This pull request is ready. Please merge it." in github.bodies[-1]


def test_should_leave_the_draft_alone_when_the_user_made_it():
    # Arrange
    github = FakeSetupGitHub(is_draft=True)
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.is_draft) == ([], True)


def test_should_keep_the_hold_when_the_story_was_parked_after_it_was_sent_back():
    # Arrange: every result at the old version passed, but a repair began and no new version was validated.
    github = FakeSetupGitHub()
    moves = _validated_run(extra=[_move("claimed")])
    target = _target(runs=moves, github=github)
    target.execute_loop()
    target._records.paths[RUN_LOG].append(_move("parked"))

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.is_draft) == (["comment", "draft"], True)


def test_should_hold_the_pr_when_the_dev_already_pushed_a_repair():
    # Arrange
    github = FakeSetupGitHub(head="9" * 40)
    target = _target(runs=_validated_run(extra=[_move("building")]), github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == ["comment", "draft"]


def test_should_say_the_newest_state_when_one_version_is_sent_back_twice():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(github=github)
    target.execute_loop()

    # Act: sent back, validated again at the same version, and sent back again.
    for move in (_move("claimed"), _move("validating", SHA), _move("claimed")):
        target._records.paths[RUN_LOG].append(move)
        target.execute_loop()

    # Assert
    announce, hold = ["assign", "comment"], ["comment", "draft"]
    assert github.calls == [*announce, *hold, "ready", *announce, *hold]
    assert "Please do not merge this pull request yet." in github.bodies[-1]


def test_should_write_nothing_when_the_user_already_holds_the_sent_back_pr_as_a_draft():
    # Arrange
    github = FakeSetupGitHub(is_draft=True)
    target = _target(runs=_validated_run(extra=[_move("claimed")]), github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == []


def test_should_leave_the_users_draft_alone_when_an_earlier_hold_was_already_lifted():
    # Arrange: the runner held an older version and announced this one; then the User made the draft.
    github = FakeSetupGitHub(is_draft=True)
    github.post_marker(f"setup-sent-back:{STORY}:{BASELINE}")
    github.post_marker(f"setup-ready:{STORY}:{SHA}")
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.is_draft) == ([], True)
