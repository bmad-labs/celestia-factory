"""FR-27: the 15-minute health digest, gated by the newest `health.digest` record."""

import logging
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from celestia.modules.clocks.models.requests.run_health_digest_request import (
    RunHealthDigestRequest,
)
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.transcript_repository import TranscriptRepository
from celestia.shared.domain.rules.health_digest import (
    DELIVERY_MANAGER,
    DEPENDENCY_CHANGED,
    DEPENDENCY_KEY,
    HEALTH_ITEM,
    OPERATIONS_DIRECTOR,
    ChildProcess,
    Problem,
    already_told,
    blocked_sessions,
    dedupe,
    dependency_changed,
    dependency_subject,
    digest_due,
    digest_items,
    digest_record,
    failing_checks,
    hung_sessions,
    last_digest,
    last_scheduled_digest,
    may_stay_quiet,
    new_problems,
    recorded_problems,
    request_key,
    stale_claims,
    still_open,
    stuck_labs,
    unanswered_messages,
    unread_input,
)
from celestia.shared.domain.rules.help_ladder import HELP_LOG, requests_from
from celestia.shared.domain.rules.inbox import inbox_log, unacked
from celestia.shared.domain.rules.lab_slot import live_labs
from celestia.shared.domain.rules.live_session import is_live
from celestia.shared.domain.rules.obligations import (
    addressed_to_operations,
    obligation_problems,
)
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

HEALTH = "health.jsonl"
LABS = "labs.jsonl"
RUN_STATES = "runs/*/state.jsonl"
SESSIONS = "registry/sessions.json"
RECORDED = "registry/health.json"
OBLIGATIONS = "obligations.jsonl"
# The child Claude Code keeps while it works, so the Mac stays awake; it is no command of the Agent.
KEEP_AWAKE = "caffeinate -i -t 300"


class RunHealthDigestUseCase:
    """`loop`: one `health.digest` every 15 awake minutes, and the Delivery Manager only on a new problem.

    The scheduled record is the clock (AD-12): the gate reads the newest non-early `health.digest` and
    asks for the awake time since it, so no process timer runs and a sleep owes no digest. Five scheduled
    checks answer at that cadence; the Agent rows answer every loop, so a stranded owner or a waiting
    Agent shows in one minute, and an early write carries the earlier problems that still stand forward
    without moving the 15-minute gate. A read that fails adds one `health-problem` naming the input, so the
    Delivery Manager hears of the fault and the digest still lands. A problem that the previous digest named
    rides its unacked item, which the tick rings again, so only a new problem writes an item and a wake. Once
    that item is acked, a problem that still stands writes its next item at the next scheduled digest;
    so does one that healed and came back in between. A problem of a quiet kind waits after the ack until
    its detail changes or a reminder is due.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        health: HealthProblemRepository,
        git: GitApi,
        app_token: AppTokenApi,
        github: GitHubApi,
        locks: SessionLockApi,
        process: ProcessApi,
        bus: CommandBus,
        clock: ClockApi,
        gate: Path,
        config: ConfigRepository,
        transcripts: TranscriptRepository,
    ) -> None:
        self._records = records
        self._registry = registry
        self._health = health
        self._git = git
        self._app_token = app_token
        self._github = github
        self._locks = locks
        self._process = process
        self._bus = bus
        self._clock = clock
        self._gate = gate
        self._config = config
        self._transcripts = transcripts

    def execute(self, request: RunHealthDigestRequest) -> ClockResponse:
        now = self._clock.now()
        digests, unreadable = self._read(HEALTH)
        previous = last_digest(digests)
        scheduled = last_scheduled_digest(digests)
        health_problems, health_error = self._health_read()
        agents = dedupe(self._agent_rows(health_problems))
        held, operations_reachable = self._held(digests)
        if not digest_due(scheduled, self._clock):
            # Only the Agent rows were re-read, so only they may become a new item: a scheduled problem
            # that healed or was acked waits for the next scheduled digest to prove it still stands (W2).
            # An acked Agent row that still stands waits for it too: a ring in each loop costs a turn a
            # minute and tells the Delivery Manager nothing new.
            new = new_problems(previous, _fresh(previous, agents, held), None)
            if not new:
                return ClockResponse(())
            _, obligations_unread = self._read(OBLIGATIONS)
            recorded = recorded_problems(health_problems) if health_error is None else (health_error,)
            current = (*agents, *self._runs(), *recorded, *obligations_unread)
            problems = dedupe((*agents, *still_open(previous, current)))
            return self._write(
                problems, now, scheduled=False, new=new, operations_reachable=operations_reachable
            )
        problems = dedupe(
            (
                *unreadable,
                *agents,
                *self._runs(),
                *self._staging(),
                *self._recorded(health_problems, health_error),
            )
        )
        return self._write(
            problems,
            now,
            scheduled=True,
            new=self._not_told(_fresh(previous, problems, held), digests),
            operations_reachable=operations_reachable,
        )

    def _not_told(self, problems: tuple[Problem, ...], digests: Sequence[Record]) -> tuple[Problem, ...]:
        """`problems` without each quiet one the Delivery Manager was told as it stands now.

        An inbox that does not read keeps nothing quiet.
        """
        items, _ = self._read(inbox_log(DELIVERY_MANAGER))
        return tuple(
            problem
            for problem in problems
            if not (may_stay_quiet(problem) and already_told(problem, digests, items, self._clock))
        )

    def _health_read(self) -> tuple[list | None, Problem | None]:
        """`registry/health.json` once per pass, so the obligation rows and the recorded rows agree."""
        try:
            return self._health.problems(), None
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read: %s", RECORDED, error)
            return None, unread_input(RECORDED, error)

    def _write(
        self,
        problems: tuple[Problem, ...],
        now: datetime,
        scheduled: bool,
        new: tuple[Problem, ...],
        operations_reachable: bool,
    ) -> ClockResponse:
        """Write the digest and, for a new problem, its items and wakes.

        The OD items land first: a refused one returns before the DM item and the digest, so the next pass
        retries it instead of the DM item holding it. A refused DM item after the OD items landed still
        writes the digest, and only the problems its item delivered are consumed.
        """
        digest = digest_record(problems, now, scheduled)
        woken: list[str] = []
        delivered_subjects: set[str] = set()
        if new:
            obligation_records, _ = self._read(OBLIGATIONS)
            to_operations = (
                addressed_to_operations(obligation_records) if operations_reachable else frozenset()
            )
            operations = frozenset(to_operations)
            delivered = tuple(problem for problem in new if problem.subject not in operations)
            items = digest_items(new, digest, now, operations)
            operations_items = [item for item in items if item.fields["to"] == OPERATIONS_DIRECTOR]
            dm_items = [item for item in items if item.fields["to"] != OPERATIONS_DIRECTOR]
            wrote = False
            for item in (*operations_items, *dm_items):
                written = self._write_item(item)
                if written is None:
                    if item.fields["to"] == OPERATIONS_DIRECTOR:
                        return ClockResponse(())
                    continue
                wrote = True
                recipient = str(item.fields["to"])
                if recipient == DELIVERY_MANAGER:
                    delivered_subjects.update(problem.subject for problem in delivered)
                else:
                    delivered_subjects.update(
                        problem.subject
                        for problem in new
                        if problem.subject in operations
                        and request_key(problem.subject, f"health-item:{digest.id}") == item.request_id
                    )
                if written.id == item.id and self._wake(recipient):
                    woken.append(recipient)
            if items and not wrote:
                return ClockResponse(())
        self._records.append(HEALTH, digest)
        if new:
            self._consume(tuple(problem for problem in new if problem.subject in delivered_subjects))
        return ClockResponse(tuple(woken))

    def _consume(self, problems: tuple[Problem, ...]) -> None:
        """Remove each dependency key this digest wrote an item for, so one change is one report.

        A problem already named by an earlier digest rides its unacked item; a newer key for that Story
        stays untouched. A crash between the record and this call repeats one report, which is acceptable.
        """
        reported = {problem.subject for problem in problems if problem.check == DEPENDENCY_CHANGED}
        if not reported:
            return
        try:
            open_problems = self._health.problems()
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read; the dependency keys stay: %s", RECORDED, error)
            return
        for problem in open_problems:
            if not problem.key.startswith(DEPENDENCY_KEY):
                continue
            rest = problem.key.removeprefix(DEPENDENCY_KEY)
            story = rest.rsplit(":", 1)[0] if ":" in rest else rest
            if story in reported:
                self._health.remove(problem.key)

    def _runs(self) -> tuple[Problem, ...]:
        """`stuck-lab` and `stale-claim`, over the run logs of the live Labs and the registry entries."""
        labs, lab_problems = self._read(LABS)
        sessions, session_problems = self._sessions()
        if lab_problems or session_problems:
            return (*lab_problems, *session_problems)
        logs, log_problems = self._run_logs(live_labs(labs))
        return (
            *log_problems,
            *stuck_labs(logs, sessions, self._locks, self._process, self._clock),
            *stale_claims(logs, sessions, self._locks, self._process, self._clock),
        )

    def _agent_rows(self, health_problems) -> tuple[Problem, ...]:
        """`stuck-lab`, `blocked-session` and `hung-session`: the rows a silent wait needs within one loop.

        The registry, the Lab log and the help log are read once. A `busy` Agent's transcript and oldest
        child are read only for that Agent; an inbox is read for a busy Agent and for a gone one, whose
        unacked `message` item is a row too. Nothing is signalled: a child command is read for the report
        alone.
        """
        labs, lab_problems = self._read(LABS)
        sessions, session_problems = self._sessions()
        obligation_rows = self._obligation_rows(health_problems)
        if lab_problems or session_problems:
            return (*lab_problems, *session_problems, *obligation_rows)
        logs, log_problems = self._run_logs(live_labs(labs))
        help_records, help_problems = self._read(HELP_LOG)
        busy = [
            session
            for session in sessions
            if session.status is SessionStatus.BUSY and is_live(session, self._locks, self._process)
        ]
        inbox_sessions = {session.agent_id: session for session in busy}
        for session in sessions:
            if not is_live(session, self._locks, self._process):
                inbox_sessions.setdefault(session.agent_id, session)
        unacked_by_agent: dict[str, list[Record]] = {}
        last_growth: dict[str, datetime | None] = {}
        child_processes: dict[str, ChildProcess | None] = {}
        inbox_problems: list[Problem] = []
        for session in inbox_sessions.values():
            path = inbox_log(session.agent_id)
            try:
                unacked_by_agent[session.agent_id] = unacked(self._records.records(path))
            except (FactoryError, OSError, KeyError, ValueError) as error:
                logger.warning("%s did not read: %s", path, error)
                inbox_problems.append(unread_input(path, error))
            if session.status is SessionStatus.BUSY:
                last_growth[session.agent_id] = self._growth(session)
                child_processes[session.agent_id] = self._oldest_child(session)
        rows = (
            *log_problems,
            *help_problems,
            *inbox_problems,
            *blocked_sessions(logs, sessions, self._locks, self._process, requests_from(help_records)),
            *unanswered_messages(sessions, unacked_by_agent, self._locks, self._process),
        )
        try:
            minutes = self._config.load().factory.timeouts.busy_no_progress_min
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("factory.toml did not read: %s", error)
            return (*rows, unread_input("factory.toml", error))
        return (
            *rows,
            *obligation_rows,
            *hung_sessions(busy, unacked_by_agent, last_growth, child_processes, self._clock, minutes),
        )

    def _obligation_rows(self, health_problems) -> tuple[Problem, ...]:
        """`obligation-overdue`: every open obligation problem the sweep raised, every loop.

        The sweep writes the health problem and its `obligation.overdue` record on the same pass, so the
        problem is routed here even when the scheduled digest is not due.
        """
        if health_problems is None:
            return ()
        records, _ = self._read(OBLIGATIONS)
        return obligation_problems(health_problems, records)

    def _growth(self, session: Session) -> datetime | None:
        """When the session or a helper last wrote; None when the transcript is missing or cannot be read."""
        try:
            return self._transcripts.last_written(session.session_id)
        except OSError as error:
            logger.warning("the transcript of %s did not read: %s", session.agent_id, error)
            return None

    def _oldest_child(self, session: Session) -> ChildProcess | None:
        """The oldest command of the Agent's process and its age; `ps` order is oldest first by elapsed time.

        `ProcessApi.children` answers oldest first, by start time rather than by the order `ps` printed.
        """
        try:
            for pid in self._process.children(session.pid):
                command = self._process.command_of(pid)
                if command and command != KEEP_AWAKE:
                    return ChildProcess(command, self._process.age_seconds(pid))
        except (FactoryError, OSError) as error:
            logger.warning("the children of %s did not read: %s", session.agent_id, error)
        return None

    def _run_logs(self, live: set[str]) -> tuple[list[Sequence[Record]], tuple[Problem, ...]]:
        """The run logs of the live Labs, and one `health-problem` per log that does not read."""
        try:
            paths = self._records.log_paths(RUN_STATES)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not list: %s", RUN_STATES, error)
            return [], (unread_input(RUN_STATES, error),)
        logs: list[Sequence[Record]] = []
        problems: list[Problem] = []
        for path in paths:
            records, unreadable = self._read(path)
            if unreadable:
                problems.extend(unreadable)
                continue
            if Run.from_records(records).lab_id in live:
                logs.append(records)
        return logs, tuple(problems)

    def _sessions(self) -> tuple[list[Session], tuple[Problem, ...]]:
        """The registry entries, and the `health-problem` that names the file when it does not read."""
        try:
            return self._registry.sessions(), ()
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read: %s", SESSIONS, error)
            return [], (unread_input(SESSIONS, error),)

    def _staging(self) -> tuple[Problem, ...]:
        """`staging-failing`: the CI checks of the fetched `origin/staging`, or the fault that names it.

        The gate is fetched first: no Story merge moves the local `origin/staging`, so without a fetch the
        checks would read the previous staging commit.
        """
        try:
            with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))
            sha = self._git.ref_sha(self._gate, REMOTE_STAGING_BRANCH)
        except (FactoryError, OSError) as error:
            logger.warning("%s did not read: %s", REMOTE_STAGING_BRANCH, error)
            return (unread_input(REMOTE_STAGING_BRANCH, error),)
        if sha is None:
            return ()
        try:
            checks = self._github.check_runs(sha)
        except (FactoryError, OSError) as error:
            logger.warning("the %s checks did not read: %s", REMOTE_STAGING_BRANCH, error)
            return (unread_input(REMOTE_STAGING_BRANCH, error),)
        return failing_checks(checks)

    def _recorded(self, problems, error: Problem | None) -> tuple[Problem, ...]:
        """`health-problem` and `dependency-changed` from the pass's one read, or the fault that names it."""
        if problems is None:
            return (error,) if error is not None else ()
        kept = []
        for problem in problems:
            if problem.key.startswith(DEPENDENCY_KEY) and not dependency_subject(problem.key):
                logger.warning("%s names no Story; the key is dropped", problem.key)
                self._health.remove(problem.key)
                continue
            kept.append(problem)
        return (*recorded_problems(kept), *dependency_changed(kept))

    def _held(self, digests: Sequence[Record]) -> tuple[set[tuple[str, str]] | None, bool]:
        """The `(check, subject)` pairs an unacked `health` item still carries, and whether the OD read.

        A problem the previous digest named is new again only once its item is acked: until then the tick
        rings it, so a second item each 15 minutes would only duplicate it. The Delivery Manager's inbox is
        read first, as before; the Operations Director's inbox holds the items for DM-owned obligations. A
        DM fault keeps the old "all held" answer but not the routing: the OD items still build, because
        the DM is the owner such a problem goes around. An OD fault writes the DM item and skips the OD
        items for this pass, so the fault cannot add one OD item per digest. A DM item holds every problem
        its digest named; an OD item holds only the subject it was built for, so a refused DM item does
        not keep an OD subject from being retried.
        """
        items: list[Record] = []
        operations_reachable = True
        for agent_id in (DELIVERY_MANAGER, OPERATIONS_DIRECTOR):
            try:
                items.extend(unacked(self._records.records(inbox_log(agent_id))))
            except (FactoryError, OSError, KeyError, ValueError) as error:
                if agent_id == DELIVERY_MANAGER:
                    logger.warning(
                        "the %s inbox did not read, a named problem counts as held: %s", agent_id, error
                    )
                    return None, operations_reachable
                logger.warning(
                    "the %s inbox did not read; its items are skipped this pass: %s", agent_id, error
                )
                operations_reachable = False
        by_id = {record.id: record for record in digests}
        obligation_records, _ = self._read(OBLIGATIONS)
        operations = addressed_to_operations(obligation_records)
        held: set[tuple[str, str]] = set()
        for item in items:
            if item.fields.get("item") != HEALTH_ITEM:
                continue
            digest = by_id.get(item.fields.get("ref"))
            if digest is None:
                continue
            recipient = str(item.fields.get("to"))
            for entry in digest.fields.get("problems", ()):
                subject = entry.get("subject")
                if recipient != DELIVERY_MANAGER and (
                    subject not in operations
                    or request_key(subject, f"health-item:{digest.id}") != item.request_id
                ):
                    continue
                held.add((entry.get("check"), subject))
        return held, operations_reachable

    def _read(self, path: str) -> tuple[list[Record], tuple[Problem, ...]]:
        """One log, or the `health-problem` that names it when it does not read.

        `Record.from_dict` raises `KeyError` for a line with no envelope and `fromisoformat` raises
        `ValueError` for a bad `time`; either one makes the file unreadable here, and the digest still lands.
        """
        try:
            return self._records.records(path), ()
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read: %s", path, error)
            return [], (unread_input(path, error),)

    def _write_item(self, item: Record) -> Record | None:
        """Append the item to its recipient's inbox; a refused write writes no record, so the next digest retries."""
        recipient = str(item.fields["to"])
        try:
            return self._records.append(inbox_log(recipient), item)
        except (FactoryError, OSError) as error:
            logger.warning(
                "the health item for %s did not write, the next digest retries: %s", recipient, error
            )
            return None

    def _wake(self, agent_id: str) -> bool:
        """Ring the item's recipient; a failed wake leaves the item for the tick."""
        try:
            self._bus.execute(WakeAgentCommand(agent_id, HEALTH_ITEM))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the health digest wake failed: %r", agent_id, error)
            return False
        return True


def _fresh(
    previous: Record | None, problems: Sequence[Problem], held: set[tuple[str, str]] | None
) -> tuple[Problem, ...]:
    """The problems no unacked item still carries; a DM fault holds every problem its digest named."""
    if held is None:
        return new_problems(previous, problems, None)
    return tuple(problem for problem in problems if (problem.check, problem.subject) not in held)
