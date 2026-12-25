from datetime import UTC, datetime

import pytest

from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.help.models.requests.record_decision_request import RecordDecisionRequest
from celestia.modules.help.usecases.fakes import (
    COMMENT,
    FakeConfig,
    FakeGitHub,
    FakeSessions,
    repository,
)
from celestia.modules.help.usecases.record_decision_usecase import RecordDecisionUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.decision import DECISIONS_LOG
from celestia.shared.domain.rules.escalation import (
    ESCALATION_LOG,
    KEEP_PAUSED_OPTION,
    escalations_from,
)
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "delivery-manager:decision:57",
    "subject": "escalation",
    "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?",
    "user_words": "unlock after 15 min is fine",
    "where": "https://github.com/acme/shop/issues/57#issuecomment-2001",
}


def _seed(records) -> str:
    """One open Escalation on issue 57, as `celestia escalation open` writes it; its id is the answer."""
    _seed_record(records)
    return _opened_id(records)


def _target(records, github=None, bus=None):
    sessions = FakeSessions(
        (make_session("delivery-manager", Role.DELIVERY_MANAGER, "s-dm", 501, display_name="Nahida"),)
    )
    return RecordDecisionUseCase(
        github or FakeGitHub(), records, sessions, bus or FakeBus(), FakeConfig(), lambda: NOW
    )


def test_should_post_the_copy_and_write_the_decision_when_the_user_answered_on_the_issue(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    github = FakeGitHub()
    target = _target(records, github)
    request = RecordDecisionRequest.from_params({**PARAMS, "escalation_id": escalation_id}, DM)

    # Act
    result = target.execute(request)

    # Assert
    [(number, body)] = github.commented
    assert number == 57
    assert body.startswith("**[Nahida · Delivery Manager]**\n\n**The User's answer, recorded**")
    assert "key=decision:57:" in body
    [record] = records.records(DECISIONS_LOG)
    assert (record.kind, record.agent) == ("decision.recorded", "delivery-manager")
    assert record.fields["subject"] == "escalation"
    assert record.fields["user_words"] == "unlock after 15 min is fine"
    assert record.fields["where"] == PARAMS["where"]
    assert record.fields["escalation_id"] == escalation_id
    assert record.fields["copy_url"] == COMMENT.url
    assert result.to_data() == {"decision_id": record.id, "copy_url": COMMENT.url}


def test_should_write_escalation_answered_when_the_decision_links_one(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    target = _target(records)
    request = RecordDecisionRequest.from_params({**PARAMS, "escalation_id": escalation_id}, DM)

    # Act
    result = target.execute(request)

    # Assert
    [answered] = [
        record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.answered"
    ]
    assert answered.agent == "delivery-manager"
    assert answered.fields == {"escalation_id": escalation_id, "decision_id": result.decision_id}
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    assert escalation.status.value == "answered"


def test_should_record_a_second_answer_when_the_escalation_was_answered_once(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    target = _target(records)
    first = target.execute(RecordDecisionRequest.from_params({**PARAMS, "escalation_id": escalation_id}, DM))
    second = {
        **PARAMS,
        "request_id": "delivery-manager:decision:57:second",
        "user_words": "2",
        "where": "https://github.com/acme/shop/issues/57#issuecomment-2002",
        "escalation_id": escalation_id,
    }

    # Act
    result = target.execute(RecordDecisionRequest.from_params(second, DM))

    # Assert
    answered = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.answered"]
    assert len(answered) == 2
    assert {record.fields["decision_id"] for record in answered} == {
        first.decision_id,
        result.decision_id,
    }
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    assert escalation.status.value == "answered"


def test_should_return_the_first_copy_when_the_same_request_id_runs_again(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    github = FakeGitHub()
    target = _target(records, github)
    request = {**PARAMS, "escalation_id": escalation_id}
    first = target.execute(RecordDecisionRequest.from_params(request, DM))

    # Act
    second = target.execute(RecordDecisionRequest.from_params(request, DM))

    # Assert
    assert second.to_data() == first.to_data()
    assert len(github.commented) == 1
    assert len(records.records(DECISIONS_LOG)) == 1
    answered = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.answered"]
    assert len(answered) == 1


def test_should_post_on_the_issue_the_retry_already_copied_into_when_the_record_was_lost(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    github = FakeGitHub(existing_comment=COMMENT)
    target = _target(records, github)
    request = RecordDecisionRequest.from_params({**PARAMS, "escalation_id": escalation_id}, DM)

    # Act
    result = target.execute(request)

    # Assert
    assert github.commented == []
    assert [(number, review_thread) for number, _, review_thread in github.comment_lookups] == [(57, False)]
    assert result.copy_url == COMMENT.url
    assert len(records.records(DECISIONS_LOG)) == 1


def test_should_refuse_a_reused_request_id_when_the_words_changed(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    target = _target(records)
    target.execute(RecordDecisionRequest.from_params({**PARAMS, "escalation_id": escalation_id}, DM))
    changed = {**PARAMS, "escalation_id": escalation_id, "user_words": "no, only an admin"}

    # Act
    act = lambda: target.execute(RecordDecisionRequest.from_params(changed, DM))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED


def test_should_refuse_a_process_outside_a_session_when_the_caller_is_the_user():
    # Arrange
    target = RecordDecisionRequest.from_params

    # Act
    act = lambda: target(PARAMS, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_refuse_an_escalation_id_no_record_holds_when_the_call_links_one(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)
    request = RecordDecisionRequest.from_params(
        {**PARAMS, "escalation_id": "0199a6f0-0200-7000-8000-0000000002ff"}, DM
    )

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN
    assert github.commented == []


def test_should_refuse_a_decision_with_no_place_for_its_copy_when_no_issue_is_named(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)
    request = RecordDecisionRequest.from_params(
        {
            "request_id": "po:decision:reading",
            "subject": "blueprint-reading",
            "question": "Did I read the Blueprint right?",
            "user_words": "yes",
            "where": "session 6f1c2d3e, turn 4",
        },
        Caller("po", Role.PO, DM.session_id),
    )

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert github.commented == []
    assert records.records(DECISIONS_LOG) == []


def test_should_copy_the_approval_onto_the_pull_request_when_the_subject_is_a_silver_pr(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)
    request = RecordDecisionRequest.from_params(
        {
            "request_id": "delivery-manager:decision:pr-43",
            "subject": "silver-pr",
            "question": "PR 43 touches payments. Merge it?",
            "user_words": "yes",
            "where": "https://github.com/acme/shop/pull/43#pullrequestreview-3001",
            "pr": 43,
            "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
        },
        DM,
    )

    # Act
    target.execute(request)

    # Assert
    assert [number for number, _ in github.commented] == [43]
    [record] = records.records(DECISIONS_LOG)
    assert (record.fields["pr"], record.fields["sha"]) == (
        43,
        "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
    )
    assert "escalation_id" not in record.fields


def test_should_record_subject_split_with_the_plan_pr_as_copy_url_when_the_user_answers(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    target = _target(records, github)
    po = Caller("po", Role.PO, DM.session_id)
    sha = "9f2c1b3a4d5e6f708192a3b4c5d6e7f8091a2b3c"
    request = RecordDecisionRequest.from_params(
        {
            "request_id": "po:decision:plan-11",
            "subject": "split",
            "question": "I will write epic-9 and Story 9.1. Go ahead?",
            "user_words": "Yes, go ahead with those Stories.",
            "where": "session 6f1c2d3e, turn 4",
            "pr": 11,
            "sha": sha,
            "work_unit": "epic-9",
        },
        po,
    )

    # Act
    result = target.execute(request)

    # Assert
    assert [number for number, _ in github.commented] == [11]
    [record] = records.records(DECISIONS_LOG)
    assert record.fields["subject"] == "split"
    assert record.fields["user_words"] == "Yes, go ahead with those Stories."
    assert (record.fields["pr"], record.fields["sha"], record.fields["work_unit"]) == (
        11,
        sha,
        "epic-9",
    )
    assert record.fields["copy_url"] == COMMENT.url
    assert result.to_data()["copy_url"] == COMMENT.url


def test_should_copy_on_the_issue_the_call_names_when_post_on_names_one(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    github = FakeGitHub()
    target = _target(records, github)
    request = RecordDecisionRequest.from_params(
        {
            **PARAMS,
            "escalation_id": escalation_id,
            "post_on": "https://github.com/acme/shop/issues/61",
        },
        DM,
    )

    # Act
    target.execute(request)

    # Assert
    assert [number for number, _ in github.commented] == [61]


def _seed_login_escalation(records) -> str:
    opened = records.append(
        ESCALATION_LOG,
        Record.create(
            "runner",
            "escalation.opened",
            "runner:claude-login:2026-11-02T09:00",
            {
                "issue": 58,
                "escalation_kind": "rescue",
                "question": "The Factory's Claude Code login is gone. Run `celestia login`.",
                "context": "A turn ended with `authentication_failed`.",
                "options": ["I ran `celestia login`", KEEP_PAUSED_OPTION],
                "recommendation": "Run `celestia login`.",
                "default": "The Factory stays paused.",
                "default_safe": True,
                "deadline": "2026-11-03T09:00:00Z",
            },
            NOW,
        ),
    )
    return opened.id


def test_should_write_a_user_pause_when_the_user_chose_to_keep_the_factory_paused(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {**PARAMS, "user_words": KEEP_PAUSED_OPTION, "escalation_id": escalation_id}, DM
    )

    # Act
    target.execute(request)

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason) == ("pause", "User asked")


@pytest.mark.parametrize(("words", "pauses"), [("2", 1), ("Option 2.", 1), ("1", 0), ("not 2", 0), ("3", 0)])
def test_should_read_the_reply_number_as_its_words_when_the_user_answers_the_login_question(
    tmp_path, words, pauses
):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {**PARAMS, "user_words": words, "escalation_id": escalation_id}, DM
    )

    # Act
    target.execute(request)

    # Assert
    assert len([command for command in bus.commands if isinstance(command, PauseFactoryCommand)]) == pauses


def test_should_write_a_user_pause_when_the_answer_wraps_the_keep_option(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {
            **PARAMS,
            "user_words": f"Please {KEEP_PAUSED_OPTION.lower()} for now.",
            "escalation_id": escalation_id,
        },
        DM,
    )

    # Act
    target.execute(request)

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason) == ("pause", "User asked")


def test_should_write_a_user_pause_when_the_answer_paraphrases_the_keep_option(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {
            **PARAMS,
            "user_words": "keep it paused for now",
            "escalation_id": escalation_id,
        },
        DM,
    )

    # Act
    target.execute(request)

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason) == ("pause", "User asked")


def test_should_write_no_user_pause_when_the_answer_negates_the_keep_option(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {
            **PARAMS,
            "user_words": f"do not {KEEP_PAUSED_OPTION.lower()}",
            "escalation_id": escalation_id,
        },
        DM,
    )

    # Act
    target.execute(request)

    # Assert
    assert [command for command in bus.commands if isinstance(command, PauseFactoryCommand)] == []


def test_should_write_no_user_pause_when_the_answer_says_unpaused(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {**PARAMS, "user_words": "the Factory is unpaused", "escalation_id": escalation_id},
        DM,
    )

    # Act
    target.execute(request)

    # Assert
    assert [command for command in bus.commands if isinstance(command, PauseFactoryCommand)] == []


def test_should_write_a_user_pause_when_the_answer_is_the_keep_label_with_other_case(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {
            **PARAMS,
            "user_words": f"  {KEEP_PAUSED_OPTION.upper()}  ",
            "escalation_id": escalation_id,
        },
        DM,
    )

    # Act
    target.execute(request)

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason) == ("pause", "User asked")


def test_should_write_no_user_pause_when_the_answer_names_another_option(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed_login_escalation(records)
    bus = FakeBus()
    target = _target(records, bus=bus)
    request = RecordDecisionRequest.from_params(
        {**PARAMS, "user_words": "I ran `celestia login`", "escalation_id": escalation_id}, DM
    )

    # Act
    target.execute(request)

    # Assert
    assert [command for command in bus.commands if isinstance(command, PauseFactoryCommand)] == []


def _seed_record(records) -> None:
    records.append(
        ESCALATION_LOG,
        Record.create(
            "delivery-manager",
            "escalation.opened",
            "delivery-manager:escalation:seed",
            {
                "issue": 57,
                "escalation_kind": "decision",
                "question": PARAMS["question"],
                "context": "The Lab built a timer.",
                "options": ["Unlock after 15 minutes", "Admin unlocks only"],
                "recommendation": "Unlock after 15 minutes",
                "default": "The Story waits",
                "default_safe": False,
                "deadline": "2026-11-03T09:00:00Z",
            },
            NOW,
        ),
    )


def _opened_id(records) -> str:
    return next(record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.opened").id


def test_should_name_the_chosen_reply_in_the_copy_only_when_the_user_answers_with_a_number(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    github = FakeGitHub()
    escalation_id = _seed_login_escalation(records)
    target = _target(records, github)
    request = RecordDecisionRequest.from_params(
        {**PARAMS, "user_words": "1", "escalation_id": escalation_id}, DM
    )

    # Act
    target.execute(request)

    # Assert
    [(_, body)] = github.commented
    assert "> 1\n\n**This means:** I ran `celestia login`" in body
    [decision] = records.records(DECISIONS_LOG)
    assert decision.fields["user_words"] == "1"


@pytest.mark.parametrize("name", ["question", "where"])
def test_should_refuse_a_raw_record_id_when_the_agent_wrote_the_text(name):
    # Arrange
    params = {**PARAMS, name: "See 01a24939-546a-76a7-8299-9057865b81a1"}

    # Act
    act = lambda: RecordDecisionRequest.from_params(params, DM)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.message.startswith(f"{name}: ")


@pytest.mark.parametrize("name", ["question", "where"])
def test_should_post_nothing_when_the_agents_words_mention_the_user(tmp_path, name):
    # Arrange
    records = repository(tmp_path, NOW)
    escalation_id = _seed(records)
    github = FakeGitHub()
    target = _target(records, github)
    params = {**PARAMS, "escalation_id": escalation_id, name: "The comment of @phanes"}

    # Act
    act = lambda: target.execute(RecordDecisionRequest.from_params(params, DM))

    # Assert
    with pytest.raises(FactoryError, match=f"{name}: the text mentions the User"):
        act()
    assert (github.commented, len(records.records(DECISIONS_LOG))) == ([], 0)


def test_should_accept_a_raw_record_id_when_the_user_wrote_it():
    # Arrange
    words = "See 01a24939-546a-76a7-8299-9057865b81a1"

    # Act
    request = RecordDecisionRequest.from_params({**PARAMS, "user_words": words}, DM)

    # Assert
    assert request.user_words == words
