import logging
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.timings import RUNTIME_DEPLOY_INTERVAL
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.runtime_repository import RuntimeRepository
from celestia.shared.domain.repositories.runtime_shims_repository import RuntimeShimsRepository
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RUNTIME_PROBLEM = "runtime"
# The folder every Agent runs: a product repo keeps the Factory there (AD-9, AD-22).
RUNTIME_FOLDER = ".factory-runtime"
CONFIG_FOLDER = "config"
# A deploy that fails leaves the old SHA running; three failed loops in a row is a lasting problem.
FAILURES_BEFORE_PROBLEM = 3

logger = logging.getLogger(__name__)


class DeployRuntimeUseCase:
    """Timer `loop`, and `control.start` before the first launch: run the `.factory-runtime/` of `main` (AD-9).

    The tree SHA of the folder, not a commit SHA, says whether anything changed. A deploy copies that tree
    read-only, checks the `config/` in the copy, records the SHA and its digest, and points the shims at it;
    sessions on another SHA restart on their next `tick` (Story 1.17). A failure leaves the previous deploy
    running and opens health problem `runtime` after FAILURES_BEFORE_PROBLEM loops in a row.

    A tree the launcher gave up on is never deployed again: the last good tree becomes the deploy, so the
    sessions move back to it, until `main` holds another tree (AD-1).
    """

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        runtime: RuntimeRepository,
        shims: RuntimeShimsRepository,
        health: HealthProblemRepository,
        gate: Path,
        check_config: Callable[[Path], None],
        running_sha: Callable[[], str | None] = lambda: None,
        keep_shas: Callable[[], Iterable[str] | None] = lambda: (),
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        main_branch: MainBranch,
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._runtime = runtime
        self._shims = shims
        self._health = health
        self._gate = gate
        self._check_config = check_config
        self._running_sha = running_sha
        self._keep_shas = keep_shas
        self._now = now
        self._main_branch = main_branch
        self._failures = 0
        self._reads_main = False

    @property
    def reads_main(self) -> bool:
        """True once this process read the runtime on `main`: it can receive the next repair (AD-1)."""
        return self._reads_main

    def execute(self, at_once: bool = False) -> RuntimeDeploy | None:
        """The deploy sessions may run now, or None while no gate clone or no runtime on `main` exists.

        `at_once` skips the interval between two deploys: the User's start never waits for it.
        """
        if not self._git.is_repository(self._gate):
            self._reads_main = True
            return None
        deployed = self._runtime.deployed()
        returned = self._runtime.returned()
        if returned is not None and deployed is not None and deployed.sha == returned:
            # Before the fetch: a GitHub fault must not leave the record on the tree that did not run.
            deployed = self._stay_on_good(deployed)
        with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))
        sha = self._git.tree_sha(self._gate, f"{self._main_branch.remote_ref}:{RUNTIME_FOLDER}")
        self._reads_main = True
        if sha is None:
            self._missing_runtime()
            return deployed
        if sha == returned:
            return self._stay_on_good(deployed)
        if self._is_current(deployed, sha):
            if returned is not None:
                self._runtime.clear_returned()
            # Written again every loop: a shim deleted by hand comes back without a new copy of the tree.
            self._shims.install(deployed.root)
            self._clear()
            return deployed
        if not at_once and returned is None and self._waits(deployed, sha):
            return deployed
        try:
            installed = self._runtime.install(
                sha,
                lambda archive: self._git.archive(self._gate, sha, archive),
                self._check_config,
                self._running_sha(),
                self._keep(),
            )
        except (FactoryError, OSError) as error:
            self._deploy_failed(sha, error)
            return deployed
        self._shims.install(installed.root)
        if returned is not None:
            self._runtime.clear_returned()
        self._clear()
        logger.info("deployed runtime %s at %s", installed.sha, installed.root)
        return installed

    def execute_for_start(self) -> RuntimeDeploy:
        """`control.start`: the same deploy, refusing `CF604` when no runtime is there to launch."""
        deployed = self.execute(at_once=True)
        if deployed is None:
            raise missing_runtime_error(self._main_branch)
        return deployed

    def try_out(self, ref: str) -> None:
        """Check the runtime of a commit that is not merged yet, and deploy nothing (AD-16)."""
        sha = self._git.tree_sha(self._gate, f"{ref}:{RUNTIME_FOLDER}")
        if sha is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"{ref} holds no {RUNTIME_FOLDER}")
        self._runtime.try_out(
            sha, lambda archive: self._git.archive(self._gate, sha, archive), self._check_config
        )

    def _stay_on_good(self, deployed: RuntimeDeploy | None) -> RuntimeDeploy | None:
        """The newest tree did not run: the last good tree is the deploy."""
        good = self._runtime.good()
        if good is not None and (deployed is None or deployed.sha != good):
            deployed = self._runtime.use(good) or deployed
        if deployed is not None:
            self._shims.install(deployed.root)
        return deployed

    def _waits(self, deployed: RuntimeDeploy | None, sha: str) -> bool:
        """True while the last deploy is too young for another restart of every Agent (AD-9).

        A changed `config/` never waits: the User changed a setting, such as the budget, and needs it now.
        A broken copy of the running tree never waits either.
        """
        if deployed is None or self._now() - deployed.deployed_at >= RUNTIME_DEPLOY_INTERVAL:
            return False
        if self._runtime.digest(deployed.sha) != deployed.digest:
            return False
        # The gate clone holds the old tree while its commit is in the history of `main`.
        old = self._git.tree_sha(self._gate, f"{deployed.sha}:{CONFIG_FOLDER}")
        return old is not None and old == self._git.tree_sha(self._gate, f"{sha}:{CONFIG_FOLDER}")

    def _is_current(self, deployed: RuntimeDeploy | None, sha: str) -> bool:
        """The recorded SHA and the tree on disk must both match `main`; a touched deploy is redeployed."""
        return deployed is not None and deployed.sha == sha and self._runtime.digest(sha) == deployed.digest

    def _keep(self) -> tuple[str, ...] | None:
        """The trees a registered session runs; None when the registry did not read, so nothing is pruned."""
        try:
            shas = self._keep_shas()
        except (FactoryError, KeyError, OSError, TypeError, ValueError) as error:
            logger.warning("the registry did not read; no old tree is pruned: %r", error)
            return None
        return None if shas is None else tuple(shas)

    def _deploy_failed(self, sha: str, error: Exception) -> None:
        self._failures += 1
        reason = f"{error.error_code.code} {error.message}" if isinstance(error, FactoryError) else str(error)
        logger.warning("runtime %s was not deployed, the old one keeps running: %s", sha, reason)
        if self._failures < FAILURES_BEFORE_PROBLEM:
            return
        self._write(
            lambda: self._health.add(
                RUNTIME_PROBLEM,
                f"{self._main_branch}'s runtime {sha[:8]} did not deploy in {self._failures} loops: {reason}. "
                "The Agents keep the runtime they run.",
                self._now(),
            )
        )

    def _missing_runtime(self) -> None:
        """`main` holds no `.factory-runtime/`; nothing can be deployed until the User commits it."""
        message = missing_runtime_error(self._main_branch).message
        logger.warning(message)
        self._write(lambda: self._health.add(RUNTIME_PROBLEM, message, self._now()))

    def _clear(self) -> None:
        self._failures = 0
        self._write(lambda: self._health.remove(RUNTIME_PROBLEM))

    def _write(self, write: Callable[[], None]) -> None:
        """A broken health file never stops the loop, as with the timers."""
        try:
            write()
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)


def missing_runtime_error(main_branch: MainBranch) -> FactoryError:
    """The refusal when there is no runtime to run: `main` holds none, or none was deployed yet."""
    return FactoryError(
        ErrorCode.CONFIG_MISSING,
        f"no {RUNTIME_FOLDER}/ is deployed from {main_branch.remote}; commit the installed Factory to "
        f"{main_branch.remote} and start again",
    )
