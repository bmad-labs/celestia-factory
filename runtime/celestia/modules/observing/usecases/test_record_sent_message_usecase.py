from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.modules.observing.models.requests.record_sent_message_request import (
    RecordSentMessageRequest,
)
from celestia.modules.observing.usecases.fakes import FakeConfig, FakeHealth, FakeRecords, FakeRegistry
from celestia.modules.observing.usecases.record_sent_message_usecase import RecordSentMessageUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.display_names import pid_of_socket
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
TERM_SET = TermSet(
    "teyvat",
    "Name this Domain.",
    {"delivery-manager": "Domain Keeper", "review-lead": "Neuvillette", "po": "Nahida"},
)
LAB = Record.create(
    "runner",
    "lab.created",
    "runner:lab-create:lab-1",
    {
        "lab_id": "lab-1",
        "work_unit": "epic-2",
        "term_set": "teyvat",
        "lab_name": "Mondstadt",
        "dev_name": "Amber",
        "validator_name": "Kokomi",
        "port_base": 4100,
    },
    NOW,
)


class FakeBus:
    """Records each command the use case sends; nothing answers it."""

    def __init__(self):
        self.commands = []

    def execute(self, command):
        self.commands.append(command)


class FailingBus:
    """Records each command, then fails it: a wedged wake must not hide a written notice."""

    def __init__(self):
        self.commands = []

    def execute(self, command):
        self.commands.append(command)
        raise RuntimeError("no tmux server")


def _target(records=None, config=None, health=None, registry=None, bus=None):
    records = records or FakeRecords()
    return (
        RecordSentMessageUseCase(
            records,
            config or FakeConfig(TERM_SET),
            health or FakeHealth(),
            registry or FakeRegistry(),
            bus or FakeBus(),
            lambda: NOW,
            lambda: "abc",
        ),
        records,
    )


def _request(**changes):
    params = {"session_id": SESSION, "to": "Neuvillette", "text": "PR 42 is ready"}
    return RecordSentMessageRequest.from_params(params | changes)


def test_should_append_one_dm_message_when_the_receiver_name_is_known():
    # Arrange
    target, records = _target()

    # Act
    presenter = target.execute(_request(), "delivery-manager")

    # Assert
    [(path, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert path == "channels/dm-delivery-manager-review-lead.jsonl"
    assert (record.kind, record.agent, record.request_id) == (
        "channel.message",
        "runner",
        f"runner:dm:{SESSION}:abc",
    )
    assert record.fields == {
        "channel": "dm-delivery-manager-review-lead",
        "from": "delivery-manager",
        "to": ["review-lead"],
        "topic": "PR 42 is ready",
        "status": "open",
        "text": "PR 42 is ready",
        "via": "send-message",
    }
    assert (presenter.kind, presenter.ids) == ("channel.message", (record.id,))


def test_should_write_one_message_item_and_wake_the_dm_when_a_direct_message_arrives():
    # Arrange: the wedged-DM shape — an idle DM, a Validator's direct message, no prior item.
    bus = FakeBus()
    target, records = _target(bus=bus)

    # Act
    target.execute(_request(to="Domain Keeper"), "lab-1-validator")

    # Assert
    [channel] = [record for path, record in records.appended if path.startswith("channels/")]
    [item] = records.records(inbox_log("delivery-manager"))
    assert item.fields == {
        "to": "delivery-manager",
        "item": "message",
        "ref": channel.id,
        "summary": "Direct message from lab-1-validator: PR 42 is ready",
    }
    [command] = bus.commands
    assert (type(command).__name__, command.agent_id, command.item) == (
        "WakeAgentCommand",
        "delivery-manager",
        "message",
    )


def test_should_record_the_dm_when_the_receiver_is_a_labs_termset_title():
    # Arrange: a restarted Validator lists as the Term Set title, not its `lab.created` name.
    term_set = TermSet(
        "teyvat",
        "Name this Domain.",
        {"lab": "Domain", "delivery-manager": "Domain Keeper", "review-lead": "Neuvillette", "po": "Nahida"},
    )
    records = FakeRecords()
    records.paths["labs.jsonl"] = [LAB]
    bus = FakeBus()
    target = RecordSentMessageUseCase(
        records, FakeConfig(term_set), FakeHealth(), FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )

    # Act
    target.execute(_request(to="Domain 1 App Validator"), "delivery-manager")

    # Assert
    [channel] = [record for path, record in records.appended if path.startswith("channels/")]
    assert channel.fields["to"] == ["lab-1-validator"]
    [item] = records.records(inbox_log("lab-1-validator"))
    assert item.fields["to"] == "lab-1-validator"
    [command] = bus.commands
    assert command.agent_id == "lab-1-validator"


def test_should_write_no_second_item_or_wake_when_the_same_message_is_reported_again(tmp_path):
    # Arrange
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    bus = FakeBus()
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )

    # Act
    target.execute(_request(to="Domain Keeper"), "lab-1-validator")
    target.execute(_request(to="Domain Keeper"), "lab-1-validator")

    # Assert
    [channel] = records.records("channels/dm-delivery-manager-lab-1-validator.jsonl")
    [item] = records.records(inbox_log("delivery-manager"))
    assert item.fields["ref"] == channel.id
    assert [type(command).__name__ for command in bus.commands] == ["WakeAgentCommand"]


def test_should_sort_the_two_ids_when_the_receiver_sorts_first():
    # Arrange
    target, records = _target()

    # Act
    target.execute(_request(to="Domain Keeper"), "review-lead")

    # Assert
    [(path, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert path == "channels/dm-delivery-manager-review-lead.jsonl"
    assert (record.fields["from"], record.fields["to"]) == ("review-lead", ["delivery-manager"])


def test_should_keep_a_lab_pair_in_the_shared_channels_folder_when_both_are_in_lab_1():
    # Arrange
    records = FakeRecords()
    records.paths["labs.jsonl"] = [LAB]
    target, records = _target(records)

    # Act
    target.execute(_request(to="Kokomi"), "lab-1-dev")

    # Assert
    [(path, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert path == "channels/dm-lab-1-dev-lab-1-validator.jsonl"
    assert record.fields["channel"] == "dm-lab-1-dev-lab-1-validator"


def test_should_take_the_text_first_words_as_the_topic_when_the_message_is_long():
    # Arrange
    target, records = _target()
    text = "Finding 3 asks\nfor a new audit table; " + "x" * 100

    # Act
    target.execute(_request(text=text), "delivery-manager")

    # Assert
    [(_, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert record.fields["topic"] == ("Finding 3 asks for a new audit table; " + "x" * 100)[:80]
    assert record.fields["text"] == text


def test_should_name_the_channel_after_the_sender_when_an_agent_messages_itself():
    # Arrange
    target, records = _target()

    # Act
    target.execute(_request(to="Nahida"), "po")

    # Assert
    [(path, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert path == "channels/dm-po-po.jsonl"
    assert record.fields["to"] == ["po"]


def test_should_write_no_record_and_open_one_problem_when_the_name_maps_to_no_agent():
    # Arrange
    health = FakeHealth()
    target, records = _target(health=health)

    # Act
    presenter = target.execute(_request(to="Sucrose"), "delivery-manager")

    # Assert
    assert [path for path, _ in records.appended if path.startswith("channels/")] == []
    assert presenter.to_data() == {"recorded": 0, "kind": "channel.message", "ids": []}
    [item] = records.records(inbox_log("delivery-manager"))
    assert item.fields["item"] == "notice"
    [problem] = health.problems()
    assert problem.key == "dm-recipient"
    assert '"Sucrose"' in problem.message
    assert "delivery-manager" in problem.message


def test_should_open_no_problem_and_ring_nobody_when_the_receiver_is_a_subagent_of_the_sender():
    # Arrange
    health = FakeHealth()
    target, records = _target(health=health)

    # Act
    presenter = target.execute(_request(to="aa165040b8bc67827"), "lab-3-dev")

    # Assert
    assert presenter.to_data() == {"recorded": 0, "kind": "channel.message", "ids": []}
    assert (records.appended, health.problems()) == ([], [])


def test_should_write_no_record_when_the_config_does_not_load():
    # Arrange
    health = FakeHealth()
    target, records = _target(
        config=FakeConfig(error=FactoryError(ErrorCode.CONFIG_INVALID, "factory.toml is missing")),
        health=health,
    )

    # Act
    presenter = target.execute(_request(), "delivery-manager")

    # Assert
    assert records.appended == []
    assert presenter.ids == ()
    [problem] = health.problems()
    assert "factory.toml is missing" in problem.message


class FakeJournal:
    def note(self, path):
        pass


def test_should_write_the_line_the_record_store_accepts_when_the_dm_is_appended(tmp_path):
    # Arrange
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), FakeBus(), lambda: NOW, lambda: "abc"
    )

    # Act
    presenter = target.execute(_request(), "delivery-manager")

    # Assert
    [record] = records.records("channels/dm-delivery-manager-review-lead.jsonl")
    assert record.fields["channel"] == "dm-delivery-manager-review-lead"
    assert presenter.ids == (record.id,)


def test_should_record_the_message_in_the_session_channel_when_the_address_names_its_pid():
    # Arrange
    session = SimpleNamespace(agent_id="review-lead", pid=48211)
    target, records = _target(registry=FakeRegistry([session]))

    # Act
    presenter = target.execute(_request(to="uds:/tmp/cc-socks/48211.sock"), "delivery-manager")

    # Assert
    [(path, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert path == "channels/dm-delivery-manager-review-lead.jsonl"
    assert record.fields["to"] == ["review-lead"]
    assert record.fields["via"] == "send-message"
    assert presenter.ids == (record.id,)


def test_should_write_one_channel_message_when_to_is_a_session_id():
    # Arrange
    session = SimpleNamespace(agent_id="review-lead", session_id=SESSION, pid=48211)
    target, records = _target(registry=FakeRegistry([session]))

    # Act
    presenter = target.execute(_request(to=SESSION), "delivery-manager")

    # Assert
    [(path, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert path == "channels/dm-delivery-manager-review-lead.jsonl"
    assert record.fields["to"] == ["review-lead"]
    assert presenter.ids == (record.id,)


def test_should_ring_the_sender_once_when_to_matches_nothing(tmp_path):
    # Arrange
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    bus = FakeBus()
    health = FakeHealth()
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), health, FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )

    # Act: the same bad address twice; one notice, one wake, one problem.
    target.execute(_request(to="Sucrose"), "lab-1-dev")
    target.execute(_request(to="Sucrose"), "lab-1-dev")

    # Assert
    assert records.records("channels/dm-lab-1-dev-review-lead.jsonl") == []
    [item] = records.records(inbox_log("lab-1-dev"))
    assert (item.fields["item"], item.fields["ref"]) == ("notice", "registry/health.json")
    assert item.fields["summary"] == "the message was not delivered; resend by display name"
    assert item.fields["session_id"] == SESSION
    assert bus.commands == [WakeAgentCommand("lab-1-dev", "notice")]
    [problem] = health.problems()
    assert problem.key == "dm-recipient"


def test_should_ring_the_sender_for_each_lost_address_when_one_session_sends_two(tmp_path):
    # Arrange: the notice key is per address, so a second bad address in one session rings again.
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    bus = FakeBus()
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )

    # Act
    target.execute(_request(to="Albedo"), "lab-1-dev")
    target.execute(_request(to="Sucrose"), "lab-1-dev")

    # Assert
    items = records.records(inbox_log("lab-1-dev"))
    assert len(items) == 2
    assert [command.item for command in bus.commands] == ["notice", "notice"]


@pytest.mark.parametrize(
    "address",
    ["Domain 1 App Validator", " Neuvillette", "x" * 80],
    ids=["with-space", "leading-space", "too-long"],
)
def test_should_write_one_notice_when_to_cannot_be_a_request_id(tmp_path, address):
    # Arrange: the raw address would break the requestId pattern or length, so its stable digest keys it.
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    bus = FakeBus()
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )

    # Act: the same address twice; a digest key is stable, so the retry writes nothing new.
    target.execute(_request(to=address), "lab-1-dev")
    target.execute(_request(to=address), "lab-1-dev")

    # Assert
    [item] = records.records(inbox_log("lab-1-dev"))
    assert item.fields["item"] == "notice"
    assert [command.item for command in bus.commands] == ["notice"]


def test_should_write_two_notices_when_two_unsafe_addresses_would_share_a_short_digest(tmp_path):
    # Arrange: these two inputs collide in the first 12 hex of their sha256, so a short digest would
    # merge them and suppress the second notice.
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    bus = FakeBus()
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )

    # Act: two distinct unsafe addresses, then a retry of the first.
    target.execute(_request(to="collision 10054453"), "lab-1-dev")
    target.execute(_request(to="collision 49390026"), "lab-1-dev")
    target.execute(_request(to="collision 10054453"), "lab-1-dev")

    # Assert
    items = records.records(inbox_log("lab-1-dev"))
    assert len(items) == 2
    assert [command.item for command in bus.commands] == ["notice", "notice"]


def test_should_ring_once_for_each_session_when_one_address_is_sent_from_two(tmp_path):
    # Arrange: the notice key names the session, so the same bad address in another session rings again.
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    bus = FakeBus()
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )
    other = "2c3d4e5f-6a7b-4c8d-9e0f-1a2b3c4d5e6f"

    # Act
    target.execute(_request(to="Sucrose"), "lab-1-dev")
    target.execute(_request(to="Sucrose", session_id=other), "lab-1-dev")

    # Assert
    items = records.records(inbox_log("lab-1-dev"))
    assert len(items) == 2
    assert [command.item for command in bus.commands] == ["notice", "notice"]


def test_should_write_one_notice_when_to_holds_a_lone_surrogate(tmp_path):
    # Arrange: a lone surrogate cannot be UTF-8 encoded, so the key must survive it.
    records = JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)
    bus = FakeBus()
    target = RecordSentMessageUseCase(
        records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), bus, lambda: NOW, lambda: "abc"
    )

    # Act
    target.execute(_request(to="bad\ud800address"), "lab-1-dev")

    # Assert
    [item] = records.records(inbox_log("lab-1-dev"))
    assert item.fields["item"] == "notice"
    assert [command.item for command in bus.commands] == ["notice"]


def test_should_keep_one_notice_when_the_sender_wake_fails():
    # Arrange: a wedged tmux server fails the wake after the notice is written (D16).
    budget = FailingBus()
    health = FakeHealth()
    target, records = _target(bus=budget, health=health)

    # Act
    presenter = target.execute(_request(to="Sucrose"), "lab-1-dev")

    # Assert
    [item] = records.records(inbox_log("lab-1-dev"))
    assert item.fields["item"] == "notice"
    [problem] = health.problems()
    assert problem.key == "dm-recipient"
    assert presenter.ids == ()


def test_should_open_the_problem_and_record_nothing_when_the_socket_pid_is_unknown():
    # Arrange
    health = FakeHealth()
    session = SimpleNamespace(agent_id="review-lead", pid=48211)
    target, records = _target(health=health, registry=FakeRegistry([session]))
    address = "uds:/tmp/cc-socks/99999.sock"

    # Act
    presenter = target.execute(_request(to=address), "delivery-manager")

    # Assert
    assert [path for path, _ in records.appended if path.startswith("channels/")] == []
    [item] = records.records(inbox_log("delivery-manager"))
    assert item.fields["item"] == "notice"
    assert presenter.ids == ()
    [problem] = health.problems()
    assert problem.key == "dm-recipient"
    assert address in problem.message
    assert "pid" in problem.message
    assert "display name" not in problem.message


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("uds:/tmp/cc-socks/48211.sock", 48211),
        ("uds:48211.sock", 48211),
        ("Neuvillette", None),
        ("uds:/tmp/cc-socks/abc.sock", None),
    ],
)
def test_should_read_the_pid_when_the_address_is_a_socket_path(address, expected):
    # Arrange
    target = pid_of_socket

    # Act
    pid = target(address)

    # Assert
    assert pid == expected
