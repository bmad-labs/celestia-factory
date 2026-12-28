"""The obligation sweep on the `loop` timer: ring, make visible, then Escalate an overdue row (AD-26)."""

import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from celestia.modules.clocks.models.requests.sweep_obligations_request import (
    SweepObligationsRequest,
)
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.obligation import (
    ESCALATION,
    HEALTH,
    OBLIGATION_RECORD,
    Obligation,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.escalation import (
    OWNER_ESCALATION_KEY,
    RUNNER,
    deadline_text,
    escalations_from,
)
from celestia.shared.domain.rules.health_digest import (
    CLAUDE_LOGIN,
    DEAF_SESSION_KEY,
    DELIVERY_MANAGER,
    HEALTH_ITEM,
    OBLIGATION_KEY,
    RESTART_LIMIT_KEY,
    request_key,
)
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log, notice, summary
from celestia.shared.domain.rules.obligations import (
    open_obligations,
    overdue_actions,
    overdue_rows,
    owners_catching_up,
)
from celestia.shared.domain.rules.overdue_question import MESSAGE, LateStep, People, owner_question
from celestia.shared.domain.rules.record_files import record_globs
from celestia.shared.domain.rules.restart_limits import stuck_cause
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.files.repositories.obligation_logs import read_obligation_logs
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

ESCALATIONS = "escalations.jsonl"
OBLIGATIONS = "obligations.jsonl"
# The key Story 9.28 writes when the Factory is logged out; read here, never written.
LOGIN_KEY = "claude-login:"
# What the User reads on the issue when the late Agent caught up before the User answered.
CAUGHT_UP = (
    "You do not need to answer this question any more. The Agent did the work, its session ended, or the work "
    "left the plan. The Factory goes on and closes this issue. If work of this Agent is late again, the "
    "Factory asks you again."
)
CHANNEL = "channel"
CHANNEL_MESSAGE = "channel.message"
SETTLES = {
    "claimed": "move the run on",
    "building": "get a build result at the pushed sha",
    "reviewing": "record a review verdict",
    "grading": "move the run on",
    "parked": "move the run on",
    "plan": "open the Plan PR for the next unit",
}


@dataclass(frozen=True)
class _State:
    """What one loop read once: the open rows, the overdue ones, the stuck causes and the markers.

    `opened` collects the owner request ids this pass commands, so three rows of one owner ask once.
    """

    rows: tuple[Obligation, ...]
    escalating: frozenset[str]
    overdue: frozenset[str]
    deaf: frozenset[str]
    login: frozenset[str]
    markers: Mapping[str, HealthProblem]
    health_unreadable: bool
    sessions: tuple[Session, ...]
    escalations: tuple[Escalation, ...]
    closed_at: Mapping[str, str]
    escalations_unreadable: bool
    opened: set[str]


class SweepObligationsUseCase:
    """`loop`: project the records into obligations, and act on every row whose deadline passed.

    A ring writes one `notice` item and one `obligation.overdue` record, then wakes the owner. At the cap
    one health record follows, and the digest routes the problem to the Delivery Manager, or to the
    Operations Director when the DM owns the row. `escalate_after_min` after the deadline one Escalation
    opens, and it closes again when the owner caught up before the User answered. Every write is keyed, so
    a replayed loop writes nothing twice; one failing row never stops the others.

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
        plan: PlanRepository,
        close_escalation: CloseEscalationUseCase,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._records = records
        self._registry = registry
        self._health = health
        self._config = config
        self._bus = bus
        self._clock = clock
        self._git = git
        self._gate = gate
        self._repo_slug = repo_slug
        self._plan = plan
        self._close_escalation = close_escalation
        # A dropped Story keeps its silence through a loop in which the plan does not read.
        self._last_planned: frozenset[str] | None = None

    def execute(self, request: SweepObligationsRequest) -> ClockResponse:
        now = self._clock.now()
        try:
            settings = self._config.load().factory.timeouts
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("factory.toml did not read; the sweep waits: %s", error)
            return ClockResponse(())
        logs, logs_read = read_obligation_logs(self._records)
        try:
            sessions = tuple(self._registry.sessions())
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("registry/sessions.json did not read; the sweep waits: %s", error)
            return ClockResponse(())
        names = {session.agent_id: session.display_name for session in sessions}
        plan_present = self._plan_present()
        obligations = open_obligations(
            logs,
            sessions,
            settings,
            now,
            plan_present=plan_present is not False,
            repo=self._repo_slug,
            planned=self._planned() if plan_present else self._last_planned,
        )
        by_key = {row.key: row for row in obligations}
        done = _done_actions(logs.get(OBLIGATIONS, ()))
        escalations, unreadable = self._escalations()
        closed_at = self._closed_at(escalations)
        reopen = frozenset(
            owner
            for owner in closed_at
            if not any(
                escalation.is_open and _owner_of(escalation.request_id) == owner for escalation in escalations
            )
        )
        catching_up = owners_catching_up(logs, sessions, settings, self._clock)
        actions = overdue_actions(obligations, done, settings, self._clock, reopen, catching_up)
        state = self._state(obligations, actions, sessions, settings, escalations, closed_at, unreadable)
        woken: list[str] = []
        for action in actions:
            row = by_key.get(action.key)
            if row is None:
                continue
            try:
                if self._act(row, action, now, names, state):
                    woken.append(row.owner)
            except Exception as error:  # noqa: BLE001 -- one row never stops the sweep
                logger.warning("%s: the obligation action failed: %r", row.key, error)
        self._ask_limits(state)
        if logs_read and plan_present is not None and not state.health_unreadable:
            # A row that is absent because its source did not read proves nothing.
            self._close_caught_up(state)
        self._maintain_health(obligations, now, names)
        return ClockResponse(tuple(dict.fromkeys(woken)))

    def _state(
        self,
        obligations: Sequence[Obligation],
        actions: Sequence,
        sessions: Sequence[Session],
        settings: TimeoutSettings,
        escalations: tuple[Escalation, ...],
        closed_at: Mapping[str, str],
        unreadable: bool,
    ) -> _State:
        """The one read of the health file and the registry's statuses that the owner escalation uses."""
        read = self._problems()
        problems = read or ()
        return _State(
            rows=tuple(obligations),
            escalating=frozenset(action.key for action in actions if action.kind == ESCALATION),
            overdue=overdue_rows(obligations, settings, self._clock),
            deaf=frozenset(
                problem.key.removeprefix(DEAF_SESSION_KEY)
                for problem in problems
                if problem.key.startswith(DEAF_SESSION_KEY)
            ),
            login=frozenset(
                problem.key.removeprefix(LOGIN_KEY)
                for problem in problems
                if problem.key.startswith(LOGIN_KEY)
            ),
            markers={
                problem.key.removeprefix(RESTART_LIMIT_KEY): problem
                for problem in problems
                if problem.key.startswith(RESTART_LIMIT_KEY)
            },
            health_unreadable=read is None,
            sessions=tuple(sessions),
            escalations=escalations,
            closed_at=closed_at,
            escalations_unreadable=unreadable,
            opened=set(),
        )

    def _escalations(self) -> tuple[tuple[Escalation, ...], bool]:
        """Every Escalation the log holds, and whether the read failed; a fault waits for the next loop."""
        try:
            return tuple(escalations_from(self._records.records(ESCALATIONS))), False
        except (FactoryError, KeyError, OSError, ValueError) as error:
            logger.warning("%s did not read; the owner question waits: %s", ESCALATIONS, error)
            return (), True

    def _closed_at(self, escalations: Sequence[Escalation]) -> dict[str, str]:
        """The newest closed obligation question of each owner, as the episode segment it contributes.

        A line whose time does not parse still closes the owner's episode: its record id is a stable,
        unique segment, so the owner reopens instead of losing the question (D31). The last closed
        question in the log order is the newest, parsed or not.
        """
        closed: dict[str, str] = {}
        for escalation in escalations:
            owner = _owner_of(escalation.request_id)
            if owner is None or escalation.closed is None:
                continue
            closed[owner] = (
                f"{escalation.opened_at:%Y%m%dT%H%M%S}" if escalation.opened_at is not None else escalation.id
            )
        return closed

    def _plan_present(self) -> bool | None:
        """Whether `staging`'s head holds the plan; None when it did not read, which rings nobody."""
        try:
            return self._layout.plan_index in self._git.ls_tree(self._gate, REMOTE_STAGING_BRANCH)
        except (FactoryError, OSError) as error:
            logger.warning(
                "the plan at %s did not read; the plan row waits: %s", REMOTE_STAGING_BRANCH, error
            )
            return None

    def _planned(self) -> frozenset[str] | None:
        """The Story ids of the plan, or of its last read when it does not read now or holds no Story.

        None before the first read since the runner started, which drops no row.
        """
        try:
            self._last_planned = frozenset(story.id for story in self._plan.stories()) or self._last_planned
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("the plan did not read; its last read counts: %s", error)
        return self._last_planned

    def _act(self, row: Obligation, action, now: datetime, names: Mapping[str, str], state: _State) -> bool:
        if action.kind == HEALTH:
            self._write_overdue(row, action, now)
            self._health.add(f"{OBLIGATION_KEY}{row.key}", self._health_detail(row, names), now)
            return False
        if action.kind == "rering":
            self._ring(row, action, now, names)
            return True
        self._escalate(row, action, now, state)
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

    def _escalate(self, row: Obligation, action, now: datetime, state: _State) -> None:
        """One question per owner: every row of this owner due in this pass is named in the one issue."""
        rows = sorted(
            (
                candidate
                for candidate in state.rows
                if candidate.owner == row.owner and candidate.key in state.overdue
            ),
            key=lambda candidate: candidate.key,
        )
        opened = self._ask(
            row.owner,
            rows,
            self._cause(row.owner, state),
            state.markers.get(row.owner),
            action,
            state,
        )
        if opened:
            # The row's own record says its escalation was asked; an open question that named it counts.
            self._write_overdue(row, action, now)

    def _ask_limits(self, state: _State) -> None:
        """A restart-limit marker asks its owner once, naming the owner's rows when it has any (D31)."""
        escalated = {row.owner for row in state.rows if row.key in state.escalating}
        for agent, marker in state.markers.items():
            if agent in escalated:
                continue
            rows = sorted(
                (row for row in state.rows if row.owner == agent and row.key in state.overdue),
                key=lambda row: row.key,
            )
            try:
                self._ask(agent, rows, self._cause(agent, state), marker, None, state)
            except Exception as error:  # noqa: BLE001 -- one owner never stops the sweep
                logger.warning("%s: the owner question failed: %r", agent, error)

    def _close_caught_up(self, state: _State) -> None:
        """Close each open owner question whose owner has no overdue row and no restart-limit marker."""
        late = {row.owner for row in state.rows if row.key in state.overdue} | set(state.markers)
        for escalation in state.escalations:
            owner = _owner_of(escalation.request_id)
            if owner is None or owner in late or not escalation.is_open:
                continue
            try:
                self._close_escalation.close_resolved(
                    escalation.request_id, f"{escalation.request_id}:closed", CAUGHT_UP
                )
            except Exception as error:  # noqa: BLE001 -- the next loop tries again
                logger.warning("%s: the settled owner question did not close: %r", owner, error)

    def _ask(
        self,
        owner: str,
        rows: Sequence[Obligation],
        cause: str | None,
        marker: HealthProblem | None,
        action,
        state: _State,
    ) -> bool:
        """Open the owner's one question, unless it is already open; True when this pass asked it."""
        episode = (
            f"{rows[0].key[:12]}:{rows[0].opened_at:%Y%m%d%H%M}" if rows else f"{marker.since:%Y-%m-%dT%H}"
        )
        closed = state.closed_at.get(owner)
        if closed is not None:
            # A new episode after the last question closed needs its own id, or the row set reuses it.
            episode = f"{episode}:{closed}"
        request_id = request_key(f"owner:{owner}:{episode}", "escalation")
        if request_id in state.opened:
            return True
        if self._owner_question_open(owner, state):
            return False
        ask = owner_question(
            owner,
            [self._late_step(row, state) for row in rows],
            People(state.sessions),
            cause,
            marker.message if marker is not None else None,
            action.attempt if action is not None else 0,
            int(self._clock.awake_since(action.deadline).total_seconds // 60) if action is not None else 0,
        )
        state.opened.add(request_id)
        self._bus.execute(
            OpenEscalationCommand(
                agent_id=RUNNER,
                role=Role.OPERATIONS_DIRECTOR,
                request_id=request_id,
                escalation_kind=EscalationKind.RESCUE,
                question=ask.question,
                context=ask.context,
                options=ask.options,
                recommendation=ask.recommendation,
                default=ask.default,
                default_safe=True,
                story_id=rows[0].story_id if rows else None,
                work=ask.work,
                steps=ask.steps,
                current_step=ask.current_step,
                option_effects=ask.option_effects,
                recommended_option=ask.recommended_option,
                details=ask.details,
            )
        )
        return True

    def _late_step(self, row: Obligation, state: _State) -> LateStep:
        """The row with the message and the Story title behind it; a fact that does not read is absent."""
        sender = text = None
        if row.item_kind == MESSAGE:
            sender, text = self._message(row)
        story_id = row.story_id or _story_of((sender, row.owner), state.sessions, row.opened_at)
        return LateStep(row, self._story_title(story_id), sender, text)

    def _message(self, row: Obligation) -> tuple[str | None, str | None]:
        """Who sent the message an item points at, and its text; None for what no log holds."""
        try:
            item = next(
                (item for item in self._records.records(inbox_log(row.owner)) if item.id == row.opened_by),
                None,
            )
            if item is None:
                return None, None
            for pattern in record_globs(CHANNEL):
                for path in self._records.log_paths(pattern):
                    for record in self._records.records(path):
                        if record.kind == CHANNEL_MESSAGE and record.id == item.fields.get("ref"):
                            return str(record.fields["from"]), str(record.fields["text"])
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s: the message did not read; the question names none: %s", row.key, error)
            return None, None
        return (item.agent if item.agent != RUNNER else None), None

    def _story_title(self, story_id: str | None) -> str | None:
        if story_id is None:
            return None
        try:
            return self._plan.story(story_id).title
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("%s: the Story title did not read: %s", story_id, error)
            return None

    def _cause(self, owner: str, state: _State) -> str | None:
        """The cause `stuck_cause` answers for this owner's live session, so question and restart agree."""
        for session in state.sessions:
            if session.agent_id != owner:
                continue
            cause = stuck_cause(session, state.deaf)
            if cause is not None:
                return cause
        return CLAUDE_LOGIN if owner in state.login else None

    def _owner_question_open(self, owner: str, state: _State) -> bool:
        """True while an obligation Escalation of this owner is open; a read fault waits for the loop."""
        if state.escalations_unreadable:
            return True
        prefix = f"{OWNER_ESCALATION_KEY}{owner}:"
        return any(
            escalation.is_open and escalation.request_id.startswith(prefix)
            for escalation in state.escalations
        )

    def _maintain_health(
        self, obligations: Iterable[Obligation], now: datetime, names: Mapping[str, str]
    ) -> None:
        """Add a health problem again for an open row that has a health record; remove every stale one.

        Only a health record written after the row's clock started counts: the plan row keeps its key
        across Factory runs, and an item keeps its key across the sessions of a Lab Agent, so an earlier
        record must not speak for this one.
        """
        rows = tuple(obligations)
        opened = {row.key: row.clock_start for row in rows}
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
        for problem in self._problems() or ():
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

    def _problems(self) -> Sequence[HealthProblem] | None:
        """The open health problems, or None when the file did not read."""
        try:
            return self._health.problems()
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("registry/health.json did not read: %s", error)
            return None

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


def _owner_of(request_id: str) -> str | None:
    """The owner an obligation Escalation's request id names, or None for another question."""
    if not request_id.startswith(OWNER_ESCALATION_KEY):
        return None
    owner = request_id.removeprefix(OWNER_ESCALATION_KEY).split(":", 1)[0]
    return owner or None


def _story_of(
    agent_ids: Sequence[str | None], sessions: Sequence[Session], opened_at: datetime
) -> str | None:
    """The Story the first of these Agents worked on: its own, or its Lab's when the Agent is a Validator.

    A session that started after `opened_at` may build a later Story, so it names none.
    """
    for agent_id in agent_ids:
        if agent_id is None:
            continue
        lab = agent_id.rpartition("-")[0] if agent_id.startswith("lab-") else None
        for session in sessions:
            same_lab = lab is not None and session.agent_id.rpartition("-")[0] == lab
            if session.story_id is None or session.started_at > opened_at:
                continue
            if session.agent_id == agent_id or same_lab:
                return session.story_id
    return None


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
