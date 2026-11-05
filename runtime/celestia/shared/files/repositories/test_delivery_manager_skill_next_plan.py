"""Story 6.5: the Delivery Manager claims on; the runner rings the PO for the next plan (AD-20)."""

from pathlib import Path

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Labs"


def test_should_say_the_runner_rings_the_po_when_the_claimed_story_ends_its_unit():
    # Arrange
    text = " ".join(section(SECTION, DM_SKILL).split())

    # Act
    says = all(
        phrase in text
        for phrase in (
            "When the Story you claim is the last of its work unit",
            "the runner rings the PO Agent to open the next unit's Plan PR",
            "do not wait for it and do not open the plan yourself",
        )
    )

    # Assert
    assert says is True
