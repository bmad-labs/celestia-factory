from datetime import UTC, datetime

import pytest

from celestia.modules.talk.models.requests.add_channel_member_request import AddChannelMemberRequest
from celestia.modules.talk.usecases.add_channel_member_usecase import AddChannelMemberUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import channel_file
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
CALLER = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
LAB_CALLER = Caller("lab-2-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


class FakeJournal:
    def note(self, path):
        pass


def _repository(factory_root):
    return JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW)


def _seed(records, visibility="private"):
    fields = {
        "channel": "general",
        "owner": "po",
        "visibility": visibility,
        "members": ["po"],
    }
    records.append(
        channel_file("general"),
        Record.create("po", "channel.created", "po:channel:general", fields, NOW),
    )


def _request(**changes):
    params = {
        "request_id": "po:channel-join:architect",
        "channel": "general",
        "member": "architect",
    }
    return AddChannelMemberRequest.from_params(params | changes, CALLER)


@pytest.mark.parametrize("visibility", ["private", "public"], ids=["private", "public"])
def test_should_add_any_member_when_the_owner_asks(tmp_path, visibility):
    # Arrange
    records = _repository(tmp_path)
    _seed(records, visibility)
    target = AddChannelMemberUseCase(records, lambda: NOW)

    # Act
    result = target.execute(_request())

    # Assert
    [joined] = records.records(channel_file("general"))[1:]
    assert (joined.kind, joined.agent) == ("channel.member-added", "po")
    assert joined.fields == {"channel": "general", "member": "architect"}
    assert result.to_data() == {"record_id": joined.id}


def test_should_add_itself_when_a_lab_agent_joins_a_public_channel(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _seed(records, "public")
    target = AddChannelMemberUseCase(records, lambda: NOW)
    params = {
        "request_id": "lab-2-dev:channel-join:general",
        "channel": "general",
        "member": "lab-2-dev",
    }

    # Act
    result = target.execute(AddChannelMemberRequest.from_params(params, LAB_CALLER))

    # Assert
    joined = records.records(channel_file("general"))[-1]
    assert joined.fields["member"] == "lab-2-dev"
    assert result.to_data() == {"record_id": joined.id}


def test_should_refuse_with_cf201_when_a_non_owner_adds_another_agent_to_a_public_channel(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _seed(records, "public")
    target = AddChannelMemberUseCase(records, lambda: NOW)
    caller = Caller("architect", Role.ARCHITECT, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
    request = AddChannelMemberRequest.from_params(
        {"request_id": "architect:channel-join:review-lead", "channel": "general", "member": "review-lead"},
        caller,
    )

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert len(records.records(channel_file("general"))) == 1


def test_should_refuse_with_cf201_when_a_non_owner_joins_a_private_channel(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _seed(records, "private")
    target = AddChannelMemberUseCase(records, lambda: NOW)
    params = {
        "request_id": "architect:channel-join:architect",
        "channel": "general",
        "member": "architect",
    }
    caller = Caller("architect", Role.ARCHITECT, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    act = lambda: target.execute(AddChannelMemberRequest.from_params(params, caller))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert len(records.records(channel_file("general"))) == 1


def test_should_refuse_with_cf102_when_no_channel_has_that_name(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    target = AddChannelMemberUseCase(records, lambda: NOW)

    # Act
    act = lambda: target.execute(_request(channel="nope"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN
    assert "nope" in raised.value.message
