import logging

from celestia.modules.guarding.models.requests.report_stop_request import ReportStopRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.utils.factory_error import FactoryError

STOP = "hook.stop"

logger = logging.getLogger(__name__)


class ReportStopUseCase:
    """`Stop`: ask the runner to read this Story's build result (AD-6, `hooks.md:35`).

    Only a Dev Agent session reports: every Role's `--settings` registers the event, so the six other
    Roles answer nothing and their turn end costs one local process. A report-only hook never blocks a
    turn (AD-9): a runner that is down, or one that refuses the call, answers allow.
    """

    def __init__(self, runner: RunnerApi) -> None:
        self._runner = runner

    def execute(self, request: ReportStopRequest) -> HookDecisionResponse:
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
