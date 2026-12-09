"""The obligation sweep on the `loop` timer: ring, make visible, then Escalate an overdue row (AD-26)."""

import logging
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path

from celestia.modules.clocks.models.requests.sweep_obligations_request import (
    SweepObligationsRequest,
)
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.obligation import HEALTH, OBLIGATION_RECORD, Obligation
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
    request_key,
)
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log, notice, summary
from celestia.shared.domain.rules.obligations import open_obligations, overdue_actions
from celestia.shared.domain.rules.plan_pr_only import PLAN_INDEX
from celestia.shared.files.repositories.obligation_logs import read_obligation_logs
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

ESCALATIONS = "escalations.jsonl"
OBLIGATIONS = "obligations.jsonl"
SETTLES = {
    "claimed": "move the run on",
    "building": "get a build result at the pushed sha",
    "reviewing": "record a review verdict",
    "grading": "move the run on",
    "parked": "move the run on",
    "plan": "open the Plan PR for the next unit",
}


class SweepObligationsUseCase:
    """`loop`: project the records into obligations, and act on every row whose deadline passed.

    A ring writes one `notice` item and one `obligation.overdue` record, then wakes the owner. At the cap
    one health record follows, and the digest routes the problem to the Delivery Manager, or to the
    Operations Director when the DM owns the row. `escalate_after_min` after the deadline one Escalation
    opens. Every write is keyed, so a replayed loop writes nothing twice; one failing row never stops the
    others.

    The ledger is rebuilt from files each loop, so a restart keeps the same keys, owners and deadlines.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        health: HealthProblemRepository,
        config: ConfigRepository,
        bus: CommandBus,
        clock: ClockApi,
        git: GitApi,
        gate: Path,
        repo_slug: str,
    ) -> None:
        self._records = records
        self._registry = registry
        self._health = health
        self._config = config
        self._bus = bus
        self._clock = clock
        self._git = git
        self._gate = gate
        self._repo_slug = repo_slug

    def execute(self, request: SweepObligationsRequest) -> ClockResponse:
        now = self._clock.now()
        try:
            settings = self._config.load().factory.timeouts
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("factory.toml did not read; the sweep waits: %s", error)
            return ClockResponse(())
        logs = read_obligation_logs(self._records)
        try:
            sessions = tuple(self._registry.sessions())
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("registry/sessions.json did not read; the sweep waits: %s", error)
            return ClockResponse(())
        names = {session.agent_id: session.display_name for session in sessions}
        po = next((session for session in sessions if session.agent_id == Role.PO.value), None)
        obligations = open_obligations(
            logs,
            sessions,
            settings,
            now,
            plan_present=self._plan_present(),
            repo=self._repo_slug,
            po_session_id=po.session_id if po is not None else None,
            po_started_at=(po.last_stop_at or po.started_at) if po is not None else None,
        )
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

    def _plan_present(self) -> bool:
        """True when `staging`'s head holds the plan; a read fault counts as present, so it rings nobody."""
        try:
            return PLAN_INDEX in self._git.ls_tree(self._gate, REMOTE_STAGING_BRANCH)
        except (FactoryError, OSError) as error:
            logger.warning(
                "the plan at %s did not read; the plan row waits: %s", REMOTE_STAGING_BRANCH, error
            )
            return True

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
        request_id = _record_key(row, str(action.attempt))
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
        request_id = _record_key(row, suffix)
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
        self._records.append(OBLIGATIONS, Record.create(RUNNER, OBLIGATION_RECORD, request_id, fields, now))

    def _escalate(self, row: Obligation, action, now: datetime, names: Mapping[str, str]) -> None:
        request_id = _record_key(row, "escalation")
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
        """Add a health problem again for an open row that has a health record; remove every stale one.

        Only a health record written at or after the row's opening counts: the plan row keeps its key
        across Factory runs, so an earlier run's health record must not suppress this opening's ask.
        """
        rows = tuple(obligations)
        opened = {row.key: row.opened_at for row in rows}
        try:
            records = self._records.records(OBLIGATIONS)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read; the health problems stay: %s", OBLIGATIONS, error)
            return
        health_keys = {
            key
            for record in records
            if record.kind == OBLIGATION_RECORD
            and record.fields.get("action") == HEALTH
            and isinstance(key := record.fields.get("obligation"), str)
            and key in opened
            and (at := _moment(record.time)) is not None
            and at >= opened[key]
        }
        for problem in self._problems():
            if not problem.key.startswith(OBLIGATION_KEY):
                continue
            key = problem.key.removeprefix(OBLIGATION_KEY)
            # A problem is kept only by a health record of the current opening; an earlier opening's
            # problem is stale even while the row is open again.
            if key not in health_keys:
                self._health.remove(problem.key)
        for row in rows:
            if row.key not in health_keys:
                continue
            self._health.add(f"{OBLIGATION_KEY}{row.key}", self._health_detail(row, names), now)

    def _problems(self):
        try:
            return self._health.problems()
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("registry/health.json did not read: %s", error)
            return ()

    def _ring_summary(self, row: Obligation, names: Mapping[str, str]) -> str:
        """The ring names the owner and the ask, and the Story when the row is about one."""
        owner = self._display_name(names, row.owner)
        text = row.summary if row.summary.strip() else self._settles(row)
        story = f" for {row.story_id}" if row.story_id is not None else ""
        return summary(f"Overdue for {owner}: {text}{story}")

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
    """The state segment of an obligation key, or `item`/`plan` for the two keys without one."""
    if key.startswith("item:"):
        return "item"
    if key.startswith("plan:"):
        return "plan"
    parts = key.split(":")
    return parts[2] if len(parts) >= 4 else ""


def _record_key(row: Obligation, suffix: str) -> str:
    """The idempotency key of one write; the plan row names its opening, so a new run writes again.

    Every other row key already names the record that opened it, so its suffix alone is unique. The plan
    row keeps `plan:<repo>` across Factory runs, so the opening joins the suffix.
    """
    if row.key.startswith("plan:"):
        return request_key(row.key, f"{row.opened_at:%Y%m%dT%H%M%SZ}:{suffix}")
    return request_key(row.key, suffix)


def _moment(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _done_actions(records: Sequence[Record]) -> dict[str, list[Record]]:
    done: dict[str, list[Record]] = {}
    for record in records:
        if record.kind != OBLIGATION_RECORD:
            continue
        key = record.fields.get("obligation")
        if isinstance(key, str):
            done.setdefault(key, []).append(record)
    return done
