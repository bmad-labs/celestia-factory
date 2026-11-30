import plistlib
import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.constants.timings import OSASCRIPT_TIMEOUT
from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings

ITERM_APP = Path("/Applications/iTerm.app")
PREFERENCES_DOMAIN = "com.googlecode.iterm2"
# D26's two rows: the mode 2 is "tabs in the attaching window", and the auto-hide buries the client session.
OPEN_TMUX_WINDOWS_KEY = "OpenTmuxWindowsIn"
AUTO_HIDE_CLIENT_SESSION_KEY = "AutoHideTmuxClientSession"
SHORT_VERSION_KEY = "CFBundleShortVersionString"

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

    def tmux_settings(self) -> ItermTmuxSettings:
        """Read the tmux pair and the app's version; never writes a setting."""
        preferences = self._preferences() or {}
        return ItermTmuxSettings(
            version=self._version(),
            open_tmux_windows_in=_mode(preferences.get(OPEN_TMUX_WINDOWS_KEY)),
            auto_hide_client_session=_flag(preferences.get(AUTO_HIDE_CLIENT_SESSION_KEY)),
        )

    def _preferences(self) -> dict[str, object] | None:
        """The iTerm2 preference domain, or None when it cannot be read as a plist.

        One call answers presence and value: a key iTerm2 never wrote is simply absent from the dict.
        """
        if not self._app.exists():
            return None
        try:
            completed = self._run(
                ["defaults", "export", PREFERENCES_DOMAIN, "-"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=OSASCRIPT_TIMEOUT.total_seconds(),
                check=False,
            )
        except subprocess.TimeoutExpired, OSError:
            return None
        if completed.returncode != 0:
            return None
        try:
            preferences = plistlib.loads(completed.stdout.encode())
        except Exception:  # noqa: BLE001 -- a parse fault is "no settings": the read must never fail the view
            return None
        return preferences if isinstance(preferences, dict) else None

    def _version(self) -> str | None:
        """`CFBundleShortVersionString` from the app bundle, read by `plutil`, or None.

        The bundle answers with iTerm2 closed and needs no automation grant, unlike AppleScript.
        """
        if not self._app.exists():
            return None
        bundle_plist = self._app / "Contents" / "Info.plist"
        try:
            completed = self._run(
                ["plutil", "-extract", SHORT_VERSION_KEY, "raw", "-o", "-", str(bundle_plist)],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=OSASCRIPT_TIMEOUT.total_seconds(),
                check=False,
            )
        except subprocess.TimeoutExpired, OSError:
            return None
        if completed.returncode != 0:
            return None
        return completed.stdout.strip() or None


def _mode(value: object) -> int | None:
    """`OpenTmuxWindowsIn` as a number: `2`, `2.0`, `"2"` and `" 2"` are the same setting.

    A value that is not a whole number, and a boolean, was not written by iTerm2's own tmux page.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
        return int(number) if number.is_integer() else None
    return None


def _flag(value: object) -> bool | None:
    """`AutoHideTmuxClientSession`; anything that is not a boolean was not written by iTerm2."""
    return value if isinstance(value, bool) else None
