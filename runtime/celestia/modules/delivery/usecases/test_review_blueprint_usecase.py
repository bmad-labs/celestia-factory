from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.models.requests.review_blueprint_request import ReviewBlueprintRequest
from celestia.modules.delivery.usecases.review_blueprint_usecase import ReviewBlueprintUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import IssueComment, PullRequestState
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.schema_files import bundled_schema
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 12, 30, 9, 0, tzinfo=UTC)
PR = 141
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
PATH = f"blueprint-reviews/{PR}/{SHA}.json"
KEY = f"blueprint-review:{PR}:3f9a1c2b7d4e"
DIRECTOR = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
P = DEFAULT_LAYOUT.planning_artifacts
DESIGN = f"{P}/design/login.md"
PRD = f"{P}/prds/prd.md"
RECORD_ID = "0199a6f0-0400-7000-8000-000000000400"
OPEN = PullRequestState(
    PR, "https://github.com/acme/shop/pull/141", SHA, "blueprint/lock", "main", "OPEN", None, "Lock"
)
BLUEPRINT = replace(OPEN, by_factory=True)
STORY = replace(BLUEPRINT, head_branch="story/3-1-login", base_branch="staging")
PARAMS = {
    "request_id": "operations-director:blueprint-review:141:3f9a1c2b7d4e",
    "pr": PR,
    "sha": SHA,
    "result": "fits",
    "before": "A lock had no end.",
    "after": "A lock ends after 15 minutes.",
    "why": "The PRD asks for a lock that ends without help.",
    "diagram": "flowchart LR\n    A --> B",
}
CONFLICT = {"result": "conflicts", "conflicts_with": "The User keeps one sign-in page."}


class FakeGitHub:
    def __init__(self, state=BLUEPRINT, paths=(DESIGN,)):
        self.state = state
        self.paths = paths
        self.comments = []
        self.edits = []
        self.edit_error = None
        self.labels = []
        self.comment_error = None
        self.label_error = None

    def read_pr(self, number):
        return self.state

    def pull_paths(self, number):
        return self.paths

    def bot_login(self):
        return "celestia-factory[bot]"

    def pull_comments(self, number):
        return tuple(self.comments)

    def comment(self, number, body):
        if self.comment_error is not None:
            raise self.comment_error
        self.add("celestia-factory", body)
        return SimpleNamespace(url=self.comments[-1].url)

    def edit_comment(self, comment_id, body):
        if self.edit_error is not None:
            raise self.edit_error
        [index] = [index for index, comment in enumerate(self.comments) if comment.id == comment_id]
        self.edits.append(comment_id)
        self.comments[index] = replace(self.comments[index], body=body)
        return SimpleNamespace(url=self.comments[index].url)

    def add(self, author, body):
        number = len(self.comments) + 1
        url = f"https://github.com/acme/shop/pull/{PR}#issuecomment-{number}"
        self.comments.append(IssueComment(number, author, NOW, url, body))

    def set_grade_label(self, number, grade):
        if self.label_error is not None:
            raise self.label_error
        self.labels.append((number, grade))


class World:
    def __init__(self, state=BLUEPRINT, paths=(DESIGN,)):
        self.github = FakeGitHub(state, paths)
        self.documents = {}
        config = SimpleNamespace(factory=SimpleNamespace(user_github_login="octocat"))
        self.target = ReviewBlueprintUseCase(
            self.github,
            SimpleNamespace(read=self.documents.get, replace=self.documents.__setitem__),
            SimpleNamespace(sessions=dict),
            SimpleNamespace(load=lambda: config),
            lambda: NOW,
            layout=DEFAULT_LAYOUT,
        )

    def review_head(self, head, **changes):
        self.github.state = replace(self.github.state, head_sha=head)
        return self.review(sha=head, **changes)

    def review(self, **changes):
        params = {name: value for name, value in (PARAMS | changes).items() if value is not None}
        return self.target.execute(ReviewBlueprintRequest.from_params(params, DIRECTOR)).to_data()


def test_should_record_the_review_comment_once_and_answer_the_grade_when_the_change_fits():
    # Arrange
    world = World()

    # Act
    answer = world.review()

    # Assert
    [comment] = world.github.comments
    assert answer == {"pr": PR, "sha": SHA, "url": comment.url, "grade": "gold"}
    assert "**Now:** A lock ends after 15 minutes." in comment.body
    assert "```mermaid\nflowchart LR\n    A --> B\n```" in comment.body
    assert f"<!-- factory-agent=operations-director; key={KEY} -->" in comment.body
    assert world.documents[PATH]["kind"] == "blueprint.review"
    assert world.github.labels == [(PR, "gold")]


@pytest.mark.parametrize("changes", [{}, CONFLICT], ids=["fits", "conflicts"])
def test_should_write_a_record_the_schema_accepts_when_a_review_is_written(changes):
    # Arrange
    world = World()
    schema = bundled_schema("02-factory-records/blueprint.review.schema.json")

    # Act
    world.review(**changes)

    # Assert
    assert JsonschemaValidator().first_violation(world.documents[PATH], schema) is None


def test_should_answer_the_grade_of_the_files_when_a_higher_part_changes():
    # Arrange
    world = World(paths=(DESIGN, PRD))

    # Act
    answer = world.review()

    # Assert
    assert (answer["grade"], world.github.labels) == ("silver", [(PR, "silver")])


def test_should_make_the_pr_bronze_and_name_the_conflict_when_the_change_conflicts():
    # Arrange
    world = World()

    # Act
    answer = world.review(**CONFLICT)

    # Assert
    assert (answer["grade"], world.github.labels) == ("bronze", [(PR, "bronze")])
    assert (
        "conflicts with your direction:** The User keeps one sign-in page." in world.github.comments[0].body
    )


@pytest.mark.parametrize("changes", [{}, CONFLICT], ids=["fits", "conflicts"])
def test_should_answer_no_grade_and_set_no_label_when_the_pr_is_of_a_story(changes):
    # Arrange
    world = World(STORY)

    # Act
    answer = world.review(**changes)

    # Assert
    assert "grade" not in answer
    assert (len(world.github.comments), world.github.labels) == (1, [])
    assert PATH in world.documents


@pytest.mark.parametrize(
    ("state", "paths", "words"),
    [
        (replace(BLUEPRINT, state="CLOSED"), (DESIGN,), "is closed"),
        (replace(BLUEPRINT, state="MERGED"), (DESIGN,), "is merged"),
        (replace(BLUEPRINT, head_sha="b" * 40), (DESIGN,), "is at bbbbbbbbbbbb"),
        (STORY, ("src/app.py",), "no Blueprint file, so it needs no review"),
        (BLUEPRINT, ("src/app.py",), "no Blueprint file, and does not belong on a `blueprint/` branch"),
    ],
    ids=["closed", "merged", "a moved head", "a Story PR with no Blueprint file", "a wrong branch"],
)
def test_should_refuse_and_write_nothing_when_the_pr_is_the_wrong_one(state, paths, words):
    # Arrange
    world = World(state, paths)

    # Act
    act = lambda: world.review()

    # Assert
    with pytest.raises(FactoryError, match=words) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (world.documents, world.github.comments, world.github.labels) == ({}, [], [])


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"diagram": "```mermaid\nflowchart LR\n```"}, "diagram"),
        ({"diagram": "pie\n    title Pets"}, "diagram"),
        ({"diagram": "flowchart LR\n    A[@octocat] --> B"}, "diagram"),
        ({"before": "@octocat asked."}, "before"),
        ({"after": "`code\n@octocat asked."}, "after"),
        ({"why": f"See {RECORD_ID}."}, "why"),
        ({"why": " \n "}, "why"),
        ({"before": "```@octocat asked."}, "before"),
        ({"after": "~~~ @octocat asked."}, "after"),
        (CONFLICT | {"conflicts_with": "```What @octocat said."}, "conflicts_with"),
        ({"why": f"``` {RECORD_ID}"}, "why"),
        ({"before": f"~~~{RECORD_ID}"}, "before"),
        (CONFLICT | {"conflicts_with": "What @octocat said."}, "conflicts_with"),
        ({"result": "conflicts"}, "conflicts_with"),
        ({"conflicts_with": "The User keeps one sign-in page."}, "conflicts_with"),
    ],
)
def test_should_name_the_field_and_write_nothing_when_a_text_is_wrong(changes, field):
    # Arrange
    world = World()

    # Act
    act = lambda: world.review(**changes)

    # Assert
    with pytest.raises(FactoryError, match=field) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (world.documents, world.github.comments) == ({}, [])


@pytest.mark.parametrize("request_id", [PARAMS["request_id"], "operations-director:blueprint-review:again"])
def test_should_post_no_second_comment_when_the_same_review_comes_again(request_id):
    # Arrange
    world = World()
    first = world.review()
    stored = dict(world.documents)

    # Act
    second = world.review(request_id=request_id)

    # Assert
    assert second == first
    assert (len(world.github.comments), world.github.edits, world.documents) == (1, [], stored)


def test_should_keep_the_first_review_when_the_same_head_gets_another_one():
    # Arrange
    world = World()
    world.review()
    stored = dict(world.documents)

    # Act
    act = lambda: world.review(**CONFLICT)

    # Assert
    with pytest.raises(FactoryError, match="get a new commit on the PR and review the new head") as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert (len(world.github.comments), world.documents) == (1, stored)


def test_should_post_the_missing_comment_when_the_first_call_was_cut():
    # Arrange
    world = World()
    world.github.comment_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut")
    with pytest.raises(FactoryError, match="cut"):
        world.review()
    recorded = PATH in world.documents
    world.github.comment_error = None

    # Act
    answer = world.review()

    # Assert
    assert recorded
    assert [comment.url for comment in world.github.comments] == [answer["url"]]


def test_should_post_the_stored_review_once_when_the_retry_of_a_cut_call_has_other_words():
    # Arrange
    world = World()
    world.github.comment_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut")
    with pytest.raises(FactoryError, match="cut"):
        world.review()
    world.github.comment_error = None

    # Act
    codes = []
    for _ in range(2):
        with pytest.raises(FactoryError) as raised:
            world.review(after="A lock ends after one hour.")
        codes.append(raised.value.error_code)

    # Assert
    [comment] = world.github.comments
    assert codes == [ErrorCode.REQUEST_ID_REUSED] * 2
    assert "**Now:** A lock ends after 15 minutes." in comment.body


def test_should_set_no_label_when_the_factory_did_not_open_the_pr():
    # Arrange
    world = World(replace(BLUEPRINT, by_factory=False))

    # Act
    answer = world.review()

    # Assert
    assert (answer["grade"], len(world.github.comments), world.github.labels) == ("gold", 1, [])


def test_should_post_its_own_comment_when_another_account_wrote_the_marker():
    # Arrange
    world = World()
    world.github.add("octocat", f"<!-- factory-agent=operations-director; key={KEY} -->")

    # Act
    world.review()

    # Assert
    assert [comment.author for comment in world.github.comments] == ["octocat", "celestia-factory"]


def test_should_show_the_last_review_in_the_one_comment_when_the_head_moved_twice():
    # Arrange
    world = World()
    first = world.review()
    world.review_head("b" * 40)

    # Act
    last = world.review_head("c" * 40, after="A lock ends after one hour.")

    # Assert
    [comment] = world.github.comments
    assert sorted(world.documents) == [
        f"blueprint-reviews/{PR}/{sha}.json" for sha in (SHA, "b" * 40, "c" * 40)
    ]
    assert last["url"] == first["url"] == comment.url
    assert "**Now:** A lock ends after one hour." in comment.body
    assert comment.body.endswith(
        f"<!-- factory-agent=operations-director; key=blueprint-review:{PR}:{'c' * 12} -->"
    )
    assert "A lock ends after 15 minutes." not in comment.body


def test_should_show_the_stored_review_again_when_the_head_goes_back():
    # Arrange
    world = World()
    world.review()
    world.review_head("b" * 40, after="A lock ends after one hour.")

    # Act
    world.review_head(SHA)

    # Assert
    [comment] = world.github.comments
    assert "**Now:** A lock ends after 15 minutes." in comment.body
    assert KEY in comment.body


def test_should_show_the_new_review_when_the_call_is_repeated_after_a_failed_edit():
    # Arrange
    world = World()
    world.review()
    head = "b" * 40
    world.github.edit_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut")
    with pytest.raises(FactoryError, match="cut"):
        world.review_head(head, after="A lock ends after one hour.")
    recorded = f"blueprint-reviews/{PR}/{head}.json" in world.documents
    world.github.edit_error = None

    # Act
    world.review_head(head, after="A lock ends after one hour.")

    # Assert
    [comment] = world.github.comments
    assert recorded
    assert "**Now:** A lock ends after one hour." in comment.body
    assert comment.body.endswith(f"key=blueprint-review:{PR}:{'b' * 12} -->")


def test_should_name_the_reviewed_commit_in_a_closed_block_when_the_review_is_shown():
    # Arrange
    world = World()

    # Act
    world.review()

    # Assert
    visible, _, block = world.github.comments[0].body.partition("<details>")
    assert "```mermaid" in visible
    assert SHA[:12] not in visible
    assert f"- Reviewed commit: `{SHA[:12]}`" in block


def test_should_edit_the_newest_review_when_the_head_goes_back_to_one_an_older_comment_shows():
    # Arrange
    world = World()
    for sha in (SHA[:12], "b" * 12):
        world.github.add(
            "celestia-factory",
            f"Old\n\n<!-- factory-agent=operations-director; key=blueprint-review:{PR}:{sha} -->",
        )

    # Act
    answer = world.review()

    # Assert
    newest = world.github.comments[1]
    assert (len(world.github.comments), world.github.edits, answer["url"]) == (2, [2], newest.url)
    assert "**Now:** A lock ends after 15 minutes." in newest.body
    assert KEY in newest.body


def test_should_edit_the_newest_review_when_an_older_release_left_one_comment_per_head():
    # Arrange
    world = World()
    for sha in ("a" * 12, "b" * 12):
        world.github.add(
            "celestia-factory",
            f"Old\n\n<!-- factory-agent=operations-director; key=blueprint-review:{PR}:{sha} -->",
        )

    # Act
    world.review()

    # Assert
    assert (len(world.github.comments), world.github.edits) == (2, [2])


@pytest.mark.parametrize(
    ("author", "body"),
    [
        (
            "octocat",
            f"Mine\n\n<!-- factory-agent=operations-director; key=blueprint-review:{PR}:{'a' * 12} -->",
        ),
        (
            "celestia-factory",
            f"Other\n\n<!-- factory-agent=operations-director; key=blueprint-review:7:{'a' * 12} -->",
        ),
        (
            "celestia-factory",
            f"See `; key=blueprint-review:{PR}:{'a' * 12}`.\n\n<!-- factory-agent=review-lead; key=comment:pr -->",
        ),
        (
            "celestia-factory",
            f"See <!-- factory-agent=operations-director; key={KEY} -->\n\n<!-- factory-agent=po; key=comment:pr -->",
        ),
    ],
    ids=["another account", "another PR", "a quoted marker", "the quoted marker of this head"],
)
def test_should_edit_nothing_when_the_comment_is_no_review_of_the_factory(author, body):
    # Arrange
    world = World()
    world.github.add(author, body)

    # Act
    world.review()

    # Assert
    assert (len(world.github.comments), world.github.edits) == (2, [])
    assert world.github.comments[0].body == body


def test_should_answer_when_github_refuses_the_grade_label():
    # Arrange
    world = World()
    world.github.label_error = FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403")

    # Act
    answer = world.review()

    # Assert
    assert answer["grade"] == "gold"
