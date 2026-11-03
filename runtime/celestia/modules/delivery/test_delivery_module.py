from celestia.modules.delivery import delivery_module
from celestia.modules.delivery.delivery_controller import DeliveryController
from celestia.modules.delivery.models.presenters.request_presenter import RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest


class StubRequest:
    def execute(self, request: ExecuteRequestRequest) -> RequestPresenter:
        return RequestPresenter("id-1", "accepted", outcome="merged")


def test_should_hold_the_request_and_board_commands_when_the_module_is_read():
    # Arrange
    target = delivery_module

    # Act
    methods = target.rpc_methods(DeliveryController(StubRequest()))

    # Assert
    assert sorted(methods) == ["agent.board.status", "agent.request"]
