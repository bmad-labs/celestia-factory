from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.shutdown import Relaunch
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.claude_config_repository import ClaudeConfigRepository
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.rules.session_worktree import session_worktree
from celestia.shared.domain.types.factory_home import FactoryHome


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
    renders its settings and its argv from the deployed runtime.
    """

    def __init__(self, bus: CommandBus, home: FactoryHome, claude_config: ClaudeConfigRepository) -> None:
        self._bus = bus
        self._home = home
        self._claude_config = claude_config

    def execute(self, agent_id: str, relaunch: Relaunch) -> None:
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
