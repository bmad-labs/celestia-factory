import pytest

from celestia.modules.github_writes.models.requests.open_issue_request import OpenIssueRequest
from celestia.modules.github_writes.usecases.fakes import ISSUE, FakeConfig, FakeGitHub, FakeSessions
from celestia.modules.github_writes.usecases.open_issue_usecase import OpenIssueUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import Issue
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "delivery-manager:release:epic-1",
    "title": "The login MVP is ready to try",
    "body": "## What was built\nLockout.",
    "labels": ["factory:release"],
}


def _target(github):
    sessions = FakeSessions(
        (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 4321, display_name="Domain Keeper"),)
    )
    return OpenIssueUseCase(github, sessions, FakeConfig("octocat"))


def _request(caller=DM, **changes):
    return OpenIssueRequest.from_params({**PARAMS, **changes}, caller)


def test_should_open_an_issue_with_the_header_labels_and_no_assignee_when_the_dm_does_not_ask(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    result = target.execute(_request())

    # Assert
    assert (result.issue, result.url) == (ISSUE.number, ISSUE.url)
    [issued] = github.issued
    assert issued.labels == ("factory:release",)
    assert issued.assignee is None
    assert issued.body.startswith("**[Domain Keeper · Delivery Manager]**\n\n## What was built")
    assert "key=issue:delivery-manager:" in issued.body


def test_should_assign_the_user_when_the_delivery_manager_asks_for_it():
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    target.execute(_request(assign_user=True))

    # Assert
    assert github.issued[0].assignee == "octocat"


def test_should_refuse_cf201_before_any_github_call_when_a_dev_assigns_the_user():
    # Arrange
    github = FakeGitHub()
    target = _target(github)
    dev = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    act = lambda: target.execute(_request(dev, assign_user=True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert (github.lookups, github.issued) == ([], [])


@pytest.mark.parametrize("changes", [{"title": "Ask @octocat"}, {"body": "Lockout. @octocat, please look."}])
def test_should_refuse_an_issue_that_mentions_the_user(changes):
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    act = lambda: target.execute(_request(**changes))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert github.issued == []


def test_should_return_the_existing_issue_and_write_nothing_when_the_lookup_finds_it():
    # Arrange
    existing = Issue(58, "https://github.com/acme/shop/issues/58")
    github = FakeGitHub(existing_issue=existing)
    target = _target(github)

    # Act
    result = target.execute(_request())

    # Assert
    assert (result.issue, result.url) == (58, existing.url)
    assert github.issued == []


def test_should_refuse_cf207_when_the_caller_is_outside_every_factory_session():
    # Arrange
    target = OpenIssueRequest

    # Act
    act = lambda: target.from_params(PARAMS, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
