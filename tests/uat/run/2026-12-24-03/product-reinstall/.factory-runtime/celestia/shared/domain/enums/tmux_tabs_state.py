from enum import StrEnum


class TmuxTabsState(StrEnum):
    """What iTerm2 will do with the session's two windows, read from its own tmux settings (D26)."""

    READY = "ready"
    NOT_SET = "not-set"
    NO_SETTING = "no-setting"
