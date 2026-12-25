from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.modules.guarding.write_guard import WriteGuard
from celestia.shared.domain.constants.alerts import RULE_GH_WRITE, RULE_HOLDOUT_READ, RULE_PROTECTED_PATH
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.gh_write_command import GhCommand, gh_command
from celestia.shared.domain.rules.kill_by_name import kills_by_name
from celestia.shared.domain.rules.render_settings import LOGIN_FILE
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# Claude Code's own question tool: it asks in the Agent's pane, where no User reads it (CAP-11, J6).
PANE_QUESTION_TOOL = "AskUserQuestion"


class CheckToolUseUseCase:
    """`PreToolUse`: deny a Protected write (CF202), a holdout read (CF203), a `gh` write (CF204), an
    unreadable command (CF209), a write outside the worktree (CF210), any use of the login file (CF211),
    a stop by name (CF212), a search of the whole Mac (CF213) and a pane question (CF208), and report every
    deny but the unreadable command, the stop by name, the search and the pane question.

    The decision comes from local data only, so a runner that is down changes no answer; its alert goes
    to `spool/hooks.jsonl` for the next start (AD-9, AD-10, D12, D13). An unreadable command writes no
    alert (`P_ALERT.rule` has no value for it), and its own answer carries `CF209` (Story 9.14). A pane
    question, a stop by name and a search of the whole Mac write none for the same reason (Story 9.11).
    """

    def __init__(self, guard: WriteGuard) -> None:
        self._guard = guard

    def execute(self, request: CheckToolUseRequest) -> HookDecisionResponse:
        if request.tool_name == PANE_QUESTION_TOOL:
            # Before the write and holdout branches: a question is refused for every Role and path.
            return HookDecisionResponse.denied(ErrorCode.PANE_QUESTION_DENIED)
        if request.names_login_file():
            # For every Role and tool: the file holds the sign-in URL of the User's login (AD-25).
            self._guard.report(request, RULE_PROTECTED_PATH, LOGIN_FILE)
            return HookDecisionResponse.denied(ErrorCode.LOGIN_FILE_DENIED)
        if request.is_write:
            try:
                refused = self._guard.verdict(request)
            except FactoryError:
                return HookDecisionResponse.denied(ErrorCode.GUARD_UNPARSEABLE)
            if refused is not None:
                return HookDecisionResponse.denied(refused.code)
            return HookDecisionResponse.allow()
        if request.role is not Role.VALIDATOR:
            target = request.holdout_target(self._guard.holdouts)
            if target is not None:
                self._guard.report(request, RULE_HOLDOUT_READ, target)
                return HookDecisionResponse.denied(ErrorCode.HOLDOUT_READ_DENIED)
        if request.tool_name == "Bash":
            verdict = gh_command(request.command)
            if verdict is GhCommand.WRITE:
                self._guard.report(request, RULE_GH_WRITE, "gh")
                return HookDecisionResponse.denied(ErrorCode.GH_WRITE_DENIED)
            if verdict is GhCommand.UNPARSEABLE:
                return HookDecisionResponse.denied(ErrorCode.GUARD_UNPARSEABLE)
            if kills_by_name(request.command):
                return HookDecisionResponse.denied(ErrorCode.KILL_BY_NAME_DENIED)
        if request.searches_whole_disk():
            return HookDecisionResponse.denied(ErrorCode.WHOLE_DISK_SEARCH_DENIED)
        return HookDecisionResponse.allow()
