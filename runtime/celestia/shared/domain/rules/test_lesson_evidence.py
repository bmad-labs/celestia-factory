import pytest

from celestia.shared.domain.rules.lesson_evidence import (
    DECISION,
    ISSUE,
    PULL,
    all_checks_passed,
    evidence_links,
)
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.github_repo import GitHubRepo

REPO = GitHubRepo("acme", "shop")
DECISION_ID = "0199a6f0-0300-7000-8000-000000000300"


def test_should_read_a_decision_id_an_issue_and_a_pr_in_the_order_they_appear():
    # Arrange
    text = (
        f"A decision {DECISION_ID}, an issue https://github.com/acme/shop/issues/57, "
        "and a pull request https://github.com/acme/shop/pull/42."
    )

    # Act
    links = evidence_links(text, REPO)

    # Assert
    assert [(link.kind, link.number) for link in links] == [
        (DECISION, None),
        (ISSUE, 57),
        (PULL, 42),
    ]
    assert links[0].text == DECISION_ID


def test_should_leave_out_a_url_of_another_repo_when_the_links_are_read():
    # Arrange
    text = "https://github.com/other/repo/pull/42 and https://github.com/acme/shop/issues/57"

    # Act
    links = evidence_links(text, REPO)

    # Assert
    assert [(link.kind, link.number) for link in links] == [(ISSUE, 57)]


@pytest.mark.parametrize(
    "text",
    [
        "See `/workspace/.factory/decisions.jsonl`, row three.",
        "The UUID 0199a6f0-0300-4000-8000-000000000300 is version 4, not a Decision Record.",
        "No link at all.",
    ],
)
def test_should_read_no_evidence_when_the_text_names_a_path_or_no_uuid7(text):
    # Arrange
    target = text

    # Act
    links = evidence_links(target, REPO)

    # Assert
    assert links == ()


@pytest.mark.parametrize(
    ("runs", "expected"),
    [
        ([], False),
        ([CheckRun("ci", "completed", "success")], True),
        ([CheckRun("ci", "completed", "success"), CheckRun("lint", "completed", "skipped")], True),
        ([CheckRun("ci", "completed", "success"), CheckRun("lint", "completed", "neutral")], True),
        ([CheckRun("ci", "completed", "success"), CheckRun("lint", "completed", "failure")], False),
        ([CheckRun("ci", "in_progress", None)], False),
        ([CheckRun("ci", "completed", None)], False),
    ],
)
def test_should_pass_only_finished_successful_checks_when_the_runs_are_judged(runs, expected):
    # Arrange
    target = runs

    # Act
    passed = all_checks_passed(target)

    # Assert
    assert passed is expected


def test_should_pass_when_a_failed_check_has_a_newer_green_attempt():
    # Arrange
    runs = (
        CheckRun("ci", "completed", "failure", 41),
        CheckRun("ci", "completed", "success", 42),
    )

    # Act
    passed = all_checks_passed(runs)

    # Assert
    assert passed is True
