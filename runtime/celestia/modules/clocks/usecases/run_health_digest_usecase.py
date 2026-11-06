"""FR-27: the 15-minute health digest, gated by the newest `health.digest` record."""

import logging
from collections.abc import Sequence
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
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.health_digest import (
    DELIVERY_MANAGER,
    DEPENDENCY_CHANGED,
    DEPENDENCY_KEY,
    HEALTH_ITEM,
    HEALTH_PROBLEM,
    Problem,
    dedupe,
    dependency_changed,
    dependency_subject,
    digest_due,
    digest_item,
    digest_record,
    failing_checks,
    last_digest,
    new_problems,
    recorded_problems,
    stale_claims,
    stuck_labs,
)
from celestia.shared.domain.rules.inbox import inbox_log, unacked
from celestia.shared.domain.rules.lab_slot import live_labs
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

HEALTH = "health.jsonl"
LABS = "labs.jsonl"
RUN_STATES = "runs/*/state.jsonl"
SESSIONS = "registry/sessions.json"
RECORDED = "registry/health.json"


class RunHealthDigestUseCase:
    """`loop`: one `health.digest` every 15 awake minutes, and the Delivery Manager only on a new problem.

    The record is the clock (AD-12): the gate reads the newest `health.digest` and asks for the awake time
    since it, so no process timer runs and a sleep owes no digest. Five checks answer; a read that fails
    adds one `health-problem` naming the input, so the Delivery Manager hears of the fault and the digest
    still lands. A problem that the previous digest named rides its unacked item, which the tick rings
    again, so only a new problem writes an item and a wake.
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

    def execute(self, request: RunHealthDigestRequest) -> ClockResponse:
        now = self._clock.now()
        digests, unreadable = self._read(HEALTH)
        previous = last_digest(digests)
        if not digest_due(previous, self._clock):
            return ClockResponse(())
        problems = dedupe(
            (
                *unreadable,
                *self._runs(),
                *self._staging(),
                *self._recorded(),
            )
        )
        digest = digest_record(problems, now)
        new = new_problems(previous, problems, self._held(digests))
        woken: tuple[str, ...] = ()
        if new:
            item = digest_item(new, digest, now)
            written = self._write_item(item)
            if written is None:
                return ClockResponse(())
            woken = (DELIVERY_MANAGER,) if written.id == item.id and self._wake() else ()
        self._records.append(HEALTH, digest)
        if new:
            self._consume(new)
        return ClockResponse(woken)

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

    def _run_logs(self, live: set[str]) -> tuple[list[Sequence[Record]], tuple[Problem, ...]]:
        """The run logs of the live Labs, and one `health-problem` per log that does not read."""
        try:
            paths = self._records.log_paths(RUN_STATES)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not list: %s", RUN_STATES, error)
            return [], (_unreadable(RUN_STATES, error),)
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
            return [], (_unreadable(SESSIONS, error),)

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
            return (_unreadable(REMOTE_STAGING_BRANCH, error),)
        if sha is None:
            return ()
        try:
            checks = self._github.check_runs(sha)
        except (FactoryError, OSError) as error:
            logger.warning("the %s checks did not read: %s", REMOTE_STAGING_BRANCH, error)
            return (_unreadable(REMOTE_STAGING_BRANCH, error),)
        return failing_checks(checks)

    def _recorded(self) -> tuple[Problem, ...]:
        """`health-problem` and `dependency-changed`: one read of `registry/health.json`, or its fault."""
        try:
            problems = self._health.problems()
            kept = []
            for problem in problems:
                if problem.key.startswith(DEPENDENCY_KEY) and not dependency_subject(problem.key):
                    logger.warning("%s names no Story; the key is dropped", problem.key)
                    self._health.remove(problem.key)
                    continue
                kept.append(problem)
            return (*recorded_problems(kept), *dependency_changed(kept))
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read: %s", RECORDED, error)
            return (_unreadable(RECORDED, error),)

    def _held(self, digests: Sequence[Record]) -> tuple[Record, ...] | None:
        """The digests the Delivery Manager still holds an unacked `health` item for; None when unreadable.

        A problem the previous digest named is new again only once that item is acked: until then the tick
        rings it, so a second item each 15 minutes would only duplicate it.
        """
        try:
            items = unacked(self._records.records(inbox_log(DELIVERY_MANAGER)))
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning(
                "the %s inbox did not read, a named problem counts as held: %s", DELIVERY_MANAGER, error
            )
            return None
        by_id = {record.id: record for record in digests}
        held: list[Record] = []
        for item in items:
            if item.fields.get("item") != HEALTH_ITEM:
                continue
            digest = by_id.get(item.fields.get("ref"))
            if digest is not None:
                held.append(digest)
        return tuple(held)

    def _read(self, path: str) -> tuple[list[Record], tuple[Problem, ...]]:
        """One log, or the `health-problem` that names it when it does not read.

        `Record.from_dict` raises `KeyError` for a line with no envelope and `fromisoformat` raises
        `ValueError` for a bad `time`; either one makes the file unreadable here, and the digest still lands.
        """
        try:
            return self._records.records(path), ()
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not read: %s", path, error)
            return [], (_unreadable(path, error),)

    def _write_item(self, item: Record) -> Record | None:
        """Append the Delivery Manager's item; a refused write writes no record, so the next digest retries."""
        try:
            return self._records.append(inbox_log(DELIVERY_MANAGER), item)
        except (FactoryError, OSError) as error:
            logger.warning("the health item did not write, the next digest retries: %s", error)
            return None

    def _wake(self) -> bool:
        """Ring the Delivery Manager after its item is written; a failed wake leaves it for the tick."""
        try:
            self._bus.execute(WakeAgentCommand(DELIVERY_MANAGER, HEALTH_ITEM))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the health digest wake failed: %r", DELIVERY_MANAGER, error)
            return False
        return True


def _unreadable(path: str, error: Exception) -> Problem:
    """One `health-problem` for an input that did not read: the Delivery Manager hears of it."""
    return Problem(HEALTH_PROBLEM, path, f"{path} did not read: {error}")
