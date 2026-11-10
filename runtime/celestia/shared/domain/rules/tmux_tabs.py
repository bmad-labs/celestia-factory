"""The two tabs of the Factory view (D26): the five shared Agents, and the Agents of every Lab.

iTerm2 shows one tmux window as one tab and its panes as splits, so a tab is a window and an Agent is a
pane. Keeping the count at two keeps the view readable however many Labs a Story opens.
"""

from celestia.shared.domain.enums.role import SHARED_ROLES, Role

FACTORY_TAB = "Factory"
LABS_TAB = "Labs"


def tab_of(role: Role) -> str:
    """The tab an Agent's pane belongs in: the shared court, or the Labs."""
    return FACTORY_TAB if role in SHARED_ROLES else LABS_TAB
