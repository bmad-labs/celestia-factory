from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from celestia.shared.domain.rules.transcript_slice import Window


class TranscriptRepository(Protocol):
    """A Claude Code session transcript, cut to the windows of one Story (AD-5, AD-11).

    A transcript is `projects/<cwd slug>/<session id>.jsonl` in the Factory config folder; Claude Code
    deletes it after 30 days (`cleanupPeriodDays`), so `find` answers `None` for a session whose
    transcript is gone while its `sessions.jsonl` line stays.
    """

    def find(self, session_id: str) -> Path | None:
        """The transcript file of one session, or None when no kept transcript carries that id."""
        ...

    def last_written(self, session_id: str) -> datetime | None:
        """When the session or one of its helpers last wrote; None when no kept transcript carries that id."""
        ...

    def slice(self, session_id: str, windows: Sequence[Window]) -> tuple[dict[str, Any], ...]:
        """The kept entries of one session, then the subagent files a kept tool call started.

        A subagent file is marked by one `{"type": "subagent", ...}` line before its own entries, so a
        reader can tell the helper's turns from the parent's. An empty answer means every entry sits
        outside the windows.
        """
        ...
