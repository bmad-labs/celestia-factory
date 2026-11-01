from celestia.modules.talk.talk_controller import TalkController
from celestia.modules.talk.talk_module import rpc_methods
from celestia.modules.talk.usecases.add_channel_member_usecase import AddChannelMemberUseCase
from celestia.modules.talk.usecases.create_channel_usecase import CreateChannelUseCase
from celestia.modules.talk.usecases.fakes import FakeRecords, FakeSnapshots
from celestia.modules.talk.usecases.post_to_channel_usecase import PostToChannelUseCase
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.modules.talk.usecases.set_contacts_usecase import SetContactsUseCase
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


def _controller(records=None):
    records = records or FakeRecords()
    return TalkController(
        CreateChannelUseCase(records),
        AddChannelMemberUseCase(records),
        PostToChannelUseCase(records, CommandBus()),
        ReadInboxUseCase(records),
        SetContactsUseCase(FakeSnapshots()),
    )


def test_should_hold_the_channel_inbox_and_contacts_methods_when_the_module_is_read():
    # Arrange
    target = _controller()

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == [
        "agent.channel.create",
        "agent.channel.add-member",
        "agent.channel.post",
        "agent.inbox",
        "agent.contacts.set",
    ]


def test_should_answer_the_empty_inbox_when_the_inbox_method_runs():
    # Arrange
    controller = _controller()
    run = rpc_methods(controller)["agent.inbox"]
    caller = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    response = run(caller, {})

    # Assert
    assert response.data == {"items": []}
