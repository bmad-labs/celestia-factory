"""Story 5.4: the Delivery Manager settles each review finding (FR-10, AD-21).

`epics.md:1544-1555` and the Story's spec put the judgement in the DM skill: the verdict item, one fix
list and one claim for an agreed send-back, one thread reply for a questioned finding, the PR-level
fallback, the refused merge while a finding is open, and the ten-exchange Escalation. The last count
must be `DISAGREEMENT_EXCHANGE_CAP`, so a constant drift fails this test.
"""

from pathlib import Path

import pytest

from celestia.shared.domain.constants.timings import DISAGREEMENT_EXCHANGE_CAP
from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Settle review comments"
LOOP = "## Loop a failed Story"
PARK = "## Park a waiting Story"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "A `verdict` inbox item means a Review Lead finished a PR SHA",
        "Read the verdict file at the item's `ref`",
        "`celestia records show` `--path <ref>`",
        "The file holds the verdict and every finding",
        "its `path` and `line`, and its `comment_id`",
        "Never edit a verdict",
        "`approve`: no fix list and no reply",
        "one fix list with `celestia handover write` `--scope story`",
        "`--story-id <story_id>`",
        "with its number, `path`, `line` and `comment_id`",
        "`to: claimed` `--lab-id <lab_id>`",
        "`--pr <pr>`",
        "That move spends one Review Cycle",
        "Never make it twice for one verdict",
        "`request_id` `delivery-manager:comment:<pr>:<comment_id>:<exchange>`",
        "`target` `pr`",
        "`number` `<pr>`",
        "`in_reply_to` that finding's `comment_id` from the verdict file",
        "each reply has its own `request_id`",
        "a second reply in the same thread never replays the first",
        "`SendMessage` to the Review Lead that names the PR, the SHA and the finding number",
        "`celestia contacts set`",
        "If GitHub refuses that reply (`CF502`) because the thread was deleted or resolved",
        "answer at PR level",
        "no `in_reply_to`",
        "Say in the Escalation's view that the reply was refused",
        "A finding with no `comment_id`",
        "read its id in `open_findings` of `celestia pr show --number <pr>`",
        "The Dev Agent answers each one with `in_reply_to` that id",
        "Only the Review Lead settles a finding",
        "refuses the `approve`, the grade and the merge with `CF415`",
        "Then send the same request again",
        "`decision` Escalation",
        "quotes the code inline in a fenced block",
        "gives both views",
    ],
)
def test_should_name_the_clause_when_the_dm_reads_the_settle_section(wording):
    # Arrange
    prose = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in prose

    # Assert
    assert missing is False


def test_should_state_the_exchange_cap_when_the_dm_reads_the_settle_section():
    # Arrange
    prose = _prose(section(SECTION, DM_SKILL))

    # Act
    stated = f"{DISAGREEMENT_EXCHANGE_CAP} exchanges" in prose

    # Assert
    assert stated is True


def test_should_place_the_settle_section_between_the_loop_and_the_park_sections():
    # Arrange
    skill = DM_SKILL.read_text(encoding="utf-8")
    headings = [line for line in skill.splitlines() if line.startswith("## ")]

    # Act
    order = [headings.index(LOOP), headings.index(SECTION), headings.index(PARK)]

    # Assert
    assert order == sorted(order)


def test_should_point_the_settle_section_at_the_rescue_when_a_claim_names_review_cycle():
    # Arrange
    prose = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = ("`review_cycle`" in prose, "`## Rescue a reviewed PR`" in prose)

    # Assert
    assert answer == (True, True)
