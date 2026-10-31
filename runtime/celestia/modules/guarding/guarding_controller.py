from collections.abc import Mapping
from typing import Any

from celestia.modules.guarding.models.requests.check_session_start_request import (
    CheckSessionStartRequest,
)
from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.modules.guarding.usecases.check_session_start_usecase import CheckSessionStartUseCase
from celestia.modules.guarding.usecases.check_tool_use_usecase import CheckToolUseUseCase


class GuardingController:
    """The hook events of the `guarding` module; one process answers one event (modules.md)."""

    def __init__(
        self, check_session_start: CheckSessionStartUseCase, check_tool_use: CheckToolUseUseCase
    ) -> None:
        self._check_session_start = check_session_start
        self._check_tool_use = check_tool_use

    def session_start(
        self, hook_input: dict[str, Any], environment: Mapping[str, str]
    ) -> HookDecisionResponse:
        return self._check_session_start.execute(
            CheckSessionStartRequest.from_hook_input(hook_input, dict(environment))
        )

    def pre_tool_use(
        self, hook_input: dict[str, Any], environment: Mapping[str, str]
    ) -> HookDecisionResponse:
        return self._check_tool_use.execute(
            CheckToolUseRequest.from_hook_input(hook_input, dict(environment))
        )
