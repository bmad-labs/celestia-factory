from typing import Any

from celestia.modules.control.models.requests.get_status_request import GetStatusRequest
from celestia.modules.control.models.requests.start_factory_request import StartFactoryRequest
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class ControlController:
    """JSON-RPC `control.*`. The transport lets only the User through."""

    def __init__(self, start_factory: StartFactoryUseCase, get_status: GetStatusUseCase) -> None:
        self._start_factory = start_factory
        self._get_status = get_status

    def start(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._start_factory.execute(StartFactoryRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def status(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._get_status.execute(GetStatusRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())
