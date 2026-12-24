from typing import Any

from celestia.modules.metering.models.requests.handle_rate_limit_request import HandleRateLimitRequest
from celestia.modules.metering.models.requests.sum_meters_request import SumMetersRequest
from celestia.modules.metering.usecases.handle_rate_limit_usecase import HandleRateLimitUseCase
from celestia.modules.metering.usecases.sum_meters_usecase import SumMetersUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class MeteringController:
    """The runner's `metering` entries: the `tick` meter pass and JSON-RPC `hook.stop-failure`.

    The status line is the third entry of this module, but it runs in its own process and answers
    Claude Code on stdin and stdout (`apps/statusline_app.py`), so it builds `WriteMeterReadingUseCase`
    itself instead of reaching this controller.
    """

    def __init__(self, sum_meters: SumMetersUseCase, handle_rate_limit: HandleRateLimitUseCase) -> None:
        self._sum_meters = sum_meters
        self._handle_rate_limit = handle_rate_limit

    def tick(self) -> Response:
        presenter = self._sum_meters.execute(SumMetersRequest())
        return Response.ok("Done", presenter.to_data())

    def stop_failure(self, caller: Caller, params: dict[str, Any]) -> Response:
        """`hook.stop-failure`: the answer carries no data, as the socket contract fixes it."""
        self._handle_rate_limit.execute(HandleRateLimitRequest.from_params(params))
        return Response.ok("Done", {})
