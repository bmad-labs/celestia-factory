# /// script
# requires-python = ">=3.14"
# dependencies = ["jsonschema==4.26.0", "pyyaml==6.0.2"]
# ///
import argparse
import asyncio
import importlib
import logging
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.modules.auth import auth_module
from celestia.modules.auth.auth_controller import AuthController
from celestia.modules.auth.commands import COMMAND_HANDLERS as AUTH_COMMAND_HANDLERS
from celestia.modules.auth.commands.handlers.require_login_handler import RequireLoginHandler
from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator
from celestia.modules.clocks import clocks_module
from celestia.modules.clocks.models.requests.advance_help_clocks_request import AdvanceHelpClocksRequest
from celestia.modules.clocks.usecases.advance_help_clocks_usecase import AdvanceHelpClocksUseCase
from celestia.modules.clocks.usecases.apply_escalation_deadlines_usecase import (
    ApplyEscalationDeadlinesUseCase,
)
from celestia.modules.clocks.usecases.archive_stale_health_usecase import ArchiveStaleHealthUseCase
from celestia.modules.clocks.usecases.rewake_inboxes_usecase import RewakeInboxesUseCase
from celestia.modules.clocks.usecases.run_health_digest_usecase import RunHealthDigestUseCase
from celestia.modules.clocks.usecases.sweep_obligations_usecase import SweepObligationsUseCase
from celestia.modules.control import control_module
from celestia.modules.control.commands import COMMAND_HANDLERS as CONTROL_COMMAND_HANDLERS
from celestia.modules.control.commands.handlers.pause_factory_handler import PauseFactoryHandler
from celestia.modules.control.commands.handlers.resume_factory_handler import ResumeFactoryHandler
from celestia.modules.control.control_controller import ControlController
from celestia.modules.control.usecases.deploy_runtime_usecase import DeployRuntimeUseCase
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.load_app_environment_usecase import (
    LoadAppEnvironmentUseCase,
)
from celestia.modules.control.usecases.pause_factory_usecase import PauseFactoryUseCase
from celestia.modules.control.usecases.prepare_claude_code_usecase import (
    PrepareClaudeCodeUseCase,
)
from celestia.modules.control.usecases.restart_runner_usecase import RestartRunnerUseCase
from celestia.modules.control.usecases.resume_factory_usecase import ResumeFactoryUseCase
from celestia.modules.control.usecases.set_hold_usecase import SetHoldUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.modules.control.usecases.stop_factory_usecase import StopFactoryUseCase
from celestia.modules.control.usecases.watch_power_usecase import WatchPowerUseCase
from celestia.modules.control.usecases.watch_runtime_usecase import WatchRuntimeUseCase
from celestia.modules.delivery import delivery_module
from celestia.modules.delivery.commands import COMMAND_HANDLERS as DELIVERY_COMMAND_HANDLERS
from celestia.modules.delivery.commands.handlers.announce_retro_handler import AnnounceRetroHandler
from celestia.modules.delivery.commands.handlers.dispatch_story_handler import DispatchStoryHandler
from celestia.modules.delivery.commands.handlers.grade_readiness_handler import GradeReadinessHandler
from celestia.modules.delivery.commands.handlers.park_story_handler import ParkStoryHandler
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.delivery.delivery_controller import DeliveryController
from celestia.modules.delivery.usecases.announce_release_usecase import AnnounceReleaseUseCase
from celestia.modules.delivery.usecases.announce_retro_usecase import AnnounceRetroUseCase
from celestia.modules.delivery.usecases.announce_setup_ready_usecase import AnnounceSetupReadyUseCase
from celestia.modules.delivery.usecases.dispatch_story_usecase import DispatchStoryUseCase
from celestia.modules.delivery.usecases.execute_request_usecase import ExecuteRequestUseCase
from celestia.modules.delivery.usecases.grade_readiness_usecase import GradeReadinessUseCase
from celestia.modules.delivery.usecases.merge_proposal_usecase import MergeProposalUseCase
from celestia.modules.delivery.usecases.park_story_usecase import ParkStoryUseCase
from celestia.modules.delivery.usecases.read_build_result_usecase import ReadBuildResultUseCase
from celestia.modules.delivery.usecases.reconcile_runs_usecase import ReconcileRunsUseCase
from celestia.modules.delivery.usecases.refresh_refs_usecase import RefreshRefsUseCase
from celestia.modules.delivery.usecases.refresh_worktrees_usecase import RefreshWorktreesUseCase
from celestia.modules.delivery.usecases.report_changes_usecase import ReportChangesUseCase
from celestia.modules.delivery.usecases.review_blueprint_usecase import ReviewBlueprintUseCase
from celestia.modules.github_writes import github_writes_module
from celestia.modules.github_writes.github_writes_controller import GithubWritesController
from celestia.modules.github_writes.usecases.close_pr_usecase import ClosePrUseCase
from celestia.modules.github_writes.usecases.open_issue_usecase import OpenIssueUseCase
from celestia.modules.github_writes.usecases.open_pr_usecase import OpenPrUseCase
from celestia.modules.github_writes.usecases.post_comment_usecase import PostCommentUseCase
from celestia.modules.github_writes.usecases.push_own_branch_usecase import PushOwnBranchUseCase
from celestia.modules.github_writes.usecases.show_pr_usecase import ShowPrUseCase
from celestia.modules.help import help_module
from celestia.modules.help.commands import COMMAND_HANDLERS as HELP_COMMAND_HANDLERS
from celestia.modules.help.commands.handlers.open_escalation_handler import OpenEscalationHandler
from celestia.modules.help.help_controller import HelpController
from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.help.usecases.move_up_help_usecase import MoveHelpUpUseCase
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.record_decision_usecase import RecordDecisionUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase
from celestia.modules.knowledge import knowledge_module
from celestia.modules.knowledge.knowledge_controller import KnowledgeController
from celestia.modules.knowledge.usecases.announce_daily_review_usecase import (
    AnnounceDailyReviewUseCase,
)
from celestia.modules.knowledge.usecases.decline_wiki_proposal_usecase import (
    DeclineWikiProposalUseCase,
)
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.modules.knowledge.usecases.lint_wikis_usecase import LintWikisUseCase
from celestia.modules.knowledge.usecases.propose_wiki_change_usecase import ProposeWikiChangeUseCase
from celestia.modules.knowledge.usecases.write_wiki_page_usecase import WriteWikiPageUseCase
from celestia.modules.memory import memory_module
from celestia.modules.memory.memory_controller import MemoryController
from celestia.modules.memory.usecases.add_diary_entry_usecase import AddDiaryEntryUseCase
from celestia.modules.memory.usecases.add_memory_usecase import AddMemoryUseCase
from celestia.modules.memory.usecases.list_memory_usecase import ListMemoryUseCase
from celestia.modules.memory.usecases.retire_memory_usecase import RetireMemoryUseCase
from celestia.modules.memory.usecases.write_handover_usecase import WriteHandoverUseCase
from celestia.modules.metering import metering_module
from celestia.modules.metering.commands import COMMAND_HANDLERS as METERING_COMMAND_HANDLERS
from celestia.modules.metering.commands.handlers.record_run_cost_handler import RecordRunCostHandler
from celestia.modules.metering.commands.handlers.summarize_story_cost_handler import (
    SummarizeStoryCostHandler,
)
from celestia.modules.metering.metering_controller import MeteringController
from celestia.modules.metering.usecases.handle_rate_limit_usecase import HandleRateLimitUseCase
from celestia.modules.metering.usecases.record_run_cost_usecase import RecordRunCostUseCase
from celestia.modules.metering.usecases.sum_meters_usecase import SumMetersUseCase
from celestia.modules.metering.usecases.summarize_story_cost_usecase import (
    SummarizeStoryCostUseCase,
)
from celestia.modules.observing import observing_module
from celestia.modules.observing.observing_controller import ObservingController
from celestia.modules.observing.usecases.drain_spool_usecase import DrainSpoolUseCase
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.modules.observing.usecases.record_sent_message_usecase import RecordSentMessageUseCase
from celestia.modules.observing.usecases.watch_github_usecase import WatchGitHubUseCase
from celestia.modules.publishing import publishing_module
from celestia.modules.publishing.commands import COMMAND_HANDLERS as PUBLISHING_COMMAND_HANDLERS
from celestia.modules.publishing.commands.handlers.publish_wiki_handler import PublishWikiHandler
from celestia.modules.publishing.commands.handlers.sync_board_handler import SyncBoardHandler
from celestia.modules.publishing.publishing_controller import PublishingController
from celestia.modules.publishing.usecases.commit_state_usecase import CommitStateUseCase
from celestia.modules.publishing.usecases.prepare_state_usecase import PrepareStateUseCase
from celestia.modules.publishing.usecases.publish_wiki_usecase import PublishWikiUseCase
from celestia.modules.publishing.usecases.renew_app_token_usecase import RenewAppTokenUseCase
from celestia.modules.publishing.usecases.sync_board_usecase import SyncBoardUseCase
from celestia.modules.reading import reading_module
from celestia.modules.reading.reading_controller import ReadingController
from celestia.modules.reading.usecases.read_session_log_usecase import ReadSessionLogUseCase
from celestia.modules.reading.usecases.restore_read import RestoreRead
from celestia.modules.reading.usecases.search_records_usecase import SearchRecordsUseCase
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.modules.reading.usecases.tail_records_usecase import TailRecordsUseCase
from celestia.modules.sessions import sessions_module
from celestia.modules.sessions.commands import COMMAND_HANDLERS as SESSIONS_COMMAND_HANDLERS
from celestia.modules.sessions.commands.handlers.epic_restart_handler import EpicRestartHandler
from celestia.modules.sessions.commands.handlers.launch_session_handler import LaunchSessionHandler
from celestia.modules.sessions.commands.handlers.stop_session_handler import StopSessionHandler
from celestia.modules.sessions.commands.handlers.wake_agent_handler import WakeAgentHandler
from celestia.modules.sessions.sessions_controller import SessionsController
from celestia.modules.sessions.usecases.advance_stop_usecase import AdvanceStopUseCase
from celestia.modules.sessions.usecases.check_turn_outcome_usecase import CheckTurnOutcomeUseCase
from celestia.modules.sessions.usecases.compact_session_usecase import CompactSessionUseCase
from celestia.modules.sessions.usecases.confirm_final_save_usecase import ConfirmFinalSaveUseCase
from celestia.modules.sessions.usecases.count_compaction_usecase import CountCompactionUseCase
from celestia.modules.sessions.usecases.end_turn_usecase import EndTurnUseCase
from celestia.modules.sessions.usecases.epic_restart_usecase import EpicRestartUseCase
from celestia.modules.sessions.usecases.note_turn_outcome_usecase import NoteTurnOutcomeUseCase
from celestia.modules.sessions.usecases.recover_after_sleep_usecase import RecoverAfterSleepUseCase
from celestia.modules.sessions.usecases.refresh_session_status_usecase import (
    RefreshSessionStatusUseCase,
)
from celestia.modules.sessions.usecases.register_session_start_usecase import (
    RegisterSessionStartUseCase,
)
from celestia.modules.sessions.usecases.relaunch import RelaunchSession
from celestia.modules.sessions.usecases.restart_on_signal_usecase import RestartOnSignalUseCase
from celestia.modules.sessions.usecases.stop_session_usecase import StopSessionUseCase
from celestia.modules.story import story_module
from celestia.modules.story.story_controller import StoryController
from celestia.modules.story.usecases.list_worktrees_usecase import ListWorktreesUseCase
from celestia.modules.story.usecases.record_holdout_result_usecase import RecordHoldoutResultUseCase
from celestia.modules.story.usecases.set_run_state_usecase import SetRunStateUseCase
from celestia.modules.story.usecases.submit_verdict_usecase import SubmitVerdictUseCase
from celestia.modules.talk import talk_module
from celestia.modules.talk.commands import COMMAND_HANDLERS as TALK_COMMAND_HANDLERS
from celestia.modules.talk.commands.handlers.ensure_general_channel_handler import (
    EnsureGeneralChannelHandler,
)
from celestia.modules.talk.commands.handlers.ensure_interviews_channel_handler import (
    EnsureInterviewsChannelHandler,
)
from celestia.modules.talk.commands.handlers.ensure_lab_channel_handler import (
    EnsureLabChannelHandler,
)
from celestia.modules.talk.commands.handlers.seed_contacts_handler import SeedContactsHandler
from celestia.modules.talk.talk_controller import TalkController
from celestia.modules.talk.usecases.add_channel_member_usecase import AddChannelMemberUseCase
from celestia.modules.talk.usecases.create_channel_usecase import CreateChannelUseCase
from celestia.modules.talk.usecases.ensure_general_channel_usecase import EnsureGeneralChannelUseCase
from celestia.modules.talk.usecases.ensure_interviews_channel_usecase import (
    EnsureInterviewsChannelUseCase,
)
from celestia.modules.talk.usecases.ensure_lab_channel_usecase import EnsureLabChannelUseCase
from celestia.modules.talk.usecases.post_to_channel_usecase import PostToChannelUseCase
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.modules.talk.usecases.seed_contacts_usecase import SeedContactsUseCase
from celestia.modules.talk.usecases.set_contacts_usecase import SetContactsUseCase
from celestia.shared.api.impl.app_token_on_first_use import AppTokenOnFirstUse
from celestia.shared.api.impl.claude_auth_api import ClaudeAuthProcessApi
from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi
from celestia.shared.api.impl.claude_smoke_process_api import ClaudeSmokeProcessApi
from celestia.shared.api.impl.claude_smoke_test_api import ClaudeSmokeTestApi
from celestia.shared.api.impl.claude_transcript_api import ClaudeTranscriptApi
from celestia.shared.api.impl.flock_session_lock_api import FlockSessionLockApi
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.github_app_token_api import GitHubAppTokenApi
from celestia.shared.api.impl.github_gh_api import GitHubGhApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.login_shell_env_api import LoginShellEnvApi
from celestia.shared.api.impl.macos_keychain_api import MacosKeychainApi
from celestia.shared.api.impl.macos_launchd_api import MacosLaunchdApi
from celestia.shared.api.impl.macos_power_api import MacosPowerApi
from celestia.shared.api.impl.macos_process_tree_api import MacosProcessTreeApi
from celestia.shared.api.impl.npm_claude_install_api import NpmClaudeInstallApi
from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi
from celestia.shared.api.impl.posix_process_api import PosixProcessApi
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.api.impl.runtime_start_check import RuntimeStartCheck
from celestia.shared.api.impl.spool_file_api import SpoolFileApi
from celestia.shared.api.impl.system_clock_api import SystemClockApi
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.api.impl.unix_socket_messaging_api import UnixSocketMessagingApi
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.claude_auth_api import ClaudeAuthApi
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.claude_install_api import ClaudeInstallApi
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.apis.keychain_api import KeychainApi
from celestia.shared.domain.apis.launchd_api import LaunchdApi
from celestia.shared.domain.apis.login_env_api import LoginEnvApi
from celestia.shared.domain.apis.power_api import PowerApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.process_tree_api import ProcessTreeApi
from celestia.shared.domain.apis.smoke_test_api import SmokeTestApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.branches import (
    APPROVE_WORKTREE,
    MERGE_WORKTREE,
    READINESS_WORKTREE,
)
from celestia.shared.domain.constants.timings import (
    APP_TOKEN_RENEWAL_INTERVAL,
    RUNNER_LOOP_INTERVAL,
    RUNNER_TICK_INTERVAL,
)
from celestia.shared.domain.entities.config import Config
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.repositories.write_journal import WriteJournal
from celestia.shared.domain.rules.bind_caller import bind_caller
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import MAX_SOCKET_PATH_BYTES, FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.files.repositories.claude_transcript_repository import (
    ClaudeTranscriptRepository,
)
from celestia.shared.files.repositories.file_app_env_repository import FileAppEnvRepository
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository
from celestia.shared.files.repositories.file_claude_config_repository import FileClaudeConfigRepository
from celestia.shared.files.repositories.file_doorbell import FileDoorbell
from celestia.shared.files.repositories.file_meter_repository import FileMeterRepository
from celestia.shared.files.repositories.file_runtime_repository import FileRuntimeRepository
from celestia.shared.files.repositories.file_runtime_shims_repository import FileRuntimeShimsRepository
from celestia.shared.files.repositories.file_session_env_repository import FileSessionEnvRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)
from celestia.shared.files.repositories.json_epic_restart_repository import JsonEpicRestartRepository
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.json_meter_state_repository import (
    JsonMeterStateRepository,
)
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.json_stop_repository import JsonStopRepository
from celestia.shared.files.repositories.json_wiki_lint_day_repository import (
    JsonWikiLintDayRepository,
)
from celestia.shared.files.repositories.json_wiki_publish_repository import (
    JsonWikiPublishRepository,
)
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.rejected_change_file_repository import RejectedChangeFileRepository
from celestia.shared.files.repositories.skill_file_repository import FileSkillRepository
from celestia.shared.files.repositories.user_claude_settings_repository import (
    UserClaudeSettingsRepository,
)
from celestia.shared.files.repositories.wiki_file_repository import WikiFileRepository
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.shared.transports.cli.runner_commands import runner_job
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
    github: Callable[[AppTokenApi, Callable[[], None], Callable[[], str | None]], GitHubApi]
    claude: ClaudeCliApi
    auth: ClaudeAuthApi
    tmux: TmuxApi
    login_env: LoginEnvApi
    power: PowerApi
    clock: Callable[[RecordRepository], ClockApi]
    process: ProcessApi
    install: ClaudeInstallApi
    smoke: SmokeTestApi
    keychain: KeychainApi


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
    keychain = MacosKeychainApi()

    def app_token(config: Config) -> AppTokenApi:
        return GitHubAppTokenApi(
            keychain,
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
        lambda token, renew, board_token: GitHubGhApi(
            repo, home.gh_config, token, renew, run, board_token=board_token
        ),
        ClaudeCliProcessApi(home.claude_tools, home.claude_config, run),
        ClaudeAuthProcessApi(home.claude_tools, home.claude_config, run),
        TmuxCliApi(lambda: login_env.environment().get("PATH", ""), run),
        login_env,
        MacosPowerApi(),
        lambda records: SystemClockApi(records),
        PosixProcessApi(run),
        NpmClaudeInstallApi(home.claude_tools, run),
        ClaudeSmokeTestApi(
            home.claude_tools,
            ClaudeSmokeProcessApi(f"celestia-smoke-{repo.slug}", run),
            UserClaudeSettingsRepository(Path.home() / ".claude" / "settings.json").provider(),
            Path.home() / ".claude" / "settings.json",
        ),
        keychain,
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


def _main_branch(config: ConfigRepository) -> MainBranch:
    """`factory.toml` `main_branch`, read once: a changed config is a new runtime tree, and `start` reloads.

    An invalid config gets the default: it mints no App token, so no git or GitHub call reads the branch
    before a valid config arrives with its own tree and its own runner.
    """
    try:
        return config.load().factory.main_branch
    except FactoryError:
        return MainBranch()


def _product_layout(config: ConfigRepository) -> ProductLayout:
    """`factory.toml` `[layout]`, read once, as `main_branch` is: a changed config is a new runtime tree.

    An invalid config gets the default layout: it starts no Agent, so no guard or plan read uses it
    before a valid config arrives with its own runner.
    """
    try:
        return config.load().factory.layout
    except FactoryError:
        return DEFAULT_LAYOUT


def _running_runtime_sha(home: FactoryHome) -> str | None:
    """The SHA of the deploy this process started from; None when it runs from a checkout.

    A runner keeps its own code until launchd reloads it, so `celestia start` compares this with the
    deploy `registry/runtime.json` names.
    """
    # RUNTIME has every link resolved, so a home behind a link must be too: `/tmp` is one on macOS.
    return RUNTIME.name if RUNTIME.parent == home.runtime.resolve() else None


def build_runner(
    home: FactoryHome,
    repo: GitHubRepo,
    config_directory: Path,
    outside: OutsideCalls,
    launchd: LaunchdApi | None = None,
) -> Runner:
    # The socket keeps the given path, which must fit the Unix socket limit; everything else is absolute,
    # since sessions and tmux do not share the runner's working folder.
    socket = home.socket
    home = FactoryHome(home.root.absolute())
    runtime_sha = _running_runtime_sha(home)
    uv = shutil.which("uv") or "uv"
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
    # One store for every Wiki page and Wiki Proposal file, so each write is journaled once.
    wiki_files = WikiFileRepository(home.factory_root, journal)
    health = JsonHealthProblemRepository(home.health_file)
    registry = JsonRegistryRepository(home.sessions_file)
    # One meter store for the tick, the compaction count and every Story's cost reading (AD-13).
    meters = FileMeterRepository(home.meter)
    # The stop's steps live outside `.factory/`: they are runner state, not committed Factory records.
    stop = JsonStopRepository(home.stop_file)
    sessions = _SessionStores(
        registry,
        FlockSessionLockApi(home.session_lock),
        FileClaudeConfigRepository(home.claude_config, Path.home() / ".claude" / "skills"),
    )
    config_repository = TomlConfigRepository(config_directory, JsonschemaValidator())
    # One pending Claude Code login for `control.login`, the start gate and every launch (FR-39, AD-25).
    login = LoginCoordinator(config_repository, outside.auth, home.login_file)
    app_token = AppTokenOnFirstUse(config_repository, outside.app_token)
    main_branch = _main_branch(config_repository)
    layout = _product_layout(config_repository)

    def board_token() -> str | None:
        """The Projects-only PAT, when the User put one in the keychain; a missing item is no start fault."""
        login = config_repository.load().factory.user_github_login
        return MacosKeychainApi().read(f"celestia.{repo.slug}.board-pat", login)

    # One renewal path for the 55-minute timer and for a `gh` that answers 401 (github.md).
    renew_token = RenewAppTokenUseCase(app_token)
    github = outside.github(app_token, renew_token.execute, board_token)
    runtime = FileRuntimeRepository(home.runtime, home.runtime_record, PosixFilePermissionsApi())
    shims = FileRuntimeShimsRepository(home.bin, home.root.parent / "bin", uv)
    deployed = runtime.deployed()
    _install_shims(shims, deployed.root if deployed is not None else RUNTIME)
    restart_runner = RestartRunnerUseCase(
        launchd
        or MacosLaunchdApi(
            Path.home() / "Library" / "LaunchAgents",
            reload_file=home.reload_file,
            stop_file=home.stop_file,
        ),
        lambda root: runner_job(repo, home, root, uv),
        runtime,
        registry,
        stop,
        health,
        records,
        outside.process,
        runtime_sha,
        home.reload_file,
    )
    start_check = RuntimeStartCheck(uv)

    def check_runtime(folder: Path) -> None:
        """A tree may run when its config loads and its own runner program starts (AD-9)."""
        TomlConfigRepository(folder / "config", JsonschemaValidator()).load()
        start_check(folder)

    deploy = DeployRuntimeUseCase(
        outside.git,
        app_token,
        runtime,
        shims,
        health,
        home.gate,
        check_runtime,
        lambda: runtime_sha,
        lambda: (entry.runtime_sha for entry in registry.sessions()),
        main_branch=main_branch,
    )
    # The timers hold these lists, so entries added after the runner started run from their next tick.
    entries: dict[str, list[TimerEntry]] = {"tick": [], "loop": [], "token": []}
    # The login deadline stops its child on the tick, with no call from the User (AC 4, AD-25).
    for timer, named in auth_module.timer_entries(login).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    # One command bus per runner process; every module's handlers are on it. The publishing loop sends
    # `SyncBoardCommand` through it, so it exists before the timers are registered.
    bus = CommandBus()

    def config_is_good(config: Config) -> None:
        """Close the `config` problem; register the publishing entries if an invalid config kept them out."""
        health.remove(CONFIG_PROBLEM)
        if any(entry.name.startswith(PUBLISHING_PREFIX) for named in entries.values() for entry in named):
            return
        publishing = _publishing_controller(
            home,
            repo,
            outside,
            app_token,
            journal,
            renew_token,
            records,
            snapshots,
            config_repository,
            github,
            wiki_files,
            health,
            bus,
        )
        for timer, named in publishing_module.timer_entries(publishing).items():
            entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
        # A config repaired after the build registers the state commit now: the reload stays after it.
        _move_restart_last(entries, restart_runner)

    try:
        config_is_good(config_repository.load())
    except FactoryError as error:
        # The socket still serves, so the User sees the problem in `celestia status`.
        logger.error("config is invalid, nothing is published: %s", error.message)
        health.add(CONFIG_PROBLEM, error.message, datetime.now(UTC))
    # The pause and resume paths are shared: `control.*` owns them, and the `metering` module sends
    # their commands for a plan limit (AD-13).
    pause = PauseFactoryUseCase(outside.power, snapshots, sessions.registry, records, bus, health)
    resume = ResumeFactoryUseCase(outside.power, snapshots, sessions.registry, records, bus, health)
    grade_readiness = GradeReadinessUseCase(
        records,
        FileBlueprintRepository(),
        outside.git,
        home.gate / READINESS_WORKTREE,
        github=github,
        app_token=app_token,
        bus=bus,
        layout=layout,
    )
    # The plan and the tip come from the readiness worktree, because `delivery.readiness` fetches and
    # resets that tree earlier on the same loop tick, and a Story's `done` status lives in its spec there.
    announce_release = AnnounceReleaseUseCase(
        records,
        YamlPlanRepository(home.gate / READINESS_WORKTREE, PyYamlParser(), JsonschemaValidator(), layout),
        outside.git,
        home.gate / READINESS_WORKTREE,
        bus,
    )
    # The plan and `origin/staging` come from the gate's merge tree, the tree the board sync resets, so a
    # Story merged less than one loop ago can answer `CF411` until that sync runs.
    merge_plan = YamlPlanRepository(home.gate / MERGE_WORKTREE, PyYamlParser(), JsonschemaValidator(), layout)
    # The Epic restart the merge asks for, and the loop entry that retries one a refusal held back.
    # One repository for the use case and the claim gate: both read `registry/epic-restart.json`.
    epic_restart_pending = JsonEpicRestartRepository(home.epic_restart_file)
    epic_restart = EpicRestartUseCase(
        stop,
        sessions.registry,
        records,
        merge_plan,
        epic_restart_pending,
        bus,
        health,
    )
    handlers = _command_handlers(
        home,
        repo,
        outside,
        app_token,
        config_repository,
        sessions,
        records,
        snapshots,
        stop,
        github,
        health,
        pause,
        resume,
        runtime,
        bus,
        grade_readiness,
        epic_restart,
        meters,
        wiki_files,
        login,
        main_branch,
        layout,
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
    restart_on_signal = RestartOnSignalUseCase(
        sessions.registry,
        stop,
        runtime,
        outside.process,
        sessions.locks,
        RelaunchSession(bus, outside.git, app_token, home, sessions.claude_config),
        records,
        bus,
        health,
        snapshots,
        config_repository,
    )
    # One store each for the tick and for the hooks: `meter/<session_id>.state.json` (D23).
    compaction_states = JsonCompactionStateRepository(home.meter)
    compact_session = CompactSessionUseCase(
        sessions.registry,
        meters,
        compaction_states,
        records,
        snapshots,
        health,
        bus,
        outside.tmux,
        outside.clock(records),
    )
    sessions_controller = SessionsController(
        RegisterSessionStartUseCase(sessions.registry, records, compaction_states, home=home),
        refresh_status,
        recover_after_sleep,
        advance_stop,
        ConfirmFinalSaveUseCase(stop, records, sessions.registry),
        CountCompactionUseCase(sessions.registry, compaction_states),
        restart_on_signal,
        compact_session,
        epic_restart,
        check_turn=CheckTurnOutcomeUseCase(records, sessions.registry, config_repository),
        end_turn=EndTurnUseCase(records),
        note_outcome=NoteTurnOutcomeUseCase(sessions.registry),
    )
    for timer, named in sessions_module.timer_entries(sessions_controller).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    # The re-wake reads the statuses the refresh just saved, so it runs after it on the same tick.
    rewake = RewakeInboxesUseCase(sessions.registry, records, bus)
    advance_help = AdvanceHelpClocksUseCase(records, bus, outside.clock(records))
    apply_deadlines = ApplyEscalationDeadlinesUseCase(records, bus, outside.clock(records))
    close_escalation = CloseEscalationUseCase(github, records, repo)
    sweep_obligations = SweepObligationsUseCase(
        records,
        sessions.registry,
        health,
        config_repository,
        bus,
        outside.clock(records),
        outside.git,
        home.gate,
        repo.slug,
        merge_plan,
        close_escalation,
        layout=layout,
    )
    run_health_digest = RunHealthDigestUseCase(
        records,
        sessions.registry,
        health,
        outside.git,
        app_token,
        github,
        sessions.locks,
        outside.process,
        bus,
        outside.clock(records),
        home.gate,
        config_repository,
        ClaudeTranscriptRepository(home.claude_config),
    )
    archive_stale_health = ArchiveStaleHealthUseCase(health, records, outside.clock(records))
    for timer, named in clocks_module.timer_entries(
        rewake, advance_help, apply_deadlines, sweep_obligations, run_health_digest, archive_stale_health
    ).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    _close_problems_of_unregistered_entries(health, entries)
    start_config = _ConfigWithGoodLoadHook(config_repository, config_is_good)
    control = _control_controller(
        home,
        repo,
        outside,
        start_config,
        app_token,
        github,
        bus,
        health,
        sessions,
        snapshots,
        stop,
        records,
        deploy,
        pause,
        resume,
        runtime_sha,
        layout,
    )
    for timer, named in control_module.timer_entries(control).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    metering = _metering_controller(
        home,
        outside,
        config_repository,
        sessions,
        records,
        snapshots,
        bus,
        meters,
        health,
        close_escalation,
    )
    for timer, named in metering_module.timer_entries(metering).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    observing = _observing_controller(
        home, records, config_repository, health, sessions.registry, bus, layout
    )
    watch_github = WatchGitHubUseCase(
        github, records, snapshots, config_repository, health, bus, main_branch=main_branch, layout=layout
    )
    for timer, named in observing_module.timer_entries(watch_github).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    talk = TalkController(
        CreateChannelUseCase(records),
        AddChannelMemberUseCase(records),
        PostToChannelUseCase(records, bus),
        ReadInboxUseCase(records),
        SetContactsUseCase(snapshots),
        layout=layout,
    )
    help = HelpController(
        OpenHelpUseCase(records, bus),
        ReplyHelpUseCase(records, bus, lambda: advance_help.execute(AdvanceHelpClocksRequest())),
        MoveHelpUpUseCase(records, bus),
        OpenEscalationUseCase(github, records, sessions.registry, config_repository, repo),
        close_escalation,
        RecordDecisionUseCase(github, records, sessions.registry, bus, config_repository),
    )
    github_writes = GithubWritesController(
        PushOwnBranchUseCase(
            outside.git, app_token, home.work, records, snapshots, main_branch=main_branch, layout=layout
        ),
        OpenPrUseCase(
            github,
            sessions.registry,
            outside.git,
            home.work,
            config_repository,
            snapshots,
            merge_plan,
            main_branch=main_branch,
            app_token=app_token,
            layout=layout,
        ),
        PostCommentUseCase(github, sessions.registry, records, config_repository),
        OpenIssueUseCase(github, sessions.registry, config_repository),
        ShowPrUseCase(github),
        ClosePrUseCase(github, sessions.registry, records, config_repository),
    )
    memory = MemoryController(
        AddDiaryEntryUseCase(records),
        AddMemoryUseCase(records),
        ListMemoryUseCase(records),
        RetireMemoryUseCase(records, home.factory_root),
        WriteHandoverUseCase(records),
    )
    # The one writer of `worktrees.json` on the loop, and the Lab create's writer for the Validator entry.
    refresh_worktrees = RefreshWorktreesUseCase(outside.git, snapshots, records)
    execute_request = ExecuteRequestUseCase(
        github,
        outside.git,
        app_token,
        config_repository,
        records,
        snapshots,
        sessions.registry,
        sessions.locks,
        stop,
        outside.process,
        bus,
        home.gate,
        home.gate / APPROVE_WORKTREE,
        home,
        merge_plan,
        health,
        refresh_worktrees,
        MergeProposalUseCase(
            github,
            outside.git,
            app_token,
            config_repository,
            snapshots,
            home.gate,
            deploy.try_out,
            main_branch=main_branch,
            layout=layout,
        ),
        RefreshRefsUseCase(
            outside.git,
            app_token,
            merge_plan,
            home.gate,
            home.gate / APPROVE_WORKTREE,
            layout=layout,
        ),
        main_branch=main_branch,
        layout=layout,
    )
    delivery = DeliveryController(
        execute_request,
        ReconcileRunsUseCase(
            records,
            sessions.registry,
            outside.git,
            sessions.locks,
            outside.process,
            snapshots,
            bus,
            home,
            execute_request,
        ),
        ReadBuildResultUseCase(
            records,
            sessions.registry,
            outside.git,
            github,
            app_token,
            config_repository,
            sessions.locks,
            outside.process,
            bus,
            home,
            outside.clock(records),
            snapshots=snapshots,
            layout=layout,
        ),
        refresh_worktrees,
        grade_readiness,
        announce_release,
        AnnounceSetupReadyUseCase(
            records, sessions.registry, merge_plan, config_repository, github, main_branch=main_branch
        ),
        ReportChangesUseCase(github, records, snapshots, config_repository, bus),
        ReviewBlueprintUseCase(github, snapshots, sessions.registry, config_repository, layout=layout),
    )
    for timer, named in delivery_module.timer_entries(delivery).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    story = StoryController(
        SetRunStateUseCase(
            outside.git,
            home.gate,
            merge_plan,
            records,
            snapshots,
            bus,
            github,
            epic_restart_pending,
            main_branch=main_branch,
        ),
        RecordHoldoutResultUseCase(records),
        SubmitVerdictUseCase(github, records, snapshots, sessions.registry, bus, config_repository),
        ListWorktreesUseCase(snapshots),
    )
    lesson_evidence = LessonEvidence(records, github, config_repository, repo)
    knowledge = KnowledgeController(
        ProposeWikiChangeUseCase(records, wiki_files, lesson_evidence),
        WriteWikiPageUseCase(records, wiki_files, lesson_evidence),
        DeclineWikiProposalUseCase(records),
        layout=layout,
    )
    lint_wikis = LintWikisUseCase(
        records,
        wiki_files,
        JsonWikiLintDayRepository(home.wiki_lint_file),
        bus,
    )
    daily_review = AnnounceDailyReviewUseCase(records, bus, github)
    for timer, named in knowledge_module.timer_entries(lint_wikis, daily_review).items():
        entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
    watch_runtime = WatchRuntimeUseCase(
        runtime,
        outside.git,
        records,
        health,
        bus,
        home.gate,
        runtime_sha,
        lambda: deploy.reads_main,
        main_branch=main_branch,
    )
    entries["loop"].append(TimerEntry(WATCH_ENTRY, watch_runtime.execute))
    # The reload is the loop's last entry: it comes after `publishing.loop` committed the state, and the
    # runner writes nothing after it asks launchd to boot the job out (AD-1).
    _move_restart_last(entries, restart_runner)
    restore_read = RestoreRead(compaction_states)
    reading = ReadingController(
        TailRecordsUseCase(records, restore_read),
        SearchRecordsUseCase(records),
        ShowRecordUseCase(records, home.factory_root, restore_read),
        ReadSessionLogUseCase(records, ClaudeTranscriptRepository(home.claude_config), home),
    )
    _drain_spool(home, observing)
    # `control.auth` and `control.login` share the one pending login of this runner (FR-39, AD-25).
    auth = AuthController(login)

    def bind(chain: Sequence[int]) -> Caller | None:
        return bind_caller(chain, registry.sessions())

    server = RpcServer(
        socket,
        {
            **control_module.rpc_methods(control),
            **auth_module.rpc_methods(auth),
            **observing_module.rpc_methods(observing),
            **reading_module.rpc_methods(reading),
            **memory_module.rpc_methods(memory),
            **knowledge_module.rpc_methods(knowledge),
            **talk_module.rpc_methods(talk),
            **help_module.rpc_methods(help),
            **github_writes_module.rpc_methods(github_writes),
            **delivery_module.rpc_methods(delivery),
            **story_module.rpc_methods(story),
            **sessions_module.rpc_methods(sessions_controller),
            **metering_module.rpc_methods(metering),
        },
        bind,
        executor,
        home.runner_lock,
        JsonschemaValidator(),
        control_module.READ_ONLY_METHODS,
        on_outcome=sessions_controller.note_outcome,
        layout=layout,
        process_chain=outside.process_tree.ancestors,
    )
    intervals = {
        "tick": RUNNER_TICK_INTERVAL,
        "loop": RUNNER_LOOP_INTERVAL,
        "token": APP_TOKEN_RENEWAL_INTERVAL,
    }
    timers = {name: Timer(interval, entries[name], executor, health) for name, interval in intervals.items()}
    return Runner(server, timers, executor)


WATCH_ENTRY = "control.watch-runtime"
RESTART_ENTRY = "control.restart-runner"


def _move_restart_last(entries: dict[str, list[TimerEntry]], restart: RestartRunnerUseCase) -> None:
    """Keep the reload the loop's last entry; a list appended later must not follow it.

    The entry that calls the runtime good stands right before it, so it runs after every other entry.
    """
    watch = [entry for entry in entries["loop"] if entry.name == WATCH_ENTRY]
    others = [entry for entry in entries["loop"] if entry.name not in (WATCH_ENTRY, RESTART_ENTRY)]
    entries["loop"][:] = [*others, *watch, TimerEntry(RESTART_ENTRY, restart.execute)]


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
    stop: JsonStopRepository,
    github: GitHubApi,
    health: JsonHealthProblemRepository,
    pause: PauseFactoryUseCase,
    resume: ResumeFactoryUseCase,
    runtime: FileRuntimeRepository,
    bus: CommandBus,
    grade_readiness: GradeReadinessUseCase,
    epic_restart: EpicRestartUseCase,
    meters: FileMeterRepository,
    wiki: WikiRepository,
    login: LoginCoordinator,
    main_branch: MainBranch,
    layout: ProductLayout,
) -> list[
    SyncStagingHandler
    | DispatchStoryHandler
    | GradeReadinessHandler
    | ParkStoryHandler
    | AnnounceRetroHandler
    | SyncBoardHandler
    | PublishWikiHandler
    | LaunchSessionHandler
    | WakeAgentHandler
    | PauseFactoryHandler
    | ResumeFactoryHandler
    | EnsureGeneralChannelHandler
    | EnsureInterviewsChannelHandler
    | EnsureLabChannelHandler
    | SeedContactsHandler
    | OpenEscalationHandler
    | StopSessionHandler
    | EpicRestartHandler
    | RequireLoginHandler
    | RecordRunCostHandler
    | SummarizeStoryCostHandler
]:
    """One instance of each class in the modules' `COMMAND_HANDLERS`; a class not built here fails the start."""
    merge_plan = YamlPlanRepository(home.gate / MERGE_WORKTREE, PyYamlParser(), JsonschemaValidator(), layout)
    built = {
        SyncStagingHandler: SyncStagingHandler(
            outside.git,
            app_token,
            repo.url,
            home.gate,
            records,
            snapshots,
            health,
            bus,
            merge_plan,
            github=github,
            main_branch=main_branch,
            layout=layout,
        ),
        DispatchStoryHandler: DispatchStoryHandler(
            DispatchStoryUseCase(
                YamlPlanRepository(home.gate / MERGE_WORKTREE, PyYamlParser(), JsonschemaValidator(), layout),
                outside.git,
                app_token,
                records,
                snapshots,
                sessions.registry,
                sessions.locks,
                outside.process,
                bus,
                home,
                main_branch=main_branch,
                layout=layout,
            ),
        ),
        GradeReadinessHandler: GradeReadinessHandler(grade_readiness),
        ParkStoryHandler: ParkStoryHandler(ParkStoryUseCase(snapshots, sessions.registry, bus)),
        AnnounceRetroHandler: AnnounceRetroHandler(
            AnnounceRetroUseCase(
                records, merge_plan, home.gate / MERGE_WORKTREE, outside.git, bus, layout=layout
            )
        ),
        SyncBoardHandler: SyncBoardHandler(
            outside.git,
            app_token,
            home.gate / MERGE_WORKTREE,
            YamlPlanRepository(home.gate / MERGE_WORKTREE, PyYamlParser(), JsonschemaValidator(), layout),
            github,
            config,
            snapshots,
            health,
            records,
            PyYamlParser(),
            layout=layout,
        ),
        PublishWikiHandler: PublishWikiHandler(
            outside.git,
            app_token,
            github,
            config,
            wiki,
            JsonWikiPublishRepository(home.wiki_publish_file),
            repo.url,
            home.gate,
        ),
        LaunchSessionHandler: _launch_session_handler(
            home, outside, sessions, records, runtime, login, layout
        ),
        WakeAgentHandler: WakeAgentHandler(
            config,
            outside.claude,
            outside.tmux,
            sessions.registry,
            records,
            snapshots,
            UnixSocketMessagingApi(),
            FileDoorbell(home.doorbells),
            health,
        ),
        PauseFactoryHandler: PauseFactoryHandler(pause),
        ResumeFactoryHandler: ResumeFactoryHandler(resume),
        EnsureGeneralChannelHandler: EnsureGeneralChannelHandler(EnsureGeneralChannelUseCase(records)),
        EnsureInterviewsChannelHandler: EnsureInterviewsChannelHandler(
            EnsureInterviewsChannelUseCase(records)
        ),
        EnsureLabChannelHandler: EnsureLabChannelHandler(EnsureLabChannelUseCase(records)),
        SeedContactsHandler: SeedContactsHandler(SeedContactsUseCase(snapshots, config)),
        OpenEscalationHandler: OpenEscalationHandler(
            OpenEscalationUseCase(github, records, sessions.registry, config, repo)
        ),
        StopSessionHandler: StopSessionHandler(StopSessionUseCase(stop, sessions.registry, records, bus)),
        EpicRestartHandler: EpicRestartHandler(epic_restart),
        RequireLoginHandler: RequireLoginHandler(login),
        RecordRunCostHandler: RecordRunCostHandler(RecordRunCostUseCase(meters, records, health)),
        SummarizeStoryCostHandler: SummarizeStoryCostHandler(
            SummarizeStoryCostUseCase(
                records,
                snapshots,
                outside.git,
                home.gate,
                merge_plan,
                ClaudeTranscriptApi(),
            )
        ),
    }
    return [
        built[handler]
        for handler in [
            *AUTH_COMMAND_HANDLERS,
            *DELIVERY_COMMAND_HANDLERS,
            *PUBLISHING_COMMAND_HANDLERS,
            *TALK_COMMAND_HANDLERS,
            *SESSIONS_COMMAND_HANDLERS,
            *CONTROL_COMMAND_HANDLERS,
            *HELP_COMMAND_HANDLERS,
            *METERING_COMMAND_HANDLERS,
        ]
    ]


def _launch_session_handler(
    home: FactoryHome,
    outside: OutsideCalls,
    sessions: _SessionStores,
    records: RecordRepository,
    runtime: FileRuntimeRepository,
    login: LoginCoordinator,
    layout: ProductLayout,
) -> LaunchSessionHandler:
    def deploy() -> RuntimeDeploy:
        """The locked deploy of `main`; a launch without one is a runner that could not deploy."""
        deployed = runtime.deployed()
        if deployed is None:
            raise FactoryError(ErrorCode.UNKNOWN, "no runtime is deployed; run `celestia start`")
        return deployed

    return LaunchSessionHandler(
        lambda folder: TomlConfigRepository(folder, JsonschemaValidator()),
        login,
        outside.claude,
        outside.tmux,
        outside.login_env,
        sessions.locks,
        FileSessionEnvRepository(home.session_env),
        sessions.claude_config,
        sessions.registry,
        records,
        home,
        deploy,
        UserClaudeSettingsRepository(Path.home() / ".claude" / "settings.json"),
        layout=layout,
    )


def _control_controller(
    home: FactoryHome,
    repo: GitHubRepo,
    outside: OutsideCalls,
    config: ConfigRepository,
    app_token: AppTokenApi,
    github: GitHubApi,
    bus: CommandBus,
    health: JsonHealthProblemRepository,
    sessions: _SessionStores,
    snapshots: JsonSnapshotRepository,
    stop: JsonStopRepository,
    records: RecordRepository,
    deploy: DeployRuntimeUseCase,
    pause: PauseFactoryUseCase,
    resume: ResumeFactoryUseCase,
    runtime_sha: str | None,
    layout: ProductLayout,
) -> ControlController:
    prepare_claude_code = PrepareClaudeCodeUseCase(config, outside.install, outside.smoke, health)
    start = StartFactoryUseCase(
        FileBlueprintRepository(),
        config,
        outside.claude,
        bus,
        outside.git,
        PosixFilePermissionsApi(),
        app_token,
        github,
        repo.url,
        home,
        health,
        sessions.registry,
        sessions.locks,
        sessions.claude_config,
        deploy,
        prepare_claude_code,
        LoadAppEnvironmentUseCase(
            config, outside.keychain, FileAppEnvRepository(home.app_env_file), repo.slug
        ),
        outside.power,
        stop,
        records,
        FileSkillRepository(),
        layout=layout,
    )
    watch_power = WatchPowerUseCase(outside.power, snapshots, health, config)
    return ControlController(
        start,
        GetStatusUseCase(health, stop, sessions.registry, snapshots, records, config, runtime_sha),
        watch_power,
        pause,
        resume,
        StopFactoryUseCase(stop, sessions.registry, records, bus, health),
        SetHoldUseCase(snapshots, sessions.registry, config, health, outside.tmux, records, stop),
        deploy,
    )


def _metering_controller(
    home: FactoryHome,
    outside: OutsideCalls,
    config: ConfigRepository,
    sessions: _SessionStores,
    records: RecordRepository,
    snapshots: JsonSnapshotRepository,
    bus: CommandBus,
    meters: FileMeterRepository,
    health: HealthProblemRepository,
    close_escalation: CloseEscalationUseCase,
) -> MeteringController:
    """The `tick` meter pass and `hook.stop-failure` (AD-13)."""
    return MeteringController(
        SumMetersUseCase(
            meters,
            JsonMeterStateRepository(home.meter_state_file),
            snapshots,
            config,
            sessions.registry,
            records,
            bus,
            outside.auth,
            health,
            close_escalation,
        ),
        HandleRateLimitUseCase(bus, meters, snapshots, config, outside.auth, health),
    )


def _observing_controller(
    home: FactoryHome,
    records: RecordRepository,
    config: ConfigRepository,
    health: JsonHealthProblemRepository,
    registry: JsonRegistryRepository,
    bus: CommandBus,
    layout: ProductLayout,
) -> ObservingController:
    """`hook.alert`, `hook.message-sent` and the spool drain; the one record store the commit checks."""
    record_alert = RecordAlertUseCase(records, home.state_worktree.is_dir, bus, registry, layout=layout)
    record_sent_message = RecordSentMessageUseCase(records, config, health, registry, bus)
    return ObservingController(
        record_alert, record_sent_message, DrainSpoolUseCase(SpoolFileApi(home.spool), record_alert, registry)
    )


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


def _install_shims(shims: FileRuntimeShimsRepository, runtime_root: Path) -> None:
    """The four commands of one runtime; a failed write leaves the previous shims and the guards off."""
    try:
        shims.install(runtime_root)
    except (FactoryError, OSError) as error:
        logger.warning("the runtime shims were not written; the guards stay off: %r", error)


def _publishing_controller(
    home: FactoryHome,
    repo: GitHubRepo,
    outside: OutsideCalls,
    app_token: AppTokenApi,
    journal: WriteJournal,
    renew_token: RenewAppTokenUseCase,
    records: RecordRepository,
    snapshots: JsonSnapshotRepository,
    config: ConfigRepository,
    github: GitHubApi,
    wiki: WikiRepository,
    health: HealthProblemRepository,
    bus: CommandBus,
) -> PublishingController:
    return PublishingController(
        PrepareStateUseCase(outside.git, app_token, repo, home.gate),
        PublishWikiUseCase(wiki, JsonWikiPublishRepository(home.wiki_publish_file), bus),
        SyncBoardUseCase(records, snapshots, config, health, bus),
        CommitStateUseCase(
            outside.git,
            app_token,
            journal,
            RejectedChangeFileRepository(home.state_worktree),
            home.state_worktree,
        ),
        renew_token,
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
    parser.add_argument("--check", action="store_true", help="build the runner in --home and end (AD-9)")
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
    if arguments.check:
        # `build_runner` goes on with an invalid config, and the version that deploys this tree knows only
        # its schema, not the rules in its code.
        TomlConfigRepository(RUNTIME / "config", JsonschemaValidator()).load()
        # The Agents run the other programs of the tree, so they must load too.
        for app in ("cli_app", "hook_app", "statusline_app"):
            importlib.import_module(f"celestia.apps.{app}")
        return 0
    logger.info("runner for %s serving %s", repo, home.socket)
    try:
        asyncio.run(_serve_until_signal(runner))
    except RunnerAlreadyRunningError as error:
        logger.error("not started: %s", error)
        _ended_on_purpose(home)
        return 1
    _ended_on_purpose(home)
    return 0


def _ended_on_purpose(home: FactoryHome) -> None:
    """A stop or a second runner is no crash, so the launcher must not count this start (AD-1)."""
    sha = _running_runtime_sha(home)
    if sha is not None:
        FileRuntimeRepository(home.runtime, home.runtime_record, PosixFilePermissionsApi()).clear_starts(sha)


if __name__ == "__main__":
    sys.exit(main())
