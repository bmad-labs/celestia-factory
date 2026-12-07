from datetime import UTC, datetime
from types import SimpleNamespace

from celestia.modules.delivery.usecases.announce_setup_ready_usecase import AnnounceSetupReadyUseCase
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.sessions.usecases.fakes import FakeRegistry
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.types.github_objects import PullRequest, PullRequestState

NOW = datetime(2026, 12, 6, 2, 35, tzinfo=UTC)
STORY = "todo-cli.setup-readme"
OTHER = "todo-cli.1"
LAB = "lab-1"
BASELINE = "0496f85a1b2c3d4e5f60718293a4b5c6d7e8f901"
SHA = "42452415a1b2c3d4e5f60718293a4b5c6d7e8f90"
BRANCH = "setup/add-readme"
LOGIN = "tannt"
PULL = 80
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
    """The PR writes as the loop makes them, recording the call order and the posted bodies."""

    def __init__(self, state: str = "OPEN", head: str = SHA):
        self.state = state
        self.head = head
        self.calls: list[str] = []
        self.bodies: list[str] = []
        self.assigned: list[tuple[int, str]] = []

    def find_pr(self, branch: str) -> PullRequest | None:
        return PullRequest(PULL, f"https://github.com/acme/shop/pull/{PULL}")

    def read_pr(self, number: int) -> PullRequestState:
        return PullRequestState(
            number,
            f"https://github.com/acme/shop/pull/{PULL}",
            self.head,
            BRANCH,
            "main",
            self.state,
            None,
            "The setup",
        )

    def find_comment(self, number: int, key: str, review_thread: bool):
        return object() if any(key in body for body in self.bodies) else None

    def assign(self, number: int, login: str) -> None:
        self.calls.append("assign")
        self.assigned.append((number, login))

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


def _move(state, sha=None):
    fields = {"story_id": STORY, "from": None, "to": state, "lab_id": LAB}
    if sha is not None:
        fields["sha"] = sha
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


def _validated_run():
    return [_move("claimed", BASELINE), _move("validating", SHA)]


def _target(
    runs=None,
    stories=None,
    sessions=None,
    github=None,
    pushes=None,
    holdouts=None,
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
    target = AnnounceSetupReadyUseCase(
        records,
        FakeRegistry([validator] if sessions is None else sessions),
        StubPlan([_story()] if stories is None else stories),
        FakeConfig(),
        github or FakeSetupGitHub(),
        lambda: NOW,
    )
    return target


def test_should_assign_the_user_and_comment_once_when_setup_readme_passed_at_42452415():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(github=github)

    # Act
    target.execute_loop()
    target.execute_loop()

    # Assert
    assert github.assigned == [(PULL, LOGIN)]
    [body] = github.bodies
    assert "Validated at 42452415a1b2" in body
    assert f"key=setup-ready:{STORY}:{SHA}" in body
    assert github.calls == ["assign", "comment"]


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
    github = FakeSetupGitHub(head="7e6d5c4b3a29182736455463728190a0b1c2d3e4")
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert (github.calls, github.bodies) == ([], [])


def test_should_assign_before_the_comment_when_the_pr_is_ready():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == ["assign", "comment"]


def test_should_skip_the_story_when_the_lab_holds_no_validator():
    # Arrange
    github = FakeSetupGitHub()
    target = _target(sessions=[], github=github)

    # Act
    target.execute_loop()

    # Assert
    assert github.calls == []
