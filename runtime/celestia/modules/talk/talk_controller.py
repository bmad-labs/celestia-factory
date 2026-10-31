from typing import Any

from celestia.modules.talk.models.requests.read_inbox_request import ReadInboxRequest
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class TalkController:
    """JSON-RPC `agent.inbox`; every Role calls it after a doorbell (modules.md)."""

    def __init__(self, read_inbox: ReadInboxUseCase) -> None:
        self._read_inbox = read_inbox

    def agent_inbox(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._read_inbox.execute(ReadInboxRequest.of(caller))
        return Response.ok(presenter.message, presenter.to_data())
