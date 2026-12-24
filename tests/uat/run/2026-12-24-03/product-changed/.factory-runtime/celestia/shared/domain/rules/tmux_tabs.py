"""The two tabs of the Factory view (D26): the five shared Agents, and the Agents of every Lab.

iTerm2 shows one tmux window as one tab and its panes as splits, so a tab is a window and an Agent is a
pane. Keeping the count at two keeps the view readable however many Labs a Story opens.
"""

from celestia.shared.domain.enums.role import SHARED_ROLES, Role
from celestia.shared.domain.enums.tmux_tabs_state import TmuxTabsState
from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings

FACTORY_TAB = "Factory"
LABS_TAB = "Labs"
# The oldest iTerm2 whose two tmux tab rows this repo documents (3.6.10 and 3.7.x, `designs/README.md` D26).
# No evidence exists for the pair below 3.6, so an older app gets the manual step, not a row name.
TMUX_TABS_SINCE = (3, 6)


def tab_of(role: Role) -> str:
    """The tab an Agent's pane belongs in: the shared court, or the Labs."""
    return FACTORY_TAB if role in SHARED_ROLES else LABS_TAB


def tmux_tabs_state(settings: ItermTmuxSettings) -> TmuxTabsState:
    """Whether iTerm2 will show the two windows as two tabs of one window (D26).

    `READY` needs `OpenTmuxWindowsIn = 2` ("tabs in the attaching window") and the auto-hide on. Anything
    else is `NOT_SET` when the app is new enough to have the rows, and `NO_SETTING` when it is older. A
    version that cannot be read counts as new enough, so a modern iTerm2 is never told to update.
    """
    if settings.open_tmux_windows_in == 2 and settings.auto_hide_client_session is True:
        return TmuxTabsState.READY
    version = _version_pair(settings.version)
    if version is not None and version < TMUX_TABS_SINCE:
        return TmuxTabsState.NO_SETTING
    return TmuxTabsState.NOT_SET


def _version_pair(version: str | None) -> tuple[int, int] | None:
    """`3.6.10` → `(3, 6)`; None when no version was read or it starts with no two numbers."""
    if version is None:
        return None
    parts = version.split(".")
    if len(parts) < 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None
