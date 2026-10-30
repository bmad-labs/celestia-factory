import json
import logging
from pathlib import Path

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role

logger = logging.getLogger(__name__)


class JsonRegistryRepository:
    """Reads `registry/sessions.json` (06-data-modeling `registry-sessions`); no file means no session."""

    def __init__(self, sessions_file: Path) -> None:
        self._sessions_file = sessions_file

    def sessions(self) -> list[Session]:
        try:
            document = json.loads(self._sessions_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        sessions = []
        for entry in document["sessions"]:
            try:
                sessions.append(_session(entry))
            except (KeyError, TypeError, ValueError) as error:
                logger.warning("skipped a bad entry of %s: %r (%r)", self._sessions_file, entry, error)
        return sessions


def _session(entry: dict) -> Session:
    pid = entry["pid"]
    if not isinstance(pid, int) or isinstance(pid, bool):
        raise TypeError("pid must be an integer")
    return Session(str(entry["agent_id"]), Role(entry["role"]), str(entry["session_id"]), pid)
