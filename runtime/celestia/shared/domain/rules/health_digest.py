"""FR-27: the checks of the 15-minute health digest, and the records it writes.

The runner reads `.factory/` and two read-only outside calls; these rules turn what it read into problems
and decide when a digest is due. A problem is `(check, subject)`: the pair dedupes, and the pair tells a
later digest what is new.
"""

import hashlib
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import datetime

from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.constants.timings import (
    HEALTH_DIGEST_INTERVAL,
    HEALTH_REMINDER_INTERVAL,
    HEALTH_STALL_WINDOW,
)
from celestia.shared.domain.entities.help_request import HelpRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.inbox import ITEM, SUMMARY_LIMIT, summary
from celestia.shared.domain.rules.lesson_evidence import PASSING
from celestia.shared.domain.rules.live_session import is_live, live_dev_session
from celestia.shared.domain.rules.review_packet import newest_checks
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.health_problem import HealthProblem

HEALTH_DIGEST = "health.digest"
STUCK_LAB = "stuck-lab"
STALE_CLAIM = "stale-claim"
STAGING_FAILING = "staging-failing"
DEPENDENCY_CHANGED = "dependency-changed"
BLOCKED_SESSION = "blocked-session"
DEAF_SESSION = "deaf-session"
HUNG_SESSION = "hung-session"
DEPENDENCY_KEY = "plan:depends-on:"
DEAF_SESSION_KEY = "deaf-session:"
RESTART_LIMIT_KEY = "session-restart-limit:"
DEPENDENCY_UNREADABLE = "plan:depends-on-unreadable"
HEALTH_PROBLEM = "health-problem"
CLAUDE_LOGIN = "claude-login"
OBLIGATION_OVERDUE = "obligation-overdue"
OBLIGATION_KEY = "runner:obligation:"
REQUEST_ID_LIMIT = 128
HEALTH_ITEM = "health"
MESSAGE_ITEM = "message"
RUNNER = "runner"
EARLY_DIGEST_PREFIX = f"{RUNNER}:health-early:"
DELIVERY_MANAGER = Role.DELIVERY_MANAGER.value
OPERATIONS_DIRECTOR = Role.OPERATIONS_DIRECTOR.value
DEV_AGENT = Role.DEV.value
VALIDATOR_AGENT = Role.VALIDATOR.value
BUILD_RESULT = "run.build-result"
IN_REVIEW = "in-review"
# The recorded problems that may stay quiet after the ack: no session is reported as stopped or missing.
QUIET_SUBJECTS = ("battery", "blueprint:drift", "dm-recipient", "origin/staging")
QUIET_SUBJECT_PREFIXES = ("timer:", "worktree-stale:")
DIGEST_FOUND = "Health digest found "
DID_NOT_READ = " did not read: "
# A full check of a Story runs silently in the background for up to 19 minutes and ends without help. Of 157
# silent stretches a warning named, 39 lasted longer than 10 minutes and 3 longer than 20.
COMMAND_LIMIT_MIN = 20
# A count that grows while one fault stands; the fault is the same one.
_GROWING_COUNT = re.compile(r"\b\d+ (?=times in a row)")


@dataclass(frozen=True)
class Problem:
    """One thing the digest found: `check` names the rule, `subject` the Story, check or key it is about."""

    check: str
    subject: str
    detail: str


@dataclass(frozen=True)
class ChildProcess:
    """The oldest child of one Agent: its command line, and how long it has run when `ps` answered."""

    command: str
    age_seconds: int | None


def stuck_labs(
    logs: Iterable[Sequence[Record]],
    sessions: Iterable[Session],
    locks: SessionLockApi,
    process: ProcessApi,
    clock: ClockApi,
) -> tuple[Problem, ...]:
    """Every `building` run whose live Dev Agent wrote nothing for the stall window.

    A Dev Agent that ends its turns without committing has no retry: `ReconcileRunsUseCase` leaves a run
    with a live Dev alone, so only this check tells the Delivery Manager that the Lab stopped moving.
    """
    entries = list(sessions)
    found: list[Problem] = []
    for records in logs:
        run = Run.from_records(records)
        if run.state is not RunState.BUILDING or run.lab_id is None:
            continue
        minutes = _stalled_minutes(records, clock)
        if minutes is None:
            continue
        agent_id = f"{run.lab_id}-{DEV_AGENT}"
        if live_dev_session(entries, run.story_id, agent_id, locks, process) is None:
            continue
        found.append(
            Problem(STUCK_LAB, run.story_id, f"building in {run.lab_id} with no record for {minutes} minutes")
        )
    return tuple(found)


def blocked_sessions(
    logs: Iterable[Sequence[Record]],
    sessions: Iterable[Session],
    locks: SessionLockApi,
    process: ProcessApi,
    help_requests: Iterable[HelpRequest],
) -> tuple[Problem, ...]:
    """Every Agent the run needs but no live session answers, and every Agent that waits for the User.

    A `building` run whose result is `in-review` hands the Story to the Lab's App Validator; while that
    session is absent nothing retries the hand-off, so the Story silently waits. A `waiting` Agent is the
    User's turn, and the Delivery Manager must see it as one problem rather than infer it from a still
    inbox. A help request to an Agent with no live session is the same kind of wait.
    """
    entries = list(sessions)
    found: list[Problem] = []
    for records in logs:
        run = Run.from_records(records)
        if run.state is not RunState.BUILDING or run.lab_id is None:
            continue
        if not _in_review_result(records):
            continue
        owner = f"{run.lab_id}-{VALIDATOR_AGENT}"
        if _live_agent(entries, owner, locks, process) is None:
            found.append(
                Problem(
                    STUCK_LAB,
                    run.story_id,
                    f"Story {run.story_id} at building in {run.lab_id} with an in-review result; "
                    f"no live {owner}",
                )
            )
    for session in entries:
        if session.status in (SessionStatus.BLOCKED, SessionStatus.WAITING) and is_live(
            session, locks, process
        ):
            found.append(Problem(BLOCKED_SESSION, session.agent_id, "waiting for the User"))
    found.extend(unanswered_help_requests(help_requests, entries, locks, process))
    return tuple(found)


def unanswered_help_requests(
    help_requests: Iterable[HelpRequest],
    sessions: Iterable[Session],
    locks: SessionLockApi,
    process: ProcessApi,
) -> tuple[Problem, ...]:
    """Every open Help Request whose helper has no live session; the subject is the missing helper."""
    entries = list(sessions)
    return tuple(
        Problem(
            HEALTH_PROBLEM,
            f"{helper}:{request.id}",
            f"{helper}: help request {request.id} has no live session",
        )
        for request in help_requests
        if request.is_open
        for helper in request.helpers
        if _live_agent(entries, helper, locks, process) is None
    )


def unanswered_messages(
    sessions: Iterable[Session],
    unacked_by_agent: Mapping[str, Sequence[Record]],
    locks: SessionLockApi,
    process: ProcessApi,
) -> tuple[Problem, ...]:
    """Every unacked `message` item whose Agent has no live session; one row per item.

    A Channel post writes a `message` item, and a stopped Agent leaves it unread with no wake. The row is
    keyed by the Agent and the item so two messages to one gone Agent stay two rows.
    """
    entries = list(sessions)
    return tuple(
        Problem(
            HEALTH_PROBLEM,
            f"{session.agent_id}:{item.id}",
            f"{session.agent_id}: message item {item.id} waits; no live session",
        )
        for session in entries
        if not is_live(session, locks, process)
        for item in unacked_by_agent.get(session.agent_id, ())
        if item.fields.get("item") == MESSAGE_ITEM
    )


def hung_sessions(
    sessions: Iterable[Session],
    unacked_by_agent: Mapping[str, Sequence[Record]],
    last_growth: Mapping[str, datetime | None],
    child_processes: Mapping[str, ChildProcess | None],
    clock: ClockApi,
    minutes: int,
) -> tuple[Problem, ...]:
    """Every `busy` Agent that made no progress for the limit, when a command or an unacked item waits.

    Progress is a new line of the session or of a helper. The silent time runs from the last one, or from
    the session's own start, in awake time, so a sleep or a fresh relaunch is never blamed on the Agent.
    The limit is `minutes`, or `COMMAND_LIMIT_MIN` when that is longer and a child command runs. The first
    shape is a command that has itself run for the limit, such as a DM busy on a shell, also when it started
    later in the silent time; an item that arrives in that time does not start the clock again. The second
    shape is an item that has waited in silence for the limit. An Agent with neither is not reported. Nothing
    is signalled: the report names the oldest item and the oldest child command so the Delivery Manager can
    act, and the wake rule stays as it is. A transcript that does not read counts as no growth, and a child
    with no readable age proves nothing.
    """
    found: list[Problem] = []
    for session in sessions:
        if session.status is not SessionStatus.BUSY:
            continue
        child = child_processes.get(session.agent_id)
        limit = minutes if child is None else max(minutes, COMMAND_LIMIT_MIN)
        growth = max(last_growth.get(session.agent_id) or session.started_at, session.started_at)
        silent = _awake_minutes(clock, growth)
        running = child.age_seconds // 60 if child is not None and child.age_seconds is not None else 0
        items = unacked_by_agent.get(session.agent_id, ())
        waited = _awake_minutes(clock, _moment(items[0].time) or session.started_at) if items else 0
        if silent < limit or max(running, waited) < limit:
            continue
        age = f", running {running} minutes" if child is not None and child.age_seconds is not None else ""
        found.append(
            Problem(
                HUNG_SESSION,
                session.agent_id,
                f"busy with no progress for {silent} minutes; "
                f"oldest item {items[0].id if items else 'none'}; "
                f"oldest child command{age}: {child.command if child is not None else 'none'}",
            )
        )
    return tuple(found)


def _awake_minutes(clock: ClockApi, since: datetime) -> int:
    return int(clock.awake_since(since).total_seconds // 60)


def problems_in(record: Record | None) -> tuple[Problem, ...]:
    """The problems an earlier digest named, so a loop pass can carry them forward unchanged."""
    return tuple(
        Problem(str(entry.get("check")), str(entry.get("subject")), str(entry.get("detail", "")))
        for entry in _problems_of(record)
    )


def unread_input(path: str, error: Exception) -> Problem:
    """One `health-problem` for an input that did not read: the Delivery Manager hears of it."""
    return Problem(HEALTH_PROBLEM, path, f"{path}{DID_NOT_READ}{error}")


def still_open(previous: Record | None, current: Sequence[Problem]) -> tuple[Problem, ...]:
    """The problems of the previous digest that an early one repeats: each that `current` still finds.

    `current` is every row an early pass reads again. It does not read `staging`, and a `dependency-changed`
    key is gone once its item is written, so those rows stay until the next scheduled digest. When an input
    of `current` did not read, a missing row proves nothing, and every problem stays. The exception is a
    failed read of an Agent's commands: it gives no row, so this digest can miss a `hung-session`.
    """
    carried = problems_in(previous)
    if any(map(_did_not_read, current)):
        return carried
    found = {(problem.check, problem.subject) for problem in current}
    return tuple(
        problem
        for problem in carried
        if (problem.check, problem.subject) in found
        or problem.check in (STAGING_FAILING, DEPENDENCY_CHANGED)
        or problem.subject == REMOTE_STAGING_BRANCH
    )


def stale_claims(
    logs: Iterable[Sequence[Record]],
    sessions: Iterable[Session],
    locks: SessionLockApi,
    process: ProcessApi,
    clock: ClockApi,
) -> tuple[Problem, ...]:
    """Every run past the stall window that claims a Lab it no longer holds, or holds one it gave up.

    A `claimed` run with no live Dev is one the dispatch keeps refusing; a `parked` run whose Dev still
    lives is the record and the process disagreeing. Nothing else retries either, so the Delivery Manager
    hears of both.
    """
    entries = list(sessions)
    found: list[Problem] = []
    for records in logs:
        run = Run.from_records(records)
        if run.state not in (RunState.CLAIMED, RunState.PARKED) or run.lab_id is None:
            continue
        minutes = _stalled_minutes(records, clock)
        if minutes is None:
            continue
        live = live_dev_session(entries, run.story_id, f"{run.lab_id}-{DEV_AGENT}", locks, process)
        if run.state is RunState.PARKED:
            if live is not None:
                found.append(
                    Problem(
                        STALE_CLAIM,
                        run.story_id,
                        f"parked, but its Dev Agent still runs; no record for {minutes} minutes",
                    )
                )
            continue
        if live is None:
            found.append(
                Problem(
                    STALE_CLAIM,
                    run.story_id,
                    f"claimed {minutes} minutes ago with no live Dev Agent session",
                )
            )
    return tuple(found)


def failing_checks(checks: Iterable[CheckRun]) -> tuple[Problem, ...]:
    """Every check of the `staging` SHA that finished and did not pass.

    An unfinished run holds no conclusion yet, and a skipped or neutral one is not a failure: both are
    left out, as `all_checks_passed` leaves them out.
    """
    return tuple(
        Problem(STAGING_FAILING, check.name, f"{check.name} ended {check.conclusion}")
        for check in newest_checks(checks)
        if check.conclusion is not None and check.conclusion not in PASSING
    )


def recorded_problems(problems: Iterable[HealthProblem]) -> tuple[Problem, ...]:
    """Every open problem of `registry/health.json`, except the keys that carry their own check.

    A `plan:depends-on:<id>` key has its own check, an `obligation-overdue` key has its own
    `obligation-overdue` row, the `claude-login` key has its own `claude-login` check, and a
    `deaf-session:<agent>` key is the `deaf-session` check, so reporting any of them here too would name one
    problem twice.
    """
    found: list[Problem] = []
    for problem in problems:
        if (
            problem.key.startswith(DEPENDENCY_KEY)
            or problem.key.startswith(DEPENDENCY_UNREADABLE)
            or problem.key.startswith(OBLIGATION_KEY)
        ):
            continue
        if problem.key == CLAUDE_LOGIN:
            found.append(Problem(CLAUDE_LOGIN, problem.key, problem.message))
            continue
        if problem.key.startswith(DEAF_SESSION_KEY):
            found.append(Problem(DEAF_SESSION, problem.key.removeprefix(DEAF_SESSION_KEY), problem.message))
            continue
        found.append(Problem(HEALTH_PROBLEM, problem.key, problem.message))
    return tuple(found)


def dependency_subject(key: str) -> str:
    """The Story id a `plan:depends-on:` key names; empty when the key carries none.

    The id is everything before the last `:` segment, so an id that holds a colon stays whole. A key
    written before the digest segment is a Story id alone.
    """
    rest = key.removeprefix(DEPENDENCY_KEY)
    return rest.rsplit(":", 1)[0] if ":" in rest else rest


def dependency_changed(problems: Iterable[HealthProblem]) -> tuple[Problem, ...]:
    """One `dependency-changed` per open `plan:depends-on:<story-id>:<digest>` key."""
    return tuple(
        Problem(DEPENDENCY_CHANGED, dependency_subject(problem.key), problem.message)
        for problem in problems
        if problem.key.startswith(DEPENDENCY_KEY)
    )


def dedupe(problems: Iterable[Problem]) -> tuple[Problem, ...]:
    """The problems in their first order, one per `(check, subject)`."""
    seen: set[tuple[str, str]] = set()
    kept: list[Problem] = []
    for problem in problems:
        key = (problem.check, problem.subject)
        if key in seen:
            continue
        seen.add(key)
        kept.append(problem)
    return tuple(kept)


def new_problems(
    previous: Record | None, current: Iterable[Problem], held: Iterable[Record] | None = ()
) -> tuple[Problem, ...]:
    """The problems `current` adds to the newest digest, and the set that decides the item and the wake.

    A problem the earlier digest already named rides its unacked item, which the tick rings again, so a
    second item each 15 minutes would only duplicate it. Once the Delivery Manager acks that item the
    problem has lost its messenger, so a still-broken problem is new again. `held` names the digests the
    Delivery Manager still has an unacked `health` item for; `None` means the inbox did not read, and
    then every problem the earlier digest named counts as held.
    """
    named = _keys(_problems_of(previous))
    still_held = named if held is None else {key for digest in held for key in _keys(_problems_of(digest))}
    return tuple(problem for problem in current if (problem.check, problem.subject) not in still_held)


def may_stay_quiet(problem: Problem) -> bool:
    """True for a recorded problem of a quiet kind; every other kind rings until it ends."""
    return problem.check == HEALTH_PROBLEM and (
        problem.subject in QUIET_SUBJECTS or problem.subject.startswith(QUIET_SUBJECT_PREFIXES)
    )


def already_told(
    problem: Problem, digests: Sequence[Record], items: Iterable[Record], clock: ClockApi
) -> bool:
    """True when the last item that names `problem` still tells the Delivery Manager how it stands now.

    An item points to a whole digest but names only the problems that were new, so the name counts. Since
    that digest the problem must stand in every one with the same detail; a growing count is no change. The
    item is too old after `HEALTH_REMINDER_INTERVAL` of awake time, and stays so until the next one.
    """
    naming = {item.fields.get("ref") for item in items if _names(item, problem)}
    known = _without_count(problem)
    for digest in reversed(digests):
        if known not in map(_without_count, problems_in(digest)):
            return False
        if digest.id in naming:
            moment = _moment(digest.time)
            return moment is not None and (
                clock.awake_since(moment).total_seconds < HEALTH_REMINDER_INTERVAL.total_seconds()
            )
    return False


def last_digest(records: Iterable[Record]) -> Record | None:
    """The newest `health.digest` of `health.jsonl`: the record that decides what is new."""
    digests = [record for record in records if record.kind == HEALTH_DIGEST]
    return digests[-1] if digests else None


def last_scheduled_digest(records: Iterable[Record]) -> Record | None:
    """The newest digest the 15-minute clock wrote; an early Agent-row write is not the clock.

    An early digest carries the earlier problems forward, so it still decides what is new; it must not
    move the 15-minute cadence that runs the four scheduled checks (W2).
    """
    digests = [
        record
        for record in records
        if record.kind == HEALTH_DIGEST and not record.request_id.startswith(EARLY_DIGEST_PREFIX)
    ]
    return digests[-1] if digests else None


def digest_due(previous: Record | None, clock: ClockApi) -> bool:
    """True when no scheduled digest exists, or one period of awake time passed since it.

    The clock is read here and never by a timer: awake time leaves out every logged sleep, so a Mac that
    slept through the window owes no digest (AD-12). A record whose `time` does not parse is treated as
    absent, so a bad line cannot stop every later digest.
    """
    if previous is None:
        return True
    moment = _moment(previous.time)
    if moment is None:
        return True
    awake = clock.awake_since(moment)
    return awake.total_seconds >= HEALTH_DIGEST_INTERVAL.total_seconds()


def digest_record(problems: Sequence[Problem], now: datetime, scheduled: bool = True) -> Record:
    """One `health.digest`: `ok` only when nothing is wrong, and its instant is the request id.

    The id carries microseconds, so two passes in one minute never share an idempotency key: a differing
    problem set would otherwise be refused as `CF104` and that digest lost. An early Agent-row write names
    `health-early`, so no later pass mistakes it for the 15-minute clock (W2).
    """
    fields = {"ok": not problems, "problems": [asdict(problem) for problem in problems]}
    name = "health" if scheduled else "health-early"
    return Record.create(RUNNER, HEALTH_DIGEST, f"{RUNNER}:{name}:{now:%Y-%m-%dT%H:%M:%S.%f}", fields, now)


def digest_item(problems: Sequence[Problem], digest: Record, now: datetime) -> Record:
    """One `health` item for the Delivery Manager: it names the digest and every problem that is new."""
    text = DIGEST_FOUND + "; ".join(f"{problem.check} {problem.subject}" for problem in problems)
    fields = {"to": DELIVERY_MANAGER, "item": HEALTH_ITEM, "ref": digest.id, "summary": summary(text)}
    return Record.create(RUNNER, ITEM, f"{RUNNER}:health-item:{digest.id}", fields, now)


def digest_items(
    problems: Sequence[Problem], digest: Record, now: datetime, to_operations: Iterable[str]
) -> tuple[Record, ...]:
    """The digest's items: one for the Delivery Manager, and one per DM-owned obligation for the OD.

    Every problem not addressed to operations rides the DM's single item, as before. A DM-owned obligation
    gets its own item in the Operations Director's inbox, keyed by the obligation key and the digest, so a
    replay writes it once and a stalled DM never holds its own reminder.
    """
    operations = frozenset(to_operations)
    delivered = [problem for problem in problems if problem.subject not in operations]
    items: list[Record] = []
    if delivered:
        items.append(digest_item(delivered, digest, now))
    subjects = dict.fromkeys(problem.subject for problem in problems if problem.subject in operations)
    for subject in subjects:
        named = [problem for problem in problems if problem.subject == subject]
        text = DIGEST_FOUND + "; ".join(f"{problem.check} {problem.subject}" for problem in named)
        fields = {
            "to": OPERATIONS_DIRECTOR,
            "item": HEALTH_ITEM,
            "ref": digest.id,
            "summary": summary(text),
        }
        request_id = request_key(subject, f"health-item:{digest.id}")
        items.append(Record.create(RUNNER, ITEM, request_id, fields, now))
    return tuple(items)


def request_key(key: str, suffix: str) -> str:
    """The idempotency key of one obligation write, never longer than the schema's 128 characters.

    The full obligation key stays in the record's `obligation` field. When the readable key would exceed
    the request-id limit, a 32-character SHA-256 of the key and suffix stands in for both, so the id is
    deterministic and a retry computes the same one.
    """
    readable = f"{OBLIGATION_KEY}{key}:{suffix}"
    if len(readable) <= REQUEST_ID_LIMIT:
        return readable
    digest = hashlib.sha256(f"{key}:{suffix}".encode()).hexdigest()[:32]
    shortened = f"{OBLIGATION_KEY}{digest}"
    assert len(shortened) <= REQUEST_ID_LIMIT
    return shortened


def _live_agent(
    sessions: Iterable[Session], agent_id: str, locks: SessionLockApi, process: ProcessApi
) -> Session | None:
    """The live session of one Agent id, or None; a shared Role and a Lab member read the same way."""
    return next(
        (
            session
            for session in sessions
            if session.agent_id == agent_id and is_live(session, locks, process)
        ),
        None,
    )


def _in_review_result(records: Sequence[Record]) -> bool:
    """True when the attempt's newest `run.build-result` after its claim says `in-review`."""
    claimed, result = False, None
    for record in records:
        if record.kind == "run.state-changed" and record.fields.get("to") == "claimed":
            claimed, result = True, None
        elif record.kind == BUILD_RESULT and claimed:
            result = record.fields.get("status")
    return result == IN_REVIEW


def _stalled_minutes(records: Sequence[Record], clock: ClockApi) -> int | None:
    """The whole awake minutes since this run log's newest record, or None while the stall window is open.

    Awake time, not wall time: a Mac that slept over 30 minutes must not turn every live Lab into
    `stuck-lab` and every parked run into `stale-claim` (AD-12). A newest record whose `time` does not
    parse is treated as absent, so the run is not checked rather than the digest lost.
    """
    moment = _moment(records[-1].time)
    if moment is None:
        return None
    stalled = clock.awake_since(moment)
    if stalled.total_seconds < HEALTH_STALL_WINDOW.total_seconds():
        return None
    return int(stalled.total_seconds // 60)


def _moment(text: str) -> datetime | None:
    """The wall time a record names; None when the text is not a time."""
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _did_not_read(problem: Problem) -> bool:
    return problem.check == HEALTH_PROBLEM and problem.detail.startswith(f"{problem.subject}{DID_NOT_READ}")


def _names(item: Record, problem: Problem) -> bool:
    """Whether the summary of a `health` item names `problem`; a name the limit cut does not count."""
    text = str(item.fields.get("summary", ""))
    if item.fields.get("item") != HEALTH_ITEM or not text.startswith(DIGEST_FOUND):
        return False
    names = text.removeprefix(DIGEST_FOUND).split("; ")
    if len(text) >= SUMMARY_LIMIT:
        names.pop()
    return f"{problem.check} {problem.subject}" in names


def _without_count(problem: Problem) -> Problem:
    """`problem` with no failure count in its detail: the count grows in each loop of the same fault."""
    return replace(problem, detail=_GROWING_COUNT.sub("", problem.detail))


def _keys(problems: Iterable[dict[str, str]]) -> set[tuple[str | None, str | None]]:
    """The `(check, subject)` pairs a digest named: the pair that decides whether a problem is new."""
    return {(entry.get("check"), entry.get("subject")) for entry in problems}


def _problems_of(record: Record | None) -> Sequence[dict[str, str]]:
    """The problems an earlier digest recorded; an absent digest named none."""
    if record is None:
        return ()
    return record.fields.get("problems", ())
