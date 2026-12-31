"""The seven Role skills give one rule for a text the User reads, so every Agent writes it the same way."""

import json
import re
from pathlib import Path

import pytest

from celestia.modules.help.models.requests.open_escalation_request import OpenEscalationRequest
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import ESCALATION_ROLES
from celestia.shared.domain.rules.user_message import raw_id_problem
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.po_skill_section import section

SKILLS = Path(__file__).resolve().parents[5] / "skills"


def _skill(role: Role) -> Path:
    return SKILLS / f"factory-{role.value}" / "SKILL.md"


def test_should_give_one_identical_writing_rule_when_the_seven_skills_are_compared():
    # Arrange
    paths = [_skill(role) for role in Role]

    # Act
    sections = {section("## Write to the User", path) for path in paths}

    # Assert
    assert len(paths) == 7
    [rule] = sections
    assert rule.index("Put the point first") < rule.index("Start from zero.")
    assert "3 to 8 boxes" in rule
    assert "Mark what is new with a word" in rule
    assert "Explain each Factory word where it first appears" in rule
    assert "Technical details" in rule
    assert raw_id_problem(rule) is None


@pytest.mark.parametrize("role", sorted(ESCALATION_ROLES))
def test_should_accept_the_example_when_an_asking_role_copies_it(role):
    # Arrange
    ask = section("## Ask the User", _skill(role))
    [example] = re.findall(r"^    (\{.*\})$", ask, re.MULTILINE)

    # Act
    request = OpenEscalationRequest.from_params(json.loads(example), Caller(role.value, role, "sid"))

    # Assert
    assert request.request_id.startswith(f"{role.value}:escalation:")
    assert len(request.option_effects) == len(request.options)
