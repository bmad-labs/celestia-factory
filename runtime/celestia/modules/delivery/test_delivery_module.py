from celestia.modules.delivery import delivery_module
from celestia.modules.delivery.delivery_controller import DeliveryController
from celestia.modules.delivery.models.presenters.request_presenter import RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.models.responses.reconcile_response import ReconcileResponse


class StubRequest:
    def execute(self, request: ExecuteRequestRequest) -> RequestPresenter:
        return RequestPresenter("id-1", "accepted", outcome="merged")


class StubReconcile:
    def execute(self) -> ReconcileResponse:
        return ReconcileResponse()


def test_should_hold_the_request_and_board_commands_when_the_module_is_read():
    # Arrange
    target = delivery_module

    # Act
    methods = target.rpc_methods(DeliveryController(StubRequest(), StubReconcile()))

    # Assert
    assert sorted(methods) == ["agent.board.status", "agent.request"]


def test_should_hold_the_reconcile_on_the_loop_when_the_module_is_read():
    # Arrange
    target = delivery_module
    controller = DeliveryController(StubRequest(), StubReconcile())

    # Act
    entries = target.timer_entries(controller)

    # Assert
    assert entries == {"loop": {"delivery.reconcile": controller.loop}}
