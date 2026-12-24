"""The Blueprint Change sections of the PO and Architect skills are the procedure they follow (Story 3.7)."""

from celestia.shared.files.repositories.po_skill_section import SKILL, section

ARCHITECT_SKILL = SKILL.parents[1] / "factory-architect" / "SKILL.md"

PO_STEPS = [
    "`bmad-correct-course`",
    "`blueprint/<slug>`",
    "`$CELESTIA_BLUEPRINT_INTENT`",
    "`$CELESTIA_BLUEPRINT_PRD`",
    "`$CELESTIA_HOLDOUTS/**`",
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
    "`$CELESTIA_BLUEPRINT_ARCHITECTURE`",
    "`$CELESTIA_BLUEPRINT_DESIGN`",
    "`CF202`",
    "`kind: blueprint`",
    "tell the Operations Director",
    "`Manual`",
    "`director_merges_proposals`",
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
