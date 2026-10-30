from dataclasses import dataclass
from pathlib import Path

from celestia.shared.common.models.seedwork.command import Command
from celestia.shared.domain.enums.role import Role


@dataclass(frozen=True)
class LaunchSessionCommand(Command):
    """Start an Agent's `claude` session in its tmux window, or resume `resume_session_id` (AD-1).

    The handler returns the session's display name. Raises `FactoryError` `CF602` when a live process
    holds the session id, `CF603` when another live session has the display name.
    """

    agent_id: str
    role: Role
    cwd: Path
    first_prompt: str
    resume_session_id: str | None = None
