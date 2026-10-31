import logging

from celestia.modules.guarding.models.requests.report_stop_failure_request import (
    ReportStopFailureRequest,
)
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.utils.factory_error import FactoryError

STOP_FAILURE = "hook.stop-failure"

logger = logging.getLogger(__name__)


class ReportStopFailureUseCase:
    """`StopFailure`: report the failed turn, so a plan limit pauses the Factory instead of crashing it.

    A report-only hook: the runner down, or refusing the call, never blocks the session (AD-9, AD-13).
    """

    def __init__(self, runner: RunnerApi) -> None:
        self._runner = runner

    def execute(self, request: ReportStopFailureRequest) -> HookDecisionResponse:
        params = {"session_id": request.session_id, "error": request.error}
        if request.resets_at is not None:
            params["resets_at"] = request.resets_at
        try:
            answer = self._runner.call(STOP_FAILURE, params)
        except FactoryError as error:
            logger.warning("the stop-failure report was not delivered: %s", error.message)
            return HookDecisionResponse.allow()
        if answer.get("status") != "ok":
            logger.warning("the stop-failure report was refused: %s", answer.get("message"))
        return HookDecisionResponse.allow()
