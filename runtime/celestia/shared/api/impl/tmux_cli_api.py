import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from celestia.shared.domain.constants.timings import TMUX_COMMAND_TIMEOUT
from celestia.shared.domain.types.tmux_window import TmuxWindow
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SERVER = "celestia"
SESSION = "factory"
FIRST_WINDOW = "runner-log"

type Run = Callable[..., subprocess.CompletedProcess[str]]


class TmuxCliApi:
    """`tmux -L celestia` (04-egress-api/tmux.md). The binary is looked up once on `search_path()`, the
    User's login `PATH`, since launchd gives the runner a bare one."""

    def __init__(self, search_path: Callable[[], str], run: Run = subprocess.run) -> None:
        self._search_path = search_path
        self._run = run
        self._binary: str | None = None

    def has_session(self) -> bool:
        try:
            return self._tmux("has-session", "-t", SESSION).returncode == 0
        except FactoryError:
            return False

    def ensure_session(self) -> None:
        if self._tmux("has-session", "-t", SESSION).returncode == 0:
            return
        self._checked("new-session", "-d", "-s", SESSION, "-n", FIRST_WINDOW)

    def new_window(self, name: str, cwd: Path, argv: Sequence[str]) -> TmuxWindow:
        # The command goes as separate arguments, so tmux runs it with no shell in between: the pane pid
        # is then the process that `argv` starts.
        format_ = "#{window_id} #{pane_pid}"
        options = ["-d", "-P", "-F", format_, "-t", f"{SESSION}:", "-n", name, "-c", str(cwd)]
        printed = self._checked("new-window", *options, *argv).stdout
        fields = printed.split()
        if len(fields) != 2 or not fields[1].isdigit():
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux new-window printed {printed!r}, not '{format_}'")
        return TmuxWindow(fields[0], int(fields[1]))

    def kill_window(self, window_id: str) -> None:
        self._checked("kill-window", "-t", window_id)

    def _checked(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        completed = self._tmux(*arguments)
        if completed.returncode != 0:
            reason = completed.stderr.strip() or completed.returncode
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux {arguments[0]} failed: {reason}")
        return completed

    def _tmux(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        if self._binary is None:
            self._binary = shutil.which("tmux", path=self._search_path()) or "tmux"
        try:
            return self._run(
                [self._binary, "-L", SERVER, *arguments],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=TMUX_COMMAND_TIMEOUT.total_seconds(),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux {arguments[0]} did not run: {error}") from None
