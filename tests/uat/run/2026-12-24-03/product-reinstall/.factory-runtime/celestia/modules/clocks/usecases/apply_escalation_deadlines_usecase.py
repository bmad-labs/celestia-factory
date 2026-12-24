import logging
from datetime import datetime

from celestia.modules.clocks.models.requests.apply_escalation_deadlines_request import (
    ApplyEscalationDeadlinesRequest,
)
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.escalation import (
    ESCALATION_LOG,
    RUNNER,
    default_used_record,
    escalations_from,
)
from celestia.shared.domain.rules.inbox import inbox_log, notice, summary

logger = logging.getLogger(__name__)


class ApplyEscalationDeadlinesUseCase:
    """`loop`: an Escalation whose deadline passed in awake time uses its default when that is safe (FR-17).

    A sleep of the Mac is skipped, so a deadline never runs out while nobody could answer. The default is
    used only when the Escalation marks it safe; every other Escalation stays open. After the record, the
    opener gets one notice and one wake, so it reads what the Factory did without the User.
    """

    def __init__(self, records: RecordRepository, bus: CommandBus, clock: ClockApi) -> None:
        self._records = records
        self._bus = bus
        self._clock = clock

    def execute(self, request: ApplyEscalationDeadlinesRequest) -> ClockResponse:
        now = self._clock.now()
        woken: list[str] = []
        for escalation in escalations_from(self._records.records(ESCALATION_LOG)):
            if not escalation.is_open or not escalation.default_safe:
                continue
            awake = self._clock.awake_since(escalation.opened_at)
            if not escalation.deadline_expired(awake):
                continue
            self._records.append(
                ESCALATION_LOG,
                default_used_record(
                    escalation,
                    awake.total_seconds / 3600,
                    f"{RUNNER}:escalation-default:{escalation.id}",
                    now,
                ),
            )
            if self._notify(escalation.opener, escalation.id, escalation.default, now):
                woken.append(escalation.opener)
        return ClockResponse(tuple(woken))

    def _notify(self, opener: str, escalation_id: str, default: str, now: datetime) -> bool:
        """One notice for the opener, then one wake; a failed wake leaves the item for the tick."""
        line = summary(f"The deadline passed: the Factory used the safe default. {default}")
        item = notice(
            opener,
            f"{RUNNER}:escalation-default-item:{escalation_id}",
            escalation_id,
            line,
            now,
        )
        written = self._records.append(inbox_log(opener), item)
        if written.id != item.id:
            return False
        try:
            self._bus.execute(WakeAgentCommand(opener, "notice"))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the Escalation deadline wake failed: %r", opener, error)
            return False
        return True
