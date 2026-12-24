from collections.abc import Mapping
from typing import Any

from celestia.modules.guarding.models.requests.check_session_start_request import (
    CheckSessionStartRequest,
)
from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.models.requests.doorbell_request import DoorbellRequest
from celestia.modules.guarding.models.requests.report_stop_failure_request import (
    ReportStopFailureRequest,
)
from celestia.modules.guarding.models.requests.report_stop_request import ReportStopRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.modules.guarding.usecases.answer_permission_request_usecase import (
    AnswerPermissionRequestUseCase,
)
from celestia.modules.guarding.usecases.check_session_start_usecase import CheckSessionStartUseCase
from celestia.modules.guarding.usecases.check_tool_use_usecase import CheckToolUseUseCase
from celestia.modules.guarding.usecases.note_checkpoint_due_usecase import NoteCheckpointDueUseCase
from celestia.modules.guarding.usecases.report_message_sent_usecase import ReportMessageSentUseCase
from celestia.modules.guarding.usecases.report_pre_compact_usecase import ReportPreCompactUseCase
from celestia.modules.guarding.usecases.report_stop_failure_usecase import ReportStopFailureUseCase
from celestia.modules.guarding.usecases.report_stop_usecase import ReportStopUseCase
from celestia.modules.guarding.usecases.ring_doorbell_usecase import RingDoorbellUseCase
from celestia.modules.guarding.usecases.watch_doorbell_usecase import WatchDoorbellUseCase


class GuardingController:
    """The hook events of the `guarding` module; one process answers one event (modules.md)."""

    def __init__(
        self,
        check_session_start: CheckSessionStartUseCase,
        check_tool_use: CheckToolUseUseCase,
        answer_permission_request: AnswerPermissionRequestUseCase,
        watch_doorbell: WatchDoorbellUseCase,
        ring_doorbell: RingDoorbellUseCase,
        report_stop_failure: ReportStopFailureUseCase,
        report_pre_compact: ReportPreCompactUseCase,
        report_message_sent: ReportMessageSentUseCase,
        note_checkpoint_due: NoteCheckpointDueUseCase,
        report_stop: ReportStopUseCase,
    ) -> None:
        self._check_session_start = check_session_start
        self._check_tool_use = check_tool_use
        self._answer_permission_request = answer_permission_request
        self._watch_doorbell = watch_doorbell
        self._ring_doorbell = ring_doorbell
        self._report_stop_failure = report_stop_failure
        self._report_pre_compact = report_pre_compact
        self._report_message_sent = report_message_sent
        self._note_checkpoint_due = note_checkpoint_due
        self._report_stop = report_stop

    def session_start(
        self, hook_input: dict[str, Any], environment: Mapping[str, str], pid: int
    ) -> HookDecisionResponse:
        return self._check_session_start.execute(
            CheckSessionStartRequest.from_hook_input(hook_input, dict(environment), pid)
        )

    def pre_tool_use(
        self, hook_input: dict[str, Any], environment: Mapping[str, str]
    ) -> HookDecisionResponse:
        return self._check_tool_use.execute(
            CheckToolUseRequest.from_hook_input(hook_input, dict(environment))
        )

    def answer_permission_request(
        self, hook_input: dict[str, Any], environment: Mapping[str, str]
    ) -> HookDecisionResponse:
        return self._answer_permission_request.execute(
            CheckToolUseRequest.from_hook_input(hook_input, dict(environment))
        )

    def cwd_changed(self, hook_input: dict[str, Any]) -> HookDecisionResponse:
        return self._watch_doorbell.execute(DoorbellRequest.from_hook_input(hook_input))

    def file_changed(self, hook_input: dict[str, Any]) -> HookDecisionResponse:
        return self._ring_doorbell.execute(DoorbellRequest.from_hook_input(hook_input))

    def stop_failure(self, hook_input: dict[str, Any]) -> HookDecisionResponse:
        return self._report_stop_failure.execute(ReportStopFailureRequest.from_hook_input(hook_input))

    def stop(self, hook_input: dict[str, Any], environment: Mapping[str, str]) -> HookDecisionResponse:
        """A turn ended; only a Dev Agent's session asks the runner to read its build result (AD-6)."""
        return self._report_stop.execute(ReportStopRequest.from_hook_input(hook_input, environment))

    def pre_compact(self, hook_input: dict[str, Any]) -> HookDecisionResponse:
        return self._report_pre_compact.execute(hook_input)

    def post_tool_use(self, hook_input: dict[str, Any]) -> HookDecisionResponse:
        """Report a delivered `SendMessage`, then answer the "checkpoint due" note of the same tool call."""
        self._report_message_sent.execute(hook_input)
        return self._note_checkpoint_due.execute(hook_input)
