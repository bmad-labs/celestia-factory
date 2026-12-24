from typing import Any

from celestia.modules.control.models.requests.get_status_request import GetStatusRequest
from celestia.modules.control.models.requests.pause_factory_request import PauseFactoryRequest
from celestia.modules.control.models.requests.resume_factory_request import ResumeFactoryRequest
from celestia.modules.control.models.requests.set_hold_request import SetHoldRequest
from celestia.modules.control.models.requests.start_factory_request import StartFactoryRequest
from celestia.modules.control.models.requests.stop_factory_request import StopFactoryRequest
from celestia.modules.control.models.requests.watch_power_request import WatchPowerRequest
from celestia.modules.control.usecases.deploy_runtime_usecase import DeployRuntimeUseCase
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.pause_factory_usecase import PauseFactoryUseCase
from celestia.modules.control.usecases.resume_factory_usecase import ResumeFactoryUseCase
from celestia.modules.control.usecases.set_hold_usecase import SetHoldUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.modules.control.usecases.stop_factory_usecase import StopFactoryUseCase
from celestia.modules.control.usecases.watch_power_usecase import WatchPowerUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class ControlController:
    """JSON-RPC `control.*` and the `loop` entries of the `control` module (modules.md). The transport lets only
    the User through."""

    def __init__(
        self,
        start_factory: StartFactoryUseCase,
        get_status: GetStatusUseCase,
        watch_power: WatchPowerUseCase,
        pause_factory: PauseFactoryUseCase,
        resume_factory: ResumeFactoryUseCase,
        stop_factory: StopFactoryUseCase,
        set_hold: SetHoldUseCase,
        deploy_runtime: DeployRuntimeUseCase,
    ) -> None:
        self._start_factory = start_factory
        self._get_status = get_status
        self._watch_power = watch_power
        self._pause_factory = pause_factory
        self._resume_factory = resume_factory
        self._stop_factory = stop_factory
        self._set_hold = set_hold
        self._deploy_runtime = deploy_runtime

    def start(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._start_factory.execute(StartFactoryRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def status(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._get_status.execute(GetStatusRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def pause(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._pause_factory.execute(PauseFactoryRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def resume(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._resume_factory.execute(ResumeFactoryRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def stop(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._stop_factory.execute(StopFactoryRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def hold(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._set_hold.execute(SetHoldRequest.from_params(params))
        return Response.ok("Done", presenter.to_data())

    def watch_power(self) -> None:
        self._watch_power.execute(WatchPowerRequest())

    def deploy_runtime(self) -> None:
        self._deploy_runtime.execute()
