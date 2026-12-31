"""Story 9.19: the outcome set and the words the Stop contract answers with (FR-34, AD-26)."""

from datetime import UTC, datetime, timedelta

from celestia.shared.domain.entities.obligation import Obligation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.turn_outcome import (
    OUTCOME_METHODS,
    REASON_LIMIT,
    UNSETTLED_REASON_LIMIT,
    escalation_opened_since,
    no_outcome_reason,
    outcome_commands,
    question_reason,
    unsettled_reason,
)

NOW = datetime(2026, 12, 6, 2, 41, tzinfo=UTC)
WRITES = {"agent.push", "agent.pr.open", "agent.comment", "agent.issue.open"}
EXPECTED_OUTCOMES = frozenset(
    {
        "agent.handover.write",
        "agent.turn.done",
        "agent.wiki.propose",
        "agent.wiki.write",
        "agent.wiki.decline",
        "agent.channel.post",
        "agent.help-request.open",
        "agent.help-request.reply",
        "agent.help-request.move-up",
        "agent.escalation.open",
        "agent.decision.record",
        "agent.run.set",
        "agent.holdout.result",
        "agent.review.verdict",
        "agent.request",
        "agent.board.status",
        "agent.blueprint.review",
        "agent.push",
        "agent.pr.open",
        "agent.comment",
        "agent.issue.open",
        "hook.message-sent",
    }
)
NOT_OUTCOMES = frozenset(
    {
        "agent.diary.add",
        "agent.memory.add",
        "agent.memory.list",
        "agent.memory.retire",
        "agent.inbox",
        "agent.records.tail",
        "agent.records.search",
        "agent.records.show",
        "agent.session-log",
        "agent.final-save",
        "agent.contacts.set",
        "agent.channel.create",
        "agent.channel.add-member",
        "agent.worktree.list",
    }
)


def _row(key: str, summary: str = "", settled_by: tuple[str, ...] = ()) -> Obligation:
    return Obligation(
        key=key,
        owner="delivery-manager",
        opened_by="opened",
        opened_at=NOW,
        deadline=NOW + timedelta(minutes=10),
        settled_by=settled_by or ("the owner's outcome after its ack",),
        summary=summary,
    )


def test_should_hold_every_github_write_when_the_outcome_set_is_read():
    # Arrange
    outcomes = OUTCOME_METHODS

    # Act
    found = WRITES & outcomes
    absent = NOT_OUTCOMES & outcomes

    # Assert
    assert found == WRITES
    assert absent == set()
    assert outcomes == EXPECTED_OUTCOMES


def test_should_list_the_role_commands_in_catalog_order_when_the_role_is_read():
    # Arrange
    target = outcome_commands

    # Act
    result = target(Role.DELIVERY_MANAGER)

    # Assert
    assert result[:5] == (
        "celestia handover write",
        "celestia wiki propose",
        "celestia wiki write",
        "celestia channel post",
        "celestia help-request open",
    )
    assert "celestia request" in result
    assert "celestia turn done" not in result
    assert "celestia inbox" not in result


def test_should_name_only_the_open_rows_up_to_five_when_more_are_open():
    # Arrange
    rows = [_row(f"item:{number}") for number in range(7)]
    target = no_outcome_reason

    # Act
    result = target(Role.DELIVERY_MANAGER, rows)

    # Assert
    assert "item:0" in result
    assert "item:4" in result
    assert "item:5" not in result
    assert "and 2 more" in result


def test_should_stay_within_the_schema_limit_when_many_rows_and_commands_are_named():
    # Arrange
    rows = [_row(f"run:todo-cli.{number}:validating:{number}", summary="x" * 300) for number in range(5)]

    # Act
    result = no_outcome_reason(Role.DELIVERY_MANAGER, rows)

    # Assert
    assert len(result) <= REASON_LIMIT
    assert "celestia turn done" in result
    assert "--reason" in result
    assert "Decide the next step" in result


def test_should_keep_every_row_key_when_the_summaries_are_cut():
    # Arrange
    rows = [_row(f"run:todo-cli.{number}:validating:{number}", summary="x" * 300) for number in range(5)]

    # Act
    result = no_outcome_reason(Role.DELIVERY_MANAGER, rows)

    # Assert
    assert all(f"run:todo-cli.{number}:validating:{number}" in result for number in range(5))
    assert "x" * 300 not in result


def test_should_name_the_escalation_for_a_role_that_may_open_one():
    # Arrange
    target = question_reason

    # Act
    result = target(Role.DELIVERY_MANAGER)

    # Assert
    assert result == (
        "This turn asks the User a question. The User reads only GitHub. Ask the Agent that owns the answer "
        "with SendMessage, or open an Escalation with celestia escalation open."
    )


def test_should_leave_the_escalation_out_for_a_role_that_may_not_open_one():
    # Arrange
    target = question_reason

    # Act
    result = target(Role.PO)

    # Assert
    assert result == (
        "This turn asks the User a question. The User reads only GitHub. Ask the Agent that owns the answer "
        "with SendMessage."
    )


def test_should_name_the_escalation_only_for_a_role_that_may_open_one():
    # Arrange
    target = question_reason

    # Act
    named = {role for role in Role if "escalation open" in target(role)}
    unnamed = {role for role in Role if "escalation open" not in target(role)}

    # Assert
    assert named == {Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR}
    assert unnamed == {Role.PO, Role.ARCHITECT, Role.DEV, Role.VALIDATOR}


def test_should_read_one_line_when_the_eighth_block_writes_the_unsettled_reason():
    # Arrange
    rows = [_row("item:0199a6f0-0042", "todo-cli.1 passed validation at d049ace")]

    # Act
    result = unsettled_reason("This turn recorded no outcome.", rows)

    # Assert
    assert result.startswith(
        "This turn recorded no outcome, open: item:0199a6f0-0042: the owner's outcome after its ack ("
    )
    assert "\n" not in result
    assert len(result) <= UNSETTLED_REASON_LIMIT


def test_should_cut_the_unsettled_reason_at_its_limit_when_the_rows_are_long():
    # Arrange
    rows = [_row(f"item:{number}", "x" * 250) for number in range(5)]

    # Act
    result = unsettled_reason("This turn recorded no outcome.", rows)

    # Assert
    assert len(result) == UNSETTLED_REASON_LIMIT


def test_should_name_the_escalation_when_it_opened_after_the_turn_started():
    # Arrange
    record = _record("escalation.opened", NOW.replace(minute=40))

    # Act
    result = escalation_opened_since([record], "delivery-manager", NOW.replace(minute=39))

    # Assert
    assert result is True


def test_should_ignore_the_escalation_when_it_opened_before_the_turn_started():
    # Arrange
    record = _record("escalation.opened", NOW.replace(minute=38))

    # Act
    result = escalation_opened_since([record], "delivery-manager", NOW.replace(minute=39))

    # Assert
    assert result is False


def test_should_ignore_the_escalation_when_another_agent_opened_it():
    # Arrange
    record = _record("escalation.opened", NOW.replace(minute=40), agent="po")

    # Act
    result = escalation_opened_since([record], "delivery-manager", NOW.replace(minute=39))

    # Assert
    assert result is False


def test_should_answer_the_question_rule_when_the_question_reason_is_read():
    # Arrange
    target = question_reason

    # Act
    result = target(Role.REVIEW_LEAD)

    # Assert
    assert result.startswith("This turn asks the User a question.")
    assert "open an Escalation with celestia escalation open" in result


def _record(kind: str, at: datetime, agent: str = "delivery-manager"):
    return Record.create(agent, kind, f"{agent}:{kind}:{at.isoformat()}", {}, at)
