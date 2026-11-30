import time
import tomllib
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

from celestia.shared.config.load_config import FACTORY_FILE
from celestia.shared.domain.apis.iterm_api import ItermApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import ITERM_VIEW_POLL_INTERVAL, ITERM_VIEW_SESSION_WAIT
from celestia.shared.domain.enums.tmux_tabs_state import TmuxTabsState
from celestia.shared.domain.rules.tmux_tabs import LABS_TAB, tmux_tabs_state

# `-d` detaches an older view, so the Factory never has two attached views.
ATTACH_COMMAND = "tmux -L celestia -CC attach -d -t factory"
OPENED = "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
ALREADY_ATTACHED = "The Factory view is already open in iTerm2, so nothing new was opened."

TABS_NOT_SET = (
    "Opened the Factory view in iTerm2, but iTerm2 will not show Factory and Labs as two tabs yet. "
    "Set iTerm2 → Settings → General → tmux: 'Open tmux windows as tabs in the attaching window', "
    "and turn on 'Automatically bury the tmux client session after connecting'. "
    "On 3.6.10 the first row is 'When attaching, restore windows as: Tabs in the attaching window'. "
    f"Then run: {ATTACH_COMMAND}."
)

TABS_UNSUPPORTED = (
    "Opened the Factory view in iTerm2. This iTerm2 is {version}, older than 3.6, the oldest version "
    "whose tmux tab rows the Factory knows. Update iTerm2 to 3.7 or later, or move the Factory and Labs "
    f"windows into one window by hand. Then run: {ATTACH_COMMAND}."
)
# D26: the Labs tab is there before the first Story, so the view always has both groups.
LABS_PLACEHOLDER = "No Lab runs yet. The Delivery Manager opens one for each Story."


def open_view(
    tmux: TmuxApi,
    iterm: ItermApi,
    wait: timedelta = ITERM_VIEW_SESSION_WAIT,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """Open the iTerm2 view of tmux session `factory` (D26); the sentence for the User's summary.

    A view that cannot open never fails the command: the sentence gives the attach command and the reason.
    A view already attached is left alone, so `celestia open` never leaves a second, dead window behind.
    The iTerm2 tmux settings are read, never written, and the sentence says what to change when they are
    off, or when the app is too old to hold the rows.
    """
    missing = _session_missing(tmux, wait, monotonic, sleep)
    if missing is not None:
        return f"Open the Factory view with: {ATTACH_COMMAND} ({missing})."
    if tmux.view_attached():
        return ALREADY_ATTACHED
    tmux.open_placeholder(LABS_TAB, LABS_PLACEHOLDER)
    settings = iterm.tmux_settings()
    reason = iterm.open_window(ATTACH_COMMAND)
    if reason is not None:
        return f"Open the Factory view with: {ATTACH_COMMAND} ({reason})."
    state = tmux_tabs_state(settings)
    if state is TmuxTabsState.NO_SETTING:
        return TABS_UNSUPPORTED.format(version=settings.version)
    if state is TmuxTabsState.NOT_SET:
        return TABS_NOT_SET
    return OPENED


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
