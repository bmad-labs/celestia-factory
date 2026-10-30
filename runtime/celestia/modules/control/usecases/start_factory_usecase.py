import logging
from pathlib import Path

from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.start_factory_request import StartFactoryRequest
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.file_permissions_api import FilePermissionsApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH, STAGING_WORKTREE
from celestia.shared.domain.enums.role import SHARED_ROLES
from celestia.shared.domain.repositories.blueprint_repository import BlueprintRepository
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.rules.blueprint_parts import check_blueprint
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class StartFactoryUseCase:
    """`control.start`: refuse unless the Blueprint, the config and the Claude Code pin are ready (FR-1,
    AD-22); then bring `staging` up to `main` and prepare the work clone (AD-7, AD-8).

    It launches no Agent yet and changes no Factory record, so it returns the status presenter.
    """

    def __init__(
        self,
        blueprints: BlueprintRepository,
        config: ConfigRepository,
        claude: ClaudeCliApi,
        bus: CommandBus,
        git: GitApi,
        permissions: FilePermissionsApi,
        app_token: AppTokenApi,
        origin_url: str,
        home: FactoryHome,
        health: HealthProblemRepository,
    ) -> None:
        self._blueprints = blueprints
        self._config = config
        self._claude = claude
        self._bus = bus
        self._git = git
        self._permissions = permissions
        self._app_token = app_token
        self._origin_url = origin_url
        self._home = home
        self._health = health

    def execute(self, request: StartFactoryRequest) -> FactoryStatusPresenter:
        warning = self._check_blueprint(request.blueprint_path)
        self._check_claude(self._config.load().factory.claude_code_version)
        self._bus.execute(SyncStagingCommand())
        self._prepare_work_clone()
        headline = f"Started on {request.blueprint_path}. No Agent runs yet.{warning}"
        return FactoryStatusPresenter.running(headline, self._health.problems())

    def _check_blueprint(self, blueprint: Path) -> str:
        """Refuse on a missing required part; return the one warning for missing optional parts."""
        files = self._blueprints.files(blueprint)
        if files is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: {blueprint} is not a folder")
        check = check_blueprint(files)
        if check.missing:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"The Blueprint at {blueprint} has no {', no '.join(check.missing)}; add them and start again",
            )
        if not check.optional_missing:
            return ""
        warning = (
            f" Warning: the Blueprint has no {' and no '.join(check.optional_missing)}; "
            "the Factory goes on without them."
        )
        logger.warning("start on %s:%s", blueprint, warning)
        return warning

    def _check_claude(self, pin: str) -> None:
        found = self._claude.version(pin)
        if found != pin:
            reported = "no version" if found is None else f"version {found}"
            raise FactoryError(
                ErrorCode.CLAUDE_VERSION_MISMATCH,
                f"{self._claude.binary(pin)} --version gave {reported}, not the pinned {pin}; "
                "install the pinned version there and start again",
            )

    def _prepare_work_clone(self) -> None:
        """`staging/` follows `origin/staging` with read-only files; a Role worktree is made once and then
        left to its Agent.

        The work clone is cloned from the gate clone, which the sync has just fetched, so only its fetch
        goes to GitHub. Every worktree is on a detached HEAD: an Agent commit then moves no shared branch,
        and each Agent makes its own `plan/`, `blueprint/`, `proposal/` or `retro/` branch there.
        """
        work = self._home.work
        if not self._git.is_repository(work):
            self._git.clone_local(self._home.gate, work, self._origin_url)
        with_token(self._app_token, lambda token: self._git.fetch(work, token))
        # A worktree folder deleted by hand stays registered and blocks `worktree add`.
        self._git.worktree_prune(work)
        staging = work / STAGING_WORKTREE
        if self._git.is_repository(staging):
            self._permissions.set_read_only(staging, False)
            self._git.reset_hard(staging, REMOTE_STAGING_BRANCH)
        else:
            self._git.worktree_add_detached(work, staging, REMOTE_STAGING_BRANCH)
        self._permissions.set_read_only(staging, True)
        for role in SHARED_ROLES:
            worktree = work / role
            if not self._git.is_repository(worktree):
                self._git.worktree_add_detached(work, worktree, REMOTE_STAGING_BRANCH)
