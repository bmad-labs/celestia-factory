import pytest

from celestia.shared.domain.rules.readiness_grade import (
    CHECKS,
    TIER_RANK,
    ReadinessGrade,
    dropped,
    readiness_grade,
    tier_rank,
)

ALL_PASS = dict.fromkeys(CHECKS, True)
# The two Gold checks, which the runner does not prove yet: the App Validator's results carry them.
GOLD_UNPROVEN = ("ci-green", "holdouts-on-staging")


def _answers(**no):
    """Every check passes, except the ones named: `_answers(**{"ci-workflow": False})`."""
    return {**ALL_PASS, **no}


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        (ALL_PASS, ReadinessGrade("gold", ())),
        (_answers(**{"ci-green": False}), ReadinessGrade("silver", ("ci-green",))),
        (_answers(**dict.fromkeys(GOLD_UNPROVEN, False)), ReadinessGrade("silver", GOLD_UNPROVEN)),
        (_answers(**{"app-start": False}), ReadinessGrade("bronze", ("app-start",))),
        (_answers(readme=False), ReadinessGrade("bronze", ("readme",))),
        (
            _answers(**dict.fromkeys(("readme", "gitignore", "blueprint"), False)),
            ReadinessGrade("bronze", ("readme", "gitignore", "blueprint")),
        ),
        (
            _answers(**{"pr-template": False, "ci-green": False}),
            ReadinessGrade("bronze", ("pr-template", "ci-green")),
        ),
        (dict.fromkeys(CHECKS, False), ReadinessGrade("bronze", CHECKS)),
        ({}, ReadinessGrade("bronze", CHECKS)),
    ],
    ids=[
        "every-check-passes",
        "gold-ci-only",
        "gold-unproven",
        "silver-app-start",
        "bronze-readme",
        "bronze-every-bronze-check",
        "one-of-each-tier",
        "every-check-fails",
        "no-answer-at-all",
    ],
)
def test_should_name_the_highest_tier_and_every_failed_check_when_the_answers_are_graded(answers, expected):
    # Arrange
    target = readiness_grade

    # Act
    result = target(answers)

    # Assert
    assert result == expected


def test_should_rank_bronze_below_silver_below_gold_when_the_tiers_are_compared():
    # Arrange
    target = (TIER_RANK, tier_rank)

    # Act
    ranks = (target[0]["bronze"], target[0]["silver"], target[0]["gold"])

    # Assert
    assert ranks == (0, 1, 2)
    assert [target[1](grade) for grade in ("bronze", "silver", "gold")] == [0, 1, 2]
    assert target[1]("platinum") == 0


@pytest.mark.parametrize(
    ("previous", "grade", "expected"),
    [
        ("gold", "silver", True),
        ("gold", "bronze", True),
        ("silver", "bronze", True),
        ("silver", "silver", False),
        ("silver", "gold", False),
        (None, "bronze", False),
    ],
    ids=[
        "gold-to-silver",
        "gold-to-bronze",
        "silver-to-bronze",
        "same-tier",
        "a-rise-is-not-a-drop",
        "no-earlier-grade",
    ],
)
def test_should_answer_whether_the_grade_dropped_when_the_last_grade_is_known(previous, grade, expected):
    # Arrange
    target = dropped

    # Act
    result = target(previous, grade)

    # Assert
    assert result is expected
