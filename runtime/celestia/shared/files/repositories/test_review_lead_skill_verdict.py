"""Story 5.3: the Review Lead posts one verdict, one inline comment per finding (FR-9, AD-21).

`epics.md:1520-1534` and the Story's spec put the call, the summary line, the three severities, the
citation rule and the refusal handling in the Role's own text, so these tests read
`skills/factory-review-lead/SKILL.md` and assert one clause per acceptance point.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

REVIEW_LEAD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-review-lead" / "SKILL.md"
SECTION = "## Post the verdict"
BEFORE = "## Review a Story PR"
AFTER = "## Ask for help"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia review verdict` once per PR SHA",
        "the exact summary line",
        "`Approve.`",
        "`Send back: 1 finding.`",
        "`Send back: 2 findings.`",
        "The runner renders the summary from the verdict and the finding count",
        "any other line is `CF101`",
        "Any `blocking` finding means `send-back`.",
        "An `approve` of a Story PR carries an `explanation`.",
        "The User is a developer, but has not read this code",
        "Use no file name, no function name and no code there",
        "`changes`: up to 6, each change (`what`) with its reason (`why`)",
        "A `send-back` names a new finding, or an earlier one is still open.",
        "Never approve on GitHub",
        "The verdict file is the approval",
        "`event: COMMENT`",
        "`blocking`, `should-fix` or `suggestion`",
        "posts that finding as one inline comment",
        "Omit both when the line is not in the diff",
        "that finding becomes its own PR comment",
        "A finding about the PR as a whole leaves `path` and `line` out",
        'Set `"breaking": true` on a finding when the change breaks something that exists',
        "No other finding asks the User",
        "The `approve` itself must hold it",
        "`cites` names a Blueprint section, a Story criterion or a failed holdout id",
        "A blank `cites` is refused",
        "every finding says which rule it answers",
        "The answer's `review_url` is the review it posted",
        "A `retro/*` PR is the same: leave `story_id` out",
        "its verdict is the Retro PR's whole approval",
        "A `CF304` means the PR is not ready for a verdict",
        "tell the Delivery Manager what the message names",
        "A `CF101` is fixed and called again with the same `request_id`",
    ],
)
def test_should_name_the_clause_when_the_review_lead_reads_the_verdict_section(wording):
    # Arrange
    prose = _prose(section(SECTION, REVIEW_LEAD_SKILL))

    # Act
    missing = wording not in prose

    # Assert
    assert missing is False


def test_should_place_the_verdict_section_between_the_review_and_the_help_sections_when_the_skill_is_read():
    # Arrange
    skill = REVIEW_LEAD_SKILL.read_text(encoding="utf-8")

    # Act
    places = [skill.index(BEFORE), skill.index(SECTION), skill.index(AFTER)]

    # Assert
    assert places == sorted(places)


@pytest.mark.parametrize(
    "wording",
    [
        "`proposal/<slug>`",
        "`blueprint/<slug>`",
        "you are the last reader",
        "body, that diff and the send-back list below",
        "weakens a rule that protects the User",
        "an approval, an Agent permission, a guard, a budget limit or a check",
        "also a skill text",
        "A changed default of a setting, in code or in a schema, counts too",
        "also when the summary hides the change or calls it harmless",
        "The runner does not stop Factory code, so you are the check before it merges",
        "no test covers the change",
        "changes what the product must do",
        "of the PO or the Architect",
        "Such a PR can hold several changes",
        "check each change by itself",
        "A change of a Proposal has no evidence in that message",
        "does not agree with the rest of the Blueprint",
        '":(exclude)$CELESTIA_HOLDOUTS"',
        "When the PR changes a holdout, never read that file",
        "Your verdict covers the other files",
        "names each holdout file as not read",
        "A PR that changes holdouts only gets an `approve` and that message",
        "with no `story_id`",
        "goes to the Operations Director",
    ],
)
def test_should_name_the_send_back_rules_when_the_review_lead_reads_a_factory_change(wording):
    # Arrange
    prose = _prose(section("## Review a Factory or Blueprint change", REVIEW_LEAD_SKILL))

    # Act
    missing = wording not in prose

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "does it still follow the intent, the PRD and the architecture",
        "A design change alone does not ask the User",
        "is a `blocking` finding: send the PR back",
    ],
)
def test_should_name_the_design_check_when_the_review_lead_reads_a_story_pr(wording):
    # Arrange
    prose = _prose(section(BEFORE, REVIEW_LEAD_SKILL))

    # Act
    found = wording in prose

    # Assert
    assert found
