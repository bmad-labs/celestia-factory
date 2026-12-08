import pytest

from celestia.shared.domain.enums.agent_state import AgentState
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.status_summary import agent_state, summarize

EMPTY = []


@pytest.mark.parametrize(
    ("status", "held", "expected"),
    [
        (SessionStatus.BUSY, False, AgentState.WORKING),
        (SessionStatus.STARTING, False, AgentState.WORKING),
        (SessionStatus.IDLE, False, AgentState.IDLE),
        (SessionStatus.IDLE, True, AgentState.HELD),
        (SessionStatus.BUSY, True, AgentState.HELD),
        (SessionStatus.BLOCKED, True, AgentState.BLOCKED),
        (SessionStatus.WAITING, False, AgentState.BLOCKED),
        (SessionStatus.DOWN, False, AgentState.DOWN),
    ],
)
def test_should_answer_the_plain_state_when_one_agent_is_read(status, held, expected):
    # Arrange
    target = agent_state

    # Act
    result = target(status, held)

    # Assert
    assert result is expected


def test_should_name_state_counts_budget_and_no_question_when_the_factory_runs():
    # Arrange
    target = summarize

    # Act
    result = target(
        "running",
        [AgentState.WORKING, AgentState.WORKING, AgentState.IDLE, AgentState.HELD],
        EMPTY,
        0.39,
        BudgetGuard.NORMAL,
        0,
    )

    # Assert
    assert result == (
        "Running. 2 working, 1 idle, 1 held.\n"
        "Budget used today: 39 %. No health problem.\n"
        "No question for you."
    )


def test_should_say_paused_and_name_the_guard_when_the_factory_waits():
    # Arrange
    target = summarize

    # Act
    result = target(
        "paused", [AgentState.WORKING, AgentState.IDLE], EMPTY, 0.92, BudgetGuard.CLAIMS_STOPPED, 1
    )

    # Assert
    assert result == (
        "Paused. 1 working, 1 idle.\n"
        "Budget used today: 92 %. Guard on: claims stopped. 1 health problem.\n"
        "No question for you."
    )


def test_should_name_the_lost_login_in_the_first_line_when_paused_for_the_login():
    # Arrange
    target = summarize

    # Act
    result = target(
        "paused",
        [AgentState.IDLE] * 6,
        EMPTY,
        0.08,
        BudgetGuard.NORMAL,
        1,
        1,
        "Claude Code is not logged in; run `celestia login`.",
    )

    # Assert
    assert result.splitlines()[0] == ("Paused. 6 idle. Claude Code is not logged in; run `celestia login`.")
    assert result.splitlines()[1].endswith("1 health problem.")


def test_should_name_the_blocked_agent_and_its_tab_when_one_agent_needs_a_look():
    # Arrange
    target = summarize

    # Act
    result = target(
        "running", [AgentState.BLOCKED, AgentState.IDLE], ["Neuvillette"], 0.0, BudgetGuard.NORMAL, 0
    )

    # Assert
    assert result == (
        "Running. 1 idle, 1 blocked.\n"
        "Budget used today: 0 %. No health problem.\n"
        "Neuvillette is blocked. Look in its tab. No question for you."
    )


def test_should_say_their_tabs_when_two_agents_are_blocked():
    # Arrange
    target = summarize

    # Act
    result = target(
        "running", [AgentState.BLOCKED, AgentState.BLOCKED], ["Nahida", "Zhongli"], 0.0, BudgetGuard.NORMAL, 0
    )

    # Assert
    assert result.splitlines()[2] == (
        "Nahida and Zhongli are blocked. Look in their tabs. No question for you."
    )


def test_should_name_two_agents_and_count_the_rest_when_more_are_blocked():
    # Arrange
    target = summarize
    agents = [AgentState.BLOCKED] * 4

    # Act
    result = target(
        "running", agents, ["Nahida", "Zhongli", "Asmoday", "Neuvillette"], 0.0, BudgetGuard.NORMAL, 0
    )

    # Assert
    assert result.splitlines()[2] == (
        "Nahida, Zhongli and 2 more are blocked. Look in their tabs. No question for you."
    )


@pytest.mark.parametrize(
    ("state", "agents", "expected"),
    [
        ("running", EMPTY, "Running. No Agent runs yet."),
        ("paused", EMPTY, "Paused. No Agent runs yet."),
        ("stopping", EMPTY, "Stopping. Each Agent saves its work first."),
        ("stopped", EMPTY, "Stopped. No Agent runs."),
    ],
)
def test_should_keep_the_first_line_short_when_the_factory_has_no_agent(state, agents, expected):
    # Arrange
    target = summarize

    # Act
    result = target(state, agents, EMPTY, 0.0, BudgetGuard.NORMAL, 0)

    # Assert
    assert result.splitlines()[0] == expected


@pytest.mark.parametrize(
    ("guard", "expected"),
    [
        (BudgetGuard.CLAIMS_STOPPED, "Guard on: claims stopped."),
        (BudgetGuard.STEPS_STOPPED, "Guard on: steps stopped."),
        (BudgetGuard.RATE_LIMITED, "Guard on: rate limited."),
    ],
)
def test_should_say_which_guard_is_on_when_one_stops_the_factory(guard, expected):
    # Arrange
    target = summarize

    # Act
    budget_line = target("running", EMPTY, EMPTY, 1.0, guard, 3).splitlines()[1]

    # Assert
    assert expected in budget_line


def test_should_say_no_guard_when_the_budget_is_normal():
    # Arrange
    target = summarize

    # Act
    budget_line = target("running", EMPTY, EMPTY, 0.1, BudgetGuard.NORMAL, 0).splitlines()[1]

    # Assert
    assert budget_line == "Budget used today: 10 %. No health problem."


def test_should_stay_within_three_short_lines_when_every_agent_is_named():
    # Arrange
    target = summarize
    names = [
        "Product Owner",
        "Solution Architect",
        "Review Lead",
        "Operations Director",
        "Delivery Manager",
        "Squad One Engineer",
        "Squad One QA",
    ]

    # Act
    result = target(
        "paused",
        [AgentState.BLOCKED] * len(names),
        names,
        1.0,
        BudgetGuard.STEPS_STOPPED,
        2,
    )

    # Assert
    assert len(result.splitlines()) == 3
    assert all(len(line) <= 100 for line in result.splitlines())


def test_should_count_the_question_when_an_escalation_waits():
    # Arrange
    target = summarize

    # Act
    result = target("running", [AgentState.IDLE], EMPTY, 0.0, BudgetGuard.NORMAL, 0, 2)

    # Assert
    assert result.splitlines()[-1] == "2 questions for you."


def test_should_name_the_blocked_agent_and_the_question_when_both_wait():
    # Arrange
    target = summarize

    # Act
    result = target("running", [AgentState.BLOCKED], ["Nahida"], 0.0, BudgetGuard.NORMAL, 0, 1)

    # Assert
    assert result.splitlines()[-1] == "Nahida is blocked. Look in its tab. 1 question for you."
