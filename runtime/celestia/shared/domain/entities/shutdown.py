import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, cast

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.session_verdict import END_REASONS, EndReason

logger = logging.getLogger(__name__)


class ShutdownPhase(StrEnum):
    """Where one session is in the stop sequence (AD-1)."""

    NOTICE = "notice"
    TERM = "term"
    DONE = "done"


class ShutdownMode(StrEnum):
    """`stop` is the factory stop the User asked for; `restart` is per-session restarts at safe points;
    `session` ends one session, for a Lab destroy, and stops nothing else."""

    STOP = "stop"
    RESTART = "restart"
    SESSION = "session"


@dataclass(frozen=True)
class Relaunch:
    """What the launch of a restarted session needs, kept while its registry entry is gone (AD-1)."""

    role: Role
    session_id: str
    # The entry's holdout flag: a transcript that read the hidden checks starts fresh for every Role but
    # the App Validator (AD-10).
    holdout_read: bool = False
    # FR-35: an Epic restart keeps no transcript, so the next session starts with no stale context.
    fresh: bool = False


@dataclass(frozen=True)
class SessionShutdown:
    """One session's step in a stop: the notice, its final save, and the signal it waits for."""

    agent_id: str
    phase: ShutdownPhase
    noticed_at: datetime
    final_save_at: datetime | None = None
    term_at: datetime | None = None
    # `session.ended` writes it: `stop`, or the restart reason (AD-1).
    end_reason: EndReason = "stop"
    # Set by a restart: the session starts again on the deployed runtime once this step is done.
    relaunch: Relaunch | None = None

    @property
    def final_save(self) -> bool:
        """True when the Agent called `celestia final-save` before its timeout."""
        return self.final_save_at is not None


@dataclass(frozen=True)
class Shutdown:
    """`registry/stop.json`: the stop in progress, so a tick and a restarted runner continue it.

    AD-1 gives no vessel for this progress and `control.json` has a closed design schema, so it lives
    beside `registry/sessions.json`. A missing file means no stop was ever asked for. The same one
    shutdown order runs a per-session restart: `mode` says which, and a `restart` record is deleted once
    its last step relaunched, so `control.status` never reports the Factory as stopped for one. A
    `session` record ends one session and is deleted the same way once its step is done.
    """

    stopping: bool
    started_at: datetime
    sessions: tuple[SessionShutdown, ...] = ()
    finished_at: datetime | None = None
    mode: ShutdownMode = ShutdownMode.STOP

    @classmethod
    def from_document(cls, document: Any) -> Shutdown | None:
        """The recorded stop; None when the document, its `started_at` or its `mode` does not read.

        A record whose mode is missing or unknown is ignored: guessing `stop` would let one Lab destroy
        end every Agent's session.
        """
        if not isinstance(document, Mapping) or not isinstance(document.get("started_at"), str):
            return None
        started_at = _moment(document["started_at"])
        if started_at is None:
            return None
        mode = _mode(document)
        if mode is None:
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
            mode=mode,
        )

    def to_document(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "stopping": self.stopping,
            "mode": str(self.mode),
            "started_at": _date(self.started_at),
            "sessions": [
                {
                    "agent_id": session.agent_id,
                    "phase": str(session.phase),
                    "noticed_at": _date(session.noticed_at),
                    "end_reason": session.end_reason,
                    **(
                        {"final_save_at": _date(session.final_save_at)}
                        if session.final_save_at is not None
                        else {}
                    ),
                    **({"term_at": _date(session.term_at)} if session.term_at is not None else {}),
                    **(
                        {
                            "relaunch": {
                                "role": str(session.relaunch.role),
                                "session_id": session.relaunch.session_id,
                                **({"holdout_read": True} if session.relaunch.holdout_read else {}),
                                **({"fresh": True} if session.relaunch.fresh else {}),
                            }
                        }
                        if session.relaunch is not None
                        else {}
                    ),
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

    def without_session(self, agent_id: str) -> Shutdown:
        """This record without one Agent's step: a restart drops it once the session runs again."""
        return replace(self, sessions=tuple(step for step in self.sessions if step.agent_id != agent_id))

    def session(self, agent_id: str) -> SessionShutdown | None:
        return next((entry for entry in self.sessions if entry.agent_id == agent_id), None)

    @property
    def saving(self) -> tuple[str, ...]:
        """The Agents whose final save the stop still waits for: no save written, and not ended."""
        return tuple(
            step.agent_id
            for step in self.sessions
            if step.phase is not ShutdownPhase.DONE and step.final_save_at is None
        )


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
        end_reason=_end_reason(entry.get("end_reason")),
        relaunch=_relaunch(entry.get("relaunch")),
    )


def _end_reason(value: Any) -> EndReason:
    return cast(EndReason, value) if value in END_REASONS else "stop"


def _relaunch(value: Any) -> Relaunch | None:
    if not isinstance(value, Mapping):
        return None
    role = value.get("role")
    session_id = value.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        return None
    try:
        return Relaunch(
            Role(role),
            session_id,
            value.get("holdout_read") is True,
            value.get("fresh") is True,
        )
    except ValueError:
        return None


def _mode(document: Mapping) -> ShutdownMode | None:
    """The record's mode; a record written before modes existed is the factory stop it always was.

    An explicit value that does not read leaves the record ignored: guessing `stop` would let one Lab
    destroy end every Agent's session.
    """
    if "mode" not in document:
        return ShutdownMode.STOP if "sessions" in document else None
    try:
        return ShutdownMode(document["mode"])
    except ValueError:
        logger.warning("registry/stop.json: mode %r does not read; the record is ignored", document["mode"])
        return None


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
