from typing import Any

from celestia.modules.control.models.requests.get_status_request import GetStatusRequest
from celestia.modules.control.models.requests.start_factory_request import StartFactoryRequest
from celestia.modules.control.models.requests.watch_power_request import WatchPowerRequest
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.modules.control.usecases.watch_power_usecase import WatchPowerUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class ControlController:
    """JSON-RPC `control.*` and the `loop` entry of the `control` module (modules.md). The transport lets only
    the User through."""

    def __init__(
        self,
        start_factory: StartFactoryUseCase,
        get_status: GetStatusUseCase,
        watch_power: WatchPowerUseCase,
    ) -> None:
        self._start_factory = start_factory
        self._get_status = get_status
        self._watch_power = watch_power

    def start(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._start_factory.execute(StartFactoryRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def status(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._get_status.execute(GetStatusRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def watch_power(self) -> None:
        self._watch_power.execute(WatchPowerRequest())
