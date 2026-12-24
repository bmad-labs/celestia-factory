import logging
import secrets
import uuid
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.login_env_api import LoginEnvApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.claude_config_repository import ClaudeConfigRepository
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.session_env_repository import SessionEnvRepository
from celestia.shared.domain.repositories.settings_repository import SettingsRepository
from celestia.shared.domain.rules.claude_provider import ClaudeProvider, key_helper_script
from celestia.shared.domain.rules.display_names import lab_member_names
from celestia.shared.domain.rules.record_files import agent_dir, lab_of
from celestia.shared.domain.rules.render_settings import (
    broken_pins,
    holdout_deny_rules,
    login_deny_rule,
    permission_mode,
    render_settings,
)
from celestia.shared.domain.rules.runtime_root import factory_exec
from celestia.shared.domain.rules.session_environment import session_environment
from celestia.shared.domain.rules.tmux_tabs import tab_of
from celestia.shared.domain.rules.transcript_path import transcript_path
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.domain.types.session_launch import SessionLaunch
from celestia.shared.domain.types.tmux_window import TmuxWindow
from celestia.shared.files.repositories.factory_files import replace_file
from celestia.shared.files.repositories.file_settings_repository import FileSettingsRepository
from celestia.shared.files.repositories.user_claude_settings_repository import (
    UserClaudeSettingsRepository,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RUNNER = "runner"
LABS_LOG = "labs.jsonl"
# Claude Code calls this script for the key; it reads the User's settings and never a copy of the key.
KEY_HELPER = "claude-key"
# A `claude` that ended at once leaves a dead pane; one more launch is a retry, two is a failure.
LAUNCH_ATTEMPTS = 2

logger = logging.getLogger(__name__)


def _new_marker() -> str:
    return f"n-{secrets.token_hex(8)}"


class LaunchSessionHandler:
    """One launch function for start and resume (AD-1, AD-17): the same Profile flags, a new settings
    marker, the Agent's tmux window, its registry entry and its `session.started` record."""

    command_type: ClassVar[type[LaunchSessionCommand]] = LaunchSessionCommand

    def __init__(
        self,
        config_at: Callable[[Path], ConfigRepository],
        login: LoginCoordinator,
        claude: ClaudeCliApi,
        tmux: TmuxApi,
        login_env: LoginEnvApi,
        locks: SessionLockApi,
        session_env: SessionEnvRepository,
        claude_config: ClaudeConfigRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        home: FactoryHome,
        runtime: Callable[[], RuntimeDeploy],
        user_claude: UserClaudeSettingsRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_session_id: Callable[[], str] = lambda: str(uuid.uuid4()),
        new_marker: Callable[[], str] = _new_marker,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._config_at = config_at
        self._login = login
        self._claude = claude
        self._tmux = tmux
        self._login_env = login_env
        self._locks = locks
        self._session_env = session_env
        self._claude_config = claude_config
        self._registry = registry
        self._records = records
        self._home = home
        self._runtime = runtime
        self._user_claude = user_claude
        self._now = now
        self._new_session_id = new_session_id
        self._new_marker = new_marker

    def execute(self, command: LaunchSessionCommand) -> str:
        # The locked deploy of `main`: its Profile, its settings, its `factory-exec` and its SHA, never the
        # local tree. After a new deploy this runner still runs the old tree while it restarts the sessions,
        # so its own config folder would launch them with the old Profile.
        deployed = self._runtime()
        config = self._config_at(deployed.root / "config").load()
        # Every launch refuses before tmux when Claude Code is not logged in (FR-39, AD-25).
        self._login.require_login()
        pin = config.factory.claude_code_version
        provider = self._user_claude.provider()
        profile = replace(
            config.profiles[command.role], model=provider.model_for(config.profiles[command.role].model)
        )
        display_name = command.display_name or self._display_name(config.term_set, command.agent_id)
        resumed = bool(command.resume_session_id)
        if self._flagged_resume(command):
            resumed = False
            session_id = self._new_session_id()
        else:
            session_id = command.resume_session_id or self._new_session_id()
        self._check_free(session_id, display_name, self._claude.agents(pin))
        marker = self._new_marker()
        settings_repository = self._settings(deployed)
        holdouts = self._layout.holdouts_folder
        settings = self._render_settings(command, marker, provider, settings_repository, holdouts)
        self._claude_config.link_user_skills()
        self._claude_config.trust([command.cwd])
        launch = SessionLaunch(
            session_id,
            resumed,
            display_name,
            settings_repository.write(command.agent_id, settings),
            permission_mode(settings),
            profile,
            command.first_prompt,
        )
        environment = session_environment(
            self._login_env.environment(),
            self._home.root,
            command.agent_id,
            command.role,
            command.cwd,
            self._layout,
        )
        env_file = self._session_env.write(session_id, environment)
        argv = [
            *factory_exec(deployed.root),
            session_id,
            str(env_file),
            "--",
            *self._claude.launch_argv(pin, launch),
        ]
        # D26: every Agent is a pane of its tab, so the view stays at two tabs however many Labs run.
        old_panes = self._session_panes(session_id)
        pane = self._launch_window(tab_of(command.role), display_name, command.cwd, argv, session_id)
        if lab_of(command.agent_id) is not None:
            self._kill_placeholders()
        try:
            started = self._now()
            self._registry.save(
                self._session(
                    command,
                    launch,
                    pane.window_id,
                    pane.pane_pid,
                    marker,
                    deployed.sha,
                    started,
                )
            )
            self._record_start(command, launch, marker, deployed.sha, started)
        except BaseException:
            # An unregistered live `claude` would hold its display name and refuse every later start.
            self._tmux.kill_window(pane.window_id)
            raise
        # The old pane goes only after the new session is registered and recorded; a failed commit
        # keeps it beside the new pane until the launch retries.
        self._kill_panes(old_panes - {pane.window_id}, session_id)
        return display_name

    def _display_name(self, term_set: TermSet, agent_id: str) -> str:
        """The Term Set's name, or a Lab member's own: a relaunch does not carry it, and Agents address it."""
        if lab_of(agent_id) is None:
            return term_set.display_name(agent_id)
        try:
            names = lab_member_names(self._records.records(LABS_LOG))
        except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:
            logger.warning("%s: the Lab names did not read, its title is used: %r", agent_id, error)
            names = {}
        return term_set.display_name(agent_id, names)

    def _flagged_resume(self, command: LaunchSessionCommand) -> bool:
        """AD-10: a flagged non-Validator resume starts a new session, so its transcript is never read.

        A registry that does not read is uncertain, so the resume starts fresh: a false positive costs one
        session, a false negative leaks the hidden checks.
        """
        if command.resume_session_id is None or command.role is Role.VALIDATOR:
            return False
        try:
            sessions = self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: the registry did not read; session %s starts fresh: %s",
                command.agent_id,
                command.resume_session_id,
                error,
            )
            return True
        return any(
            session.session_id == command.resume_session_id and session.holdout_read for session in sessions
        )

    def _session_panes(self, session_id: str) -> set[str]:
        """The panes a relaunch replaces: this session's option, or an older pane of its recorded pid.

        A pane list that fails refuses the launch: a second pane with the same option would follow from
        guessing, and the kept pane is still there for the next attempt.
        """
        try:
            sessions = self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("%s: the registry did not read; no old pane is matched: %r", session_id, error)
            sessions = []
        pid = next((session.pid for session in sessions if session.session_id == session_id), None)
        if not self._tmux.has_session():
            # The first launch creates the session; there is no pane to replace yet.
            return set()
        panes = self._tmux.panes_with_sessions()
        return {
            pane_id
            for pane_id, tagged, pane_pid in panes
            if tagged == session_id or (not tagged and pid is not None and pane_pid == pid)
        }

    def _kill_panes(self, pane_ids: set[str], session_id: str) -> None:
        """Close the replaced panes of one session; a failure is a warning, never a second record."""
        for pane_id in sorted(pane_ids):
            try:
                self._tmux.kill_window(pane_id)
            except (FactoryError, OSError) as error:
                logger.warning("the pane %s of session %s was not closed: %r", pane_id, session_id, error)

    def _kill_placeholders(self) -> None:
        """The first Lab Agent replaces the empty tab's pane, whichever process opened it (tmux.md)."""
        try:
            placeholders = self._tmux.placeholders()
        except (FactoryError, OSError) as error:
            logger.warning("the placeholder panes did not list: %r", error)
            return
        for pane_id in placeholders:
            try:
                self._tmux.kill_window(pane_id)
            except (FactoryError, OSError) as error:
                logger.warning("the placeholder pane %s was not closed: %r", pane_id, error)

    def _launch_window(
        self, tab: str, display_name: str, cwd: Path, argv: list[str], session_id: str
    ) -> TmuxWindow:
        """Open the Agent's pane in `tab`, then prove that pane lives: one retry, then refuse `CF999` (AD-1).

        A `claude` that ends at once leaves a dead pane behind; the tick's crash window would resume it
        and spend its retry on the same failure. The read is one `list-panes`, not a wait.
        """
        for _ in range(LAUNCH_ATTEMPTS):
            window = self._tmux.new_window(tab, cwd, argv, session_id)
            try:
                alive = self._window_alive(window.window_id)
            except BaseException:
                self._tmux.kill_window(window.window_id)
                raise
            if alive:
                return window
            self._tmux.kill_window(window.window_id)
        raise FactoryError(
            ErrorCode.UNKNOWN,
            f"{display_name} ended at once after {LAUNCH_ATTEMPTS} launches; its pane's last lines and "
            "the runner log name the cause",
        )

    def _window_alive(self, window_id: str) -> bool:
        """One read of the pane state: a missing window or a dead pane is not a running session."""
        return any(window.window_id == window_id and not window.pane_dead for window in self._tmux.windows())

    def _settings(self, deployed: RuntimeDeploy) -> SettingsRepository:
        """The Role templates of the deployed runtime, rendered into the Factory home."""
        return FileSettingsRepository(deployed.root / "settings", self._home.settings)

    def _record_start(
        self,
        command: LaunchSessionCommand,
        launch: SessionLaunch,
        marker: str,
        runtime_sha: str,
        started: datetime,
    ) -> None:
        """Append `session.started`; a resume gets its own record, keyed by its new marker."""
        suffix = f"resume:{marker}" if launch.resumed else "start"
        fields = {
            "agent_id": command.agent_id,
            "session_id": launch.session_id,
            "resumed": launch.resumed,
            "display_name": launch.display_name,
            "cwd": str(command.cwd),
            "model": launch.profile.model,
            "effort": launch.profile.effort,
            "autocompact_window": launch.profile.autocompact_window,
            "runtime_sha": runtime_sha,
            "transcript": str(transcript_path(self._home.claude_config, command.cwd, launch.session_id)),
        }
        if command.story_id is not None:
            fields["story_id"] = command.story_id
        request_id = f"runner:session:{launch.session_id}:{suffix}"
        record = Record.create(RUNNER, "session.started", request_id, fields, started)
        self._records.append(f"{agent_dir(command.agent_id)}/sessions.jsonl", record)

    def _check_free(self, session_id: str, display_name: str, agents: list[AgentStatus]) -> None:
        live = [agent for agent in agents if agent.is_live]
        if self._lock_held(session_id) or any(agent.session_id == session_id for agent in live):
            raise FactoryError(
                ErrorCode.SESSION_RUNNING, f"A live process already holds session {session_id}"
            )
        if any(agent.name == display_name and agent.session_id != session_id for agent in live):
            raise FactoryError(ErrorCode.NAME_TAKEN, f"Another live session is named {display_name}")

    def _lock_held(self, session_id: str) -> bool:
        """True when the session id's lock is held; a lock this probe cannot read refuses the launch."""
        try:
            return self._locks.is_held(session_id)
        except OSError as error:
            raise FactoryError(
                ErrorCode.SESSION_RUNNING,
                f"{self._home.session_lock(session_id)}: the lock of session {session_id} cannot be "
                f"read ({error})",
            ) from None

    def _render_settings(
        self,
        command: LaunchSessionCommand,
        marker: str,
        provider: ClaudeProvider,
        settings_repository: SettingsRepository,
        holdouts: str,
    ) -> dict:
        try:
            template = settings_repository.template(command.role)
            settings = render_settings(
                template, self._home.root, marker, command.agent_id, str(command.role), holdouts
            )
        except (ValueError, TypeError) as error:
            raise FactoryError(ErrorCode.CONFIG_INVALID, f"settings/{command.role}.json: {error}") from None
        broken = broken_pins(
            settings, marker, (*self._holdout_deny(command.role, holdouts), login_deny_rule(self._home.root))
        )
        if broken:
            raise FactoryError(ErrorCode.CONFIG_INVALID, f"settings/{command.role}.json: {'; '.join(broken)}")
        inherited = provider.environment()
        if inherited:
            environment = settings.get("env")
            if not isinstance(environment, dict):
                environment = {}
                settings["env"] = environment
            environment.update(inherited)
        if provider.key_name is not None:
            settings["apiKeyHelper"] = str(self._key_helper(provider.key_name))
        elif provider.key_helper is not None:
            # The User's own helper stays where it is: it already knows how to reach the key.
            settings["apiKeyHelper"] = provider.key_helper
        return settings

    def _holdout_deny(self, role: Role, holdouts: str) -> tuple[str, ...]:
        """AD-10: every Role but the App Validator hides the holdout folder from the `Read` tool."""
        return () if role is Role.VALIDATOR else holdout_deny_rules(self._home.root, holdouts)

    def _key_helper(self, key_name: str) -> Path:
        """Write the script Claude Code calls for the inherited key; it holds no secret itself."""
        path = self._home.bin / KEY_HELPER
        script = key_helper_script(key_name, self._user_claude.path)
        replace_file(path, script.encode("utf-8"), 0o700)
        return path

    def _session(
        self,
        command: LaunchSessionCommand,
        launch: SessionLaunch,
        window_id: str,
        pid: int,
        marker: str,
        runtime_sha: str,
        started: datetime,
    ) -> Session:
        session = Session(
            agent_id=command.agent_id,
            role=command.role,
            session_id=launch.session_id,
            pid=pid,
            display_name=launch.display_name,
            window_id=window_id,
            marker=marker,
            runtime_sha=runtime_sha,
            started_at=started,
            status=SessionStatus.STARTING,
            compactions=0,
            compactions_unplanned=0,
            profile=launch.profile,
            story_id=command.story_id,
        )
        if not launch.resumed:
            return session
        # A resume continues the same session, so its compaction counts and its holdout flag carry on
        # (D23, AD-10).
        for registered in self._registry.sessions():
            if registered.session_id == launch.session_id:
                return replace(
                    session,
                    compactions=registered.compactions,
                    compactions_unplanned=registered.compactions_unplanned,
                    holdout_read=registered.holdout_read,
                    last_outcome_at=registered.last_outcome_at,
                )
        return session
