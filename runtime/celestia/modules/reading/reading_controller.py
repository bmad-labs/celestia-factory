from typing import Any

from celestia.modules.reading.models.requests.search_records_request import SearchRecordsRequest
from celestia.modules.reading.models.requests.session_log_request import SessionLogRequest
from celestia.modules.reading.models.requests.show_record_request import ShowRecordRequest
from celestia.modules.reading.models.requests.tail_records_request import TailRecordsRequest
from celestia.modules.reading.usecases.read_session_log_usecase import ReadSessionLogUseCase
from celestia.modules.reading.usecases.search_records_usecase import SearchRecordsUseCase
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.modules.reading.usecases.tail_records_usecase import TailRecordsUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class ReadingController:
    """JSON-RPC `agent.records.*` and `agent.session-log` (modules.md)."""

    def __init__(
        self,
        tail: TailRecordsUseCase,
        search: SearchRecordsUseCase,
        show: ShowRecordUseCase,
        session_log: ReadSessionLogUseCase,
    ) -> None:
        self._tail = tail
        self._search = search
        self._show = show
        self._session_log = session_log

    def records_tail(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._tail.execute(TailRecordsRequest.from_params(params, caller), caller)
        return Response.ok(presenter.message, presenter.to_data())

    def records_search(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._search.execute(SearchRecordsRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def records_show(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._show.execute(ShowRecordRequest.from_params(params), caller)
        return Response.ok(presenter.message, presenter.to_data())

    def session_log(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._session_log.execute(SessionLogRequest.from_params(params))
        return Response.ok(presenter.message, presenter.to_data())
