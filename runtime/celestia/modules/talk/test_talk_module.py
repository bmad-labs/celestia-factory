from celestia.modules.talk.talk_controller import TalkController
from celestia.modules.talk.talk_module import rpc_methods
from celestia.modules.talk.usecases.fakes import FakeRecords
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


def test_should_hold_the_inbox_method_when_the_module_is_read():
    # Arrange
    target = TalkController(ReadInboxUseCase(FakeRecords()))

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == ["agent.inbox"]


def test_should_answer_the_empty_inbox_when_the_method_runs():
    # Arrange
    controller = TalkController(ReadInboxUseCase(FakeRecords()))
    [run] = rpc_methods(controller).values()
    caller = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    response = run(caller, {})

    # Assert
    assert response.data == {"items": []}
