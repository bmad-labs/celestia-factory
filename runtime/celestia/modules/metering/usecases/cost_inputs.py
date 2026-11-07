"""The reads the two cost writers share: which sessions worked on a Story, and the Role of each.

A session is known by its `session.started` records, never by the live registry: a session that ended
still worked on its Story, and its Profile is the one the summary reports. A Story's sessions are its
Lab's Dev Agent and App Validator, plus the Review Lead, which reviews every Story from one session.
A resume writes a second record for the same session id: it is one session with one counter, so the
readers see it once, with the Profile the newest record gives.
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.domain.entities.meter import moment_of
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import LAB_AGENT, record_globs
from celestia.utils.factory_error import FactoryError

SESSIONS = "sessions"
STARTED = "session.started"
# AD-13: these Roles work for every Story at once, so their cost is overhead, not one Story's.
SHARED_OVERHEAD_ROLES = frozenset({Role.DELIVERY_MANAGER, Role.PO, Role.ARCHITECT, Role.OPERATIONS_DIRECTOR})
KILO = 1000
MILLION = 1_000_000
EARLIEST = datetime.min.replace(tzinfo=UTC)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SessionStart:
    """One `session.started` record: the session, its Role, and the Profile it launched with."""

    agent_id: str
    session_id: str
    started_at: datetime | None
    role: Role | None
    story_id: str | None
    model: str
    effort: str
    autocompact_window: int
    transcript: Path | None

    def profile(self) -> str:
        """`model / effort / window`, the shape `cost.summary` reports."""
        return f"{self.model} / {self.effort} / {_window(self.autocompact_window)}"


def session_starts(records: RecordRepository) -> tuple[SessionStart, ...]:
    """Every session the Factory started, oldest first; a log that cannot be read is skipped."""
    starts: list[SessionStart] = []
    for pattern in record_globs(SESSIONS):
        try:
            paths = records.log_paths(pattern)
        except (FactoryError, OSError) as error:
            logger.warning("the session logs under %s did not list: %r", pattern, error)
            continue
        for path in paths:
            starts.extend(_starts(records, path))
    return tuple(sorted(starts, key=lambda start: (start.started_at or EARLIEST, start.session_id)))


def newest_starts(starts: Iterable[SessionStart]) -> tuple[SessionStart, ...]:
    """One start per session id, the newest record: a resume keeps the id, and its Profile is the last."""
    newest: dict[str, SessionStart] = {}
    for start in starts:
        current = newest.get(start.session_id)
        if current is None or (start.started_at or EARLIEST) >= (current.started_at or EARLIEST):
            newest[start.session_id] = start
    return tuple(sorted(newest.values(), key=lambda start: (start.started_at or EARLIEST, start.session_id)))


def first_started(starts: Iterable[SessionStart]) -> dict[str, datetime]:
    """Each session id's first start moment: a resumed session keeps the id, so it is not a new one."""
    first: dict[str, datetime] = {}
    for start in starts:
        if start.started_at is None:
            continue
        current = first.get(start.session_id)
        if current is None or start.started_at < current:
            first[start.session_id] = start.started_at
    return first


def story_sessions(
    starts: Iterable[SessionStart], story_id: str, lab_id: str | None
) -> tuple[SessionStart, ...]:
    """The sessions that worked on one Story: its Lab's two Agents and every Review Lead session.

    A Dev Agent session names the Story it builds, so a session of the same Lab that built an earlier
    Story is left out. The App Validator's record names no Story: its Lab held this Story while it ran,
    and the reading's own step keeps an earlier Story's cost out.
    """
    selected = []
    for start in starts:
        if start.role is Role.REVIEW_LEAD:
            selected.append(start)
            continue
        if lab_id is None:
            continue
        if (
            start.agent_id == f"{lab_id}-validator"
            or start.agent_id == f"{lab_id}-dev"
            and start.story_id in (None, story_id)
        ):
            selected.append(start)
    return tuple(
        sorted(selected, key=lambda start: (start.agent_id, start.started_at or EARLIEST, start.session_id))
    )


def role_of(agent_id: str) -> Role | None:
    """The Role a fixed Agent id belongs to; None for an id this build does not know."""
    try:
        return Role(agent_id)
    except ValueError:
        pass
    match = LAB_AGENT.fullmatch(agent_id)
    if match is None:
        return None
    return Role.DEV if match.group(2) == Role.DEV.value else Role.VALIDATOR


def _starts(records: RecordRepository, path: str) -> list[SessionStart]:
    try:
        read = records.records(path)
    except (FactoryError, OSError) as error:
        logger.warning("%s did not read: %r", path, error)
        return []
    return [start for start in (_start(record) for record in read) if start is not None]


def _start(record: Record) -> SessionStart | None:
    if record.kind != STARTED:
        return None
    agent_id = record.fields.get("agent_id")
    session_id = record.fields.get("session_id")
    if not isinstance(agent_id, str) or not isinstance(session_id, str):
        return None
    transcript = record.fields.get("transcript")
    story_id = record.fields.get("story_id")
    return SessionStart(
        agent_id=agent_id,
        session_id=session_id,
        started_at=moment_of(record.time),
        role=role_of(agent_id),
        story_id=story_id if isinstance(story_id, str) else None,
        model=str(record.fields.get("model", "")),
        effort=str(record.fields.get("effort", "")),
        autocompact_window=_number(record.fields.get("autocompact_window")),
        transcript=Path(transcript) if isinstance(transcript, str) else None,
    )


def _number(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _window(tokens: int) -> str:
    if tokens >= MILLION and tokens % MILLION == 0:
        return f"{tokens // MILLION}M"
    if tokens >= KILO and tokens % KILO == 0:
        return f"{tokens // KILO}K"
    return str(tokens)
