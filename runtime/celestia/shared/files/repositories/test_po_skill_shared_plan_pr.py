"""The PO keeps one open Plan PR per work unit and renews section hashes with no PR (FR-5, AD-19)."""

import json

import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.rules.agent_commands import METHODS
from celestia.shared.files.repositories.po_skill_section import section

PLAN_PR = "### The Plan PR"
REFRESH = "### Renew the Blueprint hashes"


def _prose(heading: str) -> str:
    return " ".join(section(heading).split())


@pytest.mark.parametrize(
    "wording",
    [
        "**One open Plan PR per work unit.**",
        "refuses a second one (`CF101`) and names the open PR",
        "One more change for that unit goes into that PR",
        "An urgent fix goes into it too, and you ask for its review at once",
        "only when the next Story to claim needs one of them",
        "when the Operations Director names the PR at the daily review",
        "Start a new `plan/<slug>` branch from `origin/staging`",
    ],
)
def test_should_name_the_one_open_pr_rules_when_the_po_reads_the_plan_pr_section(wording):
    # Arrange
    plan_pr = _prose(PLAN_PR)

    # Act
    stated = wording in plan_pr

    # Assert
    assert stated


@pytest.mark.parametrize(
    "wording",
    [
        "`git rev-parse origin/staging`",
        "A Story that still fits as it is goes into the request",
        "A Story you did not check stays out of both",
        "Send the request before you push a Plan PR",
        "with no PR",
        "`CF402`",
        "`CF411`",
        "`CF503`",
        "`CF610`: the runner cannot change the hashes alone, so change the plan file by Plan PR",
        "`CF410`: the Factory is paused and recorded nothing, so send the same request after it resumes",
        "Each corrected request takes a new `request_id`",
    ],
)
def test_should_name_the_renewal_steps_when_the_po_reads_the_refresh_section(wording):
    # Arrange
    refresh = _prose(REFRESH)

    # Act
    stated = wording in refresh

    # Assert
    assert stated


def test_should_show_a_request_the_runner_accepts_when_the_po_copies_the_example():
    # Arrange
    [line] = [line for line in section(REFRESH).splitlines() if '"refresh-refs"' in line]
    example = json.loads(
        line.replace("<sha12>", "a" * 12).replace("<sha>", "a" * 40).replace("<story id>", "1-1")
    )

    # Act
    problem = JsonschemaValidator().first_violation(example, METHODS["agent.request"].schema)

    # Assert
    assert problem is None
