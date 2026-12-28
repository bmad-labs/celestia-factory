from datetime import UTC, datetime

import pytest

from celestia.modules.help.models.requests.open_help_request import LOOKED_EMPTY, OpenHelpRequest
from celestia.modules.help.usecases.fakes import repository
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.help_ladder import HELP_LOG
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.record_files import channel_file
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
REVIEW_LEAD = Caller("review-lead", Role.REVIEW_LEAD, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _channel(records, members=("lab-1-dev", "lab-1-validator")):
    fields = {
        "channel": "lab-1-general",
        "owner": "lab-1-dev",
        "visibility": "private",
        "members": list(members),
    }
    records.append(
        channel_file("lab-1-general"),
        Record.create("lab-1-dev", "channel.created", "lab-1-dev:channel:general", fields, NOW),
    )


def _bus(records, log):
    """The real bus; each wake notes its command and how many items its receiver already holds."""
    bus = CommandBus()

    def wake(command):
        log.append((command, len(records.records(inbox_log(command.agent_id)))))

    bus.register(WakeAgentCommand, wake)
    return bus


def _params(**changes):
    params = {
        "request_id": "lab-1-dev:help:0001",
        "story_id": "1-2",
        "blocked": "The e2e test for the lock message cannot log in.",
        "tried": "Seed users from fixtures/users.json; all get 401.",
        "looked": ["architecture §5 test data: no seed user named"],
        "options": ["Create a seed user", "Use the validator's seed user"],
        "recommendation": "Use the validator's seed user.",
    }
    return params | changes


def test_should_open_at_the_lab_and_ring_the_other_lab_agent_when_a_lab_agent_asks(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _channel(records)
    woken = []
    target = OpenHelpUseCase(records, _bus(records, woken), lambda: NOW)
    request = OpenHelpRequest.from_params(_params(), DEV)

    # Act
    result = target.execute(request)

    # Assert
    [opened] = records.records(HELP_LOG)
    assert opened.kind == "help.opened"
    assert opened.agent == "lab-1-dev"
    assert opened.fields == {
        "step": "lab",
        "helpers": ["lab-1-validator"],
        "story_id": "1-2",
        "blocked": "The e2e test for the lock message cannot log in.",
        "tried": "Seed users from fixtures/users.json; all get 401.",
        "looked": ["architecture §5 test data: no seed user named"],
        "options": ["Create a seed user", "Use the validator's seed user"],
        "recommendation": "Use the validator's seed user.",
    }
    [item] = records.records(inbox_log("lab-1-validator"))
    assert item.agent == "lab-1-dev"
    assert item.fields["to"] == "lab-1-validator"
    assert item.fields["item"] == "help"
    assert item.fields["ref"] == opened.id
    assert result.to_data() == {
        "help_id": opened.id,
        "step": "lab",
        "helpers": ["lab-1-validator"],
    }
    assert [command.agent_id for command, _ in woken] == ["lab-1-validator"]
    assert woken[0][1] == 1


def test_should_write_the_request_before_the_item_and_ring_after_it_when_a_lab_agent_asks(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _channel(records)
    seen = []
    bus = CommandBus()

    def wake(command):
        seen.append((len(records.records(HELP_LOG)), len(records.records(inbox_log(command.agent_id)))))

    bus.register(WakeAgentCommand, wake)
    target = OpenHelpUseCase(records, bus, lambda: NOW)

    # Act
    target.execute(OpenHelpRequest.from_params(_params(), DEV))

    # Assert
    assert seen == [(1, 1)]


def test_should_open_at_the_delivery_manager_when_the_po_asks(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = OpenHelpUseCase(records, _bus(records, []), lambda: NOW)

    # Act
    result = target.execute(OpenHelpRequest.from_params(_params(request_id="po:help:0001"), PO))

    # Assert
    [opened] = records.records(HELP_LOG)
    assert opened.fields["step"] == "delivery-manager"
    assert opened.fields["helpers"] == ["delivery-manager"]
    assert result.to_data()["step"] == "delivery-manager"


def test_should_open_at_higher_when_the_review_lead_asks(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = OpenHelpUseCase(records, _bus(records, []), lambda: NOW)

    # Act
    target.execute(OpenHelpRequest.from_params(_params(request_id="review-lead:help:0001"), REVIEW_LEAD))

    # Assert
    [opened] = records.records(HELP_LOG)
    assert opened.fields["step"] == "higher"
    assert opened.fields["helpers"] == ["delivery-manager"]


def test_should_not_ask_the_delivery_manager_when_it_is_a_member_of_the_lab_channel(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _channel(records, ("delivery-manager", "lab-1-dev", "lab-1-validator"))
    target = OpenHelpUseCase(records, _bus(records, []), lambda: NOW)
    request = OpenHelpRequest.from_params(_params(), DEV)

    # Act
    result = target.execute(request)

    # Assert
    assert result.to_data()["helpers"] == ["lab-1-validator"]
    assert records.records(inbox_log("lab-1-validator"))[0].fields["item"] == "help"
    assert records.records(inbox_log("delivery-manager")) == []


def test_should_refuse_an_empty_looked_when_the_request_has_no_place_looked_at(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = OpenHelpRequest.from_params

    # Act
    act = lambda: target(_params(looked=[]), DEV)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message == LOOKED_EMPTY
    assert records.records(HELP_LOG) == []


def test_should_return_the_first_request_and_ring_once_when_the_same_request_id_retries(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _channel(records)
    woken = []
    target = OpenHelpUseCase(records, _bus(records, woken), lambda: NOW)
    request = OpenHelpRequest.from_params(_params(), DEV)

    # Act
    first = target.execute(request)
    again = target.execute(request)

    # Assert
    assert again.to_data() == first.to_data()
    assert len(records.records(HELP_LOG)) == 1
    assert len(records.records(inbox_log("lab-1-validator"))) == 1
    assert len(woken) == 1


def test_should_refuse_a_process_outside_a_session_when_the_caller_is_the_user(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = OpenHelpRequest.from_params

    # Act
    act = lambda: target(_params(), Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert records.records(HELP_LOG) == []
