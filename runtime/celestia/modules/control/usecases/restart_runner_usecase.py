import logging
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.apis.launchd_api import LaunchdApi, LaunchdJob
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.runtime_repository import RuntimeRepository
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class RestartRunnerUseCase:
    """`loop`, last: reload the launchd job into the deploy this runner did not start from (AD-1).

    A deploy asks for one reload of its SHA. The reload waits until no live session still records the
    tree this process started from, because a session that is still restarting would otherwise lose the
    settings the deploy brought. The launchd call returns at once and one detached child boots the job
    out after this process exits and back in from the deploy, so the runner writes nothing after it.
    """

    def __init__(
        self,
        launchd: LaunchdApi,
        job: Callable[[Path], LaunchdJob],
        runtime: RuntimeRepository,
        registry: RegistryRepository,
        running_sha: str | None,
    ) -> None:
        self._launchd = launchd
        self._job = job
        self._runtime = runtime
        self._registry = registry
        self._running_sha = running_sha
        self._requested: str | None = None
        self._reloaded: str | None = None

    def request(self, sha: str) -> None:
        """A deploy of `sha` installed its tree; the loop reloads once every session left the old one."""
        self._requested = sha

    def execute(self) -> None:
        deployed = self._runtime.deployed()
        if deployed is None or deployed.sha == self._running_sha or self._requested != deployed.sha:
            return
        if deployed.sha == self._reloaded or self._live_on_old_tree():
            return
        launchd_job = self._job(deployed.root)
        # launchd does not create the folder of its log files.
        launchd_job.standard_error.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._launchd.reload_after_exit(launchd_job.label, self._launchd.write_plist(launchd_job))
        self._reloaded = deployed.sha
        logger.info("the runner reloads into runtime %s when its sessions have restarted", deployed.sha)

    def _live_on_old_tree(self) -> bool:
        """True while a registered session still runs the tree this process started from."""
        try:
            return any(entry.runtime_sha == self._running_sha for entry in self._registry.sessions())
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, the runner keeps its tree: %r", error)
            return True
