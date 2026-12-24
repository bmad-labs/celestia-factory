import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.files.repositories.factory_files import replace_file

logger = logging.getLogger(__name__)


class JsonRegistryRepository:
    """`registry/sessions.json` (06-data-modeling `registry-sessions`); no file means no session.

    Mode `0600`: entries hold launch markers (AD-2).
    """

    def __init__(self, sessions_file: Path, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._sessions_file = sessions_file
        self._now = now

    def sessions(self) -> list[Session]:
        sessions = []
        for entry in self._entries():
            try:
                sessions.append(_session(entry))
            except (KeyError, TypeError, ValueError) as error:
                logger.warning("skipped a bad entry of %s: %r (%r)", self._sessions_file, entry, error)
        return sessions

    def save(self, session: Session) -> None:
        # Other entries stay as they are on disk, even one this version cannot read.
        others = [
            entry
            for entry in self._entries()
            if not (isinstance(entry, dict) and entry.get("agent_id") == session.agent_id)
        ]
        document = {"sessions": [*others, _entry(session)], "updated_at": _date(self._now())}
        replace_file(self._sessions_file, (json.dumps(document, indent=2) + "\n").encode("utf-8"))

    def remove(self, agent_id: str) -> None:
        kept = [
            entry
            for entry in self._entries()
            if not (isinstance(entry, dict) and entry.get("agent_id") == agent_id)
        ]
        document = {"sessions": kept, "updated_at": _date(self._now())}
        replace_file(self._sessions_file, (json.dumps(document, indent=2) + "\n").encode("utf-8"))

    def _entries(self) -> list[Any]:
        try:
            document = json.loads(self._sessions_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        return document["sessions"]


def _session(entry: dict) -> Session:
    return Session(
        agent_id=str(entry["agent_id"]),
        role=Role(entry["role"]),
        session_id=str(entry["session_id"]),
        pid=_integer(entry["pid"]),
        display_name=str(entry["display_name"]),
        window_id=str(entry["window_id"]),
        marker=str(entry["marker"]),
        runtime_sha=str(entry["runtime_sha"]),
        started_at=datetime.fromisoformat(entry["started_at"]),
        status=SessionStatus(entry["status"]),
        compactions=_integer(entry["compactions"]),
        compactions_unplanned=_integer(entry["compactions_unplanned"]),
        messaging_socket=_socket(entry.get("messaging_socket")),
        messaging_token=_socket(entry.get("messaging_token")),
        profile=Profile.from_document(entry.get("profile")),
        story_id=_text_or_none(entry.get("story_id")),
        holdout_read=entry.get("holdout_read") is True,
        last_stop_at=_moment_or_none(entry.get("last_stop_at")),
        last_outcome_at=_moment_or_none(entry.get("last_outcome_at")),
        turn_blocks=_integer_or_zero(entry.get("turn_blocks")),
    )


def _entry(session: Session) -> dict[str, Any]:
    entry = {
        "agent_id": session.agent_id,
        "role": str(session.role),
        "session_id": session.session_id,
        "display_name": session.display_name,
        "pid": session.pid,
        "window_id": session.window_id,
        "marker": session.marker,
        "runtime_sha": session.runtime_sha,
        "started_at": _date(session.started_at),
        "status": str(session.status),
        "compactions": session.compactions,
        "compactions_unplanned": session.compactions_unplanned,
    }
    if session.messaging_socket is not None:
        entry["messaging_socket"] = session.messaging_socket
    if session.messaging_token is not None:
        entry["messaging_token"] = session.messaging_token
    if session.profile is not None:
        entry["profile"] = session.profile.to_document()
    if session.story_id is not None:
        entry["story_id"] = session.story_id
    if session.holdout_read:
        entry["holdout_read"] = True
    if session.last_stop_at is not None:
        entry["last_stop_at"] = _moment(session.last_stop_at)
    if session.last_outcome_at is not None:
        entry["last_outcome_at"] = _moment(session.last_outcome_at)
    if session.turn_blocks != 0:
        entry["turn_blocks"] = session.turn_blocks
    return entry


def _socket(value: Any) -> str | None:
    """The saved messaging socket; absent until the first `SessionStart` report, and after a resume."""
    return value if isinstance(value, str) and value else None


def _text_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _integer(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{value!r} is not an integer")
    return value


def _integer_or_zero(value: Any) -> int:
    """A turn-state count that a file from before Story 9.19 does not hold."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _moment_or_none(value: Any) -> datetime | None:
    """A turn-state moment that a file from before Story 9.19 does not hold."""
    if value is None:
        return None
    if not isinstance(value, str):
        logger.warning("a registry turn moment is not a string: %r", value)
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        logger.warning("a registry turn moment did not parse: %r", value)
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _moment(moment: datetime) -> str:
    """A turn moment keeps its milliseconds: a stop and an outcome can land in the same second (R1-19-7)."""
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
