import logging

from celestia.modules.guarding.models.requests.report_message_sent_request import (
    ReportMessageSentRequest,
)
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.utils.factory_error import FactoryError

MESSAGE_SENT = "hook.message-sent"

logger = logging.getLogger(__name__)


class ReportMessageSentUseCase:
    """`PostToolUse`: report a delivered `SendMessage` so the runner records it in its `dm-` Channel (FR-19).

    A report-only hook: the MVP has no block (AD-3 post-MVP), so a runner that is down or refuses the
    report leaves the message unrecorded and the session goes on.
    """

    def __init__(self, runner: RunnerApi) -> None:
        self._runner = runner

    def execute(self, hook_input: dict) -> HookDecisionResponse:
        try:
            request = ReportMessageSentRequest.from_hook_input(hook_input)
        except FactoryError as error:
            logger.warning("a SendMessage was not reported: %s", error.message)
            return HookDecisionResponse.allow()
        if request is None:
            return HookDecisionResponse.allow()
        params = {"session_id": request.session_id, "to": request.to, "text": request.text}
        try:
            answer = self._runner.call(MESSAGE_SENT, params)
        except FactoryError as error:
            logger.warning("the SendMessage report was not delivered: %s", error.message)
            return HookDecisionResponse.allow()
        if answer.get("status") != "ok":
            logger.warning("the SendMessage report was refused: %s", answer.get("message"))
        return HookDecisionResponse.allow()
