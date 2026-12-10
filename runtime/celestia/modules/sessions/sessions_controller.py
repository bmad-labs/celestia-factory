from typing import Any

from celestia.modules.sessions.models.requests.advance_stop_request import AdvanceStopRequest
from celestia.modules.sessions.models.requests.check_turn_outcome_request import (
    CheckTurnOutcomeRequest,
)
from celestia.modules.sessions.models.requests.compact_session_request import CompactSessionRequest
from celestia.modules.sessions.models.requests.confirm_final_save_request import (
    ConfirmFinalSaveRequest,
)
from celestia.modules.sessions.models.requests.count_compaction_request import CountCompactionRequest
from celestia.modules.sessions.models.requests.end_turn_request import EndTurnRequest
from celestia.modules.sessions.models.requests.recover_after_sleep_request import (
    RecoverAfterSleepRequest,
)
from celestia.modules.sessions.models.requests.refresh_sessions_request import RefreshSessionsRequest
from celestia.modules.sessions.models.requests.register_session_start_request import (
    RegisterSessionStartRequest,
)
from celestia.modules.sessions.models.requests.restart_sessions_request import RestartSessionsRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.modules.sessions.usecases.advance_stop_usecase import AdvanceStopUseCase
from celestia.modules.sessions.usecases.check_turn_outcome_usecase import CheckTurnOutcomeUseCase
from celestia.modules.sessions.usecases.compact_session_usecase import CompactSessionUseCase
from celestia.modules.sessions.usecases.confirm_final_save_usecase import ConfirmFinalSaveUseCase
from celestia.modules.sessions.usecases.count_compaction_usecase import CountCompactionUseCase
from celestia.modules.sessions.usecases.end_turn_usecase import EndTurnUseCase
from celestia.modules.sessions.usecases.epic_restart_usecase import EpicRestartUseCase
from celestia.modules.sessions.usecases.note_turn_outcome_usecase import NoteTurnOutcomeUseCase
from celestia.modules.sessions.usecases.recover_after_sleep_usecase import RecoverAfterSleepUseCase
from celestia.modules.sessions.usecases.refresh_session_status_usecase import (
    RefreshSessionStatusUseCase,
)
from celestia.modules.sessions.usecases.register_session_start_usecase import (
    RegisterSessionStartUseCase,
)
from celestia.modules.sessions.usecases.restart_on_signal_usecase import RestartOnSignalUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class SessionsController:
    """JSON-RPC `hook.session-start`, `hook.pre-compact`, `hook.turn-check` and the `agent.final-save` and
    `agent.turn.done` entries of the `sessions` module (modules.md)."""

    def __init__(
        self,
        register_start: RegisterSessionStartUseCase,
        refresh_status: RefreshSessionStatusUseCase,
        recover_after_sleep: RecoverAfterSleepUseCase,
        advance_stop: AdvanceStopUseCase,
        confirm_final_save: ConfirmFinalSaveUseCase,
        count_compaction: CountCompactionUseCase,
        restart_on_signal: RestartOnSignalUseCase,
        compact_session: CompactSessionUseCase,
        epic_restart: EpicRestartUseCase,
        *,
        check_turn: CheckTurnOutcomeUseCase,
        end_turn: EndTurnUseCase,
        note_outcome: NoteTurnOutcomeUseCase,
    ) -> None:
        self._register_start = register_start
        self._refresh_status = refresh_status
        self._recover_after_sleep = recover_after_sleep
        self._advance_stop = advance_stop
        self._confirm_final_save = confirm_final_save
        self._count_compaction = count_compaction
        self._restart_on_signal = restart_on_signal
        self._compact_session = compact_session
        self._epic_restart = epic_restart
        self._check_turn = check_turn
        self._end_turn = end_turn
        self._note_outcome = note_outcome

    def hook_session_start(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._register_start.execute(RegisterSessionStartRequest.from_params(params, caller))
        return Response.ok("Done", presenter.to_data())

    def hook_pre_compact(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._count_compaction.execute(CountCompactionRequest.from_params(params, caller))
        return Response.ok("Done", presenter.to_data())

    def hook_turn_check(self, caller: Caller, params: dict[str, Any]) -> Response:
        answer = self._check_turn.execute(CheckTurnOutcomeRequest.from_params(params, caller))
        return Response.ok("Done", answer.to_data())

    def final_save(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._confirm_final_save.execute(ConfirmFinalSaveRequest.from_params(params, caller))
        return Response.ok("Done", presenter.to_data())

    def turn_done(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._end_turn.execute(EndTurnRequest.from_params(params, caller))
        return Response.ok("Done", presenter.to_data())

    def note_outcome(self, caller: Caller, method: str) -> None:
        """The transport's callback: a successful outcome method was written (RD-14)."""
        self._note_outcome.execute(caller, method)

    def recover_after_sleep(self) -> TickResponse:
        return self._recover_after_sleep.execute(RecoverAfterSleepRequest())

    def advance_stop(self) -> TickResponse:
        return self._advance_stop.execute(AdvanceStopRequest())

    def refresh_status(self) -> TickResponse:
        return self._refresh_status.execute(RefreshSessionsRequest())

    def restart_on_signal(self) -> TickResponse:
        return self._restart_on_signal.execute(RestartSessionsRequest())

    def compact(self) -> TickResponse:
        return self._compact_session.execute(CompactSessionRequest())

    def epic_restart(self) -> None:
        """`loop`: retry the Epic restarts a stop record or a running Story held back (FR-35)."""
        self._epic_restart.retry()
