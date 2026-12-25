from datetime import UTC, datetime

import pytest

from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.github_writes.models.requests.close_pull_request_request import (
    ClosePullRequestRequest,
)
from celestia.modules.github_writes.usecases.close_pr_usecase import ClosePrUseCase
from celestia.modules.github_writes.usecases.fakes import FakeConfig, FakeGitHub, FakeSessions
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, closed_record, escalations_from
from celestia.shared.domain.rules.github_writes import outside_action_key, question_marker
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import Comment
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DIRECTOR = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "sid")
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
MANAGER = Caller("delivery-manager", Role.DELIVERY_MANAGER, "sid")
OWN_BODY = (
    "Shorter digest.\n\n<!-- factory-agent=operations-director; key=pr:proposal/digest:0a1b2c3d4e5f -->"
)
QUESTION = f"May I?\n\n{question_marker('operations-director', ['comment:pr-42:0a1b2c3d4e5f'])}"


def _github(**changes) -> FakeGitHub:
    state = {"head_branch": "proposal/digest", "pr_state": "OPEN", "merged_at": None, "pr_body": OWN_BODY}
    return FakeGitHub(**(state | changes))


def _target(github: FakeGitHub, records: FakeRecords | None = None) -> ClosePrUseCase:
    sessions = FakeSessions(
        (make_session("operations-director", Role.OPERATIONS_DIRECTOR, "sid", 4321, display_name="Zhongli"),)
    )
    return ClosePrUseCase(github, sessions, records or FakeRecords(), FakeConfig())


def _request(caller: Caller = DIRECTOR, **changes) -> ClosePullRequestRequest:
    params = {"request_id": "od:close:42", "number": 42, "reason": "A newer Proposal holds this change."}
    return ClosePullRequestRequest.from_params(params | changes, caller)


def test_should_say_why_and_name_the_new_pr_before_it_closes_the_callers_own_pr():
    # Arrange
    github = _github()
    target = _target(github)

    # Act
    data = target.execute(_request(replaced_by=57)).to_data()

    # Assert
    [(number, body, thread)] = github.commented
    assert (number, thread, github.ended) == (42, None, [42])
    assert body.startswith(
        "**[Zhongli · Operations Director]**\n\n"
        "I close this pull request without a merge.\n\nA newer Proposal holds this change.\n\n"
        "The work goes on in #57."
    )
    assert data == {"pr": 42, "url": "https://github.com/acme/shop/pull/42"}


def test_should_close_the_callers_pr_when_the_user_wrote_below_its_text():
    # Arrange
    github = _github(pr_body=f"{OWN_BODY}\n\nI read it. Thanks.")
    target = _target(github)

    # Act
    target.execute(_request(DIRECTOR))

    # Assert
    assert github.ended == [42]


@pytest.mark.parametrize("branch", ["story/4-2-login", "setup/lint-rules"])
def test_should_close_the_pr_of_a_dev_when_the_delivery_manager_asks(branch):
    # Arrange
    body = "The page.\n\n<!-- factory-agent=lab-1-dev; key=pr:4-2:0a1b2c3d4e5f -->"
    github = _github(head_branch=branch, pr_body=body)
    target = _target(github)

    # Act
    target.execute(_request(MANAGER))

    # Assert
    assert github.ended == [42]


@pytest.mark.parametrize(
    ("caller", "changes"),
    [
        (DIRECTOR, {"pr_body": "x\n\n<!-- factory-agent=architect; key=pr:blueprint/x:0a1b2c3d4e5f -->"}),
        (DIRECTOR, {"pr_body": "The User wrote this."}),
        (
            DIRECTOR,
            {
                "pr_body": f"{OWN_BODY}\n\nx\n\n<!-- factory-agent=architect; key=pr:blueprint/x:0a1b2c3d4e5f -->"
            },
        ),
        (DIRECTOR, {"by_factory": False}),
        (MANAGER, {"head_branch": "story/4-2-login", "by_factory": False}),
        (MANAGER, {}),
    ],
)
def test_should_refuse_when_the_pr_is_not_the_callers(caller, changes):
    # Arrange
    github = _github(**changes)
    target = _target(github)

    # Act
    act = lambda: target.execute(_request(caller))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NOT_OWNER
    assert (github.commented, github.ended) == ([], [])


def test_should_wait_when_the_user_did_not_answer_the_question_on_the_pr():
    # Arrange
    github = _github()
    github.write(42, QUESTION)
    target = _target(github)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError, match="no answer yet") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (github.commented, github.ended) == ([], [])


def test_should_close_when_the_user_answered_the_question_on_the_pr():
    # Arrange
    github = _github()
    github.write(42, QUESTION)
    github.write(42, "Close it.", author="phanes")
    target = _target(github)

    # Act
    target.execute(_request())

    # Assert
    assert github.ended == [42]


def test_should_close_when_the_escalation_on_the_pr_ended_without_a_word_of_the_user():
    # Arrange
    records = FakeRecords()
    fields = {
        "issue": 42,
        "pr": 42,
        "escalation_kind": "decision",
        "question": "May I?",
        "context": "Two digests.",
        "options": ["Yes", "No"],
        "recommendation": "Yes",
        "default": "Wait",
        "default_safe": True,
    }
    opened = Record.create("operations-director", "escalation.opened", "od:ask:42", fields, NOW)
    records.append(ESCALATION_LOG, opened)
    [escalation] = escalations_from([opened])
    records.append(ESCALATION_LOG, closed_record(escalation, "operations-director", "moot", "od:end:42", NOW))
    github = _github()
    key = outside_action_key("comment", "pr-42", "od:ask:42")
    github.write(42, f"May I?\n\n{question_marker('operations-director', [key])}")
    target = _target(github, records)

    # Act
    target.execute(_request())

    # Assert
    assert github.ended == [42]


def test_should_leave_the_pr_open_when_its_reason_was_not_posted():
    # Arrange
    github = _github()
    github.comment_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE)
    target = _target(github)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert github.ended == []


def test_should_refuse_when_the_pr_is_merged():
    # Arrange
    github = _github(pr_state="MERGED")
    target = _target(github)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError, match="is merged"):
        act()
    assert github.commented == []


def test_should_write_nothing_when_the_pr_is_closed_already():
    # Arrange
    github = _github(pr_state="CLOSED")
    target = _target(github)

    # Act
    data = target.execute(_request()).to_data()

    # Assert
    assert (data["pr"], github.commented, github.ended) == (42, [], [])


def test_should_close_without_a_second_comment_when_the_first_call_was_cut():
    # Arrange
    github = _github(existing_comment=Comment(1, "https://github.com/acme/shop/pull/42#issuecomment-1"))
    target = _target(github)

    # Act
    target.execute(_request())

    # Assert
    assert (github.commented, github.ended) == ([], [42])


def test_should_refuse_a_reason_that_mentions_the_user():
    # Arrange
    github = _github()
    target = _target(github)

    # Act
    act = lambda: target.execute(_request(reason="Please look, @phanes."))

    # Assert
    with pytest.raises(FactoryError, match="reason: the text mentions the User"):
        act()
    assert (github.commented, github.ended) == ([], [])


def test_should_refuse_when_a_pr_replaces_itself():
    # Arrange
    replaced_by = 42

    # Act
    act = lambda: _request(replaced_by=replaced_by)

    # Assert
    with pytest.raises(FactoryError, match="replaced_by"):
        act()
