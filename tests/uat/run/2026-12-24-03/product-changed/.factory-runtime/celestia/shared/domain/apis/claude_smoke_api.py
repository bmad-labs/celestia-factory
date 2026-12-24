from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.smoke_launch import SmokeLaunch


class ClaudeSmokeApi(Protocol):
    """The outside calls one smoke run makes: `claude` processes, a private tmux server, the inbox socket.

    Every call is a scratch session of the run's own folder; none reaches the User's `claude`, the User's
    tmux server or a Factory session (AD-22).
    """

    def print_turn(self, launch: SmokeLaunch, environment: Mapping[str, str]) -> int:
        """Run one headless `claude -p` turn and return its exit code."""
        ...

    def start(self, launch: SmokeLaunch) -> None:
        """Start one interactive session in the run's private tmux server, with its first prompt."""
        ...

    def start_failing(self, launch: SmokeLaunch) -> None:
        """Start one interactive session whose first turn fails at the API, and so fires `StopFailure`.

        The turn reaches no model, so the session costs nothing.
        """
        ...

    def stop(self) -> None:
        """Kill the run's private tmux server and every session it holds."""
        ...

    def agents(self, launch: SmokeLaunch) -> list[AgentStatus]:
        """`claude agents --json` for the run's config folder."""
        ...

    def send_socket_line(self, socket_path: str, line: str, token: str | None) -> None:
        """Write one JSON line to a session's messaging socket, with the auth line when it gave one."""
        ...

    def ring(self, bell: Path, line: str) -> None:
        """Append one doorbell line to the watched file."""
        ...

    def transcript(self, config_folder: Path, cwd: Path, session_id: str) -> list[str]:
        """The session's transcript lines; `[]` while it has written none."""
        ...

    def capture(self) -> str:
        """The pane's last lines as shown, so a dialog that blocks the session is visible."""
        ...

    def window(self) -> str | None:
        """The window id of the run's one interactive session; None when it does not run."""
        ...
