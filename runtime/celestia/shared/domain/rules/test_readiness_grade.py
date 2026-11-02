import pytest

from celestia.shared.domain.rules.readiness_grade import (
    CHECKS,
    ReadinessGrade,
    readiness_grade,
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
