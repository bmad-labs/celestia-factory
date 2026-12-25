"""FR-34, FR-17, AD-26: the Stop contract, checked once per turn end.

The runner counts its own blocks, because Claude Code's cap of 8 restarts at every tool call (RD-15). The
guarding module never reads a record; the hook only calls this use case through the socket. The allow path
reads no log: only a question reads the Escalation log, and only a block builds the obligation rows.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.sessions.models.requests.check_turn_outcome_request import (
    CheckTurnOutcomeRequest,
)
from celestia.modules.sessions.models.responses.turn_check_response import TurnCheckResponse
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.obligation import Obligation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.obligations import open_obligations
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.turn_outcome import (
    NO_OUTCOME_HEADLINE,
    QUESTION_HEADLINE,
    escalation_opened_since,
    no_outcome_reason,
    question_reason,
    unsettled_reason,
)
from celestia.shared.domain.rules.user_question import asks_the_user
from celestia.shared.files.repositories.obligation_logs import read_obligation_logs
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The runner's own cap: a turn that reached it is let go and its open rows turn overdue (RD-15).
TURN_BLOCK_LIMIT = 8
ESCALATIONS = "escalations"
TURN_ENDED = "turn.ended"
TURNS = "turns"
RUNNER = "runner"

logger = logging.getLogger(__name__)


class CheckTurnOutcomeUseCase:
    """`hook.turn-check`: answer `block` with a reason, or nothing, and keep the session's turn state.

    A turn with an outcome (a marked write, a `SendMessage`, or `celestia turn done`) and no question to the
    User allows the stop. A turn with no outcome is blocked with the open rows it owns, its Role's outcome
    commands and `celestia turn done`. A question is blocked unless the session opened an Escalation in the
    turn. The eighth block lets the stop go and writes `turn.ended` `next: unsettled`.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._registry = registry
        self._config = config
        self._now = now

    def execute(self, request: CheckTurnOutcomeRequest) -> TurnCheckResponse:
        sessions = tuple(self._registry.sessions())
        entry = self._entry(request, sessions)
        if request.background_tasks > 0:
            return TurnCheckResponse.allow()
        since = entry.last_stop_at or entry.started_at
        has_outcome = entry.last_outcome_at is not None and entry.last_outcome_at > since
        question = asks_the_user(request.last_assistant_message)
        rows: tuple[Obligation, ...] | None = None
        if has_outcome and not question:
            self._allow(entry)
            return TurnCheckResponse.allow()
        if has_outcome:
            if self._escalated(entry, since):
                self._allow(entry)
                return TurnCheckResponse.allow()
            headline, reason = QUESTION_HEADLINE, question_reason(entry.role)
        else:
            rows = self._rows(entry, sessions)
            headline, reason = NO_OUTCOME_HEADLINE, no_outcome_reason(entry.role, rows)
        blocks = entry.turn_blocks + 1
        if blocks < TURN_BLOCK_LIMIT:
            self._registry.save(replace(entry, turn_blocks=blocks))
            return TurnCheckResponse.blocked(reason)
        if rows is None:
            rows = self._rows(entry, sessions)
        self._allow(entry)
        self._write_unsettled(entry, headline, rows)
        return TurnCheckResponse.allow()

    def _entry(self, request: CheckTurnOutcomeRequest, sessions: Sequence[Session]) -> Session:
        entry = next(
            (session for session in sessions if session.session_id == request.session_id),
            None,
        )
        if (
            entry is None
            or entry.agent_id != request.agent_id
            or entry.session_id != request.caller_session_id
        ):
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY, "Unknown session")
        return entry

    def _allow(self, entry: Session) -> None:
        self._registry.save(replace(entry, last_stop_at=self._now(), turn_blocks=0))

    def _escalated(self, entry: Session, since: datetime) -> bool:
        """Read the Escalation log, and only when the message asks a question; a fault counts as unanswered."""
        path = record_source(ESCALATIONS)
        if path is None:
            return False
        try:
            return escalation_opened_since(self._records.records(path), entry.agent_id, since)
        except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:
            logger.warning("escalations did not read; the question counts as unanswered: %s", error)
            return False

    def _rows(self, entry: Session, sessions: Sequence[Session]) -> tuple[Obligation, ...]:
        """The open rows this Agent owns, in the projection's order; a config or log fault reads none."""
        try:
            settings = self._config.load().factory.timeouts
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("factory.toml did not read; the turn reason names no row: %s", error)
            settings = TimeoutSettings()
        logs, _ = read_obligation_logs(self._records)
        try:
            rows = open_obligations(logs, sessions, settings, self._now())
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("the obligation projection did not read; the reason names no row: %s", error)
            return ()
        return tuple(row for row in rows if row.owner == entry.agent_id)

    def _write_unsettled(self, entry: Session, headline: str, rows: Sequence[Obligation]) -> None:
        """Append one `turn.ended` `next: unsettled`; a failed write still lets the stop go."""
        path = record_source(TURNS, agent_id=entry.agent_id)
        try:
            if path is None:
                raise FactoryError(ErrorCode.INPUT_INVALID, f"{entry.agent_id} has no turn log")
            number = 1 + sum(
                1
                for record in self._records.records(path)
                if record.kind == TURN_ENDED
                and record.fields.get("next") == "unsettled"
                and record.fields.get("session_id") == entry.session_id
            )
            fields = {
                "agent_id": entry.agent_id,
                "session_id": entry.session_id,
                "next": "unsettled",
                "blocks": TURN_BLOCK_LIMIT,
                "reason": unsettled_reason(headline, rows),
            }
            request_id = f"{RUNNER}:turn:unsettled:{entry.agent_id}:{entry.session_id}:{number}"
            self._records.append(path, Record.create(RUNNER, TURN_ENDED, request_id, fields, self._now()))
        except (FactoryError, OSError) as error:
            logger.warning("%s: the unsettled turn was not recorded: %s", entry.agent_id, error)
