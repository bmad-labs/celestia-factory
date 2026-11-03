from typing import Any

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.execute_request_usecase import BOARD_STATUS, ExecuteRequestUseCase
from celestia.modules.delivery.usecases.reconcile_runs_usecase import ReconcileRunsUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class DeliveryController:
    """JSON-RPC `agent.request` and `agent.board.status` (AD-16, D15); timer `loop` (`modules.md`)."""

    def __init__(self, execute_request: ExecuteRequestUseCase, reconcile_runs: ReconcileRunsUseCase) -> None:
        self._execute_request = execute_request
        self._reconcile_runs = reconcile_runs

    def agent_request(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._execute_request.execute(ExecuteRequestRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_board_status(self, caller: Caller, params: dict[str, Any]) -> Response:
        """One Story's board column; the request carries the action, so the use case writes one record."""
        request = ExecuteRequestRequest.from_params({**params, "action": BOARD_STATUS}, caller)
        presenter = self._execute_request.execute(request)
        return Response.ok(presenter.message, presenter.to_data())

    def loop(self) -> None:
        """Re-dispatch a `claimed` or `building` Story whose Dev Agent session is gone."""
        self._reconcile_runs.execute()
