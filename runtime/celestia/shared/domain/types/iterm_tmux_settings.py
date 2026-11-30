from dataclasses import dataclass


@dataclass(frozen=True)
class ItermTmuxSettings:
    """The two iTerm2 tmux settings the Factory view needs (D26), plus the app's own version.

    `None` means iTerm2 answered nothing for that key or for the version, so the answer is not "off" but
    "unknown"; the rule keeps the two apart.
    """

    version: str | None
    open_tmux_windows_in: int | None
    auto_hide_client_session: bool | None
