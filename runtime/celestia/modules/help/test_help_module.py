from datetime import UTC, datetime

import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.help.help_controller import HelpController
from celestia.modules.help.help_module import rpc_methods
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
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
REPO = GitHubRepo("acme", "shop")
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


def test_should_hold_the_five_help_methods_when_the_module_is_read(tmp_path):
    # Arrange
    target = _controller(repository(tmp_path, NOW))

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == [
        "agent.help-request.open",
        "agent.help-request.reply",
        "agent.help-request.move-up",
        "agent.escalation.open",
        "agent.decision.record",
    ]


def test_should_refuse_the_user_when_the_open_method_runs_outside_a_session(tmp_path):
    # Arrange
    controller = _controller(repository(tmp_path, NOW))
    run = rpc_methods(controller)["agent.help-request.open"]

    # Act
    act = lambda: run(Caller(), PARAMS)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
