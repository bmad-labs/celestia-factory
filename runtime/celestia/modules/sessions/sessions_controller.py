from typing import Any

from celestia.modules.sessions.models.requests.recover_after_sleep_request import (
    RecoverAfterSleepRequest,
)
from celestia.modules.sessions.models.requests.refresh_sessions_request import RefreshSessionsRequest
from celestia.modules.sessions.models.requests.register_session_start_request import (
    RegisterSessionStartRequest,
)
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.modules.sessions.usecases.recover_after_sleep_usecase import RecoverAfterSleepUseCase
from celestia.modules.sessions.usecases.refresh_session_status_usecase import (
    RefreshSessionStatusUseCase,
)
from celestia.modules.sessions.usecases.register_session_start_usecase import (
    RegisterSessionStartUseCase,
)
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class SessionsController:
    """JSON-RPC `hook.session-start` and the `tick` entries of the `sessions` module (modules.md)."""

    def __init__(
        self,
        register_start: RegisterSessionStartUseCase,
        refresh_status: RefreshSessionStatusUseCase,
        recover_after_sleep: RecoverAfterSleepUseCase,
    ) -> None:
        self._register_start = register_start
        self._refresh_status = refresh_status
        self._recover_after_sleep = recover_after_sleep

    def hook_session_start(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._register_start.execute(RegisterSessionStartRequest.from_params(params, caller))
        return Response.ok("Done", presenter.to_data())

    def recover_after_sleep(self) -> TickResponse:
        return self._recover_after_sleep.execute(RecoverAfterSleepRequest())

    def refresh_status(self) -> TickResponse:
        return self._refresh_status.execute(RefreshSessionsRequest())
