from datetime import UTC, datetime

from celestia.modules.talk.commands.ensure_general_channel_command import EnsureGeneralChannelCommand
from celestia.modules.talk.commands.handlers.ensure_general_channel_handler import (
    EnsureGeneralChannelHandler,
)
from celestia.modules.talk.usecases.ensure_general_channel_usecase import EnsureGeneralChannelUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.rules.record_files import channel_file
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SHARED = ["po", "architect", "delivery-manager", "review-lead", "operations-director"]


class FakeJournal:
    def note(self, path):
        pass


def _target(factory_root):
    records = JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    return EnsureGeneralChannelUseCase(records, lambda: NOW), records


def test_should_write_a_public_general_channel_with_every_shared_agent_when_it_is_absent(tmp_path):
    # Arrange
    target, records = _target(tmp_path)

    # Act
    result = target.execute()

    # Assert
    [header] = records.records(channel_file("general"))
    assert (header.kind, header.agent) == ("channel.created", "runner")
    assert header.fields == {
        "channel": "general",
        "owner": "delivery-manager",
        "visibility": "public",
        "members": SHARED,
    }
    assert result.to_data() == {"record_id": header.id}


def test_should_return_the_first_header_and_add_no_line_when_the_general_channel_exists(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    first = target.execute()

    # Act
    again = target.execute()

    # Assert
    assert again == first
    assert len(records.records(channel_file("general"))) == 1


def test_should_write_the_header_when_the_start_command_runs_and_nothing_on_the_second_run(tmp_path):
    # Arrange
    ensure, records = _target(tmp_path)
    bus = CommandBus()
    handler = EnsureGeneralChannelHandler(ensure)
    bus.register(handler.command_type, handler.execute)

    # Act
    bus.execute(EnsureGeneralChannelCommand())
    bus.execute(EnsureGeneralChannelCommand())

    # Assert
    assert len(records.records(channel_file("general"))) == 1
