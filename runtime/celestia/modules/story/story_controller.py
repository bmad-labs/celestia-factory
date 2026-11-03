from typing import Any

from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.usecases.set_run_state_usecase import SetRunStateUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class StoryController:
    """JSON-RPC `agent.run.set`: a Story's run-state move (AD-11, `modules.md`)."""

    def __init__(self, set_run_state: SetRunStateUseCase) -> None:
        self._set_run_state = set_run_state

    def run_set(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._set_run_state.execute(SetRunStateRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
