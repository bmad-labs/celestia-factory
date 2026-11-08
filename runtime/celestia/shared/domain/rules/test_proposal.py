"""Story 7.6: what makes a Proposal good enough to reach the User (FR-25).

A Proposal is one small change, and the User is its only approver. The body opens with a plain summary,
then carries its evidence, the metric it should move and the result on past finished Stories; a change to
what a Story costs adds the cost and its quality effect.
"""

import pytest

from celestia.shared.domain.rules.proposal import cost_proposal, proposal_problem

SUMMARY = "The Review Lead moves to Sonnet, so one review costs less."
EVIDENCE = "## Evidence\n- `reports/2026-11-07.md`"
METRIC = "## Metric\nSM-6: lower by about 10 %."
PAST = "## Past cases\n- Stories 4-2 and 4-5 replayed: both merged Gold."
COST = (
    "## Cost\n- Expected cost per finished Story: $4.20, from Stories 4-2 and 4-5.\n"
    "- Keeps SM-2, SM-3, SM-5 and SM-8 at their targets."
)
COST_WITHOUT_SM8 = (
    "## Cost\n- Expected cost per finished Story: $4.20, from Stories 4-2 and 4-5.\n"
    "- Keeps SM-2, SM-3 and SM-5 at their targets."
)


def _body(*sections: str) -> str:
    return "\n\n".join(sections)


def test_should_refuse_a_proposal_with_no_evidence_section_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, METRIC, PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "## Evidence" in problem


def test_should_refuse_a_proposal_whose_evidence_is_no_link_or_path_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, "## Evidence\nThe review looked slow.", METRIC, PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "link or path" in problem


@pytest.mark.parametrize(
    ("evidence", "accepted"),
    [
        ("reports/2026-11-07.md", True),
        ("`reports/2026-11-07.md`", True),
        ("runtime/celestia/shared/domain/rules/proposal.py", True),
        ("README.md", False),
        ("`README.md`", False),
        ("The review looked slow.", False),
    ],
)
def test_should_accept_a_path_with_a_folder_and_refuse_a_bare_name_when_the_evidence_is_checked(
    evidence, accepted
):
    # Arrange
    body = _body(SUMMARY, f"## Evidence\n{evidence}", METRIC, PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert (problem is None) is accepted


def test_should_refuse_a_proposal_with_an_empty_section_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, "## Evidence", METRIC, PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "## Evidence" in problem
    assert "at least one line" in problem


def test_should_refuse_a_proposal_with_no_metric_direction_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, "## Metric\nSM-6.", PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "direction" in problem


def test_should_refuse_a_proposal_with_no_metric_id_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, "## Metric\nLower by about 10 %.", PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "metric id" in problem


def test_should_refuse_a_proposal_with_no_metric_amount_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, "## Metric\nSM-6: lower.", PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "amount" in problem


def test_should_refuse_a_proposal_with_no_plain_summary_when_the_body_is_checked():
    # Arrange
    body = _body(EVIDENCE, METRIC, PAST)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "plain summary" in problem


def test_should_require_a_past_cases_line_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, METRIC)

    # Act
    problem = proposal_problem(body)

    # Assert
    assert problem is not None
    assert "## Past cases" in problem


@pytest.mark.parametrize(
    ("body", "named"),
    [
        (_body(SUMMARY, EVIDENCE, METRIC, PAST), "## Cost"),
        (_body(SUMMARY, EVIDENCE, METRIC, PAST, COST_WITHOUT_SM8), "SM-8"),
    ],
)
def test_should_require_cost_and_the_four_metrics_when_a_cost_proposal_is_checked(body, named):
    # Arrange
    cost = True

    # Act
    problem = proposal_problem(body, cost=cost)

    # Assert
    assert problem is not None
    assert named in problem


def test_should_accept_a_complete_proposal_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, METRIC, PAST, COST)

    # Act
    plain = proposal_problem(_body(SUMMARY, EVIDENCE, METRIC, PAST))
    cost = proposal_problem(body, cost=True)

    # Assert
    assert (plain, cost) == (None, None)


def test_should_refuse_a_cost_proposal_that_expects_a_drop_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, METRIC, PAST, COST, "- SM-3 may fall by 5 %.")

    # Act
    problem = proposal_problem(body, cost=True)

    # Assert
    assert problem is not None
    assert "SM-3" in problem
    assert "drop" in problem


def test_should_accept_a_cost_proposal_that_keeps_the_four_metrics_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, METRIC, PAST, COST)

    # Act
    problem = proposal_problem(body, cost=True)

    # Assert
    assert problem is None


def test_should_accept_a_cost_line_that_keeps_a_metric_from_falling_when_the_body_is_checked():
    # Arrange
    body = _body(SUMMARY, EVIDENCE, METRIC, PAST, COST, "- The change keeps SM-3 from falling.")

    # Act
    problem = proposal_problem(body, cost=True)

    # Assert
    assert problem is None


@pytest.mark.parametrize(
    ("files", "body", "expected"),
    [
        ((".factory-runtime/config/profiles/review-lead.toml",), "A cheaper model.", True),
        ((".factory-runtime/config/factory.toml",), "A smaller window.", True),
        (("skills/factory-review-lead/SKILL.md",), "This replaces an LLM turn with a script.", True),
        (("skills/factory-review-lead/SKILL.md",), "Sharper wording in one step.", False),
        ((".factory-runtime/celestia/shared/domain/rules/pr_grade.py",), "A rule fix.", False),
    ],
)
def test_should_call_only_a_profile_config_or_turn_replacing_change_a_cost_proposal(files, body, expected):
    # Arrange
    diff = files

    # Act
    cost = cost_proposal(diff, body)

    # Assert
    assert cost is expected
