"""The Blueprint Change sections of the PO and Architect skills are the procedure they follow (Story 3.7)."""

import pytest

from celestia.shared.files.repositories.po_skill_section import SKILL, section

ARCHITECT_SKILL = SKILL.parents[1] / "factory-architect" / "SKILL.md"

SHARED_PR_STEPS = [
    "One open Blueprint Change PR per grade.",
    "refuses a second one of your Role and grade (`CF101`)",
    "A change of another grade gets its own PR",
    "Keep one grade in one PR",
    'say "a Story waits"',
    "start a new `blueprint/<slug>` branch from `origin/main`",
    "undo one change of a merged PR",
]

PO_STEPS = [
    "`bmad-correct-course`",
    "`blueprint/<slug>`",
    "`$CELESTIA_BLUEPRINT_INTENT`",
    "`$CELESTIA_BLUEPRINT_PRD`",
    "`$CELESTIA_HOLDOUTS/**`",
    "`CF202`",
    "`kind: blueprint`",
    "`main`",
    "tell the Operations Director",
    "conflict with the User's direction",
    "`celestia pr close`",
    "Never argue past the User's direction",
    "After each new commit",
    "Never put holdout text in that message",
    "The grade of the PR says who merges it",
    "so keep such a file out of the PR",
    "`silver_approver` and `bronze_approver`",
    "`Manual`",
    "write-only",
    "blocks only the Stories that need",
    "`blueprint_refs`",
    "one Plan PR",
]

ARCHITECT_STEPS = [
    "`higher`",
    "`bmad-architecture`",
    "Blueprint Change PR",
    "`bmad-correct-course`",
    "`blueprint/<slug>`",
    "`$CELESTIA_BLUEPRINT_ARCHITECTURE`",
    "`$CELESTIA_BLUEPRINT_DESIGN`",
    "`CF202`",
    "`kind: blueprint`",
    "tell the Operations Director",
    "conflict with the User's direction",
    "`celestia pr close`",
    "Never argue past the User's direction",
    "After each new commit",
    "The grade of the PR says who merges it",
    "so keep such a file out of the PR",
    "`gold_approver`",
    "`silver_approver`",
    "`Manual`",
    "is scope: ask the PO",
]


def test_should_name_every_blueprint_change_rule_when_the_po_reads_its_section():
    # Arrange
    blueprint_section = section("### Blueprint changes")

    # Act
    missing = [step for step in PO_STEPS if step not in blueprint_section]

    # Assert
    assert missing == []


def test_should_name_every_design_answer_rule_when_the_architect_reads_its_section():
    # Arrange
    design_section = section("## Answer a design question", ARCHITECT_SKILL)

    # Act
    missing = [step for step in ARCHITECT_STEPS if step not in design_section]

    # Assert
    assert missing == []


@pytest.mark.parametrize(
    ("heading", "skill"),
    [("### Blueprint changes", SKILL), ("## Answer a design question", ARCHITECT_SKILL)],
    ids=["the PO", "the Architect"],
)
def test_should_name_the_one_open_pr_rules_when_an_author_reads_its_section(heading, skill):
    # Arrange
    prose = " ".join(section(heading, skill).split())

    # Act
    missing = [step for step in SHARED_PR_STEPS if step not in prose]

    # Assert
    assert missing == []
