"""FR-10: the owner of a PR answers each review comment, and the Review Lead settles it."""

import json
import re
from pathlib import Path

import pytest

from celestia.modules.github_writes.models.requests.post_comment_request import PostCommentRequest
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.po_skill_section import section

SKILLS = Path(__file__).resolve().parents[5] / "skills"
OWNERS = [
    ("factory-delivery-manager", "## Finish your own PR", Role.DELIVERY_MANAGER),
    ("factory-dev", "## Answer the review comments", Role.DEV),
    ("factory-po", "## Finish your own PR", Role.PO),
    ("factory-architect", "## Finish your own PR", Role.ARCHITECT),
    ("factory-operations-director", "## Finish your own PR", Role.OPERATIONS_DIRECTOR),
]


def _comment(text: str, role: Role) -> PostCommentRequest:
    """The `celestia comment` example of a section, read by the command itself."""
    [example] = re.findall(r"celestia comment <<'JSON'\n\s*(\{.*\})\n", text)
    return PostCommentRequest.from_params(json.loads(example), Caller(role.value, role, "sid"))


@pytest.mark.parametrize(("skill", "heading", "role"), OWNERS)
def test_should_answer_each_review_comment_when_an_agent_owns_the_pr(skill, heading, role):
    # Arrange
    text = section(heading, SKILLS / skill / "SKILL.md")
    prose = " ".join(text.split())

    # Act
    request = _comment(text, role)

    # Assert
    assert (request.in_reply_to, request.resolves) == (1001, None)
    assert request.text.startswith("Done in 3f9a1c2")
    for words in (
        "Answer each review comment",
        "write a question or your reason",
        "Only the Review Lead",
        "`CF415`",
    ):
        assert words in prose


def test_should_settle_a_finding_when_the_review_lead_checked_the_code():
    # Arrange
    text = section("## Settle a finding", SKILLS / "factory-review-lead" / "SKILL.md")
    prose = " ".join(text.split())

    # Act
    request = _comment(text, Role.REVIEW_LEAD)

    # Assert
    assert (request.in_reply_to, request.resolves) == (None, 1001)
    for words in (
        "`open_findings`",
        "**Not finished:**",
        "`last_writer` is `review-lead`",
        "after you checked the code",
    ):
        assert words in prose
