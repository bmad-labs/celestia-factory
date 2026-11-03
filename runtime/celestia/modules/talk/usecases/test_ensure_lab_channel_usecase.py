from datetime import UTC, datetime

import pytest

from celestia.modules.talk.commands.ensure_lab_channel_command import EnsureLabChannelCommand
from celestia.modules.talk.commands.handlers.ensure_lab_channel_handler import (
    EnsureLabChannelHandler,
)
from celestia.modules.talk.usecases.ensure_lab_channel_usecase import EnsureLabChannelUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.channel import (
    header_of,
    members_of,
    name_problem,
    visibility_of,
)
from celestia.shared.domain.rules.record_files import channel_file
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PATH = channel_file("lab-1-general")


class FakeJournal:
    def note(self, path):
        pass


def _target(factory_root):
    records = JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    return EnsureLabChannelUseCase(records, lambda: NOW), records


def test_should_write_a_private_lab_general_channel_with_its_members_when_it_is_absent(tmp_path):
    # Arrange
    target, records = _target(tmp_path)

    # Act
    result = target.execute("lab-1")

    # Assert
    [header] = records.records(PATH)
    assert (header.kind, header.agent, header.request_id) == (
        "channel.created",
        "runner",
        "runner:channel:lab-1-general",
    )
    assert header.fields == {
        "channel": "lab-1-general",
        "owner": "delivery-manager",
        "visibility": "private",
        "members": ["lab-1-dev", "lab-1-validator", "delivery-manager"],
    }
    assert result.to_data()["record_id"] == header.id


def test_should_answer_the_header_and_write_nothing_when_the_lab_channel_exists(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    first = target.execute("lab-1")

    # Act
    second = target.execute("lab-1")

    # Assert
    assert second.to_data() == first.to_data()
    assert len(records.records(PATH)) == 1


def test_should_keep_the_lab_channel_inside_its_lab_folder_when_the_header_names_it(tmp_path):
    # Arrange
    target, records = _target(tmp_path)

    # Act
    target.execute("lab-1")

    # Assert
    [header] = records.records(PATH)
    assert PATH == "labs/lab-1/channels/general.jsonl"
    assert name_problem(header.fields["channel"], members_of(records.records(PATH))) is None
    assert visibility_of(records.records(PATH)) == "private"


def test_should_write_the_header_when_the_channel_file_has_no_header_and_no_message(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    joined = Record.create(
        "runner",
        "channel.member-added",
        "runner:channel-join:lab-1-dev",
        {"channel": "lab-1-general", "member": "lab-1-dev"},
        NOW,
    )
    records.append(PATH, joined)

    # Act
    target.execute("lab-1")

    # Assert
    assert [record.kind for record in records.records(PATH)] == ["channel.member-added", "channel.created"]
    assert header_of(records.records(PATH)) is not None


def test_should_refuse_cf101_when_the_channel_file_holds_a_message_and_no_header(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    message = Record.create(
        "runner",
        "channel.message",
        "runner:channel-post:lab-1-dev",
        {
            "channel": "lab-1-general",
            "from": "lab-1-dev",
            "to": ["lab-1-validator"],
            "topic": "hello",
            "status": "open",
            "text": "hello",
            "via": "channel-post",
        },
        NOW,
    )
    records.append(PATH, message)

    # Act
    act = lambda: target.execute("lab-1")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert [record.kind for record in records.records(PATH)] == ["channel.message"]


def test_should_write_the_lab_channel_when_the_handler_runs_it(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    bus = CommandBus()
    bus.register(EnsureLabChannelCommand, EnsureLabChannelHandler(target).execute)

    # Act
    bus.execute(EnsureLabChannelCommand("lab-2"))

    # Assert
    [header] = records.records(channel_file("lab-2-general"))
    assert header.fields["members"] == ["lab-2-dev", "lab-2-validator", "delivery-manager"]
