import os
import plistlib
import shlex
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.constants.timings import ITERM_PROBE_TIMEOUT, OSASCRIPT_TIMEOUT
from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ITERM_APP = Path("/Applications/iTerm.app")
PREFERENCES_DOMAIN = "com.googlecode.iterm2"
# D26's two rows: the mode 2 is "tabs in the attaching window", and the auto-hide buries the client session.
OPEN_TMUX_WINDOWS_KEY = "OpenTmuxWindowsIn"
AUTO_HIDE_CLIENT_SESSION_KEY = "AutoHideTmuxClientSession"
SHORT_VERSION_KEY = "CFBundleShortVersionString"

# Never `tell application "iTerm2" to count windows`: that launches the app as a side effect of `status`.
WINDOW_PROBE_SCRIPT = (
    'tell application "System Events"\n'
    '    if exists process "iTerm2" then\n'
    '        return (count of windows of process "iTerm2") > 0\n'
    "    end if\n"
    "    return false\n"
    "end tell\n"
)
REFUSED = "iTerm2 refused the command"
DID_NOT_RUN = "osascript did not run"

type Run = Callable[..., subprocess.CompletedProcess[str]]


class MacosItermApi:
    """iTerm2 through `osascript` (04-egress-api/macos-host.md, "iTerm2 view")."""

    def __init__(
        self,
        app: Path = ITERM_APP,
        run: Run = subprocess.run,
        script_folder: Path | None = None,
    ) -> None:
        self._app = app
        self._run = run
        # D11: `osascript <file>`, never `-e`; the file lives under the User's Factory data, not `/tmp`.
        self._script_folder = script_folder or Path.home() / ".celestia"
        # The first probe may wait for the User to answer macOS's System Events grant; later ones are short.
        self._probe_wait = OSASCRIPT_TIMEOUT.total_seconds()

    def open_window(self, command: str) -> str | None:
        # Without the app, AppleScript can show a "Where is iTerm2?" dialog instead of failing.
        if not self._app.exists():
            return "iTerm2 is not installed"
        # iTerm2 runs a bare `command` without a tty, so the tmux control client exits at once and its
        # window closes with it. A login shell gives the client a tty and the view stays attached.
        quoted = f"sh -lc {shlex.quote(command)}"
        quoted = quoted.replace("\\", "\\\\").replace('"', '\\"')
        script = f'tell application "iTerm2" to create window with default profile command "{quoted}"'
        self._run_script(script, OSASCRIPT_TIMEOUT.total_seconds())
        return None

    def window_open(self) -> bool | None:
        """An iTerm2 window exists; None means the probe could not answer, not "no window".

        The first probe waits as long as any `osascript` call, because macOS shows its System Events grant
        then; a later probe uses the short bound, since a User dialog is not a 2 s event.
        """
        if not self._app.exists():
            return False
        try:
            completed = self._run_script(WINDOW_PROBE_SCRIPT, self._probe_wait)
        except FactoryError:
            return None
        finally:
            self._probe_wait = ITERM_PROBE_TIMEOUT.total_seconds()
        answer = completed.stdout.strip().lower()
        if answer == "true":
            return True
        return False if answer == "false" else None

    def _run_script(self, script: str, timeout: float) -> subprocess.CompletedProcess[str]:
        """Run `osascript` on a file (D11) and delete the file even when the call fails.

        A refusal, a timeout and a missing tool become short causes on a `CF613`; the script's text never
        reaches the message, so a `-2740` from the old `-e` path cannot surface as AppleScript.
        """
        path = self._write_script(script)
        try:
            completed = self._run(
                ["osascript", str(path)],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise FactoryError(
                ErrorCode.VIEW_FAILED,
                f"osascript did not answer within {int(timeout)} s",
            ) from None
        except OSError:
            raise FactoryError(ErrorCode.VIEW_FAILED, DID_NOT_RUN) from None
        finally:
            path.unlink(missing_ok=True)
        if completed.returncode != 0:
            raise FactoryError(ErrorCode.VIEW_FAILED, REFUSED)
        return completed

    def _write_script(self, script: str) -> Path:
        """The tell block as a private file; `mkstemp` names it and keeps its mode at 0600."""
        try:
            self._script_folder.mkdir(parents=True, exist_ok=True)
            handle, name = tempfile.mkstemp(prefix="view-", suffix=".applescript", dir=self._script_folder)
        except OSError:
            raise FactoryError(
                ErrorCode.VIEW_FAILED, f"the view script could not be written in {self._script_folder}"
            ) from None
        path = Path(name)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                file.write(script)
        except OSError:
            path.unlink(missing_ok=True)
            raise FactoryError(
                ErrorCode.VIEW_FAILED, f"the view script could not be written in {self._script_folder}"
            ) from None
        return path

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
