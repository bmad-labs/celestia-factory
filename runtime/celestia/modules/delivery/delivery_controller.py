from typing import Any

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.execute_request_usecase import BOARD_STATUS, ExecuteRequestUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class DeliveryController:
    """JSON-RPC `agent.request` and `agent.board.status` (AD-16, D15, `modules.md`)."""

    def __init__(self, execute_request: ExecuteRequestUseCase) -> None:
        self._execute_request = execute_request

    def agent_request(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._execute_request.execute(ExecuteRequestRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_board_status(self, caller: Caller, params: dict[str, Any]) -> Response:
        """One Story's board column; the request carries the action, so the use case writes one record."""
        request = ExecuteRequestRequest.from_params({**params, "action": BOARD_STATUS}, caller)
        presenter = self._execute_request.execute(request)
        return Response.ok(presenter.message, presenter.to_data())
