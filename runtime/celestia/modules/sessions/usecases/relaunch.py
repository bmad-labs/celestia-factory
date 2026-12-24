import logging

from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.shutdown import Relaunch
from celestia.shared.domain.enums.role import SHARED_ROLES, Role
from celestia.shared.domain.repositories.claude_config_repository import ClaudeConfigRepository
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.rules.session_worktree import session_worktree
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


def relaunch_command(
    agent_id: str,
    role: Role,
    session_id: str,
    home: FactoryHome,
    claude_config: ClaudeConfigRepository,
    holdout_read: bool = False,
    fresh: bool = False,
) -> LaunchSessionCommand | None:
    """The launch command of a session that ended: resume its transcript, or start fresh without one.

    None for a Dev Agent: its worktree is one Story's and the registry holds no `cwd`, so only the
    reconcile can bring it back, with a new session (AD-1, D5).

    A transcript that holds holdout text is never resumed by a Role but the App Validator (AD-10): that
    session starts fresh, so the holdout text it read is gone. An Epic restart is `fresh` on purpose: the
    new session boots with the Role skill and reads its Handover Note, and no stale context survives
    (FR-35).
    """
    cwd = session_worktree(home.work, agent_id, role)
    if cwd is None:
        return None
    resume_session_id = None if fresh else session_id
    if resume_session_id is not None and not claude_config.has_transcript(cwd, session_id):
        resume_session_id = None
    if resume_session_id is not None and holdout_read and role is not Role.VALIDATOR:
        resume_session_id = None
    return LaunchSessionCommand(
        agent_id=agent_id,
        role=role,
        cwd=cwd,
        first_prompt=first_prompt(role),
        resume_session_id=resume_session_id,
    )


class RelaunchSession:
    """Start a restarted session again through the one launch function (AD-1, Story 1.17).

    The registry entry is gone by then, so the restart step keeps what the launch needs; the command
    renders its settings and its argv from the deployed runtime. The Role skill and the Blueprint come from
    the worktree instead, so a shared Role's worktree first follows `origin/staging`.
    """

    def __init__(
        self,
        bus: CommandBus,
        git: GitApi,
        app_token: AppTokenApi,
        home: FactoryHome,
        claude_config: ClaudeConfigRepository,
    ) -> None:
        self._bus = bus
        self._git = git
        self._app_token = app_token
        self._home = home
        self._claude_config = claude_config

    def execute(self, agent_id: str, relaunch: Relaunch) -> None:
        self._refresh_worktree(relaunch.role)
        command = relaunch_command(
            agent_id,
            relaunch.role,
            relaunch.session_id,
            self._home,
            self._claude_config,
            relaunch.holdout_read,
            relaunch.fresh,
        )
        if command is not None:
            self._bus.execute(command)

    def _refresh_worktree(self, role: Role) -> None:
        """Move a shared Role's idle worktree to `origin/staging`; a git failure never stops the relaunch.

        A named branch, an uncommitted change or a commit `origin/staging` lacks is the Agent's own work, so
        the worktree stays. The start, which also knows the squash-merged heads, names a stale one in health.
        """
        if role not in SHARED_ROLES:
            return
        worktree = self._home.work / str(role)
        try:
            if self._git.current_branch(worktree) is not None or self._git.status(worktree):
                return
            head = self._git.ref_sha(worktree, "HEAD")
            if head is None or self._git.merge_base(worktree, REMOTE_STAGING_BRANCH, "HEAD") != head:
                return
            self._fetch(role)
            self._git.reset_hard(worktree, REMOTE_STAGING_BRANCH)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the worktree was not moved to %s: %s", role, REMOTE_STAGING_BRANCH, error)

    def _fetch(self, role: Role) -> None:
        """Bring the work clone's `origin/staging` up to date; the reset uses the last known one without it.

        The loop fetches the gate clone only, so a merge just before the restart is not in the work clone yet.
        """
        try:
            with_token(self._app_token, lambda token: self._git.fetch(self._home.work, token))
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: %s was not fetched before the relaunch: %s", role, REMOTE_STAGING_BRANCH, error
            )
