from typing import Any

from celestia.modules.story.models.requests.holdout_result_request import HoldoutResultRequest
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.usecases.record_holdout_result_usecase import RecordHoldoutResultUseCase
from celestia.modules.story.usecases.set_run_state_usecase import SetRunStateUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class StoryController:
    """JSON-RPC `agent.run.set` and `agent.holdout.result`: a Story's run and its holdout results
    (AD-11, `modules.md`)."""

    def __init__(
        self, set_run_state: SetRunStateUseCase, record_holdout_result: RecordHoldoutResultUseCase
    ) -> None:
        self._set_run_state = set_run_state
        self._record_holdout_result = record_holdout_result

    def run_set(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._set_run_state.execute(SetRunStateRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def holdout_result(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._record_holdout_result.execute(HoldoutResultRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
