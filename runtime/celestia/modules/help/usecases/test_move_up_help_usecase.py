from datetime import UTC, datetime

import pytest

from celestia.modules.help.models.requests.move_up_help_request import MoveHelpUpRequest
from celestia.modules.help.models.requests.open_help_request import OpenHelpRequest
from celestia.modules.help.models.requests.reply_help_request import ReplyHelpRequest
from celestia.modules.help.usecases.fakes import repository
from celestia.modules.help.usecases.move_up_help_usecase import MoveHelpUpUseCase
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.help_ladder import HELP_LOG, requests_from
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
REVIEW_LEAD = Caller("review-lead", Role.REVIEW_LEAD, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _bus(log):
    bus = CommandBus()
    bus.register(WakeAgentCommand, lambda command: log.append(command.agent_id))
    return bus


def _open(records, caller=DEV, request_id="lab-1-dev:help:0001", **changes):
    params = {
        "request_id": request_id,
        "blocked": "The e2e test cannot log in.",
        "tried": "Seeded users; all get 401.",
        "looked": ["architecture §5: no seed user named"],
        "options": ["Create a seed user"],
        "recommendation": "Use the validator's seed user.",
    }
    use_case = OpenHelpUseCase(records, CommandBus(), lambda: NOW)
    return use_case.execute(OpenHelpRequest.from_params(params | changes, caller)).help_id


def _move(**changes):
    params = {"request_id": "lab-1-dev:help-move:0001", "help_id": ""}
    return params | changes


def test_should_close_the_lab_step_and_open_the_dm_step_when_the_requester_moves_up(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _open(records)
    woken = []
    target = MoveHelpUpUseCase(records, _bus(woken), lambda: NOW)

    # Act
    result = target.execute(MoveHelpUpRequest.from_params(_move(help_id=help_id), DEV))

    # Assert
    first, second = requests_from(records.records(HELP_LOG))
    assert first.status == "moved-up"
    assert first.moved_up.fields["reason"] == "cannot-help"
    assert second.step == "delivery-manager"
    assert second.parent_id == help_id
    assert second.helpers == ("delivery-manager",)
    assert second.blocked == first.blocked
    assert result.to_data() == {"moved_to": "delivery-manager", "next_help_id": second.id}
    [item] = records.records(inbox_log("delivery-manager"))
    assert item.fields["item"] == "help"
    assert item.fields["ref"] == second.id
    assert woken == ["delivery-manager"]


def test_should_link_the_third_step_to_the_first_request_when_a_request_moves_twice(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    first_id = _open(records)

    def move(**changes):
        return MoveHelpUpUseCase(records, CommandBus(), lambda: NOW).execute(
            MoveHelpUpRequest.from_params(_move(**changes), DEV)
        )

    second_id = move(help_id=first_id).next_help_id

    # Act
    third = move(request_id="lab-1-dev:help-move:0002", help_id=second_id)

    # Assert
    _, _, third_request = requests_from(records.records(HELP_LOG))
    assert third_request.step == "higher"
    assert third_request.parent_id == first_id
    assert third_request.requester == "lab-1-dev"
    assert third.next_help_id == third_request.id


def test_should_send_the_higher_step_back_to_the_dm_when_the_requester_moves_it_up(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _open(records, REVIEW_LEAD, request_id="review-lead:help:0001")
    target = MoveHelpUpUseCase(records, _bus([]), lambda: NOW)

    # Act
    result = target.execute(
        MoveHelpUpRequest.from_params(
            _move(request_id="review-lead:help-move:0001", help_id=help_id), REVIEW_LEAD
        )
    )

    # Assert
    assert result.to_data()["moved_to"] == "delivery-manager"
    assert requests_from(records.records(HELP_LOG))[0].moved_up.fields["reason"] == "cannot-help"


def test_should_refuse_a_request_that_is_not_the_callers_when_another_agent_moves_it(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _open(records)
    target = MoveHelpUpUseCase(records, _bus([]), lambda: NOW)

    # Act
    act = lambda: target.execute(MoveHelpUpRequest.from_params(_move(help_id=help_id), VALIDATOR))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NOT_OWNER


def test_should_refuse_an_answered_request_when_it_is_moved_up(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _open(records)
    ReplyHelpUseCase(records, CommandBus(), lambda: None, lambda: NOW).execute(
        ReplyHelpRequest.from_params(
            {
                "request_id": "lab-1-validator:reply:0001",
                "help_id": help_id,
                "reply": "answer",
                "text": "Use the seed user.",
            },
            VALIDATOR,
        )
    )
    target = MoveHelpUpUseCase(records, _bus([]), lambda: NOW)

    # Act
    act = lambda: target.execute(MoveHelpUpRequest.from_params(_move(help_id=help_id), DEV))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID


def test_should_refuse_an_unknown_request_when_no_record_has_that_id(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = MoveHelpUpUseCase(records, _bus([]), lambda: NOW)

    # Act
    act = lambda: target.execute(
        MoveHelpUpRequest.from_params(_move(help_id="0199a6f0-0100-7000-8000-000000000100"), DEV)
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_answer_the_same_next_request_when_a_move_retries(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _open(records)
    woken = []
    target = MoveHelpUpUseCase(records, _bus(woken), lambda: NOW)
    request = MoveHelpUpRequest.from_params(_move(help_id=help_id), DEV)

    # Act
    first = target.execute(request)
    again = target.execute(request)

    # Assert
    assert again.to_data() == first.to_data()
    assert len(requests_from(records.records(HELP_LOG))) == 2
    assert len(records.records(inbox_log("delivery-manager"))) == 1
    assert woken == ["delivery-manager"]


def test_should_refuse_a_reused_request_id_for_another_request_when_the_move_retries(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    first_id = _open(records)
    second_id = _open(records, PO, request_id="po:help:0001")
    target = MoveHelpUpUseCase(records, _bus([]), lambda: NOW)
    target.execute(MoveHelpUpRequest.from_params(_move(help_id=first_id), DEV))

    # Act
    act = lambda: target.execute(MoveHelpUpRequest.from_params(_move(help_id=second_id), DEV))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
