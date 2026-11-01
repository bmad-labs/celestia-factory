from datetime import UTC, datetime

from celestia.modules.help.help_controller import HelpController
from celestia.modules.help.usecases.fakes import repository
from celestia.modules.help.usecases.move_up_help_usecase import MoveHelpUpUseCase
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.help_ladder import HELP_LOG, requests_from
from celestia.shared.domain.types.caller import Caller

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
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


def _controller(records):
    bus = CommandBus()
    return HelpController(
        OpenHelpUseCase(records, bus, lambda: NOW),
        ReplyHelpUseCase(records, bus, lambda: NOW),
        MoveHelpUpUseCase(records, bus, lambda: NOW),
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
