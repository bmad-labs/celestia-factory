from typing import Any

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.record_alert_request import RecordAlertRequest
from celestia.modules.observing.models.requests.record_sent_message_request import (
    RecordSentMessageRequest,
)
from celestia.modules.observing.usecases.drain_spool_usecase import DrainSpoolUseCase
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.modules.observing.usecases.record_sent_message_usecase import RecordSentMessageUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response


class ObservingController:
    """JSON-RPC `hook.alert`, `hook.message-sent`, and the spool drain of a runner start (modules.md)."""

    def __init__(
        self,
        record_alert: RecordAlertUseCase,
        record_sent_message: RecordSentMessageUseCase,
        drain_spool: DrainSpoolUseCase,
    ) -> None:
        self._record_alert = record_alert
        self._record_sent_message = record_sent_message
        self._drain_spool = drain_spool

    def hook_alert(self, caller: Caller, params: dict[str, Any]) -> Response:
        if caller.agent_id is None or caller.session_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
        request = RecordAlertRequest.from_params(params).under(caller.agent_id, caller.session_id)
        return Response.ok("Done", self._record_alert.execute(request).to_data())

    def hook_message_sent(self, caller: Caller, params: dict[str, Any]) -> Response:
        if caller.agent_id is None or caller.session_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
        request = RecordSentMessageRequest.from_params(params)
        if request.session_id != caller.session_id:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY, "The report names a session this caller is not")
        presenter = self._record_sent_message.execute(request, caller.agent_id)
        return Response.ok("Done", presenter.to_data())

    def drain_spool(self) -> ObservePresenter:
        return self._drain_spool.execute()
