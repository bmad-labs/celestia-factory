from dataclasses import replace
from types import SimpleNamespace

import pytest

from celestia.shared.domain.rules.blueprint_review import (
    BlueprintReview,
    changes_blueprint,
    diagram_problem,
    review_at,
    review_key,
    review_path,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
P = DEFAULT_LAYOUT.planning_artifacts
FITS = BlueprintReview(
    "fits",
    "A <b>lock</b> had no end.",
    "A lock ends after <15> minutes.",
    "You <asked> for it.",
    "flowchart LR\n    A --> B",
)
CONFLICT = replace(FITS, result="conflicts", conflicts_with="The User keeps <one> sign-in page.")


@pytest.mark.parametrize("review", [FITS, CONFLICT], ids=["fits", "conflicts"])
def test_should_read_the_same_review_back_when_it_was_recorded(review):
    # Arrange
    documents = {f"blueprint-reviews/141/{SHA}.json": {"kind": "blueprint.review", **review.recorded()}}
    snapshots = SimpleNamespace(read=documents.get)

    # Act
    stored = review_at(snapshots, 141, SHA)

    # Assert
    assert stored == review


def test_should_answer_no_review_when_the_head_moved():
    # Arrange
    documents = {review_path(141, SHA): FITS.recorded()}
    snapshots = SimpleNamespace(read=documents.get)

    # Act
    stored = review_at(snapshots, 141, "b" * 40)

    # Assert
    assert stored is None


def test_should_show_the_summary_and_the_picture_when_the_change_fits():
    # Arrange
    target = FITS

    # Act
    text = target.text

    # Assert
    assert text == (
        "**This change fits your direction.**\n\n"
        "**Before:** A &lt;b>lock&lt;/b> had no end.\n\n"
        "**Now:** A lock ends after &lt;15> minutes.\n\n"
        "**Why:** You &lt;asked> for it.\n\n"
        "```mermaid\nflowchart LR\n    A --> B\n```"
    )


def test_should_name_what_it_conflicts_with_when_the_change_conflicts():
    # Arrange
    target = CONFLICT

    # Act
    text = target.text

    # Assert
    assert text.splitlines()[0] == (
        "**This change conflicts with your direction:** The User keeps &lt;one> sign-in page."
    )


def test_should_name_the_pr_and_the_short_sha_when_the_comment_needs_a_key():
    # Arrange
    target = review_key

    # Act
    key = target(141, SHA)

    # Assert
    assert key == "blueprint-review:141:3f9a1c2b7d4e"


@pytest.mark.parametrize(
    ("diagram", "words"),
    [
        ("flowchart LR\n    A --> B", None),
        ("sequenceDiagram\n    A->>B: hi", None),
        ("stateDiagram-v2\n    [*] --> Open", None),
        ("erDiagram\n    USER ||--o{ LOCK : has", None),
        ("```mermaid\nflowchart LR\n```", "code fence"),
        ("flowchart LR\n    A --> B\n```\n@octocat", "code fence"),
        ("pie\n    title Pets", "kind of diagram"),
        ("flowcharts LR\n    A --> B", "kind of diagram"),
        ("%% a note\nflowchart LR", "kind of diagram"),
        ("A --> B", "kind of diagram"),
        ("", "kind of diagram"),
    ],
)
def test_should_refuse_the_diagram_when_its_form_is_wrong(diagram, words):
    # Arrange
    target = diagram_problem

    # Act
    problem = target(diagram)

    # Assert
    assert (problem is None) if words is None else (words in problem)


@pytest.mark.parametrize(
    ("branch", "path", "expected"),
    [
        ("blueprint/lock", f"{P}/design/login.md", True),
        ("blueprint/lock", f"{P}/intent/intent.md", True),
        ("blueprint/lock", f"{P}/sprint-change-proposal-2026-12-30-lock.md", True),
        ("blueprint/lock", "src/app.py", False),
        ("story/3-1-login", f"{P}/design/login.md", True),
        ("story/3-1-login", f"{P}/sprint-change-proposal-2026-12-30-lock.md", False),
        ("story/3-1-login", "src/app.py", False),
    ],
)
def test_should_answer_whether_the_pr_changes_the_blueprint_when_its_paths_are_read(branch, path, expected):
    # Arrange
    target = changes_blueprint

    # Act
    answer = target(branch, ("README.md", path), DEFAULT_LAYOUT)

    # Assert
    assert answer is expected
