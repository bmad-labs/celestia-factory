from typing import Any

from celestia.modules.help.models.requests.close_escalation_request import CloseEscalationRequest
from celestia.modules.help.models.requests.move_up_help_request import MoveHelpUpRequest
from celestia.modules.help.models.requests.open_escalation_request import OpenEscalationRequest
from celestia.modules.help.models.requests.open_help_request import OpenHelpRequest
from celestia.modules.help.models.requests.record_decision_request import RecordDecisionRequest
from celestia.modules.help.models.requests.reply_help_request import ReplyHelpRequest
from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.help.usecases.move_up_help_usecase import MoveHelpUpUseCase
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.record_decision_usecase import RecordDecisionUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class HelpController:
    """JSON-RPC `agent.help-request.*`, `agent.escalation.open` and `agent.decision.record` (modules.md)."""

    def __init__(
        self,
        open_help: OpenHelpUseCase,
        reply_help: ReplyHelpUseCase,
        move_help_up: MoveHelpUpUseCase,
        open_escalation: OpenEscalationUseCase,
        close_escalation: CloseEscalationUseCase,
        record_decision: RecordDecisionUseCase,
    ) -> None:
        self._open_help = open_help
        self._reply_help = reply_help
        self._move_help_up = move_help_up
        self._open_escalation = open_escalation
        self._close_escalation = close_escalation
        self._record_decision = record_decision

    def agent_help_request_open(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._open_help.execute(OpenHelpRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_help_request_reply(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._reply_help.execute(ReplyHelpRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_help_request_move_up(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._move_help_up.execute(MoveHelpUpRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_escalation_open(self, caller: Caller, params: dict[str, Any]) -> Response:
        """One method, two variants: `close` names an Escalation to close, its absence asks a question."""
        if "close" in params:
            presenter = self._close_escalation.execute(CloseEscalationRequest.from_params(params, caller))
        else:
            presenter = self._open_escalation.execute(OpenEscalationRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_decision_record(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._record_decision.execute(RecordDecisionRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
