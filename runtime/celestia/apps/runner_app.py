# /// script
# requires-python = ">=3.14"
# dependencies = ["jsonschema==4.26.0"]
# ///
import argparse
import asyncio
import logging
import signal
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.modules.control import control_module
from celestia.modules.control.control_controller import ControlController
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.modules.delivery.commands import COMMAND_HANDLERS as DELIVERY_COMMAND_HANDLERS
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.publishing import publishing_module
from celestia.modules.publishing.publishing_controller import PublishingController
from celestia.modules.publishing.usecases.commit_state_usecase import CommitStateUseCase
from celestia.modules.publishing.usecases.prepare_state_usecase import PrepareStateUseCase
from celestia.modules.publishing.usecases.renew_app_token_usecase import RenewAppTokenUseCase
from celestia.shared.api.impl.app_token_on_first_use import AppTokenOnFirstUse
from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.github_app_token_api import GitHubAppTokenApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.macos_keychain_api import MacosKeychainApi
from celestia.shared.api.impl.macos_process_tree_api import MacosProcessTreeApi
from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.process_tree_api import ProcessTreeApi
from celestia.shared.domain.constants.timings import (
    APP_TOKEN_RENEWAL_INTERVAL,
    RUNNER_LOOP_INTERVAL,
    RUNNER_TICK_INTERVAL,
)
from celestia.shared.domain.entities.config import Config
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.rules.bind_caller import bind_caller
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import MAX_SOCKET_PATH_BYTES, FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.rejected_change_file_repository import RejectedChangeFileRepository
from celestia.shared.transports.rpc.rpc_server import RpcServer, RunnerAlreadyRunningError
from celestia.shared.transports.timers.timers import TIMER_PROBLEM_PREFIX, Timer, TimerEntry
from celestia.utils.factory_error import FactoryError

CONFIG_PROBLEM = "config"
PUBLISHING_PREFIX = "publishing."

logger = logging.getLogger("celestia.runner")


@dataclass(frozen=True)
class OutsideCalls:
    """Every call that leaves the runner process, so a test can replace each one."""

    git: GitApi
    process_tree: ProcessTreeApi
    app_token: Callable[[Config], AppTokenApi]
    claude: ClaudeCliApi


@dataclass(frozen=True)
class Runner:
    server: RpcServer
    timers: dict[str, Timer]
    executor: ThreadPoolExecutor

    async def serve(self, stop: asyncio.Event) -> None:
        """Serve the socket and run the timers until `stop` is set; then remove the socket."""
        await self.server.start()
        tasks = [asyncio.create_task(timer.run_forever()) for timer in self.timers.values()]
        try:
            await stop.wait()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await self.server.close()
            self.executor.shutdown()


def real_outside_calls(home: FactoryHome, repo: GitHubRepo) -> OutsideCalls:
    def app_token(config: Config) -> AppTokenApi:
        return GitHubAppTokenApi(
            MacosKeychainApi(),
            repo,
            config.factory.github_app_id,
            config.factory.github_installation_id,
            home.app_token_file,
            home.app_identity_file,
        )

    return OutsideCalls(GitCliApi(), MacosProcessTreeApi(), app_token, ClaudeCliProcessApi(home.claude_tools))


class _ConfigWithGoodLoadHook:
    """The start's config: each good load runs `on_good_load` before the start goes on."""

    def __init__(self, config: ConfigRepository, on_good_load: Callable[[Config], None]) -> None:
        self._config = config
        self._on_good_load = on_good_load

    def load(self) -> Config:
        config = self._config.load()
        self._on_good_load(config)
        return config


def build_runner(
    home: FactoryHome, repo: GitHubRepo, config_directory: Path, outside: OutsideCalls
) -> Runner:
    # One worker thread runs every controller call, from the socket and from the timers: the stores
    # keep in-memory indexes and are not thread-safe, and a state commit must see no write mid-way.
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="runner-worker")
    health = JsonHealthProblemRepository(home.health_file)
    registry = JsonRegistryRepository(home.sessions_file)
    config_repository = TomlConfigRepository(config_directory, JsonschemaValidator())
    app_token = AppTokenOnFirstUse(config_repository, outside.app_token)
    # The timers hold these lists, so entries added after the runner started run from their next tick.
    entries: dict[str, list[TimerEntry]] = {"tick": [], "loop": [], "token": []}

    def config_is_good(config: Config) -> None:
        """Close the `config` problem; register the publishing entries if an invalid config kept them out."""
        health.remove(CONFIG_PROBLEM)
        if any(entry.name.startswith(PUBLISHING_PREFIX) for named in entries.values() for entry in named):
            return
        publishing = _publishing_controller(home, repo, outside, app_token)
        for timer, named in publishing_module.timer_entries(publishing).items():
            entries[timer] += [TimerEntry(name, run) for name, run in named.items()]

    try:
        config_is_good(config_repository.load())
    except FactoryError as error:
        # The socket still serves, so the User sees the problem in `celestia status`.
        logger.error("config is invalid, nothing is published: %s", error.message)
        health.add(CONFIG_PROBLEM, error.message, datetime.now(UTC))
    _close_problems_of_unregistered_entries(health, entries)
    # One command bus per runner process; every module's handlers are on it.
    bus = CommandBus()
    for handler in _command_handlers(home, repo, outside, app_token):
        bus.register(handler.command_type, handler.execute)
    start_config = _ConfigWithGoodLoadHook(config_repository, config_is_good)
    control = _control_controller(home, repo, outside, start_config, app_token, bus, health)

    def bind(peer_pid: int) -> Caller:
        return bind_caller(outside.process_tree.ancestors(peer_pid), registry.sessions())

    server = RpcServer(
        home.socket,
        control_module.rpc_methods(control),
        bind,
        executor,
        home.runner_lock,
        control_module.READ_ONLY_METHODS,
    )
    intervals = {
        "tick": RUNNER_TICK_INTERVAL,
        "loop": RUNNER_LOOP_INTERVAL,
        "token": APP_TOKEN_RENEWAL_INTERVAL,
    }
    timers = {name: Timer(interval, entries[name], executor, health) for name, interval in intervals.items()}
    return Runner(server, timers, executor)


def _close_problems_of_unregistered_entries(
    health: JsonHealthProblemRepository, entries: dict[str, list[TimerEntry]]
) -> None:
    """A `timer:<entry>` problem of an entry this runner does not run would never close by itself."""
    registered = {f"{TIMER_PROBLEM_PREFIX}{entry.name}" for named in entries.values() for entry in named}
    for problem in health.problems():
        if problem.key.startswith(TIMER_PROBLEM_PREFIX) and problem.key not in registered:
            health.remove(problem.key)


def _command_handlers(
    home: FactoryHome, repo: GitHubRepo, outside: OutsideCalls, app_token: AppTokenApi
) -> list[SyncStagingHandler]:
    """One instance of each class in the modules' `COMMAND_HANDLERS`; a class not built here fails the start."""
    built = {SyncStagingHandler: SyncStagingHandler(outside.git, app_token, repo.url, home.gate)}
    return [built[handler] for handler in DELIVERY_COMMAND_HANDLERS]


def _control_controller(
    home: FactoryHome,
    repo: GitHubRepo,
    outside: OutsideCalls,
    config: ConfigRepository,
    app_token: AppTokenApi,
    bus: CommandBus,
    health: JsonHealthProblemRepository,
) -> ControlController:
    start = StartFactoryUseCase(
        FileBlueprintRepository(),
        config,
        outside.claude,
        bus,
        outside.git,
        PosixFilePermissionsApi(),
        app_token,
        repo.url,
        home,
        health,
    )
    return ControlController(start, GetStatusUseCase(health))


def _publishing_controller(
    home: FactoryHome, repo: GitHubRepo, outside: OutsideCalls, app_token: AppTokenApi
) -> PublishingController:
    # The stores write under home.factory_root (state worktree/.factory) and note their writes in
    # home.write_journal, the same journal and worktree the commit checks.
    return PublishingController(
        PrepareStateUseCase(outside.git, app_token, repo, home.gate),
        CommitStateUseCase(
            outside.git,
            app_token,
            FileWriteJournal(home.write_journal),
            RejectedChangeFileRepository(home.state_worktree),
            home.state_worktree,
        ),
        RenewAppTokenUseCase(app_token),
    )


async def _serve_until_signal(runner: Runner) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    # launchd sends SIGTERM on `launchctl bootout`.
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signal_number, stop.set)
    await runner.serve(stop)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="runner_app")
    parser.add_argument("--home", required=True, help="~/.celestia/<repo>")
    parser.add_argument("--repo", required=True, help="<owner>/<name> of the product repo on GitHub")
    arguments = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    home = FactoryHome(Path(arguments.home))
    repo = GitHubRepo.parse(arguments.repo)
    if not home.socket_path_fits:
        logger.error(
            "socket path %s is longer than %d bytes; use a shorter home", home.socket, MAX_SOCKET_PATH_BYTES
        )
        return 2
    runner = build_runner(home, repo, RUNTIME / "config", real_outside_calls(home, repo))
    logger.info("runner for %s serving %s", repo, home.socket)
    try:
        asyncio.run(_serve_until_signal(runner))
    except RunnerAlreadyRunningError as error:
        logger.error("not started: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
