"""Story 4.10: a shared Agent reads every Lab worktree, and a Lab Agent reads only its own.

`epics.md:1438-1442` and AD-8 make the Role skill the MVP control: the permission rule is the designed
carrier, and no launch adds `--add-dir`. The text is the deliverable, so these tests read the skills.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

SKILLS = Path(__file__).resolve().parents[5] / "skills"
SHARED = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
LAB = ("dev", "validator")
HOLDOUTS = "## Holdout Scenarios"
READ = "## Lab work you can read"
OWN = "## Your Lab only"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


def _skill(role: str) -> Path:
    return SKILLS / f"factory-{role}" / "SKILL.md"


@pytest.mark.parametrize("role", SHARED)
def test_should_name_the_worktree_list_and_forbid_writing_when_a_shared_agent_reads_its_skill(role):
    # Arrange
    text = _prose(section(READ, _skill(role)))
    expected = [
        "`celestia worktree list`",
        "`parked`",
        "`~/.celestia/<repo>/work/lab-*/`",
        "Never write there",
        "Plan PR or a Blueprint Change PR",
        "write through a file tool is refused",
        "A write through `Bash` is not blocked until the AD-15 sandbox",
        "do not run one",
    ]

    # Act
    missing = [wording for wording in expected if wording not in text]

    # Assert
    assert missing == []


def test_should_keep_the_review_packet_when_the_review_lead_reads_its_skill():
    # Arrange
    text = _prose(section(READ, _skill("review-lead")))

    # Act
    names = "sees only its review packet (AD-21)" in text

    # Assert
    assert names is True


@pytest.mark.parametrize("role", LAB)
def test_should_name_its_own_lab_only_when_a_lab_agent_reads_its_skill(role):
    # Arrange
    text = _prose(section(OWN, _skill(role)))
    expected = [
        "`~/.celestia/<repo>/work/lab-<n>/`",
        "Another `work/lab-*/` folder belongs to another Lab",
        "(AD-8)",
        "`CF201`",
    ]

    # Act
    missing = [wording for wording in expected if wording not in text]

    # Assert
    assert missing == []


@pytest.mark.parametrize("role", (*SHARED, *LAB))
def test_should_place_the_lab_section_after_the_holdout_section(role):
    # Arrange
    lines = _skill(role).read_text(encoding="utf-8").splitlines()
    headings = [line for line in lines if line.startswith("## ")]
    heading = OWN if role in LAB else READ

    # Act
    order = (headings.index(HOLDOUTS), headings.index(heading))

    # Assert
    assert order == (order[0], order[0] + 1)


@pytest.mark.parametrize("role", (*SHARED, *LAB))
def test_should_tell_the_agent_to_read_the_file_when_a_file_holds_the_answer(role):
    # Arrange
    expected = [
        "Look it up first: the Blueprint, the plan, the Stories, the User Priorities, the Wikis",
        "You may read each document in the repo, except the hidden checks",
        "never ask an Agent for something that a file says: read the file",
    ]

    # Act
    text = _prose(section("## Ask for help", _skill(role)))

    # Assert
    assert [wording for wording in expected if wording not in text] == []


def test_should_name_the_command_that_reads_the_plan_entry_when_the_dev_checks_the_touches():
    # Arrange
    expected = 'Read that entry yourself: `git show "HEAD:$CELESTIA_IMPLEMENTATION_ARTIFACTS/$CELESTIA_FILE_FACTORY_PLAN"`'

    # Act
    text = _prose(section("## Before you code", _skill("dev")))

    # Assert
    assert expected in text


@pytest.mark.parametrize("role", (*SHARED, *LAB))
def test_should_name_the_reply_that_moves_a_request_up_when_an_agent_cannot_help(role):
    # Arrange
    expected = [
        "When you cannot help, use `--reply cannot-help`",
        'Never write "I cannot help" as an `answer`, because an answer closes the request.',
    ]

    # Act
    text = _prose(section("## Ask for help", _skill(role)))

    # Assert
    assert [wording for wording in expected if wording not in text] == []
