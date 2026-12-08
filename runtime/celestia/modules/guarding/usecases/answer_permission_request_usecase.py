"""`PermissionRequest`: every permission prompt answered in the hook process (D31, AD-26).

The guard is the same write rule `PreToolUse` reads (AD-23). A prompt for any other tool means the tool
is outside the Role's `allow` list, so it is denied with the tool's name. No branch leaves the prompt to
the pane, and an error answers `deny` with `CF209` (AD-9).
"""

from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.modules.guarding.usecases.check_tool_use_usecase import PANE_QUESTION_TOOL
from celestia.modules.guarding.write_guard import WriteGuard
from celestia.utils.error_codes import ErrorCode

NOT_ALLOWED_MESSAGE = (
    "CF201 {tool} prompted for a permission this Role does not hold (AD-23); "
    "use a `celestia` command or ask the owning Agent"
)


class AnswerPermissionRequestUseCase:
    """Answer one `PermissionRequest` from the AD-23 write guard; never leave it to the pane."""

    def __init__(self, guard: WriteGuard) -> None:
        self._guard = guard

    def execute(self, request: CheckToolUseRequest) -> HookDecisionResponse:
        try:
            if request.tool_name == PANE_QUESTION_TOOL:
                return HookDecisionResponse.permission_deny(
                    f"{ErrorCode.PANE_QUESTION_DENIED.code} {ErrorCode.PANE_QUESTION_DENIED.message}"
                )
            if not request.is_write:
                return HookDecisionResponse.permission_deny(
                    NOT_ALLOWED_MESSAGE.format(tool=request.tool_name)
                )
            refused = self._guard.verdict(request)
            if refused is None:
                return HookDecisionResponse.permission_allow()
            return HookDecisionResponse.permission_deny(
                f"{refused.code.code} {refused.target}: {refused.code.message}"
            )
        except Exception:  # noqa: BLE001 -- a permission hook that cannot decide denies (AD-9)
            return HookDecisionResponse.permission_deny(
                f"{ErrorCode.GUARD_UNPARSEABLE.code} {ErrorCode.GUARD_UNPARSEABLE.message}"
            )
