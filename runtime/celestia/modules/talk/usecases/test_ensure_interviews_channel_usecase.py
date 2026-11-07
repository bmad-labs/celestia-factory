from datetime import UTC, datetime

from celestia.modules.talk.commands.ensure_interviews_channel_command import (
    EnsureInterviewsChannelCommand,
)
from celestia.modules.talk.commands.handlers.ensure_interviews_channel_handler import (
    EnsureInterviewsChannelHandler,
)
from celestia.modules.talk.usecases.ensure_interviews_channel_usecase import (
    EnsureInterviewsChannelUseCase,
)
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.channel import CREATED
from celestia.shared.domain.rules.record_files import channel_file
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

NOW = datetime(2026, 11, 8, 9, 0, tzinfo=UTC)
SHARED = ["po", "architect", "delivery-manager", "review-lead", "operations-director"]


class FakeJournal:
    def note(self, path):
        pass


def _target(factory_root):
    records = JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    return EnsureInterviewsChannelUseCase(records, lambda: NOW), records


def test_should_create_the_interviews_channel_with_the_shared_agents_when_the_runner_starts(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    bus = CommandBus()
    handler = EnsureInterviewsChannelHandler(target)
    bus.register(handler.command_type, handler.execute)

    # Act
    bus.execute(EnsureInterviewsChannelCommand())

    # Assert
    [header] = records.records(channel_file("interviews"))
    assert (header.kind, header.agent, header.request_id) == (
        "channel.created",
        "runner",
        "runner:channel:interviews",
    )
    assert header.fields == {
        "channel": "interviews",
        "owner": "operations-director",
        "visibility": "public",
        "members": SHARED,
    }


def test_should_write_nothing_when_the_interviews_channel_exists(tmp_path):
    # Arrange
    target, records = _target(tmp_path)
    fields = {
        "channel": "interviews",
        "owner": "operations-director",
        "visibility": "public",
        "members": SHARED,
    }
    earlier = records.append(
        channel_file("interviews"),
        Record.create("runner", CREATED, "runner:channel:interviews:earlier", fields, NOW),
    )

    # Act
    result = target.execute()

    # Assert
    assert result.to_data() == {"record_id": earlier.id}
    assert len(records.records(channel_file("interviews"))) == 1
