from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class ShutdownPhase(StrEnum):
    """Where one session is in the stop sequence (AD-1)."""

    NOTICE = "notice"
    TERM = "term"
    DONE = "done"


@dataclass(frozen=True)
class SessionShutdown:
    """One session's step in a stop: the notice, its final save, and the signal it waits for."""

    agent_id: str
    phase: ShutdownPhase
    noticed_at: datetime
    final_save_at: datetime | None = None
    term_at: datetime | None = None

    @property
    def final_save(self) -> bool:
        """True when the Agent called `celestia final-save` before its timeout."""
        return self.final_save_at is not None


@dataclass(frozen=True)
class Shutdown:
    """`registry/stop.json`: the stop in progress, so a tick and a restarted runner continue it.

    AD-1 gives no vessel for this progress and `control.json` has a closed design schema, so it lives
    beside `registry/sessions.json`. A missing file means no stop was ever asked for.
    """

    stopping: bool
    started_at: datetime
    sessions: tuple[SessionShutdown, ...] = ()
    finished_at: datetime | None = None

    @classmethod
    def from_document(cls, document: Any) -> Shutdown | None:
        """The recorded stop; None when the document or its `started_at` does not read."""
        if not isinstance(document, Mapping) or not isinstance(document.get("started_at"), str):
            return None
        started_at = _moment(document["started_at"])
        if started_at is None:
            return None
        sessions = document.get("sessions")
        return cls(
            stopping=document.get("stopping") is True,
            started_at=started_at,
            sessions=tuple(
                session for entry in sessions if isinstance(entry, Mapping) and (session := _session(entry))
            )
            if isinstance(sessions, list)
            else (),
            finished_at=_moment(document.get("finished_at")),
        )

    def to_document(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "stopping": self.stopping,
            "started_at": _date(self.started_at),
            "sessions": [
                {
                    "agent_id": session.agent_id,
                    "phase": str(session.phase),
                    "noticed_at": _date(session.noticed_at),
                    **(
                        {"final_save_at": _date(session.final_save_at)}
                        if session.final_save_at is not None
                        else {}
                    ),
                    **({"term_at": _date(session.term_at)} if session.term_at is not None else {}),
                }
                for session in self.sessions
            ],
        }
        if self.finished_at is not None:
            document["finished_at"] = _date(self.finished_at)
        return document

    def with_session(self, session: SessionShutdown) -> Shutdown:
        """This stop with one Agent's step replaced in place, or added when it was not listed yet."""
        steps = list(self.sessions)
        for index, entry in enumerate(steps):
            if entry.agent_id == session.agent_id:
                steps[index] = session
                return replace(self, sessions=tuple(steps))
        return replace(self, sessions=(*steps, session))

    def session(self, agent_id: str) -> SessionShutdown | None:
        return next((entry for entry in self.sessions if entry.agent_id == agent_id), None)


def _session(entry: Mapping) -> SessionShutdown | None:
    agent_id = entry.get("agent_id")
    noticed_at = _moment(entry.get("noticed_at"))
    try:
        phase = ShutdownPhase(entry.get("phase"))
    except ValueError:
        return None
    if not isinstance(agent_id, str) or not agent_id or noticed_at is None:
        return None
    return SessionShutdown(
        agent_id=agent_id,
        phase=phase,
        noticed_at=noticed_at,
        final_save_at=_moment(entry.get("final_save_at")),
        term_at=_moment(entry.get("term_at")),
    )


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
