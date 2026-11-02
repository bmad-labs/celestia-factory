import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import (
    MERGE_WORKTREE,
    REMOTE_MAIN_BRANCH,
    REMOTE_STAGING_BRANCH,
    STAGING_BRANCH,
)
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.github_watch import main_cursor, watch_snapshot
from celestia.shared.domain.rules.inbox import NOTICE, RUNNER, inbox_log, notice, summary
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SYNC_PROBLEM = "sync:main-staging"
PO = "po"

logger = logging.getLogger(__name__)


class SyncStagingHandler:
    """Merges `main` into `staging` in the gate clone's `merge/` worktree and pushes `staging`.

    The worktree stays on a detached HEAD reset to `origin/staging` before each merge, so no local
    branch can fall behind GitHub. With no `staging` on GitHub, the merge starts from `main`, which
    creates the branch. After a clean merge the PO gets one `notice` naming the old and the new `main`
    head, because the plan has to follow the Blueprint. Any refusal opens the health problem
    `sync:main-staging` with its code and message, and still refuses the command; the next clean sync
    removes it.
    """

    command_type: ClassVar[type[SyncStagingCommand]] = SyncStagingCommand

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        origin_url: str,
        gate: Path,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        health: HealthProblemRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._origin_url = origin_url
        self._gate = gate
        self._records = records
        self._snapshots = snapshots
        self._health = health
        self._bus = bus
        self._now = now

    def execute(self, command: SyncStagingCommand) -> None:
        # The watch still holds the old head: it saves its cursor only after this command returns.
        previous = main_cursor(watch_snapshot(self._snapshots))
        try:
            self._clone()
            self._fetch()
            head = self._merge_staging()
        except FactoryError as error:
            # The DM sees every refusal in `celestia status`; the loop retries nothing (AD-7).
            self._health.add(SYNC_PROBLEM, f"{error.error_code.code} {error.message}", self._now())
            raise
        was_open = any(problem.key == SYNC_PROBLEM for problem in self._health.problems())
        self._health.remove(SYNC_PROBLEM)
        self._notify(previous, head, was_open)

    def _clone(self) -> None:
        if not self._git.is_repository(self._gate):
            with_token(self._app_token, lambda token: self._git.clone(self._origin_url, self._gate, token))

    def _head(self) -> str:
        """The fetched head of `main`; a repository without one cannot be synced."""
        head = self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_MAIN_BRANCH}")
        if head is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING, "origin has no `main` branch; push `main` and start again"
            )
        return head

    def _fetch(self) -> None:
        with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))

    def _merge_staging(self) -> str:
        """The `main` head this sync merges; the retry after a rejected push merges the head it re-fetched."""
        try:
            return self._merge_and_push()
        except FactoryError as error:
            if error.error_code is not ErrorCode.PUSH_REJECTED:
                raise
            # Someone pushed `staging` between the fetch and the push: merge their commits too, once.
            self._fetch()
            return self._merge_and_push()

    def _merge_and_push(self) -> str:
        merge = self._gate / MERGE_WORKTREE
        head = self._head()
        staging_sha = self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_STAGING_BRANCH}")
        base = REMOTE_MAIN_BRANCH if staging_sha is None else REMOTE_STAGING_BRANCH
        if self._git.is_repository(merge):
            self._git.reset_hard(merge, base)
        else:
            # A `merge/` folder deleted by hand stays registered and blocks `worktree add`.
            self._git.worktree_prune(self._gate)
            self._git.worktree_add_detached(self._gate, merge, base)
        conflicts = self._git.merge(merge, REMOTE_MAIN_BRANCH, self._app_token.identity())
        if conflicts:
            raise FactoryError(
                ErrorCode.STAGING_CONFLICT,
                f"main does not merge into staging: both changed {', '.join(conflicts)}; "
                "merge main into staging by hand, push staging, and start again",
            )
        if self._git.ref_sha(merge, "HEAD") != staging_sha:
            with_token(self._app_token, lambda token: self._git.push(merge, STAGING_BRANCH, token))
        return head

    def _notify(self, previous: str | None, head: str, healed: bool) -> None:
        """One `notice` to the PO when `main` moved or a refused sync healed; a first start names nothing."""
        if previous is None:
            return
        if previous == head and not healed:
            return
        if previous == head:
            text = f"main and staging now agree at {head} after a refused sync. Re-check the planned Stories."
        else:
            text = f"main moved from {previous} to {head}. Re-check the planned Stories."
        item = notice(
            PO,
            f"{RUNNER}:notice:main:{previous}:{head}",
            head,
            summary(text),
            self._now(),
        )
        written = self._records.append(inbox_log(PO), item)
        if written.id != item.id:
            return
        try:
            self._bus.execute(WakeAgentCommand(PO, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("po: the main notice wake failed: %r", error)
