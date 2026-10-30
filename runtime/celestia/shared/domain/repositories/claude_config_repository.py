from collections.abc import Sequence
from pathlib import Path
from typing import Protocol


class ClaudeConfigRepository(Protocol):
    """The Factory's own Claude Code config folder, `~/.celestia/<repo>/claude/` (AD-1, AD-17)."""

    def trust(self, folders: Sequence[Path]) -> None:
        """Mark every folder as trusted in one write, so no trust dialog stops an unattended start.

        Raises `FactoryError` `CF999` when the config file cannot be read as a JSON object.
        """
        ...

    def link_user_skills(self) -> None:
        """Link the User's `~/.claude/skills/` as `skills/` when no link is there yet."""
        ...

    def has_transcript(self, folder: Path, session_id: str) -> bool:
        """True when the session that ran in `folder` left a transcript that `--resume` can load."""
        ...
