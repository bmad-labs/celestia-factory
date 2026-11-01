from typing import Any

from celestia.modules.help.models.requests.move_up_help_request import MoveHelpUpRequest
from celestia.modules.help.models.requests.open_help_request import OpenHelpRequest
from celestia.modules.help.models.requests.reply_help_request import ReplyHelpRequest
from celestia.modules.help.usecases.move_up_help_usecase import MoveHelpUpUseCase
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class HelpController:
    """JSON-RPC `agent.help-request.open`, `.reply` and `.move-up`; every Role calls them (modules.md)."""

    def __init__(
        self,
        open_help: OpenHelpUseCase,
        reply_help: ReplyHelpUseCase,
        move_help_up: MoveHelpUpUseCase,
    ) -> None:
        self._open_help = open_help
        self._reply_help = reply_help
        self._move_help_up = move_help_up

    def agent_help_request_open(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._open_help.execute(OpenHelpRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_help_request_reply(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._reply_help.execute(ReplyHelpRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_help_request_move_up(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._move_help_up.execute(MoveHelpUpRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
