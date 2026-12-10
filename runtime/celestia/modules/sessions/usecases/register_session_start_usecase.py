import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.sessions.models.presenters.session_start_presenter import SessionStartPresenter
from celestia.modules.sessions.models.requests.register_session_start_request import (
    RESET_SOURCES,
    SOURCE_CLEAR,
    SOURCE_COMPACT,
    SOURCE_RESUME,
    RegisterSessionStartRequest,
)
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.repositories.compaction_state_repository import CompactionStateRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules import compaction
from celestia.shared.domain.rules.record_files import agent_dir, record_source
from celestia.shared.domain.rules.session_marker import marker_allows
from celestia.shared.domain.rules.transcript_path import transcript_path
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

HANDOVER = "handover"

logger = logging.getLogger(__name__)


class RegisterSessionStartUseCase:
    """`hook.session-start`: check the launch marker and the session the socket bound, save the socket.

    The hook's own pid is the socket peer, so the transport already found the registered `claude`
    ancestor; the report must name that session and carry that session's marker (AD-2, AD-12). A
    `/clear` starts a new session id in the same process, so that one report rebinds the caller's entry.
    A `compact` report moves the session to its restore step, which the tick then sends (D23).
    """

    def __init__(
        self,
        registry: RegistryRepository,
        records: RecordRepository,
        states: CompactionStateRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        home: FactoryHome | None = None,
    ) -> None:
        self._registry = registry
        self._records = records
        self._states = states
        self._now = now
        self._home = home

    def execute(self, request: RegisterSessionStartRequest) -> SessionStartPresenter:
        entry = self._entry(request.session_id)
        if request.caller_session_id == request.session_id:
            if not marker_allows(request.marker, entry):
                raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
            self._save(
                entry,
                request.messaging_socket,
                request.messaging_token,
                reset_turn=request.source in RESET_SOURCES,
                keep_outcome=request.source == SOURCE_RESUME,
            )
            self._restore_step(request, entry)
            return SessionStartPresenter.allow()
        bound = self._entry(request.caller_session_id) if request.caller_session_id else None
        if request.source == SOURCE_CLEAR and bound is not None and marker_allows(request.marker, bound):
            # A `/clear` starts a new turn; a `compact` stays in the turn it left, so only this report resets.
            self._registry.save(
                replace(
                    bound,
                    session_id=request.session_id,
                    messaging_socket=request.messaging_socket or bound.messaging_socket,
                    messaging_token=request.messaging_token or bound.messaging_token,
                    last_stop_at=self._now(),
                    last_outcome_at=None,
                    turn_blocks=0,
                )
            )
            self._record_clear(bound, request)
            return SessionStartPresenter.allow()
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)

    def _record_clear(self, bound: Session, request: RegisterSessionStartRequest) -> None:
        """Write the clear's `session.started` for the new id, so the plan window opens at the clear.

        The registry rebind alone leaves the sessions log on the old id; a push from the cleared turn then
        falls outside the new window. A best-effort record: the clear already happened, so a fault is logged.
        """
        if bound.profile is None:
            logger.warning(
                "%s: a clear reports no profile; no session.started for %s",
                bound.agent_id,
                request.session_id,
            )
            return
        config = self._home.claude_config if self._home is not None else Path.home() / ".claude"
        fields = {
            "agent_id": bound.agent_id,
            "session_id": request.session_id,
            "resumed": False,
            "display_name": bound.display_name,
            "cwd": request.cwd,
            "model": bound.profile.model,
            "effort": bound.profile.effort,
            "autocompact_window": bound.profile.autocompact_window,
            "runtime_sha": bound.runtime_sha,
            "transcript": str(transcript_path(config, Path(request.cwd), request.session_id)),
        }
        if bound.story_id is not None:
            fields["story_id"] = bound.story_id
        record = Record.create(
            "runner",
            "session.started",
            f"runner:session:{request.session_id}:clear",
            fields,
            self._now(),
        )
        try:
            self._records.append(f"{agent_dir(bound.agent_id)}/sessions.jsonl", record)
        except Exception as error:  # noqa: BLE001 -- the clear happened; its record is best effort
            logger.warning("%s: the clear's session.started was not written: %r", bound.agent_id, error)

    def _entry(self, session_id: str | None) -> Session | None:
        return next(
            (session for session in self._registry.sessions() if session.session_id == session_id),
            None,
        )

    def _save(
        self,
        entry: Session | None,
        messaging_socket: str | None,
        messaging_token: str | None,
        reset_turn: bool = False,
        keep_outcome: bool = False,
    ) -> None:
        if entry is None:
            return
        changes: dict[str, object] = {}
        if messaging_socket is not None and (
            entry.messaging_socket != messaging_socket or entry.messaging_token != messaging_token
        ):
            changes = {"messaging_socket": messaging_socket, "messaging_token": messaging_token}
        if reset_turn and (entry.turn_blocks or entry.last_stop_at or entry.last_outcome_at):
            changes |= {"last_stop_at": self._now(), "turn_blocks": 0}
            if not keep_outcome:
                changes["last_outcome_at"] = None
        if changes:
            self._registry.save(replace(entry, **changes))

    def _restore_step(self, request: RegisterSessionStartRequest, entry: Session | None) -> None:
        """Step 4: a compaction happened, planned or not, so the session must restore its state.

        The latest checkpoint of this session is named when there is one; a compaction without a
        checkpoint still restores, from the Diary and the Handover Note (D23).
        """
        if request.source != SOURCE_COMPACT:
            return
        now = self._now()
        state = self._states.read(request.session_id) or CompactionState(
            session_id=request.session_id,
            phase=CompactionPhase.NORMAL,
            checkpoint_due=False,
            written_at=now,
        )
        checkpoint = self._latest_checkpoint(entry)
        self._states.save(
            replace(
                state,
                phase=CompactionPhase.RESTORE_SENT,
                checkpoint_due=False,
                last_checkpoint_id=checkpoint.id if checkpoint is not None else state.last_checkpoint_id,
                written_at=now,
            )
        )

    def _latest_checkpoint(self, entry: Session | None) -> Record | None:
        if entry is None:
            return None
        path = record_source(HANDOVER, agent_id=entry.agent_id)
        if path is None:
            return None
        return compaction.latest_checkpoint(self._records.records(path), entry.started_at)
