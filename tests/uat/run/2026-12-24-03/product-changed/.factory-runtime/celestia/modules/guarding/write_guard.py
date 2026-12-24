"""The write rule both hook events read (AD-23, D31).

`PreToolUse` and `PermissionRequest` answer one write the same way: the session's own scratchpad passes,
a path outside the worktree is refused, and the AD-23 row of the Role and branch decides the rest.
Factoring the rule once keeps the two hook events from drifting apart.
"""

import logging
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.apis.spool_api import SpoolApi
from celestia.shared.domain.constants.alerts import ALERT_TARGET_LIMIT, RULE_PROTECTED_PATH
from celestia.shared.domain.rules.protected_path import (
    inside_worktree,
    is_own_scratchpad,
    may_write,
)
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ALERT_METHOD = "hook.alert"

logger = logging.getLogger(__name__)


class GuardRefusal(NamedTuple):
    """One refused write: the code the answer carries and the path the alert names."""

    code: ErrorCode
    target: str


class WriteGuard:
    """The write rule both hook events read (AD-23, D31)."""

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

    @property
    def holdouts(self) -> str:
        """The layout's holdouts folder, which the read tripwire refuses (AD-10)."""
        return self._paths.layout.holdouts_folder

    def verdict(self, request: CheckToolUseRequest) -> GuardRefusal | None:
        """The first refused path, or None when every path the write names passes."""
        root = request.worktree_root
        if root is None or not root.is_absolute():
            target = str(request.worktree)
            self.report(request, RULE_PROTECTED_PATH, target)
            return GuardRefusal(ErrorCode.OUTSIDE_WORKTREE, target)
        branch = self._branch_of(root)
        # A relative path is read from `cwd`; outside the worktree it cannot be trusted to land there.
        inside_cwd = inside_worktree(root, request.worktree)
        for path in request.paths():
            named = Path(path)
            if named.is_absolute():
                located = named
            elif not inside_cwd:
                self.report(request, RULE_PROTECTED_PATH, path)
                return GuardRefusal(ErrorCode.OUTSIDE_WORKTREE, path)
            else:
                located = request.worktree / named
            # Claude Code names its scratchpad from the worktree it opened, not from a later `cd` (R4).
            if is_own_scratchpad(located, root, request.session_id, self._scratchpad_root):
                continue
            if not inside_worktree(root, located):
                self.report(request, RULE_PROTECTED_PATH, path)
                return GuardRefusal(ErrorCode.OUTSIDE_WORKTREE, path)
            if may_write(
                request.role,
                root,
                located,
                self._paths.priorities,
                self._paths.wiki,
                branch,
                layout=self._paths.layout,
            ):
                continue
            self.report(request, RULE_PROTECTED_PATH, path)
            return GuardRefusal(ErrorCode.PROTECTED_PATH, path)
        return None

    def report(self, request: CheckToolUseRequest, rule: str, target: str) -> None:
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
