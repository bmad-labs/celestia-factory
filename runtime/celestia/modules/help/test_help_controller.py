from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.help.help_controller import HelpController
from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.help.usecases.fakes import (
    FakeConfig,
    FakeGitHub,
    FakeSessions,
    repository,
)
from celestia.modules.help.usecases.move_up_help_usecase import MoveHelpUpUseCase
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.record_decision_usecase import RecordDecisionUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import ESCALATION_LOG
from celestia.shared.domain.rules.help_ladder import HELP_LOG, requests_from
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
REPO = GitHubRepo("acme", "shop")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

PARAMS = {
    "request_id": "lab-1-dev:help:0001",
    "blocked": "The e2e test cannot log in.",
    "tried": "Seeded users; all get 401.",
    "looked": ["architecture §5: no seed user named"],
    "options": ["Create a seed user"],
    "recommendation": "Use the validator's seed user.",
}


def _controller(records, github=None, sessions=None):
    bus = CommandBus()
    github = github or FakeGitHub()
    return HelpController(
        OpenHelpUseCase(records, bus, lambda: NOW),
        ReplyHelpUseCase(records, bus, lambda: None, lambda: NOW),
        MoveHelpUpUseCase(records, bus, lambda: NOW),
        OpenEscalationUseCase(github, records, sessions or FakeSessions(), FakeConfig(), REPO, lambda: NOW),
        CloseEscalationUseCase(github, records, REPO, lambda: NOW),
        RecordDecisionUseCase(
            github, records, sessions or FakeSessions(), FakeBus(), FakeConfig(), lambda: NOW
        ),
    )


def test_should_answer_the_step_and_its_helpers_when_the_open_method_runs(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = _controller(records)

    # Act
    response = target.agent_help_request_open(DEV, PARAMS)

    # Assert
    assert response.to_dict()["status"] == "ok"
    assert response.data["step"] == "lab"
    assert response.data["helpers"] == ["lab-1-validator"]


def test_should_answer_the_reply_record_when_a_helper_replies(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    controller = _controller(records)
    help_id = controller.agent_help_request_open(DEV, PARAMS).data["help_id"]

    # Act
    response = controller.agent_help_request_reply(
        VALIDATOR,
        {"request_id": "lab-1-validator:reply:1", "help_id": help_id, "reply": "answer", "text": "Here."},
    )

    # Assert
    [request] = requests_from(records.records(HELP_LOG))
    assert response.data == {"record_id": request.replies[0].id}
    assert request.status == "answered"


def test_should_answer_the_next_step_when_the_requester_moves_up(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    controller = _controller(records)
    help_id = controller.agent_help_request_open(DEV, PARAMS).data["help_id"]

    # Act
    response = controller.agent_help_request_move_up(
        DEV, {"request_id": "lab-1-dev:help-move:1", "help_id": help_id}
    )

    # Assert
    assert response.data["moved_to"] == "delivery-manager"
    assert response.data["next_help_id"] == requests_from(records.records(HELP_LOG))[1].id


DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
ESCALATION = {
    "request_id": "delivery-manager:escalation:1-2:rescue",
    "escalation_kind": "rescue",
    "question": "Should a locked account unlock by itself after 15 minutes?",
    "context": "PR 42 failed review 5 times.",
    "options": ["Unlock after 15 minutes", "Admin unlocks only"],
    "recommendation": "Unlock after 15 minutes",
    "default": "Story 1-2 waits; other Stories go on",
    "default_safe": False,
    "story_id": "1-2",
    "work": "The Factory builds the sign-in page of your shop.",
    "steps": ["Write the code", "Review the code", "You decide", "Merge the code"],
    "current_step": 3,
    "option_effects": ["A locked user can sign in again after 15 minutes.", "A locked user must ask you."],
    "recommended_option": 1,
}


def test_should_answer_the_issue_and_its_deadline_when_the_escalation_method_opens_one(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _controller(repository(tmp_path, NOW), github)

    # Act
    response = target.agent_escalation_open(DM, ESCALATION)

    # Assert
    assert response.to_dict()["status"] == "ok"
    assert response.data["issue"] == 57
    assert response.data["url"] == "https://github.com/acme/shop/issues/57"
    assert response.data["deadline"] == "2026-11-03T09:00:00Z"
    assert len(github.opened) == 1


def test_should_close_the_issue_when_the_same_method_names_one(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = records.append(
        ESCALATION_LOG,
        Record.create(
            "delivery-manager",
            "escalation.opened",
            "delivery-manager:escalation:1",
            {
                "issue": 57,
                "escalation_kind": "rescue",
                "question": "Should a locked account unlock by itself?",
                "context": "PR 42 failed review 5 times.",
                "options": ["Unlock", "Admin unlocks only"],
                "recommendation": "Unlock",
                "default": "Wait",
                "default_safe": True,
                "deadline": (NOW + timedelta(hours=24)).isoformat(),
            },
            NOW,
        ),
    )
    records.append(
        ESCALATION_LOG,
        Record.create(
            "delivery-manager",
            "escalation.answered",
            "delivery-manager:answer:1",
            {"escalation_id": opened.id, "decision_id": "0199a6f0-0300-7000-8000-000000000300"},
            NOW,
        ),
    )
    github = FakeGitHub()
    target = _controller(records, github)

    # Act
    response = target.agent_escalation_open(
        DM,
        {"request_id": "delivery-manager:close:1", "close": opened.id, "outcome": "Story 1-2 went on"},
    )

    # Assert
    assert response.data == {
        "escalation_id": opened.id,
        "issue": 57,
        "url": "https://github.com/acme/shop/issues/57",
    }
    assert github.closed == [57]


DECISION = {
    "request_id": "delivery-manager:decision:pr-43",
    "subject": "silver-pr",
    "question": "PR 43 touches payments. Merge it?",
    "user_words": "yes",
    "where": "https://github.com/acme/shop/pull/43#pullrequestreview-3001",
    "pr": 43,
    "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
}


def test_should_answer_the_decision_and_its_copy_when_the_record_method_runs(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = _controller(records)

    # Act
    response = target.agent_decision_record(DM, DECISION)

    # Assert
    [record] = records.records("decisions.jsonl")
    assert response.to_dict()["status"] == "ok"
    assert response.data == {
        "decision_id": record.id,
        "copy_url": "https://github.com/acme/shop/issues/57#issuecomment-1003",
    }


def test_should_refuse_the_decision_when_the_method_runs_outside_a_session(tmp_path):
    # Arrange
    target = _controller(repository(tmp_path, NOW))

    # Act
    act = lambda: target.agent_decision_record(Caller(), DECISION)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
