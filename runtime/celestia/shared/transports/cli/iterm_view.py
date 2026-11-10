import time
import tomllib
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

from celestia.shared.config.load_config import FACTORY_FILE
from celestia.shared.domain.apis.iterm_api import ItermApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import ITERM_VIEW_POLL_INTERVAL, ITERM_VIEW_SESSION_WAIT
from celestia.shared.domain.rules.tmux_tabs import LABS_TAB

# `-d` detaches an older view, so the Factory never has two attached views.
ATTACH_COMMAND = "tmux -L celestia -CC attach -d -t factory"
OPENED = "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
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
    """
    missing = _session_missing(tmux, wait, monotonic, sleep)
    if missing is not None:
        return f"Open the Factory view with: {ATTACH_COMMAND} ({missing})."
    if tmux.view_attached():
        return OPENED
    tmux.open_placeholder(LABS_TAB, LABS_PLACEHOLDER)
    reason = iterm.open_window(ATTACH_COMMAND)
    if reason is None:
        return OPENED
    return f"Open the Factory view with: {ATTACH_COMMAND} ({reason})."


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
