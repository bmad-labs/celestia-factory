from typing import Any

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.record_alert_request import RecordAlertRequest
from celestia.modules.observing.usecases.drain_spool_usecase import DrainSpoolUseCase
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response


class ObservingController:
    """JSON-RPC `hook.alert`, and the spool drain of a runner start (modules.md)."""

    def __init__(self, record_alert: RecordAlertUseCase, drain_spool: DrainSpoolUseCase) -> None:
        self._record_alert = record_alert
        self._drain_spool = drain_spool

    def hook_alert(self, caller: Caller, params: dict[str, Any]) -> Response:
        if caller.agent_id is None or caller.session_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
        request = RecordAlertRequest.from_params(params).under(caller.agent_id, caller.session_id)
        return Response.ok("Done", self._record_alert.execute(request).to_data())

    def drain_spool(self) -> ObservePresenter:
        return self._drain_spool.execute()
