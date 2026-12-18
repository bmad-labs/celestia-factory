import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.domain.apis.launchd_api import LaunchdApi, LaunchdJob
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import ShutdownMode
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.runtime_repository import RuntimeRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.record_files import agent_dir
from celestia.utils.factory_error import FactoryError

RELOAD_PROBLEM = "runtime-reload"

logger = logging.getLogger(__name__)


class RestartRunnerUseCase:
    """`loop`, last: reload the launchd job into the deploy this runner did not start from (AD-1).

    `registry/runtime.json` is the durable request: whenever it names another tree than the one this
    process started from, the loop reloads once, so a runner restart or a crash between the deploy and
    the reload resumes on the next loop. The reload waits until no live session still records the old
    tree, because a session that is still restarting would otherwise lose the settings the deploy
    brought, and it never runs while the User's stop owns the Factory. The launchd call returns at once:
    one detached child stops this process, boots the job out after it exits, and boots it back in from
    the deploy, so the runner writes nothing after it.
    """

    def __init__(
        self,
        launchd: LaunchdApi,
        job: Callable[[Path], LaunchdJob],
        runtime: RuntimeRepository,
        registry: RegistryRepository,
        stop: StopRepository,
        health: HealthProblemRepository,
        records: RecordRepository,
        process: ProcessApi,
        running_sha: str | None,
        reload_file: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._launchd = launchd
        self._job = job
        self._runtime = runtime
        self._registry = registry
        self._stop = stop
        self._health = health
        self._records = records
        self._process = process
        self._running_sha = running_sha
        self._reload_file = reload_file
        self._now = now
        self._reloaded: str | None = None

    def execute(self) -> None:
        deployed = self._runtime.deployed()
        failed = self._failed_sha()
        if deployed is not None and deployed.sha == self._running_sha:
            # A successful start at the deploy clears the marker and the row a failed reload left.
            self._clear_failure()
        if deployed is None or deployed.sha == self._running_sha or deployed.sha == self._reloaded:
            # A failure of a tree that no longer is the deploy is stale: the next deploy may retry.
            if failed is not None and (deployed is None or failed != deployed.sha):
                self._clear_failure()
            return
        if failed == deployed.sha:
            self._report_failure(deployed.sha)
            return
        if self._stopping() or self._live_on_old_tree() or not deployed.root.is_dir():
            return
        launchd_job = self._job(deployed.root)
        # launchd does not create the folder of its log files.
        launchd_job.standard_error.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._launchd.reload_after_exit(launchd_job.label, self._launchd.write_plist(launchd_job))
        # The child re-reads the stop record and may abort: a stop that landed since the first check
        # leaves the deploy unreloaded, so this process must be able to retry it.
        self._reloaded = None if self._stopping() else deployed.sha
        logger.info("the runner reloads into runtime %s when its sessions have restarted", deployed.sha)

    def _stopping(self) -> bool:
        """True while the User's stop owns the Factory: a reload would start it again after the stop."""
        try:
            record = self._stop.read()
        except (FactoryError, KeyError, OSError, TypeError, ValueError) as error:
            logger.warning("the stop record did not read, the runner keeps its tree: %r", error)
            return True
        return record is not None and record.stopping and record.mode is ShutdownMode.STOP

    def _live_on_old_tree(self) -> bool:
        """True while a live registered session still runs the tree this process started from.

        The registry keeps an ended entry until the run is reconciled, so the session's own records and
        the pid decide: an entry with `session.ended` as its newest record, or with no process, no longer
        holds the old tree. Only an entry that is registered, not ended and whose pid still runs blocks.
        """
        try:
            sessions = self._registry.sessions()
        except (FactoryError, KeyError, OSError, TypeError, ValueError) as error:
            logger.warning("the registry did not read, the runner keeps its tree: %r", error)
            return True
        for entry in sessions:
            if entry.runtime_sha != self._running_sha or entry.status is SessionStatus.DOWN:
                continue
            if self._ended(entry):
                continue
            alive = self._pid_alive(entry.pid)
            if alive is None:
                # `ps` did not answer: the entry may still run, so keep the tree and retry next tick.
                return True
            if alive:
                return True
        return False

    def _pid_alive(self, pid: int) -> bool | None:
        try:
            return self._process.pid_alive(pid)
        except (FactoryError, OSError) as error:
            logger.warning("pid %s did not answer, the runner keeps its tree: %r", pid, error)
            return None

    def _ended(self, entry: Session) -> bool:
        """True when the newest record of this session says it ended; an unreadable log says not."""
        try:
            records = self._records.tail(f"{agent_dir(entry.agent_id)}/sessions.jsonl", 50)
        except (FactoryError, KeyError, OSError, TypeError, ValueError) as error:
            logger.warning("%s: the session records did not read: %r", entry.agent_id, error)
            return False
        for record in reversed(records):
            if record.fields.get("session_id") == entry.session_id:
                return record.kind == "session.ended"
        return False

    def _failed_sha(self) -> str | None:
        try:
            sha = self._reload_file.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return None
        except OSError as error:
            logger.warning("the reload record did not read: %r", error)
            return None
        return sha or None

    def _report_failure(self, sha: str) -> None:
        """One health problem per failed reload; the launchd child writes the marker, the loop says it."""
        message = (
            f"the runner could not reload into runtime {sha[:8]}; it kept the tree it runs. "
            "Fix the deploy on the main branch and the next loop tries again."
        )
        try:
            self._health.add(RELOAD_PROBLEM, message, self._now())
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)

    def _clear_failure(self) -> None:
        try:
            self._reload_file.unlink(missing_ok=True)
        except OSError as error:
            logger.warning("the reload record did not go: %r", error)
            return
        try:
            self._health.remove(RELOAD_PROBLEM)
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)
