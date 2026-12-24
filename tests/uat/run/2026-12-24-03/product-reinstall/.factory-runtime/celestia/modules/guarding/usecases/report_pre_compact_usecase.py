import logging

from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.utils.factory_error import FactoryError

PRE_COMPACT = "hook.pre-compact"
TRIGGERS = ("manual", "auto")

logger = logging.getLogger(__name__)


class ReportPreCompactUseCase:
    """`PreCompact`: count the compaction on the session's registry entry (AD-1, D23).

    A report-only hook: the runner down, or refusing the call, never blocks a compaction the Agent needs.
    The trigger travels as Claude Code wrote it; the runner counts `auto` as unplanned too.
    """

    def __init__(self, runner: RunnerApi) -> None:
        self._runner = runner

    def execute(self, hook_input: dict) -> HookDecisionResponse:
        trigger = hook_input.get("trigger")
        params = {
            "session_id": hook_input.get("session_id"),
            "trigger": trigger if trigger in TRIGGERS else "auto",
        }
        try:
            answer = self._runner.call(PRE_COMPACT, params)
        except FactoryError as error:
            logger.warning("the compaction report was not delivered: %s", error.message)
            return HookDecisionResponse.allow()
        if answer.get("status") != "ok":
            logger.warning("the compaction report was refused: %s", answer.get("message"))
        return HookDecisionResponse.allow()
