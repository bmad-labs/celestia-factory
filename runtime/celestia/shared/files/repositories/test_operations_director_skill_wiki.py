"""Story 7.2: the Operations Director keeps the Factory Wiki (FR-22).

`epics.md:1820-1834` puts the Librarian's work in the OD skill: read the open Wiki Proposals, fold them
with `celestia wiki write`, decline a lesson without evidence, and never write holdout text anywhere.
The text is the deliverable, so the tests read it.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

OD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-operations-director" / "SKILL.md"
WIKI = "## Wiki"
HOLDOUTS = "## Holdout Scenarios"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "celestia records tail --record wiki-proposals --n 200",
        "celestia records show --record wiki-proposals --id <proposal id>",
        "`wiki.proposed`",
        "`wiki.proposal-closed`",
        "categories",
        "`index.md`",
        "`log.md`",
        "`celestia wiki write`",
        "`closes`",
        "`celestia wiki decline`",
        "`reason`",
        "`CF201`",
    ],
)
def test_should_name_open_proposals_categories_index_and_log_when_the_od_reads_the_wiki_section(
    wording,
):
    # Arrange
    wiki = _prose(section(WIKI, OD_SKILL))

    # Act
    missing = wording not in wiki

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "never write a Holdout Scenario, its text or its steps into a Wiki page, a",
        "Wiki Proposal, a Channel, a message or any",
        "the git history still shows them",
        "is forbidden",
    ],
)
def test_should_forbid_holdout_content_in_a_wiki_proposal_channel_or_github_text_when_the_od_reads_the_holdout_section(
    wording,
):
    # Arrange
    holdouts = _prose(section(HOLDOUTS, OD_SKILL))

    # Act
    missing = wording not in holdouts

    # Assert
    assert missing is False
