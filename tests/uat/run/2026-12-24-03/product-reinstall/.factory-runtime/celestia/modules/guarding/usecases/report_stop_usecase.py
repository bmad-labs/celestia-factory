import logging

from celestia.modules.guarding.models.requests.report_stop_request import ReportStopRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.utils.factory_error import FactoryError

TURN_CHECK = "hook.turn-check"
STOP = "hook.stop"

logger = logging.getLogger(__name__)


class ReportStopUseCase:
    """`Stop`: check the turn-end contract, then read a Dev Agent's build result (`hooks.md:35`).

    Every Role calls `hook.turn-check`. A `block` answer goes back as the turn's reason and the rest of the
    hook is skipped: the turn goes on, and a Dev's result is read at the stop the contract allows. A hook
    fault never blocks a turn (AD-9): a runner that is down, or one that refuses the call, answers allow,
    and Story 9.20's sweep catches what the turn left open. A Dev's build result is not read on that fault;
    the next stop the contract allows reads it, as the spec's fail-open order says.
    """

    def __init__(self, runner: RunnerApi) -> None:
        self._runner = runner

    def execute(self, request: ReportStopRequest) -> HookDecisionResponse:
        try:
            answer = self._runner.call(TURN_CHECK, request.turn_check_params())
        except FactoryError as error:
            logger.warning("the turn check was not delivered: %s", error.message)
            return HookDecisionResponse.allow()
        if answer.get("status") != "ok":
            logger.warning("the turn check was refused: %s", answer.get("message"))
            return HookDecisionResponse.allow()
        data = answer.get("data")
        if isinstance(data, dict) and data.get("decision") == "block" and isinstance(data.get("reason"), str):
            return HookDecisionResponse.blocked(data["reason"])
        if not request.is_dev:
            return HookDecisionResponse.allow()
        try:
            answer = self._runner.call(STOP, {"session_id": request.session_id})
        except FactoryError as error:
            logger.warning("the stop report was not delivered: %s", error.message)
            return HookDecisionResponse.allow()
        if answer.get("status") != "ok":
            logger.warning("the stop report was refused: %s", answer.get("message"))
        return HookDecisionResponse.allow()
