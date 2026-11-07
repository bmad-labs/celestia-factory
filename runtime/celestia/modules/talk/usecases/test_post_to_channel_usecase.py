from datetime import UTC, datetime

import pytest

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.talk.models.requests.post_to_channel_request import PostToChannelRequest
from celestia.modules.talk.usecases.ensure_interviews_channel_usecase import (
    EnsureInterviewsChannelUseCase,
)
from celestia.modules.talk.usecases.post_to_channel_usecase import PostToChannelUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.record_files import channel_file
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
OD = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


class FakeJournal:
    def note(self, path):
        pass


def _repository(factory_root):
    return JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW)


def _seed(records, channel="lab-1-general", members=("lab-1-dev", "lab-1-validator")):
    fields = {
        "channel": channel,
        "owner": "lab-1-dev",
        "visibility": "private",
        "members": list(members),
    }
    records.append(
        channel_file(channel),
        Record.create("lab-1-dev", "channel.created", f"lab-1-dev:channel:{channel}", fields, NOW),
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
        "request_id": "lab-1-dev:post:0012",
        "channel": "lab-1-general",
        "to": ["lab-1-validator"],
        "topic": "test data",
        "text": "Which seed user do your holdout runs log in with?",
    }
    return params | changes


def test_should_write_the_message_then_one_item_per_receiver_then_wake_each_when_a_member_posts(
    tmp_path,
):
    # Arrange
    records = _repository(tmp_path)
    _seed(records)
    woken = []
    target = PostToChannelUseCase(records, _bus(records, woken), lambda: NOW)
    request = PostToChannelRequest.from_params(_params(to=["lab-1-dev", "lab-1-validator"]), DEV)

    # Act
    result = target.execute(request)

    # Assert
    lines = records.records(channel_file("lab-1-general"))
    assert [(line.kind, line.agent) for line in lines] == [
        ("channel.created", "lab-1-dev"),
        ("channel.message", "lab-1-dev"),
    ]
    message = lines[-1]
    assert message.fields == {
        "channel": "lab-1-general",
        "from": "lab-1-dev",
        "to": ["lab-1-dev", "lab-1-validator"],
        "topic": "test data",
        "status": "open",
        "text": "Which seed user do your holdout runs log in with?",
        "via": "channel-post",
    }
    items = [records.records(inbox_log(agent))[0] for agent in ("lab-1-dev", "lab-1-validator")]
    assert [(item.kind, item.fields["item"], item.fields["ref"]) for item in items] == [
        ("inbox.item", "message", message.id),
        ("inbox.item", "message", message.id),
    ]
    assert all("text" not in item.fields for item in items)
    assert result.to_data() == {
        "record_id": message.id,
        "delivered_to": ["lab-1-dev", "lab-1-validator"],
    }
    assert [command.agent_id for command, _ in woken] == ["lab-1-dev", "lab-1-validator"]
    assert all(count == 1 for _, count in woken)


def test_should_put_an_interview_item_in_the_agents_inbox_when_the_od_asks(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    EnsureInterviewsChannelUseCase(records, lambda: NOW).execute()
    woken = []
    target = PostToChannelUseCase(records, _bus(records, woken), lambda: NOW)
    params = _params(
        request_id="operations-director:interview:7-2-1",
        channel="interviews",
        to=["po"],
        topic="interview",
        text="Story 7-2 took 3 Review Cycles: which document did you read twice?",
    )

    # Act
    result = target.execute(PostToChannelRequest.from_params(params, OD))

    # Assert
    message = records.records(channel_file("interviews"))[-1]
    assert (message.kind, message.agent, message.fields["topic"]) == (
        "channel.message",
        "operations-director",
        "interview",
    )
    [item] = records.records(inbox_log("po"))
    assert (item.kind, item.fields["item"], item.fields["ref"]) == (
        "inbox.item",
        "message",
        message.id,
    )
    assert item.fields["summary"] == ("New message in interviews from operations-director: interview")
    assert [command.agent_id for command, _ in woken] == ["po"]
    assert result.to_data()["delivered_to"] == ["po"]


def test_should_write_the_lab_receivers_item_in_its_lab_folder_when_the_message_arrives(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _seed(records)
    target = PostToChannelUseCase(records, _bus(records, []), lambda: NOW)

    # Act
    target.execute(PostToChannelRequest.from_params(_params(), DEV))

    # Assert
    assert len(records.records("labs/lab-1/agents/lab-1-validator/inbox.jsonl")) == 1
    assert not (tmp_path / "agents/lab-1-validator/inbox.jsonl").exists()


def test_should_refuse_with_cf205_and_write_nothing_when_a_non_member_posts(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _seed(records)
    woken = []
    target = PostToChannelUseCase(records, _bus(records, woken), lambda: NOW)

    # Act
    act = lambda: target.execute(PostToChannelRequest.from_params(_params(), PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NOT_CHANNEL_MEMBER
    assert "lab-1-general" in raised.value.message
    assert len(records.records(channel_file("lab-1-general"))) == 1
    assert records.records(inbox_log("lab-1-validator")) == []
    assert woken == []


def test_should_refuse_with_cf102_and_write_nothing_when_no_channel_has_that_name(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    target = PostToChannelUseCase(records, _bus(records, []), lambda: NOW)

    # Act
    act = lambda: target.execute(PostToChannelRequest.from_params(_params(channel="nope"), DEV))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN


@pytest.mark.parametrize(
    ("changes", "fields"),
    [
        ({"status": "answered"}, {"status": "answered"}),
        ({"status": "closed"}, {"status": "closed"}),
        (
            {
                "refs": ["docs/spec.md", "https://example.com/pr/42"],
                "reply_to": "0199a6f0-000f-7000-8000-00000000000f",
            },
            {
                "refs": ["docs/spec.md", "https://example.com/pr/42"],
                "reply_to": "0199a6f0-000f-7000-8000-00000000000f",
            },
        ),
    ],
    ids=["answered", "closed", "refs-and-reply"],
)
def test_should_write_the_optional_fields_when_the_post_gives_them(tmp_path, changes, fields):
    # Arrange
    records = _repository(tmp_path)
    _seed(records)
    target = PostToChannelUseCase(records, _bus(records, []), lambda: NOW)

    # Act
    target.execute(PostToChannelRequest.from_params(_params(**changes), DEV))

    # Assert
    message = records.records(channel_file("lab-1-general"))[-1]
    assert {name: message.fields[name] for name in fields} == fields


def test_should_write_one_item_and_wake_once_when_a_receiver_appears_twice(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _seed(records)
    woken = []
    target = PostToChannelUseCase(records, _bus(records, woken), lambda: NOW)

    # Act
    result = target.execute(
        PostToChannelRequest.from_params(_params(to=["lab-1-validator", "lab-1-validator"]), DEV)
    )

    # Assert
    assert len(records.records(inbox_log("lab-1-validator"))) == 1
    assert [command.agent_id for command, _ in woken] == ["lab-1-validator"]
    assert result.to_data()["delivered_to"] == ["lab-1-validator"]


def test_should_write_nothing_new_and_ring_nobody_when_the_same_post_retries(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _seed(records)
    woken = []
    target = PostToChannelUseCase(records, _bus(records, woken), lambda: NOW)
    first = target.execute(PostToChannelRequest.from_params(_params(), DEV))

    # Act
    again = target.execute(PostToChannelRequest.from_params(_params(), DEV))

    # Assert
    assert again == first
    assert len(records.records(channel_file("lab-1-general"))) == 2
    assert len(records.records(inbox_log("lab-1-validator"))) == 1
    assert [command.agent_id for command, _ in woken] == ["lab-1-validator"]


@pytest.mark.parametrize(
    ("changes", "code", "expected"),
    [
        ({"refs": ["docs/spec.md\nbody"]}, ErrorCode.INPUT_INVALID, "refs:"),
        ({"refs": ["x" * 2049]}, ErrorCode.INPUT_INVALID, "2048"),
        (
            {"refs": ["planning-artifacts/holdouts/checkout.md"]},
            ErrorCode.HOLDOUT_PATH_REFUSED,
            "holdout",
        ),
    ],
    ids=["line-break", "too-long", "holdout"],
)
def test_should_refuse_a_ref_that_is_not_a_path_or_link_when_the_post_gives_one(changes, code, expected):
    # Act
    act = lambda: PostToChannelRequest.from_params(_params(**changes), DEV)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is code
    assert expected in raised.value.message
