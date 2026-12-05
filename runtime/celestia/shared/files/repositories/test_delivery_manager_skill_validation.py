"""Story 4.7: the Delivery Manager relays an `in-review` build result to the Lab's App Validator.

`epics.md:1359-1360` and the leader's answer B (2026-11-04) put the relay in the DM skill: the runner
rings the DM, and the DM sends one `SendMessage` to the Validator the Lab created.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Validate a Story"


def _prose(validation: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(validation.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`build-result`",
        "`in-review`",
        "`SendMessage`",
        "the result's `head`",
        "`celestia records show`",
        "Its `ref`",
        "`--id <ref>`",
        "take the `head` and the `status`",
        "`validator_name`",
        "`validator_pronouns`",
        "when the row holds no pronoun, use `they/them` and never a guess",
        "`lab.created`",
        "--record run-state",
        "`lab_id`",
        "--record labs",
        "contacts set",
        "`may_message`",
    ],
)
def test_should_name_the_relay_when_the_dm_reads_the_validation_section(wording):
    # Arrange
    validation = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in validation

    # Assert
    assert missing is False


def test_should_relay_to_the_lab_that_holds_the_story_when_two_labs_are_open():
    # Arrange
    validation = _prose(section(SECTION, DM_SKILL))
    expected = (
        "the newest Lab is not always the one that holds the Story",
        "the `lab.created` row whose `lab_id` matches",
        "keeps that `lab_id` on the newest record",
    )

    # Act
    missing = [wording for wording in expected if wording not in validation]

    # Assert
    assert missing == []


def test_should_read_the_result_by_its_ref_before_the_lab_lookup_when_the_dm_reads_the_section():
    # Arrange
    validation = _prose(section(SECTION, DM_SKILL))

    # Act
    order = (validation.index("`celestia records show`"), validation.index("First find the Lab"))

    # Assert
    assert order[0] < order[1]


def test_should_add_the_validator_to_the_contacts_before_the_relay_when_the_dm_reads_the_section():
    # Arrange
    validation = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = "Before the first relay to a Lab, add its App Validator to your contacts" in validation

    # Assert
    assert answer is True


def test_should_send_nothing_for_a_blocked_result_when_the_dm_reads_the_section():
    # Arrange
    validation = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = "A `blocked` result sends no message" in validation

    # Assert
    assert answer is True


def test_should_place_the_validation_section_after_the_labs_section():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index("## Labs"), headings.index(SECTION))

    # Assert
    assert order == (headings.index("## Labs"), headings.index("## Labs") + 1)
