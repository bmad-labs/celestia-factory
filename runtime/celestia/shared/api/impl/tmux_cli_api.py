import shutil
import subprocess
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.domain.constants.timings import TMUX_COMMAND_TIMEOUT
from celestia.shared.domain.types.tmux_window import TmuxWindow
from celestia.shared.domain.types.tmux_window_state import TmuxWindowState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SERVER = "celestia"
SESSION = "factory"
FIRST_WINDOW = "runner-log"
WINDOW_FORMAT = "#{window_id} #{pane_pid} #{pane_dead}"
# The User's key presses, and the mode of the client that made them: the iTerm2 view is a control client.
CLIENT_FORMAT = "#{client_activity} #{client_control_mode}"
# tmux's own answers when the server or the `factory` session is gone: no window, not a failure.
NO_WINDOW_ANSWERS = ("no server running", "can't find session", "no such session")
# The same for one window that the User already closed; `kill-window` is then a no-op, not a failure.
MISSING_WINDOW_ANSWERS = (*NO_WINDOW_ANSWERS, "can't find window", "no such window")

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

    def end_session(self) -> bool:
        """Close the whole `factory` session; a server that is already gone answers False."""
        ended = self._tmux("kill-session", "-t", SESSION)
        if ended.returncode == 0:
            return True
        reason = ended.stderr.strip()
        if any(answer in reason.lower() for answer in NO_WINDOW_ANSWERS):
            return False
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux kill-session failed: {reason or ended.returncode}")

    def kill_window(self, window_id: str) -> bool:
        """Close one window; a window that is already gone answers False instead of raising."""
        killed = self._tmux("kill-window", "-t", window_id)
        if killed.returncode == 0:
            return True
        reason = killed.stderr.strip()
        if any(answer in reason.lower() for answer in MISSING_WINDOW_ANSWERS):
            return False
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux kill-window failed: {reason or killed.returncode}")

    def windows(self) -> list[TmuxWindowState]:
        # `has-session` swallows every tmux failure, so asking it first would report a hung tmux as no
        # window and the runner would end and resume every session. Only tmux's own "no session" answers
        # mean no window; everything else raises.
        listed = self._tmux("list-windows", "-t", SESSION, "-F", WINDOW_FORMAT)
        if listed.returncode != 0:
            reason = listed.stderr.strip()
            if any(answer in reason.lower() for answer in NO_WINDOW_ANSWERS):
                return []
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-windows failed: {reason or listed.returncode}")
        return [_window_state(line) for line in listed.stdout.splitlines() if line.strip()]

    def last_client_activity(self) -> datetime | None:
        listed = self._tmux("list-clients", "-F", CLIENT_FORMAT)
        if listed.returncode != 0:
            reason = listed.stderr.strip()
            if any(answer in reason.lower() for answer in NO_WINDOW_ANSWERS):
                return None
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-clients failed: {reason or listed.returncode}")
        moments = [_activity(line) for line in listed.stdout.splitlines() if line.strip()]
        return max(moments) if moments else None

    def pane_in_mode(self, window_id: str) -> bool:
        printed = self._checked("display", "-p", "-t", window_id, "#{pane_in_mode}").stdout.strip()
        if printed not in {"0", "1"}:
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux display printed {printed!r}, not '0' or '1'")
        return printed == "1"

    def prompt_text(self, window_id: str) -> str:
        # `-e` keeps the SGR codes: the prompt's hint is grey, and the draft rule needs that colour.
        return self._checked("capture-pane", "-p", "-e", "-t", window_id, "-S", "-3").stdout

    def pane_tail(self, window_id: str) -> str:
        # Twenty lines show the error that ended a `claude`; `-S -20` starts above the visible pane.
        return self._checked("capture-pane", "-p", "-t", window_id, "-S", "-20").stdout

    def type_text(self, window_id: str, text: str) -> None:
        self._checked("send-keys", "-t", window_id, "-l", text)

    def press_key(self, window_id: str, key: str) -> None:
        self._checked("send-keys", "-t", window_id, key)

    def clear_line(self, window_id: str) -> None:
        self._checked("send-keys", "-t", window_id, "C-u")

    def press_enter(self, window_id: str) -> None:
        self._checked("send-keys", "-t", window_id, "Enter")

    def send_keys(self, window_id: str, text: str) -> None:
        # One tmux invocation, so a failure cannot leave the line typed but unsent. `-l` types the line
        # literally, so `[factory-wake …]` is not read as key names.
        options = ["-t", window_id, "-l", text, ";", "send-keys", "-t", window_id, "Enter"]
        self._checked("send-keys", *options)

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


def _window_state(line: str) -> TmuxWindowState:
    fields = line.split()
    if len(fields) != 3 or not fields[1].isdigit() or fields[2] not in {"0", "1"}:
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-windows printed {line!r}, not '{WINDOW_FORMAT}'")
    return TmuxWindowState(fields[0], int(fields[1]), fields[2] == "1")


def _activity(line: str) -> datetime:
    """The epoch seconds of one `list-clients` line; the client's mode changes nothing for the gate."""
    fields = line.split()
    if len(fields) != 2 or not fields[0].isdigit() or fields[1] not in {"0", "1"}:
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-clients printed {line!r}, not '{CLIENT_FORMAT}'")
    return datetime.fromtimestamp(int(fields[0]), UTC)
