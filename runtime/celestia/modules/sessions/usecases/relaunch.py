from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.shutdown import Relaunch
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.claude_config_repository import ClaudeConfigRepository
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.types.factory_home import FactoryHome


def relaunch_command(
    agent_id: str,
    role: Role,
    session_id: str,
    home: FactoryHome,
    claude_config: ClaudeConfigRepository,
) -> LaunchSessionCommand:
    """The launch command of a session that ended: resume its transcript, or start fresh without one."""
    cwd = home.work / role
    resume_session_id = session_id if claude_config.has_transcript(cwd, session_id) else None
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
        self._bus.execute(
            relaunch_command(agent_id, relaunch.role, relaunch.session_id, self._home, self._claude_config)
        )
