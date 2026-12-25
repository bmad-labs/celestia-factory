"""Story 5.9: the App Validator validates the `staging` tip after every merge (FR-32, AD-20).

`epics.md:1651-1652` puts the sweep in the DM's ask and the Validator's own `Bash`; the text is the
deliverable, so these tests read `skills/factory-validator/SKILL.md`.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

VALIDATOR_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-validator" / "SKILL.md"
SECTION = "## Validate staging"
STORY = "## Validate a Story"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "every Holdout Scenario",
        """`git fetch "$FACTORY_HOME/gate" '+refs/remotes/origin/*:refs/remotes/origin/*'`""",
        "`git rev-parse origin/staging`",
        "`git worktree add --detach .staging <sha>`",
        "`app_start_command`",
        "`celestia holdout result`",
        "`target: staging`",
        "no `story_id`",
        "`grades/staging-holdouts.jsonl`",
        '`docker compose -p "$FACTORY_LAB_PROJECT" down`',
        "`git worktree remove --force .staging`",
        "`rm -rf .runs/<sha12>`",
        "`git worktree prune`",
        "A `staging` run that recorded `fail` cleans up the same way",
    ],
)
def test_should_name_the_staging_step_when_the_validator_reads_the_section(wording):
    # Arrange
    staging = _prose(section(SECTION, VALIDATOR_SKILL))

    # Act
    missing = wording not in staging

    # Assert
    assert missing is False


def test_should_place_the_staging_section_after_the_story_validation_when_the_validator_reads_the_skill():
    # Arrange
    headings = [
        line for line in VALIDATOR_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")
    ]

    # Act
    order = (headings.index(STORY), headings.index(SECTION))

    # Assert
    assert order == (order[0], order[0] + 1)


def test_should_keep_the_named_sha_when_the_tip_moves(wording="the tip moved again"):
    # Arrange
    staging = _prose(section(SECTION, VALIDATOR_SKILL))

    # Act
    keeps = "never run" in staging and wording in staging

    # Assert
    assert keeps is True


def test_should_name_one_checkout_folder_when_the_section_makes_and_removes_it():
    # Arrange
    staging = _prose(section(SECTION, VALIDATOR_SKILL))

    # Act
    folders = {".staging", ".app"} & set(staging.replace("`", " ").split())

    # Assert
    assert folders == {".staging"}
