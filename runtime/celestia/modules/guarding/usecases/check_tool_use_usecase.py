import logging
import uuid
from collections.abc import Callable
from pathlib import Path

from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.apis.spool_api import SpoolApi
from celestia.shared.domain.constants.alerts import (
    ALERT_TARGET_LIMIT,
    RULE_GH_WRITE,
    RULE_HOLDOUT_READ,
    RULE_PROTECTED_PATH,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.gh_write_command import GhCommand, gh_command
from celestia.shared.domain.rules.protected_path import inside_worktree, is_own_scratchpad, may_write
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ALERT_METHOD = "hook.alert"
# Claude Code's own question tool: it asks in the Agent's pane, where no User reads it (CAP-11, J6).
PANE_QUESTION_TOOL = "AskUserQuestion"

logger = logging.getLogger(__name__)


class CheckToolUseUseCase:
    """`PreToolUse`: deny a Protected write (CF202), a holdout read (CF203), a `gh` write (CF204), an
    unreadable command (CF209), a write outside the worktree (CF210) and a pane question (CF208), and
    report every deny but the unreadable command and the pane question.

    The decision comes from local data only, so a runner that is down changes no answer; its alert goes
    to `spool/hooks.jsonl` for the next start (AD-9, AD-10, D12, D13). An unreadable command writes no
    alert (`P_ALERT.rule` has no value for it), and its own answer carries `CF209` (Story 9.14). A pane
    question writes none for the same reason (Story 9.11).
    """

    def __init__(
        self,
        runner: RunnerApi,
        spool: SpoolApi,
        paths: GuardPaths,
        new_request_id: Callable[[], str] = lambda: str(uuid.uuid4()),
        branch_of: Callable[[Path], str] = lambda _: "",
        *,
        scratchpad_root: Path,
    ) -> None:
        self._runner = runner
        self._spool = spool
        self._paths = paths
        self._new_request_id = new_request_id
        self._branch_of = branch_of
        self._scratchpad_root = scratchpad_root

    def execute(self, request: CheckToolUseRequest) -> HookDecisionResponse:
        if request.tool_name == PANE_QUESTION_TOOL:
            # Before the write and holdout branches: a question is refused for every Role and path.
            return HookDecisionResponse.denied(ErrorCode.PANE_QUESTION_DENIED)
        if request.is_write:
            return self._check_write(request)
        if request.role is not Role.VALIDATOR:
            target = request.holdout_target()
            if target is not None:
                self._report(request, RULE_HOLDOUT_READ, target)
                return HookDecisionResponse.denied(ErrorCode.HOLDOUT_READ_DENIED)
        if request.tool_name == "Bash":
            verdict = gh_command(request.command)
            if verdict is GhCommand.WRITE:
                self._report(request, RULE_GH_WRITE, "gh")
                return HookDecisionResponse.denied(ErrorCode.GH_WRITE_DENIED)
            if verdict is GhCommand.UNPARSEABLE:
                return HookDecisionResponse.denied(ErrorCode.GUARD_UNPARSEABLE)
        return HookDecisionResponse.allow()

    def _check_write(self, request: CheckToolUseRequest) -> HookDecisionResponse:
        branch = self._branch_of(request.worktree)
        for path in request.paths():
            # Claude Code tells every session to keep temporary files in its own scratchpad (R4).
            if is_own_scratchpad(Path(path), request.worktree, request.session_id, self._scratchpad_root):
                continue
            if not inside_worktree(request.worktree, Path(path)):
                self._report(request, RULE_PROTECTED_PATH, path)
                return HookDecisionResponse.denied(ErrorCode.OUTSIDE_WORKTREE)
            if may_write(
                request.role,
                request.worktree,
                Path(path),
                self._paths.priorities,
                self._paths.wiki,
                branch,
            ):
                continue
            self._report(request, RULE_PROTECTED_PATH, path)
            return HookDecisionResponse.denied(ErrorCode.PROTECTED_PATH)
        return HookDecisionResponse.allow()

    def _report(self, request: CheckToolUseRequest, rule: str, target: str) -> None:
        alert = {
            "rule": rule,
            "agent_id": request.agent_id,
            "session_id": request.session_id,
            "tool": request.tool_name,
            "target": target[:ALERT_TARGET_LIMIT],
            "request_id": self._new_request_id(),
        }
        try:
            answer = self._runner.call(ALERT_METHOD, alert)
        except FactoryError:
            self._spool_alert(alert)
            return
        if answer.get("status") != "ok":
            # The runner answered but wrote no record (a busy file, a refused role): replay it later.
            self._spool_alert(alert)

    def _spool_alert(self, alert: dict[str, str]) -> None:
        try:
            self._spool.append({"method": ALERT_METHOD, "params": alert})
        except (FactoryError, OSError) as error:
            # The deny answer stands; a lost alert record is not worth changing it.
            logger.warning("guard alert was not spooled: %r", error)
