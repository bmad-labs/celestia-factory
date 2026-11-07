"""Story 7.5: every Role answers its interview questions in the `interviews` Channel (FR-24).

`epics.md:1893-1894` puts the answer in the Role skill: an Agent's next session or idle moment. The text
is the deliverable, so the tests read every skill.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

SKILLS = Path(__file__).resolve().parents[5] / "skills"
BOOT = "## Boot"
SHARED = ("po", "architect", "delivery-manager", "review-lead")
LAB = ("dev", "validator")


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


def _skill(role: str) -> Path:
    return SKILLS / f"factory-{role}" / "SKILL.md"


@pytest.mark.parametrize("role", [*SHARED, *LAB])
def test_should_tell_each_role_to_answer_interviews_when_its_skill_is_read(role):
    # Arrange
    boot = _prose(section(BOOT, _skill(role)))
    expected = [
        "Answer your interview questions",
        "`celestia records tail --record channel --channel interviews --n 50`",
        "`celestia channel post --channel interviews",
        "--topic interview",
        "--request-id <new id>",
        "--reply-to <message id>",
        '--text "<your answer>"',
        "one reply per question",
    ]

    # Act
    missing = [wording for wording in expected if wording not in boot]

    # Assert
    assert missing == []


@pytest.mark.parametrize("role", [*SHARED, *LAB])
def test_should_pass_the_interview_target_as_a_json_array_when_the_skill_is_read(role):
    # Arrange
    boot = _prose(section(BOOT, _skill(role)))
    array_form = "--to '[\"operations-director\"]'"

    # Act
    covered = array_form in boot, "--to operations-director" in boot

    # Assert
    assert covered == (True, False)


@pytest.mark.parametrize("role", LAB)
def test_should_tell_a_lab_role_to_join_the_public_channel_first_when_its_skill_is_read(role):
    # Arrange
    boot = _prose(section(BOOT, _skill(role)))
    join = (
        "`celestia channel add-member --channel interviews --member $FACTORY_AGENT_ID --request-id <new id>`"
    )

    # Act
    joined = join in boot

    # Assert
    assert joined is True


@pytest.mark.parametrize("role", SHARED)
def test_should_leave_the_member_roles_no_join_step_when_their_skill_is_read(role):
    # Arrange
    boot = _prose(section(BOOT, _skill(role)))

    # Act
    joined = "channel add-member --channel interviews" in boot

    # Assert
    assert joined is False
