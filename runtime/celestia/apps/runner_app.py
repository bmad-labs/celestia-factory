# /// script
# requires-python = ">=3.14"
# dependencies = ["jsonschema==4.26.0"]
# ///
import argparse
import asyncio
import logging
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.modules.clocks import clocks_module
from celestia.modules.clocks.usecases.rewake_inboxes_usecase import RewakeInboxesUseCase
from celestia.modules.control import control_module
from celestia.modules.control.commands import COMMAND_HANDLERS as CONTROL_COMMAND_HANDLERS
from celestia.modules.control.commands.handlers.pause_factory_handler import PauseFactoryHandler
from celestia.modules.control.commands.handlers.resume_factory_handler import ResumeFactoryHandler
from celestia.modules.control.control_controller import ControlController
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.pause_factory_usecase import PauseFactoryUseCase
from celestia.modules.control.usecases.resume_factory_usecase import ResumeFactoryUseCase
from celestia.modules.control.usecases.set_hold_usecase import SetHoldUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.modules.control.usecases.stop_factory_usecase import StopFactoryUseCase
from celestia.modules.control.usecases.watch_power_usecase import WatchPowerUseCase
from celestia.modules.delivery.commands import COMMAND_HANDLERS as DELIVERY_COMMAND_HANDLERS
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.metering import metering_module
from celestia.modules.metering.metering_controller import MeteringController
from celestia.modules.metering.usecases.handle_rate_limit_usecase import HandleRateLimitUseCase
from celestia.modules.metering.usecases.sum_meters_usecase import SumMetersUseCase
from celestia.modules.observing import observing_module
from celestia.modules.observing.observing_controller import ObservingController
from celestia.modules.observing.usecases.drain_spool_usecase import DrainSpoolUseCase
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.modules.publishing import publishing_module
from celestia.modules.publishing.publishing_controller import PublishingController
from celestia.modules.publishing.usecases.commit_state_usecase import CommitStateUseCase
from celestia.modules.publishing.usecases.prepare_state_usecase import PrepareStateUseCase
from celestia.modules.publishing.usecases.renew_app_token_usecase import RenewAppTokenUseCase
from celestia.modules.sessions import sessions_module
from celestia.modules.sessions.commands import COMMAND_HANDLERS as SESSIONS_COMMAND_HANDLERS
from celestia.modules.sessions.commands.handlers.launch_session_handler import LaunchSessionHandler
from celestia.modules.sessions.commands.handlers.wake_agent_handler import WakeAgentHandler
from celestia.modules.sessions.sessions_controller import SessionsController
from celestia.modules.sessions.usecases.advance_stop_usecase import AdvanceStopUseCase
from celestia.modules.sessions.usecases.confirm_final_save_usecase import ConfirmFinalSaveUseCase
from celestia.modules.sessions.usecases.recover_after_sleep_usecase import RecoverAfterSleepUseCase
from celestia.modules.sessions.usecases.refresh_session_status_usecase import (
    RefreshSessionStatusUseCase,
)
from celestia.modules.sessions.usecases.register_session_start_usecase import (
    RegisterSessionStartUseCase,
)
from celestia.modules.talk import talk_module
from celestia.modules.talk.talk_controller import TalkController
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.shared.api.impl.app_token_on_first_use import AppTokenOnFirstUse
from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi
from celestia.shared.api.impl.flock_session_lock_api import FlockSessionLockApi
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.github_app_token_api import GitHubAppTokenApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.login_shell_env_api import LoginShellEnvApi
from celestia.shared.api.impl.macos_keychain_api import MacosKeychainApi
from celestia.shared.api.impl.macos_power_api import MacosPowerApi
from celestia.shared.api.impl.macos_process_tree_api import MacosProcessTreeApi
from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi
from celestia.shared.api.impl.posix_process_api import PosixProcessApi
from celestia.shared.api.impl.spool_file_api import SpoolFileApi
from celestia.shared.api.impl.system_clock_api import SystemClockApi
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.api.impl.unix_socket_messaging_api import UnixSocketMessagingApi
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.login_env_api import LoginEnvApi
from celestia.shared.domain.apis.power_api import PowerApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.process_tree_api import ProcessTreeApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.branches import REMOTE_MAIN_BRANCH
from celestia.shared.domain.constants.timings import (
    APP_TOKEN_RENEWAL_INTERVAL,
    RUNNER_LOOP_INTERVAL,
    RUNNER_TICK_INTERVAL,
)
from celestia.shared.domain.entities.config import Config
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.write_journal import WriteJournal
from celestia.shared.domain.rules.bind_caller import bind_caller
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import MAX_SOCKET_PATH_BYTES, FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository
from celestia.shared.files.repositories.file_claude_config_repository import FileClaudeConfigRepository
from celestia.shared.files.repositories.file_cli_shim_repository import (
    HOOK_SHIM,
    STATUSLINE_SHIM,
    FileCliShimRepository,
)
from celestia.shared.files.repositories.file_doorbell import FileDoorbell
from celestia.shared.files.repositories.file_guard_shim_repository import FileGuardShimRepository
from celestia.shared.files.repositories.file_meter_repository import FileMeterRepository
from celestia.shared.files.repositories.file_session_env_repository import FileSessionEnvRepository
from celestia.shared.files.repositories.file_settings_repository import FileSettingsRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.json_meter_state_repository import (
    JsonMeterStateRepository,
)
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.json_stop_repository import JsonStopRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.rejected_change_file_repository import RejectedChangeFileRepository
from celestia.shared.files.repositories.user_claude_settings_repository import (
    UserClaudeSettingsRepository,
)
from celestia.shared.transports.rpc.rpc_server import RpcServer, RunnerAlreadyRunningError
from celestia.shared.transports.timers.timers import TIMER_PROBLEM_PREFIX, Timer, TimerEntry
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

CONFIG_PROBLEM = "config"
PUBLISHING_PREFIX = "publishing."

logger = logging.getLogger("celestia.runner")

type Run = Callable[..., subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class OutsideCalls:
    """Every call that leaves the runner process, so a test can replace each one."""

    git: GitApi
    process_tree: ProcessTreeApi
    app_token: Callable[[Config], AppTokenApi]
    claude: ClaudeCliApi
    tmux: TmuxApi
    login_env: LoginEnvApi
    power: PowerApi
    clock: Callable[[RecordRepository], ClockApi]
    process: ProcessApi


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


@dataclass(frozen=True)
class _SessionStores:
    """The session stores that the start and the launch share."""

    registry: JsonRegistryRepository
    locks: FlockSessionLockApi
    claude_config: FileClaudeConfigRepository


def real_outside_calls(home: FactoryHome, repo: GitHubRepo, run: Run = subprocess.run) -> OutsideCalls:
    def app_token(config: Config) -> AppTokenApi:
        return GitHubAppTokenApi(
            MacosKeychainApi(),
            repo,
            config.factory.github_app_id,
            config.factory.github_installation_id,
            home.app_token_file,
            home.app_identity_file,
        )

    login_env = LoginShellEnvApi(run=run)
    return OutsideCalls(
        GitCliApi(),
        MacosProcessTreeApi(),
        app_token,
        ClaudeCliProcessApi(home.claude_tools, home.claude_config, run),
        TmuxCliApi(lambda: login_env.environment().get("PATH", ""), run),
        login_env,
        MacosPowerApi(),
        lambda records: SystemClockApi(records),
        PosixProcessApi(run),
    )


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
    # The socket keeps the given path, which must fit the Unix socket limit; everything else is absolute,
    # since sessions and tmux do not share the runner's working folder.
    socket = home.socket
    home = FactoryHome(home.root.absolute())
    uv = shutil.which("uv") or "uv"
    _install_hook_shims(home, uv)
    # One worker thread runs every controller call, from the socket and from the timers: the stores
    # keep in-memory indexes and are not thread-safe, and a state commit must see no write mid-way.
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="runner-worker")
    # One journal for every writer: it keeps the noted paths in memory, so a second instance would miss
    # the commit's clear and its next record would look like a stray.
    journal = FileWriteJournal(home.write_journal)
    # The request-id index lives in memory, so the launch handler and the tick share one store (D20).
    records = JsonlRecordRepository(home.factory_root, journal, JsonschemaValidator())
    # One snapshot store for every `.factory/` snapshot, so a wake reads `control.json` when it exists.
    snapshots = JsonSnapshotRepository(home.factory_root, journal)
    health = JsonHealthProblemRepository(home.health_file)
    registry = JsonRegistryRepository(home.sessions_file)
    # The stop's steps live outside `.factory/`: they are runner state, not committed Factory records.
    stop = JsonStopRepository(home.stop_file)
    sessions = _SessionStores(
        registry,
        FlockSessionLockApi(home.session_lock),
        FileClaudeConfigRepository(home.claude_config, Path.home() / ".claude" / "skills"),
    )
    config_repository = TomlConfigRepository(config_directory, JsonschemaValidator())
    app_token = AppTokenOnFirstUse(config_repository, outside.app_token)
    # The timers hold these lists, so entries added after the runner started run from their next tick.
    entries: dict[str, list[TimerEntry]] = {"tick": [], "loop": [], "token": []}

    def config_is_good(config: Config) -> None:
        """Close the `config` problem; register the publishing entries if an invalid config kept them out."""
        health.remove(CONFIG_PROBLEM)
        if any(entry.name.startswith(PUBLISHING_PREFIX) for named in entries.values() for entry in named):
            return
        publishing = _publishing_controller(home, repo, outside, app_token, journal)
        for timer, named in publishing_module.timer_entries(publishing).items():
            entries[timer] += [TimerEntry(name, run) for name, run in named.items()]

    try:
        config_is_good(config_repository.load())
    except FactoryError as error:
        # The socket still serves, so the User sees the problem in `celestia status`.
        logger.error("config is invalid, nothing is published: %s", error.message)
        health.add(CONFIG_PROBLEM, error.message, datetime.now(UTC))
    # One command bus per runner process; every module's handlers are on it.
    bus = CommandBus()
    # The pause and resume paths are shared: `control.*` owns them, and the `metering` module sends
    # their commands for a plan limit (AD-13).
    pause = PauseFactoryUseCase(outside.power, snapshots, sessions.registry, records, bus, health)
    resume = ResumeFactoryUseCase(outside.power, snapshots, sessions.registry, records, bus, health)
    handlers = _command_handlers(
        home, repo, outside, app_token, config_repository, sessions, records, snapshots, pause, resume
    )
    for handler in handlers:
        bus.register(handler.command_type, handler.execute)
    # Sessions are followed from the first tick even with a bad config: that has its own `config` problem,
    # and the tick then keeps every status.
    refresh_status = RefreshSessionStatusUseCase(
        config_repository,
        outside.claude,
        outside.tmux,
        sessions.registry,
        sessions.claude_config,
        records,
        bus,
        health,
        home,
        stop,
    )
    recover_after_sleep = RecoverAfterSleepUseCase(outside.clock(records), records)
    advance_stop = AdvanceStopUseCase(stop, sessions.registry, records, outside.process, outside.tmux)
    sessions_controller = SessionsController(
        RegisterSessionStartUseCase(sessions.registry),
        refresh_status,
        recover_after_sleep,
        advance_stop,
        ConfirmFinalSaveUseCase(stop),
    )
    for timer, named in sessions_module.timer_entries(sessions_controller).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    # The re-wake reads the statuses the refresh just saved, so it runs after it on the same tick.
    rewake = RewakeInboxesUseCase(sessions.registry, records, bus)
    for timer, named in clocks_module.timer_entries(rewake).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    _close_problems_of_unregistered_entries(health, entries)
    start_config = _ConfigWithGoodLoadHook(config_repository, config_is_good)
    control = _control_controller(
        home,
        repo,
        outside,
        start_config,
        app_token,
        bus,
        health,
        sessions,
        snapshots,
        stop,
        records,
        uv,
        pause,
        resume,
    )
    for timer, named in control_module.timer_entries(control).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    metering = _metering_controller(home, outside, config_repository, sessions, records, snapshots, bus)
    for timer, named in metering_module.timer_entries(metering).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    observing = _observing_controller(home, journal)
    talk = TalkController(ReadInboxUseCase(records))
    _drain_spool(home, observing)

    def bind(peer_pid: int) -> Caller:
        return bind_caller(outside.process_tree.ancestors(peer_pid), registry.sessions())

    server = RpcServer(
        socket,
        {
            **control_module.rpc_methods(control),
            **observing_module.rpc_methods(observing),
            **talk_module.rpc_methods(talk),
            **sessions_module.rpc_methods(sessions_controller),
            **metering_module.rpc_methods(metering),
        },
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
    home: FactoryHome,
    repo: GitHubRepo,
    outside: OutsideCalls,
    app_token: AppTokenApi,
    config: ConfigRepository,
    sessions: _SessionStores,
    records: RecordRepository,
    snapshots: JsonSnapshotRepository,
    pause: PauseFactoryUseCase,
    resume: ResumeFactoryUseCase,
) -> list[
    SyncStagingHandler | LaunchSessionHandler | WakeAgentHandler | PauseFactoryHandler | ResumeFactoryHandler
]:
    """One instance of each class in the modules' `COMMAND_HANDLERS`; a class not built here fails the start."""
    built = {
        SyncStagingHandler: SyncStagingHandler(outside.git, app_token, repo.url, home.gate),
        LaunchSessionHandler: _launch_session_handler(home, outside, config, sessions, records),
        WakeAgentHandler: WakeAgentHandler(
            config,
            outside.claude,
            outside.tmux,
            sessions.registry,
            records,
            snapshots,
            UnixSocketMessagingApi(),
            FileDoorbell(home.doorbells),
        ),
        PauseFactoryHandler: PauseFactoryHandler(pause),
        ResumeFactoryHandler: ResumeFactoryHandler(resume),
    }
    return [
        built[handler]
        for handler in [
            *DELIVERY_COMMAND_HANDLERS,
            *SESSIONS_COMMAND_HANDLERS,
            *CONTROL_COMMAND_HANDLERS,
        ]
    ]


def _launch_session_handler(
    home: FactoryHome,
    outside: OutsideCalls,
    config: ConfigRepository,
    sessions: _SessionStores,
    records: RecordRepository,
) -> LaunchSessionHandler:
    def runtime_sha() -> str:
        """Until the locked deploy exists, sessions run the runtime of `main` as the start fetched it."""
        sha = outside.git.ref_sha(home.work, f"refs/remotes/{REMOTE_MAIN_BRANCH}")
        if sha is None:
            raise FactoryError(ErrorCode.UNKNOWN, f"{home.work} has no {REMOTE_MAIN_BRANCH}")
        return sha

    return LaunchSessionHandler(
        config,
        outside.claude,
        outside.tmux,
        outside.login_env,
        sessions.locks,
        FileSettingsRepository(RUNTIME / "settings", home.settings),
        FileSessionEnvRepository(home.session_env),
        sessions.claude_config,
        sessions.registry,
        records,
        home,
        [sys.executable, str(RUNTIME / "celestia" / "apps" / "factory_exec.py")],
        runtime_sha,
        UserClaudeSettingsRepository(Path.home() / ".claude" / "settings.json"),
    )


def _control_controller(
    home: FactoryHome,
    repo: GitHubRepo,
    outside: OutsideCalls,
    config: ConfigRepository,
    app_token: AppTokenApi,
    bus: CommandBus,
    health: JsonHealthProblemRepository,
    sessions: _SessionStores,
    snapshots: JsonSnapshotRepository,
    stop: JsonStopRepository,
    records: RecordRepository,
    uv: str,
    pause: PauseFactoryUseCase,
    resume: ResumeFactoryUseCase,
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
        sessions.registry,
        sessions.locks,
        sessions.claude_config,
        FileCliShimRepository(home.bin, uv, RUNTIME / "celestia" / "apps" / "cli_app.py"),
        FileCliShimRepository(
            home.bin,
            uv,
            RUNTIME / "celestia" / "apps" / "statusline_app.py",
            STATUSLINE_SHIM,
        ),
        outside.power,
        stop,
    )
    watch_power = WatchPowerUseCase(outside.power, snapshots, health)
    return ControlController(
        start,
        GetStatusUseCase(health, stop, sessions.registry, snapshots),
        watch_power,
        pause,
        resume,
        StopFactoryUseCase(stop, sessions.registry, records, bus, health),
        SetHoldUseCase(snapshots, sessions.registry, config, health),
    )


def _metering_controller(
    home: FactoryHome,
    outside: OutsideCalls,
    config: ConfigRepository,
    sessions: _SessionStores,
    records: RecordRepository,
    snapshots: JsonSnapshotRepository,
    bus: CommandBus,
) -> MeteringController:
    """The `tick` meter pass and `hook.stop-failure` (AD-13)."""
    meters = FileMeterRepository(home.meter)
    return MeteringController(
        SumMetersUseCase(
            meters,
            JsonMeterStateRepository(home.meter_state_file),
            snapshots,
            config,
            sessions.registry,
            records,
            bus,
        ),
        HandleRateLimitUseCase(bus, meters, snapshots, config),
    )


def _observing_controller(home: FactoryHome, journal: WriteJournal) -> ObservingController:
    """`hook.alert` and the spool drain; the same record store and journal the commit checks."""
    records = JsonlRecordRepository(home.factory_root, journal, JsonschemaValidator())
    record_alert = RecordAlertUseCase(records, home.state_worktree.is_dir)
    return ObservingController(record_alert, DrainSpoolUseCase(SpoolFileApi(home.spool), record_alert))


def _drain_spool(home: FactoryHome, observing: ObservingController) -> None:
    """Replay the hook reports of the downtime, once the state worktree can take a record.

    A record would create `gate/state/.factory/`, which stops the gate clone of the first loop. A spool
    that cannot be read is not a reason to refuse to serve.
    """
    if not home.state_worktree.is_dir():
        logger.info("spool kept until %s exists", home.state_worktree)
        return
    try:
        drained = observing.drain_spool()
    except (FactoryError, OSError) as error:
        logger.warning("the spool was not drained; the next start retries it: %r", error)
        return
    if drained.ids:
        logger.info("replayed %d hook report(s) from the spool", len(drained.ids))


def _install_hook_shims(home: FactoryHome, uv: str) -> None:
    """`bin/celestia-hook` for the Role hooks, and the project guard shared by every repo."""
    hook_app = RUNTIME / "celestia" / "apps" / "hook_app.py"
    try:
        FileCliShimRepository(home.bin, uv, hook_app, HOOK_SHIM).install()
        FileGuardShimRepository(home.root.parent / "bin", uv, hook_app).install()
    except (FactoryError, OSError) as error:
        logger.warning("the hook shims were not written; the guards stay off: %r", error)


def _publishing_controller(
    home: FactoryHome, repo: GitHubRepo, outside: OutsideCalls, app_token: AppTokenApi, journal: WriteJournal
) -> PublishingController:
    return PublishingController(
        PrepareStateUseCase(outside.git, app_token, repo, home.gate),
        CommitStateUseCase(
            outside.git,
            app_token,
            journal,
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
