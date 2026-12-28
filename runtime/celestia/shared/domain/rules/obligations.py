"""The obligation ledger: open work derived from the records, and the actions its deadline asks (AD-26).

The rows come only from records, so a restart rebuilds the same keys, owners and deadlines. The plan only
takes rows away: a parked Story it dropped has none. `open_obligations` never stores a row; `overdue_actions`
decides what the sweep does with a row whose deadline passed. Both are pure: the caller reads the files,
writes the records and rings the owners.
"""

import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath

from celestia.shared.domain.constants.branches import PLAN_BRANCH_PREFIX
from celestia.shared.domain.constants.timings import (
    CATCH_UP_LIMIT,
    OUTCOME_BEFORE_ACK_WINDOW,
    RUNNER_LOOP_INTERVAL,
)
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.obligation import (
    ESCALATION,
    HEALTH,
    OBLIGATION_RECORD,
    RERING,
    Action,
    Obligation,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.decision import DECISION, DECISIONS_LOG, PLAN_SUBJECTS
from celestia.shared.domain.rules.escalation import (
    ANSWERED,
    CLOSED,
    DEFAULT_USED,
    OWNER_ESCALATION_KEY,
    escalations_from,
)
from celestia.shared.domain.rules.health_digest import (
    DELIVERY_MANAGER,
    HEALTH_ITEM,
    OBLIGATION_KEY,
    OBLIGATION_OVERDUE,
    RUNNER,
    Problem,
)
from celestia.shared.domain.rules.inbox import ACKED, ITEM, NOTICE, is_stale_shutdown
from celestia.shared.domain.rules.lab_slot import closed_labs
from celestia.shared.domain.rules.record_files import LAB_AGENT
from celestia.shared.domain.rules.session_end import session_end_request_id
from celestia.shared.domain.types.health_problem import HealthProblem

logger = logging.getLogger(__name__)

PUSHES = "pushes.jsonl"
ESCALATIONS = "escalations.jsonl"
LABS = "labs.jsonl"
BRANCH_PUSHED = "branch.pushed"
PLAN_PREFIX = PLAN_BRANCH_PREFIX
BUILD_RESULT = "run.build-result"
HOLDOUT_RESULT = "holdout.result"
VERDICT = "review.verdict"
TURNS = "turns.jsonl"
ITEM_KEY = "item:"
SESSION_ENDED = "session.ended"
NOT_AN_OUTCOME = frozenset({"inbox.item", "inbox.acked", "session.started", "session.ended"})
SETTLED_BY: Mapping[str, tuple[str, ...]] = {
    "item": ("the owner's outcome after its ack, or at most 2 min before it",),
    "claimed": ("a run.state-changed move",),
    "building": ("a run.build-result at its sha", "a newer branch.pushed of the same Story"),
    "validating": ("a holdout.result", "a run.state-changed move", "an Escalation on the Story"),
    "reviewing": ("a review.verdict at its sha", "a run.state-changed move"),
    "grading": ("a run.state-changed move",),
    "parked": ("a run.state-changed move", "an Escalation on the Story", "a plan without the Story"),
    "plan": (
        "a branch.pushed on a plan/ branch",
        f"a decision.recorded with subject {' or '.join(PLAN_SUBJECTS)}",
    ),
}


def open_obligations(
    records_by_log: Mapping[str, Sequence[Record]],
    sessions: Iterable[Session],
    settings: TimeoutSettings,
    now: datetime,
    plan_present: bool = True,
    repo: str = "",
    planned: frozenset[str] | None = None,
) -> tuple[Obligation, ...]:
    """Every obligation still open in `records_by_log`, one per open piece of work (AC 1).

    Item rows and run rows come from their opening records, and the building row from the newest
    `branch.pushed` of a Story whose `sha` has no `run.build-result`. The `plan:` row opens only when the
    caller read no plan at `staging`'s head, at the oldest start of the PO's newest session id; a resume,
    a restart or a clear keeps that id and the window, while a new PO session opens a new one. `planned`
    holds the Story ids of the plan, or None when it did not read, which drops no row. A settled
    row is absent. `now` is kept for the signature; no key, owner or deadline reads it, so two calls over
    the same records agree.
    """
    entries = tuple(sessions)
    rows: list[Obligation] = [
        *_item_rows(records_by_log, settings, entries),
        *_run_rows(records_by_log, entries, settings, planned),
        *_building_rows(records_by_log, settings),
    ]
    if not plan_present:
        rows.extend(_plan_rows(records_by_log, settings, repo))
    return _with_unsettled_turns(tuple(rows), records_by_log)


def overdue_actions(
    obligations: Iterable[Obligation],
    done_actions: Mapping[str, Sequence[Record]],
    settings: TimeoutSettings,
    clock,
    reopen: frozenset[str] = frozenset(),
    catching_up: frozenset[str] = frozenset(),
) -> tuple[Action, ...]:
    """What the sweep does with each overdue row, given the `obligation.overdue` records already written.

    A ring repeats up to `rering_cap`, one loop apart. At the cap one health record follows, and once
    `escalate_after_min` of awake time passed the deadline one Escalation follows. A row whose deadline has
    not come in awake time asks nothing, so a sleep makes no row overdue (AD-12). `reopen` lists the owners
    whose last question closed while their rows are still overdue, so a second episode can be asked.
    `catching_up` lists the owners who still read their inbox by themselves: a question about their items
    waits, at most `CATCH_UP_LIMIT` past the first deadline.
    """
    actions: list[Action] = []
    for row in obligations:
        if not _overdue(row, settings, clock):
            continue
        done = tuple(
            record
            for record in done_actions.get(row.key, ())
            if (at := _moment(record.time)) is not None and at >= row.opened_at
        )
        rings = [record for record in done if record.fields.get("action") == RERING]
        health_done = any(record.fields.get("action") == HEALTH for record in done)
        deadline = row.deadline
        if len(rings) < settings.rering_cap:
            if _ring_spaced(rings, clock):
                actions.append(Action(row.key, RERING, len(rings) + 1, deadline))
        elif not health_done:
            actions.append(Action(row.key, HEALTH, settings.rering_cap, deadline))
        if (
            len(rings) >= settings.rering_cap
            and health_done
            and (row.owner in reopen or not any(record.fields.get("action") == ESCALATION for record in done))
            and _escalation_due(deadline, settings, clock)
            and not (
                row.key.startswith(ITEM_KEY)
                and row.owner in catching_up
                and _may_catch_up(row, settings, clock)
            )
        ):
            actions.append(Action(row.key, ESCALATION, len(rings), deadline))
    return tuple(actions)


def _may_catch_up(row: Obligation, settings: TimeoutSettings, clock) -> bool:
    """The limit counts from the row's own start: each unsettled turn moves its deadline."""
    limit = timedelta(minutes=settings.item_outcome_wait_min) + CATCH_UP_LIMIT
    return clock.awake_since(row.clock_start).total_seconds < limit.total_seconds()


def owners_catching_up(
    records_by_log: Mapping[str, Sequence[Record]],
    sessions: Iterable[Session],
    settings: TimeoutSettings,
    clock,
) -> frozenset[str]:
    """The owners at work, and the ones idle for less than `deaf_wake_min`, when a wake counts as unanswered.

    No doorbell rings in a busy session, and a helper in the background keeps a session busy for an hour. The
    User cannot speed that up. A crashed session keeps its last status in the registry, so a launch whose end
    is recorded reads nothing any more.
    """
    ended = {
        record.request_id
        for records in records_by_log.values()
        for record in records
        if record.kind == SESSION_ENDED
    }
    return frozenset(
        session.agent_id
        for session in sessions
        if session_end_request_id(session) not in ended
        and (
            session.status is SessionStatus.BUSY
            or (
                session.status is SessionStatus.IDLE
                and clock.awake_since(session.last_stop_at or session.started_at).total_seconds
                < settings.deaf_wake_min * 60
            )
        )
    )


def obligation_problems(
    health_problems: Iterable[HealthProblem], obligation_records: Sequence[Record]
) -> tuple[Problem, ...]:
    """The `obligation-overdue` problems of the open health problems the sweep raised.

    `registry/health.json` names the problem key as `runner:obligation:<key>`, so the subject is the
    obligation key. A problem whose record is gone is left out, because no row can route it.
    """
    raised = {
        record.fields.get("obligation")
        for record in obligation_records
        if record.kind == OBLIGATION_RECORD and record.fields.get("action") == HEALTH
    }
    return tuple(
        Problem(OBLIGATION_OVERDUE, key, problem.message)
        for problem in health_problems
        if problem.key.startswith(OBLIGATION_KEY)
        and (key := problem.key.removeprefix(OBLIGATION_KEY)) in raised
    )


def addressed_to_operations(obligation_records: Iterable[Record]) -> frozenset[str]:
    """The obligation keys the Delivery Manager owns, so their digest item goes to the Operations Director.

    The DM may be the stalled owner, and an item in its own inbox would wait with it. The newest record of
    each key decides, because a restart writes the same owner again.
    """
    owners: dict[str, str] = {}
    for record in obligation_records:
        if record.kind != OBLIGATION_RECORD:
            continue
        key = record.fields.get("obligation")
        owner = record.fields.get("owner")
        if isinstance(key, str) and isinstance(owner, str):
            owners[key] = owner
    return frozenset(key for key, owner in owners.items() if owner == DELIVERY_MANAGER)


def _item_rows(
    records_by_log: Mapping[str, Sequence[Record]], settings: TimeoutSettings, sessions: tuple[Session, ...]
) -> list[Obligation]:
    """One row per inbox item still waiting for its owner's outcome, keyed `item:<item id>`.

    An Agent of a closed Lab has no session left to answer, so its items open no row. A Lab Agent between
    two sessions cannot answer either: its item opens a row again when its next session starts, and the
    deadline counts from that start. A stop notice of an earlier session asks nothing of this one.
    """
    all_records = [record for records in records_by_log.values() for record in records]
    closed = closed_labs(records_by_log.get(LABS, ()))
    rows: list[Obligation] = []
    for path, records in records_by_log.items():
        owner = _agent_of(path, "inbox.jsonl")
        if owner is None or _lab_of(owner) in closed:
            continue
        session = next((entry for entry in sessions if entry.agent_id == owner), None)
        in_lab = _lab_of(owner) is not None
        if in_lab and session is None:
            continue
        acked = _acked(records)
        for item in records:
            if item.kind != ITEM:
                continue
            if _runner_reminder(item):
                continue
            to = item.fields.get("to")
            if not isinstance(to, str) or not to:
                continue
            opened_at = _moment(item.time)
            if opened_at is None:
                continue
            if session is not None and is_stale_shutdown(item, session.session_id, session.started_at):
                continue
            if _item_settled(item, acked.get(item.id), to, all_records, sessions):
                continue
            # `opened_at` stays: a later one would forget the rings whose request ids are already used.
            readable_at = max(opened_at, session.started_at) if in_lab else opened_at
            deadline = readable_at + timedelta(minutes=settings.item_outcome_wait_min)
            rows.append(
                Obligation(
                    f"{ITEM_KEY}{item.id}",
                    to,
                    item.id,
                    opened_at,
                    deadline,
                    settled_by=SETTLED_BY["item"],
                    summary=str(item.fields.get("summary") or ""),
                    item_kind=str(item.fields.get("item") or ""),
                    readable_at=readable_at,
                )
            )
    return rows


def _runner_reminder(item: Record) -> bool:
    """True for a reminder the sweep or the digest wrote, which opens no row: the tick re-wakes it (D16)."""
    return item.request_id.startswith(OBLIGATION_KEY) or item.request_id.startswith(f"{RUNNER}:health-item:")


def _item_settled(
    item: Record,
    ack: Record | None,
    owner: str,
    records: Sequence[Record],
    sessions: tuple[Session, ...],
) -> bool:
    """True on the item's ack, plus an outcome near or after it except for `notice` and `health` items.

    A stop notice asks for no outcome, so its ack is the whole answer. Every other item waits for a record
    the owner wrote after the ack, a `channel.message` from it (RD-14), or the owner's registry outcome
    mark after the ack, which is how a `pr open`, `comment` or `issue open` answer settles. An outcome
    between the item's arrival and the ack settles it too, inside `OUTCOME_BEFORE_ACK_WINDOW`.
    """
    if ack is None:
        return False
    if item.fields.get("item") in (NOTICE, HEALTH_ITEM):
        return True
    acked_at = _moment(ack.time)
    if acked_at is None:
        return False
    arrived_at = _moment(item.time)
    return any(
        _is_outcome(record, owner) and _answers(_moment(record.time), arrived_at, acked_at)
        for record in records
    ) or any(
        session.agent_id == owner and _answers(session.last_outcome_at, arrived_at, acked_at)
        for session in sessions
    )


def _answers(outcome_at: datetime | None, arrived_at: datetime | None, acked_at: datetime) -> bool:
    """True for an outcome after the ack, or one after the arrival and just before the ack."""
    if outcome_at is None:
        return False
    if outcome_at >= acked_at:
        return True
    return (
        arrived_at is not None
        and outcome_at > arrived_at
        and acked_at - outcome_at <= OUTCOME_BEFORE_ACK_WINDOW
    )


def _is_outcome(record: Record, owner: str) -> bool:
    """True when `record` is an outcome the owner wrote (RD-14); `agent_id` wins over the envelope."""
    if record.kind == "channel.message":
        return record.fields.get("from") == owner
    if owner_of(record) != owner:
        return False
    if record.kind == "turn.ended":
        return record.fields.get("next") == "none"
    return record.kind not in NOT_AN_OUTCOME


def owner_of(record: Record) -> str:
    """The Agent a record is about: its `agent_id` field wins, else the envelope `agent`."""
    agent_id = record.fields.get("agent_id")
    return agent_id if isinstance(agent_id, str) and agent_id else record.agent


def _run_rows(
    records_by_log: Mapping[str, Sequence[Record]],
    sessions: tuple[Session, ...],
    settings: TimeoutSettings,
    planned: frozenset[str] | None,
) -> list[Obligation]:
    """One row for the newest `run.state-changed` of each Story that still asks its owner for work.

    The end of a question about a parked Story opens a new row: its owner could not act while the User held
    the question, so the clock and the rings start there.
    """
    holdouts = _logs_with_suffix(records_by_log, "holdouts.jsonl")
    escalations = escalations_from(records_by_log.get(ESCALATIONS, ()))
    verdicts = {
        record.fields.get("sha")
        for records in records_by_log.values()
        for record in records
        if record.kind == VERDICT and isinstance(record.fields.get("sha"), str)
    }
    rows: list[Obligation] = []
    for path, records in records_by_log.items():
        story = _story_of(path)
        if story is None:
            continue
        moves = [record for record in records if record.kind == "run.state-changed"]
        if not moves:
            continue
        newest = moves[-1]
        opened_at = _moment(newest.time)
        if opened_at is None:
            continue
        state = _state(newest.fields.get("to"))
        run = Run.from_records(records)
        named = str(newest.fields.get("story_id") or story)
        # A parked Story the plan dropped cannot resume (`CF411`), so its owner has no step left to take.
        if state == RunState.PARKED and planned is not None and named not in planned:
            continue
        owner = _owner_of(state, run, newest, named, holdouts, sessions, escalations, verdicts)
        if owner is None:
            continue
        opened_by = newest.id
        deadline = _deadline_of(state, newest, holdouts, run, sessions, settings, named)
        if state == RunState.PARKED:
            asked = {question.id for question in _questions(escalations, named)}
            ended = _newest_end(records_by_log.get(ESCALATIONS, ()), asked)
            if ended is not None and ended[0] > opened_at:
                opened_at, opened_by = ended
                deadline = opened_at + timedelta(minutes=settings.parked_wait_min)
        rows.append(
            Obligation(
                f"run:{named}:{state}:{opened_by}",
                owner,
                opened_by,
                opened_at,
                deadline,
                story_id=named,
                settled_by=SETTLED_BY.get(str(state), ()),
            )
        )
    return rows


def _owner_of(
    state: RunState | None,
    run: Run,
    newest: Record,
    story: str,
    holdouts: Mapping[str, Sequence[Record]],
    sessions: tuple[Session, ...],
    escalations,
    verdicts: set[object],
) -> str | None:
    """The Agent that must act next in this state, or None when no row opens."""
    if state == RunState.CLAIMED:
        return DELIVERY_MANAGER
    if state == RunState.VALIDATING:
        return _validating_owner(newest, run, story, holdouts, sessions, escalations)
    if state == RunState.REVIEWING:
        sha = _sha(newest, run)
        if sha is not None and sha in verdicts:
            return None
        return Role.REVIEW_LEAD.value
    if state == RunState.GRADING:
        return DELIVERY_MANAGER
    if state == RunState.PARKED:
        if _open_escalation(escalations, story):
            return None
        return DELIVERY_MANAGER
    return None


def _validating_owner(
    newest: Record,
    run: Run,
    story: str,
    holdouts: Mapping[str, Sequence[Record]],
    sessions: tuple[Session, ...],
    escalations,
) -> str | None:
    """The App Validator until its results are in and its session is idle; then the Delivery Manager (R10)."""
    if run.lab_id is None:
        logger.warning("%s: a validating move names no Lab; no obligation row", story)
        return None
    validator = f"{run.lab_id}-{Role.VALIDATOR.value}"
    sha = _sha(newest, run)
    results = [
        record
        for record in holdouts.get(story, ())
        if record.kind == HOLDOUT_RESULT and sha is not None and record.fields.get("sha") == sha
    ]
    if results and _idle(validator, sessions):
        if _open_escalation(escalations, story):
            return None
        return DELIVERY_MANAGER
    return validator


def _deadline_of(
    state: RunState | None,
    newest: Record,
    holdouts: Mapping[str, Sequence[Record]],
    run: Run,
    sessions: tuple[Session, ...],
    settings: TimeoutSettings,
    story: str,
) -> datetime | None:
    """The deadline of a state row, from the table in `obligations.md`."""
    opened_at = _moment(newest.time)
    if opened_at is None:
        return None
    if state == RunState.CLAIMED:
        return opened_at + timedelta(minutes=settings.claim_wait_min)
    if state == RunState.VALIDATING:
        return _validating_deadline(newest, run, holdouts, sessions, settings, story)
    if state == RunState.REVIEWING:
        return opened_at + timedelta(minutes=settings.review_verdict_wait_min)
    if state == RunState.GRADING:
        return opened_at + timedelta(minutes=settings.grade_wait_min)
    if state == RunState.PARKED:
        return opened_at + timedelta(minutes=settings.parked_wait_min)
    return None


def _validating_deadline(
    newest: Record,
    run: Run,
    holdouts: Mapping[str, Sequence[Record]],
    sessions: tuple[Session, ...],
    settings: TimeoutSettings,
    story: str,
) -> datetime | None:
    opened_at = _moment(newest.time)
    if opened_at is None:
        return None
    validator = f"{run.lab_id}-{Role.VALIDATOR.value}" if run.lab_id else Role.VALIDATOR.value
    sha = _sha(newest, run)
    results = [
        _moment(record.time)
        for record in holdouts.get(story, ())
        if record.kind == HOLDOUT_RESULT and sha is not None and record.fields.get("sha") == sha
    ]
    moments = [moment for moment in results if moment is not None]
    if moments and _idle(validator, sessions):
        return max(moments) + timedelta(minutes=settings.review_wait_min)
    return opened_at + timedelta(minutes=settings.busy_no_progress_min)


def _building_rows(
    records_by_log: Mapping[str, Sequence[Record]], settings: TimeoutSettings
) -> list[Obligation]:
    """One row for the newest `branch.pushed` of a Story whose `sha` has no `run.build-result` (A6)."""
    pushes = records_by_log.get(PUSHES, ())
    states = {
        story: records
        for path, records in records_by_log.items()
        if PurePosixPath(path).name == "state.jsonl" and (story := _story_of(path))
    }
    newest_by_story: dict[str, Record] = {}
    for record in pushes:
        story = record.fields.get("story_id") if record.kind == BRANCH_PUSHED else None
        if isinstance(story, str) and story:
            newest_by_story[story] = record
    rows: list[Obligation] = []
    for story, push in newest_by_story.items():
        sha = push.fields.get("sha")
        if not isinstance(sha, str) or not sha:
            continue
        state = states.get(story)
        if state is None:
            logger.warning("%s: a branch.pushed record has no state log; no building row", story)
            continue
        newest = _newest_move(state)
        if newest is None:
            logger.warning("%s: the state log holds no move; no building row", story)
            continue
        if any(record.kind == BUILD_RESULT and record.fields.get("head") == sha for record in state):
            continue
        if _state(newest.fields.get("to")) not in (RunState.CLAIMED, RunState.BUILDING):
            continue
        run = Run.from_records(state)
        if run.lab_id is None:
            logger.warning("%s: a branch.pushed record names no Lab; no building row", story)
            continue
        pushed_at = _moment(push.time)
        moved_at = _moment(newest.time)
        opened_at = max(pushed_at, moved_at) if pushed_at and moved_at else pushed_at or moved_at
        if opened_at is None:
            logger.warning("%s: a branch.pushed record has no readable time; no building row", story)
            continue
        deadline = opened_at + timedelta(minutes=settings.build_result_wait_min)
        rows.append(
            Obligation(
                f"run:{story}:building:{push.id}",
                f"{run.lab_id}-{Role.DEV.value}",
                push.id,
                opened_at,
                deadline,
                story_id=story,
                settled_by=SETTLED_BY["building"],
            )
        )
    return rows


def _plan_rows(
    records_by_log: Mapping[str, Sequence[Record]],
    settings: TimeoutSettings,
    repo: str,
) -> list[Obligation]:
    """One row for a repo with no plan at `staging`'s head and no Plan push since the current session.

    The window opens at the oldest `session.started` of the PO's newest session id: a resume, a restart or
    a `/clear` (which writes a start for the new id) keeps that id and the window, while a new PO session
    opens a new one. An earlier session and its push cannot anchor or settle it. A start with no readable
    time or no session id is dropped, as a legacy or hand-edited line.
    """
    starts = [
        (moment, record)
        for path, records in records_by_log.items()
        if _agent_of(path, "sessions.jsonl") == Role.PO.value
        for record in records
        if record.kind == "session.started"
        and isinstance(record.fields.get("session_id"), str)
        and record.fields["session_id"]
        and (moment := _moment(record.time)) is not None
    ]
    if not starts:
        return []
    newest_at = max(moment for moment, _ in starts)
    current = next(record for moment, record in reversed(starts) if moment == newest_at).fields["session_id"]
    window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
    opened_at, opened = min(window, key=lambda pair: pair[0])
    if _plan_settled(records_by_log, opened_at):
        return []
    return [
        Obligation(
            f"plan:{repo}",
            Role.PO.value,
            opened.id,
            opened_at,
            opened_at + timedelta(minutes=settings.plan_wait_min),
            settled_by=SETTLED_BY["plan"],
            summary=(
                "No plan exists at `staging`'s head and no Plan branch was pushed since "
                f"{opened_at:%Y-%m-%dT%H:%MZ}."
            ),
        )
    ]


def _plan_settled(records_by_log: Mapping[str, Sequence[Record]], since: datetime) -> bool:
    """True when a `plan/` branch was pushed, or a split decision recorded, at or after `since`."""
    for record in records_by_log.get(PUSHES, ()):
        branch = record.fields.get("branch")
        if record.kind == BRANCH_PUSHED and isinstance(branch, str) and branch.startswith(PLAN_PREFIX):
            at = _moment(record.time)
            if at is not None and at >= since:
                return True
    for record in records_by_log.get(DECISIONS_LOG, ()):
        if record.kind == DECISION and record.fields.get("subject") in PLAN_SUBJECTS:
            at = _moment(record.time)
            if at is not None and at >= since:
                return True
    return False


def _newest_move(state: Sequence[Record] | None) -> Record | None:
    """The newest `run.state-changed` of a Story's state log, or None when the log is absent or empty."""
    if state is None:
        return None
    moves = [record for record in state if record.kind == "run.state-changed"]
    return moves[-1] if moves else None


def _with_unsettled_turns(
    rows: tuple[Obligation, ...], records_by_log: Mapping[str, Sequence[Record]]
) -> tuple[Obligation, ...]:
    """Set every row an Agent owns to overdue at the time its turn ended `unsettled` (AC 4, RD-15)."""
    turns = [
        (owner_of(record), _moment(record.time))
        for path, records in records_by_log.items()
        if PurePosixPath(path).name == TURNS
        for record in records
        if record.kind == "turn.ended" and record.fields.get("next") == "unsettled"
    ]
    if not turns:
        return rows
    changed: list[Obligation] = []
    for row in rows:
        deadline = row.deadline
        for agent, at in turns:
            if isinstance(agent, str) and at is not None and row.owner == agent and at > row.clock_start:
                deadline = at
        changed.append(replace(row, deadline=deadline) if deadline != row.deadline else row)
    return tuple(changed)


def overdue_rows(obligations: Iterable[Obligation], settings: TimeoutSettings, clock) -> frozenset[str]:
    """Every row past its deadline in awake time, whether or not it has an action this pass.

    The sweep names all of them in one owner question, so a row still inside its ring window or waiting
    for the next loop is not lost from the question (AC 4).
    """
    return frozenset(row.key for row in obligations if _overdue(row, settings, clock))


def _overdue(row: Obligation, settings: TimeoutSettings, clock) -> bool:
    return (
        clock.awake_since(row.clock_start).total_seconds >= (row.deadline - row.clock_start).total_seconds()
    )


def _ring_spaced(rings: Sequence[Record], clock) -> bool:
    if not rings:
        return True
    last = _moment(rings[-1].time)
    if last is None:
        return True
    return clock.awake_since(last).total_seconds >= RUNNER_LOOP_INTERVAL.total_seconds()


def _escalation_due(deadline: datetime, settings: TimeoutSettings, clock) -> bool:
    return clock.awake_since(deadline).total_seconds >= settings.escalate_after_min * 60


def _acked(records: Sequence[Record]) -> dict[str, Record]:
    """The newest `inbox.acked` record that names each item id."""
    acked: dict[str, Record] = {}
    for record in records:
        if record.kind != ACKED:
            continue
        for item_id in record.fields.get("items", ()):
            if isinstance(item_id, str):
                acked[item_id] = record
    return acked


def _logs_with_suffix(
    records_by_log: Mapping[str, Sequence[Record]], suffix: str
) -> dict[str, Sequence[Record]]:
    return {
        story: records
        for path, records in records_by_log.items()
        if PurePosixPath(path).name == suffix and (story := _story_of(path)) is not None
    }


def _agent_of(path: str, file_name: str) -> str | None:
    path_name = PurePosixPath(path)
    if path_name.name != file_name:
        return None
    return path_name.parent.name or None


def _lab_of(agent_id: str) -> str | None:
    """The Lab id of a Lab Agent; None for any other Agent."""
    match = LAB_AGENT.fullmatch(agent_id)
    return f"lab-{match.group(1)}" if match is not None else None


def _story_of(path: str) -> str | None:
    """The Story id of a `runs/<story>/...` log path; None for any other path."""
    parts = PurePosixPath(path).parts
    if len(parts) < 3 or parts[0] != "runs":
        return None
    return parts[1] or None


def _state(value: object) -> RunState | None:
    try:
        return RunState(value)
    except ValueError:
        return None


def _sha(record: Record, run: Run) -> str | None:
    sha = record.fields.get("sha")
    if isinstance(sha, str) and sha:
        return sha
    return run.sha


def _idle(agent_id: str, sessions: tuple[Session, ...]) -> bool:
    session = next((entry for entry in sessions if entry.agent_id == agent_id), None)
    return session is None or session.status is SessionStatus.IDLE


def _open_escalation(escalations, story: str) -> bool:
    """True when the User holds a question about the Story."""
    return any(escalation.is_open for escalation in _questions(escalations, story))


def _newest_end(records: Sequence[Record], asked: set[str]) -> tuple[datetime, str] | None:
    """The time and the record id of the newest end among the questions `asked`.

    A question ends once, at its first answer, used default or close. A later answer to it gives no new time,
    or an owner who notes answers again and again would never be reported.
    """
    ends: dict[str, tuple[datetime, str]] = {}
    for record in records:
        question = record.fields.get("escalation_id")
        at = _moment(record.time)
        if record.kind not in (ANSWERED, DEFAULT_USED, CLOSED) or question not in asked or at is None:
            continue
        ends[question] = min(ends.get(question, (at, record.id)), (at, record.id))
    return max(ends.values(), default=None)


def _questions(escalations, story: str) -> list:
    """The questions to the User about the Story, open or ended.

    The sweep's own question about a late owner names the Story too, but it settles nothing: counted here,
    it would hide the late row, close as caught up, and open again in the next loop.
    """
    return [
        escalation
        for escalation in escalations
        if escalation.story_id == story and not escalation.request_id.startswith(OWNER_ESCALATION_KEY)
    ]


def _moment(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    # Every writer stamps an offset; a naive legacy line is read as UTC, not left to raise in the clock.
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
