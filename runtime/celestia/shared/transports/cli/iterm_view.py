import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from celestia.shared.config.load_config import FACTORY_FILE
from celestia.shared.domain.apis.iterm_api import ItermApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import ITERM_VIEW_POLL_INTERVAL, ITERM_VIEW_SESSION_WAIT
from celestia.shared.domain.enums.tmux_tabs_state import TmuxTabsState
from celestia.shared.domain.rules.tmux_tabs import LABS_TAB, tmux_tabs_state
from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# `-d` detaches an older view, so the Factory never has two attached views.
ATTACH_COMMAND = "tmux -L celestia -CC attach -d -t factory"
OPENED = "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
ALREADY_ATTACHED = "The Factory view is already open in iTerm2, so nothing new was opened."

# What to change when iTerm2 will not show the two windows as two tabs; the sentence before it says whether
# the view opened or was already there. The tail makes iTerm2 apply the pair to a new attachment, and it
# never repeats `ATTACH_COMMAND`: after a successful open that command would detach the view just opened.
TABS_NOT_SET = (
    "iTerm2 will not show Factory and Labs as two tabs yet. "
    "Set iTerm2 → Settings → General → tmux: 'Open tmux windows as tabs in the attaching window', "
    "and turn on 'Automatically bury the tmux client session after connecting'. "
    "On 3.6.10 the first row is 'When attaching, restore windows as: Tabs in the attaching window'. "
    "Quit iTerm2 and open it again, then run: celestia open."
)

TABS_UNSUPPORTED = (
    "This iTerm2 is {version}, older than 3.6, the oldest version whose tmux tab rows the Factory knows. "
    "Update iTerm2 to 3.6 or later, or move the Factory and Labs windows into one window by hand. "
    "Quit iTerm2 and open it again, then run: celestia open."
)
# D26: the Labs tab is there before the first Story, so the view always has both groups.
LABS_PLACEHOLDER = "No Lab runs yet. The Delivery Manager opens one for each Story."


@dataclass(frozen=True)
class ViewAnswer:
    """The sentence for the User's summary, and whether the view itself failed (`CF613`).

    `celestia open` renders `CF613` when `failed`; `celestia start` keeps its own answer, because the
    Factory did start, and only adds the sentence with the code. A missing app, a missing session and a
    settings pair that is off are advice beside a view the User can still attach by hand, so `failed` is
    false for them. A script iTerm2 refused, a timeout, or a tmux fault that hides the view fails the open.
    """

    sentence: str
    failed: bool = False


def open_view(
    tmux: TmuxApi,
    iterm: ItermApi,
    wait: timedelta = ITERM_VIEW_SESSION_WAIT,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> ViewAnswer:
    """Open the iTerm2 view of tmux session `factory` (D26); the answer for the User's summary.

    The iTerm2 window decides together with the tmux client, not the client alone: a client can survive
    the closed app, and a window can be the User's own shell. "Already attached" is true only when both
    hold. A view that cannot open never fails the command by itself: the sentence gives the attach command
    and the reason, and only a refused script sets `failed` (`CF613`).
    The iTerm2 tmux settings are read on every path, never written, and the sentence adds what to change
    when they are off or when the app is too old to hold the rows.
    """
    missing = _session_missing(tmux, wait, monotonic, sleep)
    if missing is not None:
        return ViewAnswer(f"Open the Factory view with: {ATTACH_COMMAND} ({missing}).")
    settings = _tmux_tabs_settings(iterm)
    state = tmux_tabs_state(settings)
    # Both remaining paths reach iTerm2, so both relabel: a session from before an upgrade is fixed too.
    _name_tabs(tmux)
    try:
        window = iterm.window_open()
        # Both facts must hold: a window may be the User's own shell, and a client may have outlived the
        # app. A probe that cannot answer is None: the view opens rather than answer a wrong "already open".
        if window is True and tmux.view_attached():
            return ViewAnswer(_after(ALREADY_ATTACHED, state, settings))
    except FactoryError as error:
        return _failed_view(error.message)
    except OSError:
        return _failed_view("the view check did not answer")
    # Only the path that opens a window writes the placeholder: an attached view is left untouched.
    try:
        tmux.open_placeholder(LABS_TAB, LABS_PLACEHOLDER)
    except FactoryError as error:
        return _failed_view(error.message)
    except OSError:
        return _failed_view("the view check did not answer")
    try:
        reason = iterm.open_window(ATTACH_COMMAND)
    except FactoryError as error:
        if error.error_code is not ErrorCode.VIEW_FAILED:
            raise
        return _failed_view(error.message)
    if reason is not None:
        return ViewAnswer(f"Open the Factory view with: {ATTACH_COMMAND} ({reason}).")
    # The client attaches in the new window a moment after osascript returns; wait for it, so a second
    # open in that gap does not add a window and detach the one just opened.
    _wait_for_attached(tmux, wait, monotonic, sleep)
    if state is TmuxTabsState.READY:
        return ViewAnswer(OPENED)
    if state is TmuxTabsState.NOT_SET:
        return ViewAnswer(_after("Opened the Factory view in iTerm2, but", state, settings))
    return ViewAnswer(_after("Opened the Factory view in iTerm2.", state, settings))


def _failed_view(cause: str) -> ViewAnswer:
    """One sentence with the manual command; the cause is short and never holds a script."""
    return ViewAnswer(f"Open the Factory view with: {ATTACH_COMMAND} ({cause}).", failed=True)


def _after(sentence: str, state: TmuxTabsState, settings: ItermTmuxSettings) -> str:
    """`sentence`, then the advice for a pair that is off or an app that is too old; nothing when ready."""
    if state is TmuxTabsState.NOT_SET:
        return f"{sentence} {TABS_NOT_SET}"
    if state is TmuxTabsState.NO_SETTING:
        return f"{sentence} {TABS_UNSUPPORTED.format(version=settings.version)}"
    return sentence


def _name_tabs(tmux: TmuxApi) -> None:
    """Label each tab from its window name; a refused tmux option must never cost the User the view."""
    try:
        tmux.name_tabs_after_windows()
    except OSError, FactoryError:
        pass


def _tmux_tabs_settings(iterm: ItermApi) -> ItermTmuxSettings:
    """The iTerm2 settings read; a failed read is "unknown", which is advice, never a view that fails.

    Only the faults an `ItermApi` can raise at this boundary are caught: `OSError` and `FactoryError`. A
    programming error must surface in the tests, and a timeout never reaches here — the implementation
    catches its own.
    """
    try:
        return iterm.tmux_settings()
    except OSError, FactoryError:
        return ItermTmuxSettings(version=None, open_tmux_windows_in=None, auto_hide_client_session=None)


def open_iterm_on_start(config_directory: Path) -> bool:
    """`open_iterm_on_start` of `factory.toml`; true when unset or unreadable.

    The runner validated the file before it answered the start, so the CLI reads only this key and
    needs no schema library.
    """
    try:
        with (config_directory / FACTORY_FILE).open("rb") as file:
            return tomllib.load(file).get("open_iterm_on_start", True) is not False
    except OSError, ValueError:
        return True


def _session_missing(
    tmux: TmuxApi, wait: timedelta, monotonic: Callable[[], float], sleep: Callable[[float], None]
) -> str | None:
    deadline = monotonic() + wait.total_seconds()
    while not tmux.has_session():
        if monotonic() >= deadline:
            return "the tmux session factory is not running"
        sleep(ITERM_VIEW_POLL_INTERVAL.total_seconds())
    return None


def _wait_for_attached(
    tmux: TmuxApi, wait: timedelta, monotonic: Callable[[], float], sleep: Callable[[float], None]
) -> None:
    """Wait until the new window's control client attaches, so a second open sees it (D12).

    osascript returns when iTerm2 made the window, before `sh -lc tmux -CC attach` has run. The bound is
    the session wait; a client that never attaches leaves the view open, so the wait is advice, never a
    failed open, and a tmux that cannot answer ends it.
    """
    deadline = monotonic() + wait.total_seconds()
    while True:
        try:
            if tmux.view_attached():
                return
        except OSError, FactoryError:
            return
        if monotonic() >= deadline:
            return
        sleep(min(ITERM_VIEW_POLL_INTERVAL.total_seconds(), max(0.0, deadline - monotonic())))
