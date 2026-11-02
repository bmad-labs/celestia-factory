"""The Blueprint Change sections of the PO and Architect skills are the procedure they follow (Story 3.7)."""

from celestia.shared.files.repositories.po_skill_section import SKILL, section

ARCHITECT_SKILL = SKILL.parents[1] / "factory-architect" / "SKILL.md"

PO_STEPS = [
    "`bmad-correct-course`",
    "`blueprint/<slug>`",
    "`.ai-aftifacts/planning-artifacts/intent/**`",
    "`.ai-aftifacts/planning-artifacts/prds/**`",
    "`.ai-aftifacts/planning-artifacts/holdouts/**`",
    "`CF202`",
    "`kind: blueprint`",
    "`main`",
    "Only the User merges",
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
    "`architecture/**`",
    "`design/**`",
    "`CF202`",
    "`kind: blueprint`",
    "Only the User merges",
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
