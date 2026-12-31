"""Story 7.7: the Operations Director never publishes the Factory Wiki (AD-4, D17).

The runner copies `.factory/wiki/` to `factory_wiki_path` on `staging`, at most once a day, before the daily
review. The skill says so, and says the OD does not do it, so the one writer of the working copy
never mistakes the published copy for its own.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

OD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-operations-director" / "SKILL.md"
WIKI = "## Wiki"


@pytest.mark.parametrize(
    "wording",
    [
        "You never publish the Wiki.",
        "The runner copies `.factory/wiki/` to the product repo at `factory_wiki_path`",
        "(default `docs/wiki/`)",
        "`wiki/<date>`",
        "before your daily review",
        "at most once a day",
        "A merged Retro PR starts none.",
        "only when the Wiki changed",
        "A Lab Wiki is never published.",
    ],
)
def test_should_name_the_runner_publish_and_the_no_publish_rule_when_the_od_reads_the_wiki_section(
    wording,
):
    # Arrange
    wiki = " ".join(section(WIKI, OD_SKILL).split())

    # Act
    missing = wording not in wiki

    # Assert
    assert missing is False
