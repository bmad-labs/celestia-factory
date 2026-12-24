from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

import pytest

from celestia.modules.help.models.requests.open_escalation_request import OpenEscalationRequest
from celestia.modules.help.usecases.fakes import (
    COMMENT,
    ISSUE,
    FakeConfig,
    FakeGitHub,
    FakeSessions,
    repository,
)
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import Comment
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
REPO = GitHubRepo("acme", "shop")
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "delivery-manager:escalation:1-2:rescue",
    "escalation_kind": "rescue",
    "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?",
    "context": "PR 42 failed review 5 times:\n```py\nif attempts >= 5: lock_until = now + delta\n```",
    "options": ["Unlock after 15 minutes", "Admin unlocks only"],
    "recommendation": "Unlock after 15 minutes",
    "default": "Story 1-2 waits; other Stories go on",
    "default_safe": False,
    "story_id": "1-2",
    "pr": 42,
    "work": "The Factory builds the sign-in page of your shop.",
    "steps": ["Write the code", "Review the code", "You decide", "Merge the code"],
    "current_step": 3,
    "option_effects": ["A locked user can sign in again after 15 minutes.", "A locked user must ask you."],
    "recommended_option": 1,
}


def _target(records, github=None):
    sessions = FakeSessions(
        (make_session("delivery-manager", Role.DELIVERY_MANAGER, "s-dm", 501, display_name="Nahida"),)
    )
    return OpenEscalationUseCase(
        github or FakeGitHub(),
        records,
        sessions,
        FakeConfig("phanes"),
        REPO,
        lambda: NOW,
    )


def test_should_open_one_issue_for_the_user_when_the_dm_asks(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    result = target.execute(OpenEscalationRequest.from_params(PARAMS, DM))

    # Assert
    [issue] = github.opened
    assert issue.title == PARAMS["question"]
    assert issue.labels == ("factory:escalation",)
    assert issue.assignee == "phanes"
    assert issue.body.startswith("**[Nahida · Delivery Manager]**\n\n**What the Factory was doing**")
    assert "<!-- factory-agent=delivery-manager; key=escalation:delivery-manager:" in issue.body
    assert result.to_data() == {
        "escalation_id": escalations_from(records.records(ESCALATION_LOG))[0].id,
        "issue": 57,
        "url": "https://github.com/acme/shop/issues/57",
        "deadline": "2026-11-03T09:00:00Z",
    }


def test_should_write_the_opening_record_after_the_issue_exists_when_the_open_succeeds(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    target.execute(OpenEscalationRequest.from_params(PARAMS, DM))

    # Assert
    [record] = records.records(ESCALATION_LOG)
    assert (record.kind, record.agent) == ("escalation.opened", "delivery-manager")
    assert record.fields["issue"] == 57
    assert record.fields["deadline"] == "2026-11-03T09:00:00Z"
    assert record.fields["story_id"] == "1-2"
    assert record.fields["pr"] == 42
    assert "sha" not in record.fields
    assert "help_id" not in record.fields


def test_should_use_the_hours_the_call_names_when_it_states_a_deadline(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = _target(records)
    params = {**PARAMS, "deadline_hours": 2, "request_id": "delivery-manager:escalation:2"}

    # Act
    result = target.execute(OpenEscalationRequest.from_params(params, DM))

    # Assert
    assert result.to_data()["deadline"] == "2026-11-02T11:00:00Z"


def test_should_carry_the_pr_and_the_sha_when_a_silver_review_asks(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = _target(records)
    params = {
        **PARAMS,
        "escalation_kind": "silver-review",
        "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
        "request_id": "delivery-manager:escalation:silver",
    }

    # Act
    target.execute(OpenEscalationRequest.from_params(params, DM))

    # Assert
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    assert escalation.escalation_kind == "silver-review"
    assert escalation.sha == "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"


@dataclass
class _CommentThenRefuse(FakeGitHub):
    """The comment lands, then the call fails before the record: the crash a retry must survive."""

    refusals: int = 1
    keys: list[str] = field(default_factory=list)

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        return COMMENT if key in self.keys else super().find_comment(number, key, review_thread)

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        posted = super().comment(number, body, in_reply_to)
        self.keys.append(body.rsplit("key=", 1)[1].split(" -->")[0].strip())
        if self.refusals > 0:
            self.refusals -= 1
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the comment read back failed")
        return posted


def _request(**changes) -> OpenEscalationRequest:
    return replace(OpenEscalationRequest.from_params(PARAMS, DM), **changes)


def test_should_open_no_new_issue_when_the_command_names_an_issue(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)

    # Act
    result = target.execute(_request(issue=77))

    # Assert
    assert github.opened == []
    assert [number for number, _ in github.commented] == [77]
    [record] = records.records(ESCALATION_LOG)
    assert record.fields["issue"] == 77
    assert result.to_data()["issue"] == 77


def test_should_comment_the_question_once_when_the_same_command_is_retried(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = _CommentThenRefuse()
    target = _target(records, github)
    request = _request(issue=77)

    # Act
    act = lambda: target.execute(request)
    with pytest.raises(FactoryError):
        act()
    target.execute(request)

    # Assert
    assert len(github.commented) == 1
    [record] = records.records(ESCALATION_LOG)
    assert record.fields["issue"] == 77


def test_should_ignore_an_issue_an_agent_names_when_the_request_is_read():
    # Arrange
    params = {**PARAMS, "issue": 77}

    # Act
    request = OpenEscalationRequest.from_params(params, DM)

    # Assert
    assert request.issue is None


def test_should_refuse_a_role_that_cannot_ask_the_user_when_a_dev_opens_one(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)
    request = OpenEscalationRequest.from_params({**PARAMS, "request_id": "lab-1-dev:escalation:1"}, DEV)

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert github.opened == []


def test_should_refuse_a_process_outside_a_session_when_the_caller_is_the_user(tmp_path):
    # Arrange
    target = OpenEscalationRequest.from_params

    # Act
    act = lambda: target(PARAMS, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_return_the_first_issue_when_a_retry_comes_with_the_same_request_id(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)
    first = target.execute(OpenEscalationRequest.from_params(PARAMS, DM))

    # Act
    second = target.execute(OpenEscalationRequest.from_params(PARAMS, DM))

    # Assert
    assert second.to_data() == first.to_data()
    assert len(github.opened) == 1
    assert len(records.records(ESCALATION_LOG)) == 1


def test_should_find_the_issue_by_key_when_the_record_was_lost(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub(existing_issue=ISSUE)
    target = _target(records, github)

    # Act
    result = target.execute(OpenEscalationRequest.from_params(PARAMS, DM))

    # Assert
    assert github.opened == []
    assert result.to_data()["issue"] == 57
    [record] = records.records(ESCALATION_LOG)
    assert record.fields["issue"] == 57


def test_should_refuse_a_reused_request_id_when_the_question_changed(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = _target(records)
    target.execute(OpenEscalationRequest.from_params(PARAMS, DM))
    changed = {**PARAMS, "question": "Another question?"}

    # Act
    act = lambda: target.execute(OpenEscalationRequest.from_params(changed, DM))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED


@pytest.mark.parametrize("name", ["work", "steps", "current_step", "option_effects", "recommended_option"])
def test_should_name_the_missing_field_when_an_agent_leaves_one_out(name):
    # Arrange
    params = {key: value for key, value in PARAMS.items() if key != name}

    # Act
    act = lambda: OpenEscalationRequest.from_params(params, DM)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith(f"{name}: ")


@pytest.mark.parametrize(
    ("name", "value"),
    [("option_effects", ["Only one effect."]), ("current_step", 5), ("recommended_option", 3)],
)
def test_should_name_the_field_when_it_does_not_fit_the_steps_or_the_options(name, value):
    # Arrange
    params = {**PARAMS, name: value}

    # Act
    act = lambda: OpenEscalationRequest.from_params(params, DM)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.message.startswith(f"{name}: ")


@pytest.mark.parametrize(
    ("name", "wrap"),
    [
        ("work", str),
        ("question", str),
        ("context", str),
        ("recommendation", str),
        ("default", str),
        ("steps", lambda text: [text, "Go on"]),
        ("options", lambda text: [text, "Wait"]),
        ("option_effects", lambda text: [text, "Wait"]),
    ],
)
def test_should_refuse_a_raw_record_id_when_a_user_text_holds_one(name, wrap):
    # Arrange
    record_id = "01a24939-546a-76a7-8299-9057865b81a1"
    params = {**PARAMS, "current_step": 1, name: wrap(f"See {record_id}")}

    # Act
    act = lambda: OpenEscalationRequest.from_params(params, DM)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith(f"{name}: ")
    assert record_id in raised.value.message
    assert "describe the thing in words" in raised.value.message


def test_should_show_a_record_id_only_in_the_technical_details_when_the_details_hold_one(tmp_path):
    # Arrange
    record_id = "01a24939-546a-76a7-8299-9057865b81a1"
    github = FakeGitHub()
    target = _target(repository(tmp_path, NOW), github)
    request = OpenEscalationRequest.from_params({**PARAMS, "details": f"- Record: `{record_id}`"}, DM)

    # Act
    target.execute(request)

    # Assert
    before, _, block = github.opened[0].body.partition("<details>")
    assert record_id in block
    assert "- Asked by: `delivery-manager`" in block
    assert record_id not in before


def test_should_return_the_first_answer_when_the_runner_words_the_same_ask_differently(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)
    first = replace(
        OpenEscalationRequest.from_params(PARAMS, DM), agent_id="runner", request_id="runner:sync-staging:a:b"
    )
    answer = target.execute(first)

    # Act
    again = target.execute(replace(first, question="New words from a new release?"))

    # Assert
    assert again.to_data() == answer.to_data()
    assert len(github.opened) == 1


def test_should_keep_every_later_part_readable_when_the_work_and_the_context_leave_a_fence_open(tmp_path):
    # Arrange
    github = FakeGitHub()
    params = {**PARAMS, "work": "```\nwork", "context": "```py\ncontext"}

    # Act
    _target(repository(tmp_path, NOW), github).execute(OpenEscalationRequest.from_params(params, DM))

    # Assert
    [issue] = github.opened
    assert "```\nwork\n```\n" in issue.body
    assert "```py\ncontext\n```\n" in issue.body
