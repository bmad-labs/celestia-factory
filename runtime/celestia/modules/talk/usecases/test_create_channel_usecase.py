from datetime import UTC, datetime

import pytest

from celestia.modules.talk.models.requests.create_channel_request import CreateChannelRequest
from celestia.modules.talk.usecases.create_channel_usecase import CreateChannelUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import channel_file
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
CALLER = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


class FakeJournal:
    def note(self, path):
        pass


def _target(factory_root):
    records = JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    return CreateChannelUseCase(records, lambda: NOW), records


def _request(**changes):
    params = {
        "request_id": "po:channel:general-2",
        "channel": "general-2",
        "visibility": "public",
        "members": ["po", "architect"],
    }
    return CreateChannelRequest.from_params(params | changes, CALLER)


def test_should_write_the_header_with_members_and_visibility_when_a_shared_agent_opens(tmp_path):
    # Arrange
    target, records = _target(tmp_path)

    # Act
    result = target.execute(_request())

    # Assert
    [header] = records.records(channel_file("general-2"))
    assert header.kind == "channel.created"
    assert header.agent == "po"
    assert header.fields == {
        "channel": "general-2",
        "owner": "po",
        "visibility": "public",
        "members": ["po", "architect"],
    }
    assert result.to_data() == {"record_id": header.id}


def test_should_write_a_lab_channel_in_the_lab_folder_without_the_prefix_when_every_member_is_in_lab_1(
    tmp_path,
):
    # Arrange
    target, records = _target(tmp_path)
    params = {
        "request_id": "lab-1-dev:channel:lab-1-general",
        "channel": "lab-1-general",
        "visibility": "private",
        "members": ["lab-1-dev", "lab-1-validator"],
    }
    request = CreateChannelRequest.from_params(
        params, Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
    )

    # Act
    target.execute(request)

    # Assert
    assert len(records.records("labs/lab-1/channels/general.jsonl")) == 1
    assert records.records(channel_file("lab-1-general"))
    assert not (tmp_path / "channels/lab-1-general.jsonl").exists()


def test_should_answer_the_first_header_and_add_no_line_when_the_same_request_repeats(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    first = target.execute(_request())

    # Act
    again = target.execute(_request())

    # Assert
    assert again == first
    assert len(records.records(channel_file("general-2"))) == 1


def test_should_refuse_with_cf104_when_the_request_id_repeats_with_other_members(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    target.execute(_request())

    # Act
    act = lambda: target.execute(_request(members=["po", "review-lead"]))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert len(records.records(channel_file("general-2"))) == 1


def test_should_refuse_with_cf302_when_another_request_opened_the_same_name(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    target.execute(_request())

    # Act
    act = lambda: target.execute(_request(request_id="architect:channel:general-2"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID
    assert "general-2" in raised.value.message
    assert len(records.records(channel_file("general-2"))) == 1


def test_should_refuse_with_cf207_when_the_caller_is_not_in_a_session():
    # Arrange
    params = {"request_id": "po:channel:general-2", "channel": "general-2", "visibility": "public"}
    params["members"] = ["po"]

    # Act
    act = lambda: CreateChannelRequest.from_params(params, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_refuse_with_cf101_naming_channel_when_every_member_is_in_a_lab_and_the_name_has_no_prefix():
    # Arrange
    params = {
        "request_id": "lab-1-dev:channel:standup",
        "channel": "standup",
        "visibility": "private",
        "members": ["lab-1-dev", "lab-1-validator"],
    }
    caller = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    act = lambda: CreateChannelRequest.from_params(params, caller)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith("channel:")
    assert "lab-1-" in raised.value.message


def test_should_refuse_with_cf101_naming_members_when_the_owner_is_not_a_member():
    # Arrange
    params = {
        "request_id": "po:channel:general-2",
        "channel": "general-2",
        "visibility": "public",
        "members": ["architect"],
    }

    # Act
    act = lambda: CreateChannelRequest.from_params(params, CALLER)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith("members:")
