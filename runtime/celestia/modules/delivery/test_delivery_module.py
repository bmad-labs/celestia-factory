from celestia.modules.delivery import delivery_module
from celestia.modules.delivery.delivery_controller import DeliveryController
from celestia.modules.delivery.models.presenters.request_presenter import RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.models.responses.build_result_response import BuildResultResponse
from celestia.modules.delivery.models.responses.reconcile_response import ReconcileResponse


class StubRequest:
    def execute(self, request: ExecuteRequestRequest) -> RequestPresenter:
        return RequestPresenter("id-1", "accepted", outcome="merged")


class StubReconcile:
    def execute(self) -> ReconcileResponse:
        return ReconcileResponse()


class StubWorktrees:
    def execute(self) -> None:
        pass


class StubBuildResult:
    def execute(self, session_id: str) -> BuildResultResponse:
        return BuildResultResponse()

    def execute_loop(self) -> BuildResultResponse:
        return BuildResultResponse()


class StubReadiness:
    def execute_loop(self) -> None:
        pass


class StubRelease:
    def execute_loop(self) -> None:
        pass


class StubSetupReady:
    def execute_loop(self) -> None:
        pass


class StubChanges:
    def execute(self) -> None:
        pass


class StubReview:
    def execute(self, request) -> None:
        pass


def _controller() -> DeliveryController:
    return DeliveryController(
        StubRequest(),
        StubReconcile(),
        StubBuildResult(),
        StubWorktrees(),
        StubReadiness(),
        StubRelease(),
        StubSetupReady(),
        StubChanges(),
        StubReview(),
    )


def test_should_hold_every_agent_and_hook_command_when_the_module_is_read():
    # Arrange
    target = delivery_module

    # Act
    methods = target.rpc_methods(_controller())

    # Assert
    assert sorted(methods) == [
        "agent.blueprint.review",
        "agent.board.status",
        "agent.request",
        "hook.stop",
    ]


def test_should_hold_the_refresh_first_on_the_loop_when_the_module_is_read():
    # Arrange
    target = delivery_module
    controller = _controller()

    # Act
    entries = target.timer_entries(controller)

    # Assert
    assert entries == {
        "loop": {
            "delivery.worktrees": controller.worktrees,
            "delivery.build-result": controller.build_result,
            "delivery.setup-ready": controller.setup_ready,
            "delivery.reconcile": controller.loop,
            "delivery.readiness": controller.readiness,
            "delivery.release": controller.release,
            "delivery.changes": controller.changes,
        }
    }
