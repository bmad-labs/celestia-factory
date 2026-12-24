"""FR-32: the Readiness Grade of `staging`, from one yes/no answer per check.

The grade is the highest tier whose checks all pass, and `failed_checks` lists every check that answered
no, across every tier. A check with no answer does not pass: a repo the runner could not read is not
ready. The App Validator proves the app start on its first run; `app-start` only proves a command is set
(D28).
"""

from collections.abc import Mapping
from dataclasses import dataclass

BRONZE_CHECKS = ("readme", "gitignore", "blueprint")
SILVER_CHECKS = ("ci-workflow", "pr-template", "app-start")
GOLD_CHECKS = ("ci-green", "holdouts-on-staging")
CHECKS = (*BRONZE_CHECKS, *SILVER_CHECKS, *GOLD_CHECKS)
# Highest first. Bronze is the lowest grade a repo can get, so it is also the answer for a repo that
# passes no check at all.
TIERS = (
    ("gold", CHECKS),
    ("silver", (*BRONZE_CHECKS, *SILVER_CHECKS)),
    ("bronze", BRONZE_CHECKS),
)
# Bronze is lowest. The readiness loop asks whether one grade is below or above the last one, so the
# order is one fact, not a comparison of names repeated at each call.
TIER_RANK = {"bronze": 0, "silver": 1, "gold": 2}


@dataclass(frozen=True)
class ReadinessGrade:
    """One grade and the checks that answered no, in tier order."""

    grade: str
    failed_checks: tuple[str, ...]


def readiness_grade(answers: Mapping[str, bool]) -> ReadinessGrade:
    """The highest tier whose checks all pass, and every check that answered no."""
    failed = tuple(check for check in CHECKS if not answers.get(check, False))
    grade = next((name for name, checks in TIERS if not any(check in failed for check in checks)), "bronze")
    return ReadinessGrade(grade, failed)


def tier_rank(grade: str) -> int:
    """Where a grade sits: bronze 0, silver 1, gold 2. An unknown name ranks as bronze."""
    return TIER_RANK.get(grade, TIER_RANK["bronze"])


def dropped(previous: str | None, grade: str) -> bool:
    """True when this grade is below the last one; a first grade dropped from nothing."""
    return previous is not None and tier_rank(grade) < tier_rank(previous)
