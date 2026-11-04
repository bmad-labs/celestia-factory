"""The Dev Agent skill's Boot is the order `epics.md:1282-1283` asks for: note first, then `building`."""

from pathlib import Path

from celestia.shared.files.repositories.po_skill_section import section

DEV_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-dev" / "SKILL.md"

BOOT_STEPS = [
    "`celestia records tail --record handover --n 1`",
    "`celestia run set`",
    "`to: building`",
    "`celestia memory list`",
    "`SendMessage`",
]


def test_should_name_the_building_move_after_the_handover_note_when_the_dev_reads_its_boot():
    # Arrange
    boot = section("## Boot", DEV_SKILL)

    # Act
    missing = [step for step in BOOT_STEPS if step not in boot]

    # Assert
    assert missing == []


def test_should_move_the_run_after_the_handover_note_when_the_dev_boots():
    # Arrange
    boot = section("## Boot", DEV_SKILL)

    # Act
    note = boot.index("`celestia records tail --record handover --n 1`")
    move = boot.index("`celestia run set`")

    # Assert
    assert note < move


def test_should_read_the_delivery_managers_note_when_the_story_came_back_from_review():
    # Arrange
    boot = " ".join(section("## Boot", DEV_SKILL).split())
    expected = [
        "`celestia records tail --record handover --agent-id delivery-manager --n 5`",
        "the newest note whose `story_id` is yours",
        "It holds your fix list",
    ]

    # Act
    missing = [wording for wording in expected if wording not in boot]

    # Assert
    assert missing == []
