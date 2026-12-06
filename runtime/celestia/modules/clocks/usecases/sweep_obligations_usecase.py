"""The obligation sweep on the `loop` timer: ring, make visible, then Escalate an overdue row (AD-26)."""

import logging
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import PurePosixPath

from celestia.modules.clocks.models.requests.sweep_obligations_request import (
    SweepObligationsRequest,
)
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.dispatch_refusals import DispatchRefusals
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.entities.obligation import HEALTH, Obligation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.escalation import RUNNER, deadline_text
from celestia.shared.domain.rules.health_digest import (
    DELIVERY_MANAGER,
    HEALTH_ITEM,
    OBLIGATION_KEY,
    OBLIGATION_OVERDUE,
    request_key,
)
from celestia.shared.domain.rules.inbox import (
    ACKED,
    ITEM,
    NOTICE,
    SUMMARY_LIMIT,
    inbox_log,
    notice,
    summary,
)
from celestia.shared.domain.rules.obligations import open_obligations, overdue_actions
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

AGENT_INBOXES = ("agents/*/inbox.jsonl", "labs/lab-*/agents/*/inbox.jsonl")
AGENT_TURNS = ("agents/*/turns.jsonl", "labs/lab-*/agents/*/turns.jsonl")
RUN_STATES = "runs/*/state.jsonl"
HOLDOUTS = "runs/*/holdouts.jsonl"
CHANNELS = ("channels/*.jsonl", "labs/lab-*/channels/*.jsonl")
OUTCOMES = ("requests.jsonl", "help/requests.jsonl", "decisions.jsonl")
PUSHES = "pushes.jsonl"
ESCALATIONS = "escalations.jsonl"
OBLIGATIONS = "obligations.jsonl"
SETTLES = {
    "claimed": "move the run on",
    "building": "get a build result at the pushed sha",
    "reviewing": "record a review verdict",
    "grading": "move the run on",
    "parked": "move the run on",
}


class SweepObligationsUseCase:
    """`loop`: project the records into obligations, and act on every row whose deadline passed.

    A ring writes one `notice` item and one `obligation.overdue` record, then wakes the owner. At the cap
    one health record follows, and the digest routes the problem to the Delivery Manager, or to the
    Operations Director when the DM owns the row. `escalate_after_min` after the deadline one Escalation
    opens. Every write is keyed, so a replayed loop writes nothing twice; one failing row never stops the
    others.

    The ledger is rebuilt from files each loop, so a restart keeps the same keys, owners and deadlines. Only
    the count of refused dispatches is in memory, so a restart delays the claimed row's first ring by up to
    `dispatch_refusal_loops` loops.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        health: HealthProblemRepository,
        config: ConfigRepository,
        bus: CommandBus,
        clock: ClockApi,
        refusals: DispatchRefusals,
    ) -> None:
        self._records = records
        self._registry = registry
        self._health = health
        self._config = config
        self._bus = bus
        self._clock = clock
        self._refusals = refusals

    def execute(self, request: SweepObligationsRequest) -> ClockResponse:
        now = self._clock.now()
        try:
            settings = self._config.load().factory.timeouts
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("factory.toml did not read; the sweep waits: %s", error)
            return ClockResponse(())
        logs = self._read_logs()
        try:
            sessions = tuple(self._registry.sessions())
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("registry/sessions.json did not read; the sweep waits: %s", error)
            return ClockResponse(())
        names = {session.agent_id: session.display_name for session in sessions}
        refusals = {story: self._refusals.count(story) for story in _stories(logs)}
        obligations = open_obligations(logs, sessions, settings, now, refusals)
        by_key = {row.key: row for row in obligations}
        done = _done_actions(logs.get(OBLIGATIONS, ()))
        woken: list[str] = []
        for action in overdue_actions(obligations, done, settings, self._clock):
            row = by_key.get(action.key)
            if row is None:
                continue
            try:
                if self._act(row, action, now, names):
                    woken.append(row.owner)
            except Exception as error:  # noqa: BLE001 -- one row never stops the sweep
                logger.warning("%s: the obligation action failed: %r", row.key, error)
        self._maintain_health(obligations, now, names)
        return ClockResponse(tuple(dict.fromkeys(woken)))

    def _act(self, row: Obligation, action, now: datetime, names: Mapping[str, str]) -> bool:
        if action.kind == HEALTH:
            self._write_overdue(row, action, now)
            self._health.add(f"{OBLIGATION_KEY}{row.key}", self._health_detail(row, names), now)
            return False
        if action.kind == "rering":
            self._ring(row, action, now, names)
            return True
        self._escalate(row, action, now, names)
        return False

    def _ring(self, row: Obligation, action, now: datetime, names: Mapping[str, str]) -> None:
        request_id = request_key(row.key, str(action.attempt))
        path = inbox_log(row.owner)
        if self._records.find_by_request_id(path, request_id) is None:
            item = notice(row.owner, request_id, row.opened_by, self._ring_summary(row, names), now)
            self._records.append(path, item)
        self._write_overdue(row, action, now)
        try:
            self._bus.execute(WakeAgentCommand(row.owner))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the obligation ring failed: %r", row.key, error)

    def _write_overdue(self, row: Obligation, action, now: datetime) -> None:
        suffix = str(action.attempt) if action.kind == "rering" else action.kind
        request_id = request_key(row.key, suffix)
        if self._records.find_by_request_id(OBLIGATIONS, request_id) is not None:
            return
        fields: dict[str, object] = {
            "obligation": row.key,
            "owner": row.owner,
            "opened_by": row.opened_by,
            "deadline": deadline_text(action.deadline),
            "action": action.kind,
            "attempt": action.attempt,
        }
        if row.story_id is not None:
            fields["story_id"] = row.story_id
        self._records.append(OBLIGATIONS, Record.create(RUNNER, OBLIGATION_OVERDUE, request_id, fields, now))

    def _escalate(self, row: Obligation, action, now: datetime, names: Mapping[str, str]) -> None:
        request_id = request_key(row.key, "escalation")
        owner = self._display_name(names, row.owner)
        awaited = int(self._clock.awake_since(action.deadline).total_seconds // 60)
        question = (
            f"{row.story_id or row.key} has waited {awaited} min for {owner} to "
            f"{self._settles(row)}. How should the Factory go on?"
        )
        context = (
            f"Opened by record {row.opened_by} at {deadline_text(row.opened_at)}. "
            f"The runner rang {owner} {action.attempt} time(s). "
            f"The row has been overdue for {awaited} minutes."
        )
        if self._records.find_by_request_id(ESCALATIONS, request_id) is None:
            self._bus.execute(
                OpenEscalationCommand(
                    agent_id=RUNNER,
                    role=Role.OPERATIONS_DIRECTOR,
                    request_id=request_id,
                    escalation_kind=EscalationKind.RESCUE,
                    question=question,
                    context=context,
                    options=(
                        "Ring the owner again and keep waiting",
                        "Restart the owner's session",
                        "Park the Story",
                    ),
                    recommendation=f"Restart the owner's session: {action.attempt} rings got no outcome.",
                    default="The Story stays as it is and the runner keeps ringing once a loop.",
                    default_safe=True,
                    story_id=row.story_id,
                )
            )
        self._write_overdue(row, action, now)

    def _maintain_health(
        self, obligations: Iterable[Obligation], now: datetime, names: Mapping[str, str]
    ) -> None:
        """Add a health problem again for an open row that has a health record; remove every stale one."""
        open_keys = {row.key for row in obligations}
        try:
            records = self._records.records(OBLIGATIONS)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read; the health problems stay: %s", OBLIGATIONS, error)
            return
        health_keys = {
            record.fields.get("obligation")
            for record in records
            if record.kind == OBLIGATION_OVERDUE and record.fields.get("action") == HEALTH
        }
        for problem in self._problems():
            if not problem.key.startswith(OBLIGATION_KEY):
                continue
            key = problem.key.removeprefix(OBLIGATION_KEY)
            if key not in open_keys:
                self._health.remove(problem.key)
        for row in obligations:
            if row.key not in health_keys:
                continue
            self._health.add(f"{OBLIGATION_KEY}{row.key}", self._health_detail(row, names), now)

    def _problems(self):
        try:
            return self._health.problems()
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("registry/health.json did not read: %s", error)
            return ()

    def _read_logs(self) -> dict[str, list[Record]]:
        logs: dict[str, list[Record]] = {}
        for pattern in (*AGENT_INBOXES, *AGENT_TURNS, RUN_STATES, HOLDOUTS):
            for path in self._paths(pattern):
                logs[path] = self._read(path)
        for path in (PUSHES, ESCALATIONS, OBLIGATIONS):
            logs[path] = self._read(path)
        if _needs_outcomes(logs):
            for path in OUTCOMES:
                logs[path] = self._read(path)
            for pattern in CHANNELS:
                for path in self._paths(pattern):
                    logs[path] = self._read(path)
        return logs

    def _paths(self, pattern: str) -> tuple[str, ...]:
        try:
            return self._records.log_paths(pattern)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not list: %s", pattern, error)
            return ()

    def _read(self, path: str) -> list[Record]:
        try:
            return self._records.records(path)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read: %s", path, error)
            return []

    def _ring_summary(self, row: Obligation, names: Mapping[str, str]) -> str:
        """The ring names the owner and the ask; a long row summary is cut so the ask still fits."""
        owner = self._display_name(names, row.owner)
        head = f"Overdue for {owner}: "
        tail = "; decide the next step"
        text = row.summary or self._settles(row)
        return summary(f"{head}{text[: max(SUMMARY_LIMIT - len(head) - len(tail), 0)]}{tail}")

    def _settles(self, row: Obligation) -> str:
        state = _row_state(row.key)
        if state == "item":
            if row.item_kind in (NOTICE, HEALTH_ITEM):
                return "read and ack the notice"
            return "record an outcome for the item"
        if state == "validating":
            if row.owner == DELIVERY_MANAGER:
                return "decide the next step after the holdout results"
            return "record the holdout result"
        return SETTLES.get(state, "record an outcome")

    def _health_detail(self, row: Obligation, names: Mapping[str, str]) -> str:
        return f"{row.key}: {self._settles(row)}; {self._display_name(names, row.owner)} has not acted"

    def _display_name(self, names: Mapping[str, str], agent_id: str) -> str:
        return names.get(agent_id, agent_id)


def _row_state(key: str) -> str:
    """The state segment of an obligation key, or `item` for an inbox item."""
    if key.startswith("item:"):
        return "item"
    parts = key.split(":")
    return parts[2] if len(parts) >= 4 else ""


def _done_actions(records: Sequence[Record]) -> dict[str, list[Record]]:
    done: dict[str, list[Record]] = {}
    for record in records:
        if record.kind != OBLIGATION_OVERDUE:
            continue
        key = record.fields.get("obligation")
        if isinstance(key, str):
            done.setdefault(key, []).append(record)
    return done


def _stories(logs: Mapping[str, Sequence[Record]]) -> set[str]:
    return {
        PurePosixPath(path).parent.name
        for path in logs
        if PurePosixPath(path).name == "state.jsonl" and PurePosixPath(path).parent.parent.name == "runs"
    }


def _needs_outcomes(logs: Mapping[str, Sequence[Record]]) -> bool:
    """True when some item has an ack and may still need an outcome, so the outcome logs are read."""
    for path, records in logs.items():
        if PurePosixPath(path).name != "inbox.jsonl":
            continue
        acked = {
            item_id
            for record in records
            if record.kind == ACKED
            for item_id in record.fields.get("items", ())
            if isinstance(item_id, str)
        }
        for record in records:
            if record.kind != ITEM or record.id not in acked:
                continue
            if record.fields.get("item") not in (NOTICE, HEALTH_ITEM):
                return True
    return False
