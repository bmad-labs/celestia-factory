from datetime import UTC, datetime

import pytest

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.talk.talk_controller import TalkController
from celestia.modules.talk.usecases.add_channel_member_usecase import AddChannelMemberUseCase
from celestia.modules.talk.usecases.create_channel_usecase import CreateChannelUseCase
from celestia.modules.talk.usecases.fakes import FakeRecords, FakeSnapshots
from celestia.modules.talk.usecases.post_to_channel_usecase import PostToChannelUseCase
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.modules.talk.usecases.set_contacts_usecase import SetContactsUseCase
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.record_files import channel_file, record_source
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
ITEM = {
    "to": "lab-1-dev",
    "item": "help-reply",
    "ref": "0199a6f0-0100-7000-8000-000000000100",
    "summary": "Sucrose answered your question about the test database.",
}
CALLER = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _controller(records=None, bus=None, layout=DEFAULT_LAYOUT):
    records = records or FakeRecords()
    return TalkController(
        CreateChannelUseCase(records),
        AddChannelMemberUseCase(records),
        PostToChannelUseCase(records, bus or CommandBus()),
        ReadInboxUseCase(records),
        SetContactsUseCase(FakeSnapshots(), lambda: NOW),
        layout=layout,
    )


def _seed_channel(records, members=("lab-1-dev", "lab-1-validator")):
    fields = {
        "channel": "lab-1-general",
        "owner": "lab-1-dev",
        "visibility": "private",
        "members": list(members),
    }
    records.append(
        channel_file("lab-1-general"),
        Record.create("lab-1-dev", "channel.created", "lab-1-dev:channel:lab-1-general", fields, NOW),
    )


def test_should_answer_the_items_and_ack_them_when_a_session_asks():
    # Arrange
    records = FakeRecords()
    item = Record.create("lab-1-validator", "inbox.item", "help-1", ITEM, NOW)
    records.append(inbox_log("lab-1-dev"), item)
    target = _controller(records)

    # Act
    response = target.agent_inbox(CALLER, {})

    # Assert
    assert response == Response.ok(
        "Done",
        {
            "items": [
                {
                    "id": item.id,
                    "time": item.time,
                    "item": "help-reply",
                    "ref": ITEM["ref"],
                    "summary": ITEM["summary"],
                }
            ]
        },
    )
    assert [record.kind for record in records.records(inbox_log("lab-1-dev"))] == [
        "inbox.item",
        "inbox.acked",
    ]


def test_should_hide_the_old_notice_when_the_caller_binds_a_resumed_session():
    # Arrange
    records = FakeRecords()
    day = datetime(2026, 12, 3, tzinfo=UTC)
    started = {
        "agent_id": CALLER.agent_id,
        "session_id": CALLER.session_id,
        "resumed": True,
        "display_name": "Albedo",
        "cwd": "/home/.celestia/acme-shop/work/lab-1/story-9-1",
        "model": "claude-sonnet-5-5",
    }
    records.append(
        record_source("sessions", agent_id=CALLER.agent_id),
        Record.create(
            "runner", "session.started", "runner:session:bound", started, day.replace(hour=8, minute=20)
        ),
    )
    old_fields = {
        "to": CALLER.agent_id,
        "item": "notice",
        "ref": "control.json",
        "summary": "The Factory is stopping.",
        "session_id": "96ba0c1d-2e3f-4a5b-8c6d-7e8f9a0b1c2d",
    }
    old = records.append(
        inbox_log(CALLER.agent_id),
        Record.create(
            "runner", "inbox.item", "runner:notice:old", old_fields, day.replace(hour=8, minute=19)
        ),
    )
    dispatch_fields = {
        "to": CALLER.agent_id,
        "item": "story-dispatch",
        "ref": "runs/9-1/state.jsonl",
        "summary": "Story 9.1 waits.",
    }
    dispatch = records.append(
        inbox_log(CALLER.agent_id),
        Record.create(
            "runner", "inbox.item", "runner:dispatch:9-1", dispatch_fields, day.replace(hour=8, minute=21)
        ),
    )
    target = _controller(records)

    # Act
    response = target.agent_inbox(CALLER, {})

    # Assert
    assert [item["id"] for item in response.data["items"]] == [dispatch.id]
    ack = records.records(inbox_log(CALLER.agent_id))[-1]
    assert (ack.kind, ack.fields["items"]) == ("inbox.acked", [old.id, dispatch.id])


def test_should_answer_the_users_words_when_a_reply_item_waits():
    # Arrange
    records = FakeRecords()
    words = "yes, approve the merge"
    fields = {
        **ITEM,
        "item": "user-reply",
        "ref": "https://github.com/acme/shop/issues/44#issuecomment-9",
        "text": words,
    }
    item = Record.create("runner", "inbox.item", "runner:user-reply:9", fields, NOW)
    records.append(inbox_log("lab-1-dev"), item)
    target = _controller(records)

    # Act
    response = target.agent_inbox(CALLER, {})

    # Assert
    [answered] = response.data["items"]
    assert answered["text"] == words


def test_should_refuse_with_cf207_when_the_caller_is_not_in_a_session():
    # Arrange
    target = _controller()

    # Act
    act = lambda: target.agent_inbox(Caller(), {})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_answer_nothing_waiting_when_the_inbox_is_empty():
    # Arrange
    target = _controller()

    # Act
    response = target.agent_inbox(CALLER, {})

    # Assert
    assert (response.message, response.data) == ("Nothing waiting", {"items": []})


def test_should_answer_the_record_id_when_an_agent_creates_a_channel():
    # Arrange
    records = FakeRecords()
    target = _controller(records)
    params = {
        "request_id": "lab-1-dev:channel:lab-1-general",
        "channel": "lab-1-general",
        "visibility": "private",
        "members": ["lab-1-dev", "lab-1-validator"],
    }

    # Act
    response = target.agent_channel_create(CALLER, params)

    # Assert
    [header] = records.records(channel_file("lab-1-general"))
    assert response.message == "Done"
    assert response.data == {"record_id": header.id}


def test_should_refuse_with_cf207_when_a_channel_create_comes_from_outside_a_session():
    # Arrange
    target = _controller()
    params = {
        "request_id": "po:channel:general",
        "channel": "general",
        "visibility": "public",
        "members": ["po"],
    }

    # Act
    act = lambda: target.agent_channel_create(Caller(), params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_answer_the_record_id_when_the_owner_adds_a_member():
    # Arrange
    records = FakeRecords()
    _seed_channel(records)
    target = _controller(records)
    params = {
        "request_id": "lab-1-dev:channel-join:architect",
        "channel": "lab-1-general",
        "member": "architect",
    }

    # Act
    response = target.agent_channel_add_member(CALLER, params)

    # Assert
    joined = records.records(channel_file("lab-1-general"))[-1]
    assert (joined.kind, joined.fields["member"]) == ("channel.member-added", "architect")
    assert response.data == {"record_id": joined.id}


def test_should_refuse_with_cf201_when_an_agent_adds_another_to_a_private_channel():
    # Arrange
    records = FakeRecords()
    _seed_channel(records)
    target = _controller(records)
    params = {"request_id": "po:channel-join:architect", "channel": "lab-1-general", "member": "architect"}

    # Act
    act = lambda: target.agent_channel_add_member(PO, params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED


def test_should_answer_the_message_and_receivers_when_a_member_posts():
    # Arrange
    records = FakeRecords()
    _seed_channel(records)
    woken = []
    bus = CommandBus()
    bus.register(WakeAgentCommand, woken.append)
    target = _controller(records, bus)
    params = {
        "request_id": "lab-1-dev:post:0012",
        "channel": "lab-1-general",
        "to": ["lab-1-validator"],
        "topic": "test data",
        "text": "Which seed user do your holdout runs log in with?",
    }

    # Act
    response = target.agent_channel_post(CALLER, params)

    # Assert
    message = records.records(channel_file("lab-1-general"))[-1]
    assert response.data == {"record_id": message.id, "delivered_to": ["lab-1-validator"]}
    assert [command.agent_id for command in woken] == ["lab-1-validator"]
    assert records.records(inbox_log("lab-1-validator"))[0].fields["ref"] == message.id


def test_should_refuse_with_cf205_when_a_po_posts_to_a_lab_channel():
    # Arrange
    records = FakeRecords()
    _seed_channel(records)
    target = _controller(records)
    params = {
        "request_id": "po:post:0001",
        "channel": "lab-1-general",
        "to": ["lab-1-dev"],
        "topic": "hi",
        "text": "hello",
    }

    # Act
    act = lambda: target.agent_channel_post(PO, params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NOT_CHANNEL_MEMBER


def test_should_answer_the_contacts_path_when_the_delivery_manager_sets_them():
    # Arrange
    target = _controller()
    delivery_manager = Caller(
        "delivery-manager", Role.DELIVERY_MANAGER, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
    )
    params = {"request_id": "delivery-manager:contacts:epic-1", "contacts": {"po": ["architect"]}}

    # Act
    response = target.agent_contacts_set(delivery_manager, params)

    # Assert
    assert response.data == {"path": "contacts.json"}


def test_should_refuse_with_cf201_when_another_role_sets_the_contacts():
    # Arrange
    target = _controller()
    params = {"request_id": "po:contacts:epic-1", "contacts": {"po": ["architect"]}}

    # Act
    act = lambda: target.agent_contacts_set(PO, params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED


def test_should_refuse_with_cf103_when_a_post_refs_the_configured_holdouts_folder():
    # Arrange
    records = FakeRecords()
    _seed_channel(records)
    target = _controller(records, layout=ProductLayout(holdouts="qa/scenarios"))
    params = {
        "request_id": "lab-1-dev:post:0013",
        "channel": "lab-1-general",
        "to": ["lab-1-validator"],
        "topic": "test data",
        "text": "See the scenario.",
        "refs": ["qa/scenarios/HS-1.md"],
    }

    # Act
    act = lambda: target.agent_channel_post(CALLER, params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.HOLDOUT_PATH_REFUSED
