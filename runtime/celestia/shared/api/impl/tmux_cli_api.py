import shlex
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
# D26: one tab per pane group; iTerm2 renders a tmux window as a tab and its panes as splits.
PANE_FORMAT = "#{pane_id} #{pane_pid}"
WINDOW_FORMAT = "#{pane_id} #{pane_pid} #{pane_dead}"
# `open_view` marks the empty tab's pane, so the runner finds it from its own process (tmux.md). A pane an
# older runtime opened before the option existed is found by the Labs tab's `sleep` and its missing session.
PLACEHOLDER_OPTION = "@celestia-placeholder"
# Every Agent pane names its session, so a relaunch or a destroy finds it from any process.
SESSION_OPTION = "@celestia-session"
# The `-` sentinel keeps one option field for a pane an older runtime launched.
SESSION_FORMAT = f"#{{pane_id}} #{{?{SESSION_OPTION},#{{{SESSION_OPTION}}},-}} #{{pane_pid}}"
# `-` for a pane an older CLI left before the option, and `1` for one that carries a session: only the
# untagged placeholder of the Labs tab runs `sleep` and is replaced.
PLACEHOLDER_FORMAT = (
    f"#{{pane_id}} #{{?{PLACEHOLDER_OPTION},#{{{PLACEHOLDER_OPTION}}},-}} "
    f"#{{?{SESSION_OPTION},1,0}} #{{pane_current_command}}"
)
# RD-5: a pane keeps its last line, so the process's exit must leave the pane in place.
KEEP_PANE = "remain-on-exit"
# The User's key presses, and the mode of the client that made them: the iTerm2 view is a control client.
CLIENT_FORMAT = "#{client_activity} #{client_control_mode}"
# The view as the session sees it: a control-mode client of `factory`, not a client of another session.
VIEW_CLIENT_FORMAT = "#{client_control_mode}"
# tmux's own answers when the server or the `factory` session is gone: no pane, not a failure.
NO_WINDOW_ANSWERS = ("no server running", "can't find session", "no such session")
# The same for one pane that the User already closed; `kill-pane` is then a no-op, not a failure.
MISSING_WINDOW_ANSWERS = (*NO_WINDOW_ANSWERS, "can't find pane", "can't find window", "no such pane")

type Run = Callable[..., subprocess.CompletedProcess[str]]


class TmuxCliApi:
    """`tmux -L celestia` (04-egress-api/tmux.md). The binary is looked up once on `search_path()`, the
    User's login `PATH`, since launchd gives the runner a bare one."""

    def __init__(self, search_path: Callable[[], str], run: Run = subprocess.run) -> None:
        self._search_path = search_path
        self._run = run
        self._binary: str | None = None
        # The pane of an empty tab, by tab name; the first Agent of that tab replaces it.
        self._placeholders: dict[str, str] = {}

    def has_session(self) -> bool:
        try:
            return self._tmux("has-session", "-t", SESSION).returncode == 0
        except FactoryError:
            return False

    def new_window(self, name: str, cwd: Path, argv: Sequence[str], session_id: str) -> TmuxWindow:
        """Open `argv` in a pane of tab `name`, creating the session, tab or split as needed.

        The first Agent of a tab starts the session or the window; the next one splits it. `-d` keeps the
        focus where the User left it. The pane carries its session's option, so a relaunch finds it. The
        pane id is the target every later call uses.
        """
        target = f"{SESSION}:{name}"
        if not self.has_session():
            printed = self._checked(
                "new-session",
                "-d",
                "-s",
                SESSION,
                "-n",
                name,
                "-c",
                str(cwd),
                "-P",
                "-F",
                PANE_FORMAT,
                *argv,
            ).stdout
        elif not self._has_window(name):
            printed = self._checked(
                "new-window",
                "-d",
                "-P",
                "-F",
                PANE_FORMAT,
                "-t",
                f"{SESSION}:",
                "-n",
                name,
                "-c",
                str(cwd),
                *argv,
            ).stdout
        else:
            printed = self._checked(
                "split-window",
                "-d",
                "-P",
                "-F",
                PANE_FORMAT,
                "-t",
                target,
                "-c",
                str(cwd),
                *argv,
            ).stdout
        # Interactive programs rename their window; the tab must keep the group's name.
        self._tmux("set-option", "-w", "-t", target, "automatic-rename", "off")
        # The pane must outlive its `claude`: its last line is the session's end (RD-5).
        self._tmux("set-option", "-w", "-t", target, KEEP_PANE, "on")
        fields = printed.split()
        if len(fields) != 2 or not fields[1].isdigit():
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux printed {printed!r}, not '{PANE_FORMAT}'")
        pane_id = fields[0]
        try:
            self._checked("set-option", "-p", "-t", pane_id, SESSION_OPTION, session_id)
        except FactoryError:
            # An untaggable pane is one no relaunch or destroy can find: close it with its `claude`.
            self._tmux("kill-pane", "-t", pane_id)
            raise
        self._drop_placeholder(name)
        self._tmux("select-layout", "-t", target, "tiled")
        return TmuxWindow(pane_id, int(fields[1]))

    def open_placeholder(self, tab: str, text: str) -> None:
        """Create an empty tab that says why, so the view shows both groups before the first Story."""
        if not self.has_session() or self._has_window(tab):
            return
        line = f"printf '%s\\n' {shlex.quote(text)}; exec sleep 86400"
        printed = self._checked(
            "new-window",
            "-d",
            "-P",
            "-F",
            PANE_FORMAT,
            "-t",
            f"{SESSION}:",
            "-n",
            tab,
            "-c",
            str(Path.home()),
            "sh",
            "-c",
            line,
        ).stdout
        fields = printed.split()
        if not fields:
            return
        self._placeholders[tab] = fields[0]
        self._tmux("set-option", "-w", "-t", fields[0], KEEP_PANE, "on")
        self._tmux("set-option", "-p", "-t", fields[0], PLACEHOLDER_OPTION, "1")

    def placeholders(self) -> tuple[str, ...]:
        """Every pane that says it is the empty tab's placeholder, listed from the server.

        A pane the option names is one. A pane the deploy before the option opened is the Labs tab's
        untagged `sleep`; an ended Agent's kept pane also runs `sleep` but carries its session option.
        """
        listed = self._tmux("list-panes", "-s", "-t", SESSION, "-F", PLACEHOLDER_FORMAT)
        if listed.returncode != 0:
            reason = listed.stderr.strip()
            if any(answer in reason.lower() for answer in NO_WINDOW_ANSWERS):
                return ()
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-panes failed: {reason or listed.returncode}")
        found = []
        for line in listed.stdout.splitlines():
            fields = line.split()
            if len(fields) != 4:
                continue
            pane_id, placeholder, tagged, command = fields
            if placeholder == "1" or (tagged == "0" and command == "sleep"):
                found.append(pane_id)
        return tuple(found)

    def panes_with_sessions(self) -> tuple[tuple[str, str, int], ...]:
        """Every pane, the session its option names (or ``) and its pid, read from the server."""
        listed = self._tmux("list-panes", "-s", "-t", SESSION, "-F", SESSION_FORMAT)
        if listed.returncode != 0:
            reason = listed.stderr.strip()
            if any(answer in reason.lower() for answer in NO_WINDOW_ANSWERS):
                return ()
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-panes failed: {reason or listed.returncode}")
        found = []
        for line in listed.stdout.splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2].isdigit():
                found.append((fields[0], "" if fields[1] == "-" else fields[1], int(fields[2])))
        return tuple(found)

    def print_pane_end(self, pane_id: str, session_id: str, line: str, pid: int | None = None) -> bool:
        """Respawn the dead pane as a shell that prints `line` and waits, keeping the pane id (RD-5).

        An untagged pane takes the session's option for the next relaunch.
        """
        tagged = self._owned_tag(pane_id, session_id, pid)
        if tagged is None:
            return False
        if not tagged:
            self._tmux("set-option", "-p", "-t", pane_id, SESSION_OPTION, session_id)
        self._tmux("set-option", "-w", "-t", pane_id, KEEP_PANE, "on")
        respawned = self._tmux(
            "respawn-pane",
            "-k",
            "-t",
            pane_id,
            "--",
            "sh",
            "-c",
            f"printf '%s\\n' {shlex.quote(line)}; exec sleep 86400",
        )
        if respawned.returncode == 0:
            return True
        reason = respawned.stderr.strip()
        if any(answer in reason.lower() for answer in MISSING_WINDOW_ANSWERS):
            return False
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux respawn-pane failed: {reason or respawned.returncode}")

    def close_session_pane(self, pane_id: str, session_id: str, pid: int | None = None) -> bool:
        """Close the pane of a finished session, and never one that now belongs to another session."""
        if self._owned_tag(pane_id, session_id, pid) is None:
            return False
        return self.kill_window(pane_id)

    def _owned_tag(self, pane_id: str, session_id: str, pid: int | None) -> str | None:
        """The session option of the pane, empty when untagged; None when the pane is not this session's.

        A pane id can name another session after a tmux restart, so the option must carry `session_id`. A
        pane from an older runtime has no option: its `#{pane_pid}` matching the session's recorded pid
        proves it.
        """
        owner = self._tmux(
            "display", "-p", "-t", pane_id, f"#{{?{SESSION_OPTION},#{{{SESSION_OPTION}}},-}} #{{pane_pid}}"
        )
        fields = owner.stdout.split()
        if owner.returncode != 0 or len(fields) != 2 or not fields[1].isdigit():
            return None
        tagged = "" if fields[0] == "-" else fields[0]
        if tagged != session_id and (tagged or pid is None or int(fields[1]) != pid):
            return None
        return tagged

    def _drop_placeholder(self, tab: str) -> None:
        placeholder = self._placeholders.pop(tab, None)
        if placeholder is not None:
            self._tmux("kill-pane", "-t", placeholder)

    def view_attached(self) -> bool:
        """True when a live iTerm2 control client watches the Factory session, so `open` adds no window.

        The client must be a control-mode client of `factory`: a client of another session on the same
        socket, and a normal terminal client, are not the view.
        """
        listed = self._tmux("list-clients", "-t", SESSION, "-F", VIEW_CLIENT_FORMAT)
        return any(line.strip() == "1" for line in listed.stdout.splitlines())

    def name_tabs_after_windows(self) -> None:
        """Give each iTerm2 tmux tab its window name as the label.

        Measured on the guest: a `-CC` tab follows `set-titles-string` only when `set-titles` is on; with
        it off the tab keeps iTerm2's own `user@host:path`. The options live on the private server, so a
        session created before this version is relabelled as well. A refused option is ignored.
        """
        self._tmux("set-option", "-g", "set-titles", "on")
        self._tmux("set-option", "-g", "set-titles-string", "#{window_name}")

    def _has_window(self, name: str) -> bool:
        listed = self._tmux("list-windows", "-t", SESSION, "-F", "#{window_name}")
        return name in listed.stdout.split()

    def end_session(self) -> bool:
        """Close the whole `factory` session; a server that is already gone answers False."""
        ended = self._tmux("kill-session", "-t", SESSION)
        if ended.returncode == 0:
            return True
        reason = ended.stderr.strip()
        if any(answer in reason.lower() for answer in NO_WINDOW_ANSWERS):
            return False
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux kill-session failed: {reason or ended.returncode}")

    def kill_window(self, pane_id: str) -> bool:
        """Close one pane; a pane that is already gone answers False instead of raising."""
        killed = self._tmux("kill-pane", "-t", pane_id)
        if killed.returncode == 0:
            return True
        reason = killed.stderr.strip()
        if any(answer in reason.lower() for answer in MISSING_WINDOW_ANSWERS):
            return False
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux kill-pane failed: {reason or killed.returncode}")

    def windows(self) -> list[TmuxWindowState]:
        # `has-session` swallows every tmux failure, so asking it first would report a hung tmux as no
        # pane and the runner would end and resume every session. Only tmux's own "no session" answers
        # mean no pane; everything else raises.
        listed = self._tmux("list-panes", "-s", "-t", SESSION, "-F", WINDOW_FORMAT)
        if listed.returncode != 0:
            reason = listed.stderr.strip()
            if any(answer in reason.lower() for answer in NO_WINDOW_ANSWERS):
                return []
            raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-panes failed: {reason or listed.returncode}")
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
        # Ctrl-U removes only what stands before the cursor, and Ctrl-K the rest of the row.
        self._checked("send-keys", "-t", window_id, "C-u", "C-k")

    def press_enter(self, window_id: str) -> None:
        self._checked("send-keys", "-t", window_id, "Enter")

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
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-panes printed {line!r}, not '{WINDOW_FORMAT}'")
    return TmuxWindowState(fields[0], int(fields[1]), fields[2] == "1")


def _activity(line: str) -> datetime:
    """The epoch seconds of one `list-clients` line; the client's mode changes nothing for the gate."""
    fields = line.split()
    if len(fields) != 2 or not fields[0].isdigit() or fields[1] not in {"0", "1"}:
        raise FactoryError(ErrorCode.UNKNOWN, f"tmux list-clients printed {line!r}, not '{CLIENT_FORMAT}'")
    return datetime.fromtimestamp(int(fields[0]), UTC)
