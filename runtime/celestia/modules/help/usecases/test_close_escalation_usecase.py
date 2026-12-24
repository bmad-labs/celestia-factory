from datetime import UTC, datetime

import pytest

from celestia.modules.help.models.requests.close_escalation_request import CloseEscalationRequest
from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.help.usecases.fakes import FakeGitHub, repository
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, closed_record, escalations_from
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
REPO = GitHubRepo("acme", "shop")
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
OD = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {"request_id": "delivery-manager:escalation-close:57", "outcome": "Story 1-2 re-dispatched"}
FIELDS = {
    "issue": 57,
    "escalation_kind": "rescue",
    "question": "Should a locked account unlock by itself?",
    "context": "PR 42 failed review 5 times.",
    "options": ["Unlock after 15 minutes", "Admin unlocks only"],
    "recommendation": "Unlock after 15 minutes",
    "default": "Story 1-2 waits",
    "default_safe": True,
    "deadline": "2026-11-03T09:00:00Z",
}


def _seed(records, opener="delivery-manager", answer=False, **changes) -> Record:
    opened = records.append(
        ESCALATION_LOG,
        Record.create(opener, "escalation.opened", f"{opener}:escalation:57", FIELDS | changes, NOW),
    )
    if answer:
        records.append(
            ESCALATION_LOG,
            Record.create(
                opener,
                "escalation.answered",
                f"{opener}:answer:57",
                {"escalation_id": opened.id, "decision_id": "0199a6f0-0300-7000-8000-000000000300"},
                NOW,
            ),
        )
    return opened


def _target(records, github=None):
    return CloseEscalationUseCase(github or FakeGitHub(), records, REPO, lambda: NOW)


def _request(records, caller=DM, **extra):
    escalation_id = records.records(ESCALATION_LOG)[0].id
    params = {**PARAMS, "close": escalation_id, **extra}
    return CloseEscalationRequest.from_params(params, caller)


def test_should_close_the_issue_when_the_opener_acted_on_the_answer(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records, answer=True)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    result = target.execute(_request(records))

    # Assert
    assert github.closed == [57]
    [closed] = records.records(ESCALATION_LOG)[-1:]
    assert (closed.kind, closed.agent) == ("escalation.closed", "delivery-manager")
    assert closed.fields == {"escalation_id": opened.id, "outcome": PARAMS["outcome"]}
    assert result.to_data() == {
        "escalation_id": opened.id,
        "issue": 57,
        "url": "https://github.com/acme/shop/issues/57",
    }


def test_should_keep_an_escalation_open_when_nobody_answered_and_the_opener_closes_it(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    act = lambda: target.execute(_request(records))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID
    assert github.closed == []


def test_should_refuse_an_agent_that_did_not_open_it_when_another_agent_closes_it(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, answer=True)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    act = lambda: target.execute(_request(records, OD))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NOT_OWNER
    assert github.closed == []


def test_should_close_a_runner_escalation_when_the_operations_director_acted_on_the_answer(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records, opener="runner", answer=True)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    target.execute(_request(records, OD))

    # Assert
    assert github.closed == [57]
    [closed] = records.records(ESCALATION_LOG)[-1:]
    assert (closed.kind, closed.agent) == ("escalation.closed", "operations-director")
    assert closed.fields == {"escalation_id": opened.id, "outcome": PARAMS["outcome"]}


def test_should_keep_a_runner_escalation_open_when_nobody_answered_and_the_operations_director_closes_it(
    tmp_path,
):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, opener="runner")
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    act = lambda: target.execute(_request(records, OD))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID
    assert github.closed == []


def test_should_refuse_a_runner_escalation_when_the_delivery_manager_closes_it(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, opener="runner", answer=True)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    act = lambda: target.execute(_request(records, DM))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NOT_OWNER
    assert github.closed == []


def test_should_refuse_a_role_that_cannot_ask_the_user_when_a_dev_closes_it(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, answer=True)
    target = _target(records)

    # Act
    act = lambda: target.execute(_request(records, DEV))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED


def test_should_refuse_an_id_no_escalation_holds_when_the_close_names_it(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = _target(records)
    params = {
        "request_id": "delivery-manager:escalation-close:x",
        "outcome": "Nothing to close",
        "close": "0199a6f0-0200-7000-8000-000000000200",
    }

    # Act
    act = lambda: target.execute(CloseEscalationRequest.from_params(params, DM))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_answer_the_first_close_when_a_retry_comes_with_the_same_request_id(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, answer=True)
    github = FakeGitHub()
    target = _target(records, github)
    first = target.execute(_request(records))

    # Act
    second = target.execute(_request(records))

    # Assert
    assert second.to_data() == first.to_data()
    assert github.closed == [57]
    assert [record.kind for record in records.records(ESCALATION_LOG)].count("escalation.closed") == 1


def test_should_close_an_open_runner_escalation_with_a_comment_when_the_cause_cleared(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records, opener="runner")
    github = FakeGitHub()
    target = _target(records, github)
    outcome = "The login is back; the Factory resumed."

    # Act
    result = target.close_resolved(
        "runner:escalation:57", "runner:claude-login:2026-11-02T09:12:closed", outcome
    )

    # Assert
    assert [(number, outcome in body) for number, body in github.commented] == [(57, True)]
    assert github.closed == [57]
    closed = records.records(ESCALATION_LOG)[-1]
    assert (closed.kind, closed.agent) == ("escalation.closed", "runner")
    assert closed.fields == {"escalation_id": opened.id, "outcome": outcome}
    assert result.to_data() == {
        "escalation_id": opened.id,
        "issue": 57,
        "url": "https://github.com/acme/shop/issues/57",
    }


def test_should_answer_the_first_close_when_the_cause_cleared_twice(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, opener="runner")
    github = FakeGitHub()
    target = _target(records, github)
    outcome = "The login is back; the Factory resumed."
    first = target.close_resolved(
        "runner:escalation:57", "runner:claude-login:2026-11-02T09:12:closed", outcome
    )

    # Act
    second = target.close_resolved(
        "runner:escalation:57", "runner:claude-login:2026-11-02T09:12:closed", outcome
    )

    # Assert
    assert second.to_data() == first.to_data()
    assert len(github.commented) == 1
    assert [record.kind for record in records.records(ESCALATION_LOG)].count("escalation.closed") == 1


def test_should_refuse_an_escalation_an_agent_opened_when_the_runner_closes_it_by_request_id(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    act = lambda: target.close_resolved(
        "delivery-manager:escalation:57", "runner:claude-login:2026-11-02T09:12:closed", "cleared"
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NOT_OWNER
    assert github.commented == []
    assert github.closed == []


def test_should_close_nothing_when_no_escalation_holds_the_opening_request_id(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    result = target.close_resolved(
        "runner:claude-login:2026-11-02T09:12", "runner:claude-login:2026-11-02T09:12:closed", "cleared"
    )

    # Assert
    assert result is None
    assert github.closed == []


def test_should_refuse_a_close_request_id_reused_with_another_outcome(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, opener="runner")
    github = FakeGitHub()
    target = _target(records, github)
    target.close_resolved(
        "runner:escalation:57", "runner:claude-login:2026-11-02T09:12:closed", "The login is back."
    )

    # Act
    act = lambda: target.close_resolved(
        "runner:escalation:57", "runner:claude-login:2026-11-02T09:12:closed", "Another outcome"
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert len(github.commented) == 1
    assert github.closed == [57]


def test_should_close_the_record_and_leave_the_pr_open_when_the_question_was_on_the_pr(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, answer=True, issue=42, pr=42)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    result = target.execute(_request(records))

    # Assert
    assert github.closed == []
    assert records.records(ESCALATION_LOG)[-1].kind == "escalation.closed"
    assert result.to_data()["url"] == "https://github.com/acme/shop/pull/42"


def test_should_leave_the_pr_open_when_the_runner_closes_its_question_there(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, opener="runner", issue=42, pr=42)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    target.close_resolved("runner:escalation:57", "runner:escalation-resolved:57", "The cause cleared")

    # Assert
    assert github.closed == []
    assert records.records(ESCALATION_LOG)[-1].kind == "escalation.closed"


def test_should_close_the_issue_when_an_older_question_names_a_pr_but_lives_on_an_issue(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, answer=True, pr=42)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    target.execute(_request(records))

    # Assert
    assert github.closed == [57]


def test_should_answer_and_write_nothing_when_the_merge_already_closed_the_question(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, answer=True, issue=42, pr=42)
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    records.append(
        ESCALATION_LOG, closed_record(escalation, "delivery-manager", "PR 42 merged", "dm:closed:pr", NOW)
    )
    before = records.records(ESCALATION_LOG)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    result = target.execute(_request(records))

    # Assert
    assert result.to_data()["url"] == "https://github.com/acme/shop/pull/42"
    assert (records.records(ESCALATION_LOG), github.closed) == (before, [])
