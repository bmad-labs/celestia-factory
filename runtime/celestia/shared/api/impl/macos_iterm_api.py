import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.constants.timings import OSASCRIPT_TIMEOUT

ITERM_APP = Path("/Applications/iTerm.app")

type Run = Callable[..., subprocess.CompletedProcess[str]]


class MacosItermApi:
    """iTerm2 through `osascript` (04-egress-api/macos-host.md, "iTerm2 view")."""

    def __init__(self, app: Path = ITERM_APP, run: Run = subprocess.run) -> None:
        self._app = app
        self._run = run

    def open_window(self, command: str) -> str | None:
        # Without the app, AppleScript can show a "Where is iTerm2?" dialog instead of failing.
        if not self._app.exists():
            return "iTerm2 is not installed"
        # iTerm2 runs a bare `command` without a tty, so the tmux control client exits at once and its
        # window closes with it. A login shell gives the client a tty and the view stays attached.
        quoted = f"sh -lc {shlex.quote(command)}"
        quoted = quoted.replace("\\", "\\\\").replace('"', '\\"')
        script = f'tell application "iTerm2" to create window with default profile command "{quoted}"'
        try:
            completed = self._run(
                ["osascript", "-e", script],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=OSASCRIPT_TIMEOUT.total_seconds(),
                check=False,
            )
        except subprocess.TimeoutExpired:
            return f"osascript did not answer within {int(OSASCRIPT_TIMEOUT.total_seconds())} s"
        except OSError as error:
            return f"osascript did not run: {error}"
        if completed.returncode != 0:
            lines = completed.stderr.strip().splitlines()
            return lines[-1] if lines else f"osascript exited with {completed.returncode}"
        return None
