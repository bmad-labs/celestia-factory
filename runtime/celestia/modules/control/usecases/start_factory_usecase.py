import json
import logging
import os
import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from functools import cache
from pathlib import Path, PurePosixPath

from celestia.modules.auth.commands.require_login_command import RequireLoginCommand
from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.prepare_claude_code_request import (
    PrepareClaudeCodeRequest,
)
from celestia.modules.control.models.requests.start_factory_request import StartFactoryRequest
from celestia.modules.control.usecases.deploy_runtime_usecase import DeployRuntimeUseCase
from celestia.modules.control.usecases.load_app_environment_usecase import (
    LoadAppEnvironmentUseCase,
)
from celestia.modules.control.usecases.prepare_claude_code_usecase import PrepareClaudeCodeUseCase
from celestia.modules.delivery.commands.grade_readiness_command import GradeReadinessCommand
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.usecases.relaunch import relaunch_command
from celestia.modules.talk.commands.ensure_general_channel_command import EnsureGeneralChannelCommand
from celestia.modules.talk.commands.ensure_interviews_channel_command import (
    EnsureInterviewsChannelCommand,
)
from celestia.modules.talk.commands.seed_contacts_command import SeedContactsCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.file_permissions_api import FilePermissionsApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.apis.power_api import PowerApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH, STAGING_WORKTREE
from celestia.shared.domain.constants.labels import FACTORY_LABELS
from celestia.shared.domain.constants.requests import REQUESTS_LOG
from celestia.shared.domain.entities.record import ENVELOPE_FIELDS, Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import ShutdownMode
from celestia.shared.domain.enums.role import SHARED_ROLES, Role
from celestia.shared.domain.repositories.blueprint_repository import BlueprintRepository
from celestia.shared.domain.repositories.claude_config_repository import ClaudeConfigRepository
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.skill_repository import SkillRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.blueprint_parts import check_blueprint, listing_roots, repo_files
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.rules.lab_slot import live_labs
from celestia.shared.domain.rules.merge_record import merged_head
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.skill_check import (
    ProductSkills,
    missing_factory_message,
    missing_skill_message,
    missing_skills,
    not_pushed_message,
    role_skill_message,
    skill_lines,
)
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintPart, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

# A Role worktree that keeps work of its own cannot follow `origin/staging`; `celestia status` counts it.
STALE_WORKTREE_PROBLEM = "worktree-stale:{role}"
LABS_LOG = "labs.jsonl"
LAB_PROBLEM = "labs"
LAB_WORKTREE_PROBLEM = "lab-worktree:{lab}"
LAB_LAUNCH_PROBLEM = "lab-launch:{lab}"
SESSIONS_PROBLEM = "sessions:{agent}"
TORN_KIND = re.compile(r'"kind"\s*:\s*"lab\.(created|destroyed)"')
TORN_LAB_ID = re.compile(r'"lab_id"\s*:\s*"([^"]+)"')
HEAD = "HEAD"
ROLE_SKILL_PREFIX = "factory-"
REPAIR = "Fix the fault in {path} (`git -C {path} status` shows it), then start again."
MERGED_HEADS_SCANNED = 50


class StartFactoryUseCase:
    """`control.start`: refuse unless the Blueprint, the config and the Claude Code pin are ready (FR-1,
    AD-22); then bring `staging` up to `main`, prepare the work clone (AD-7, AD-8) and launch the shared
    Agents (AD-1).

    Factory records are written by the launch command, so it returns the status presenter.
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
        github: GitHubApi,
        origin_url: str,
        home: FactoryHome,
        health: HealthProblemRepository,
        registry: RegistryRepository,
        locks: SessionLockApi,
        claude_config: ClaudeConfigRepository,
        deploy_runtime: DeployRuntimeUseCase,
        prepare_claude_code: PrepareClaudeCodeUseCase,
        load_app_env: LoadAppEnvironmentUseCase,
        power: PowerApi,
        stop: StopRepository,
        records: RecordRepository,
        skills: SkillRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._blueprints = blueprints
        self._config = config
        self._claude = claude
        self._bus = bus
        self._git = git
        self._permissions = permissions
        self._app_token = app_token
        self._github = github
        self._origin_url = origin_url
        self._home = home
        self._health = health
        self._registry = registry
        self._locks = locks
        self._claude_config = claude_config
        self._deploy_runtime = deploy_runtime
        self._prepare_claude_code = prepare_claude_code
        self._load_app_env = load_app_env
        self._power = power
        self._stop = stop
        self._records = records
        self._skills = skills
        self._now = now

    def execute(self, request: StartFactoryRequest) -> FactoryStatusPresenter:
        # A stop or a restart owns the record and its sessions: the start waits before any side effect. A
        # `session` record is one Lab session ending, and blocks nothing.
        record = self._stop.read()
        if record is not None and record.stopping and record.mode is not ShutdownMode.SESSION:
            # `control.start` publishes no "stopping" code: `CF602` is its declared conflict for a
            # shared Agent whose session id a live process still holds, and a stop is exactly that.
            raise FactoryError(
                ErrorCode.SESSION_RUNNING,
                "A stop or restart is still running, and its sessions hold their ids; run "
                "`celestia start` again when it has finished",
            )
        warning = self._check_blueprint(request)
        # The pinned install is proved before anything launches: a failed test refuses `CF606` (AD-22).
        pin = self._prepare_claude_code.execute(PrepareClaudeCodeRequest())
        # An unauthenticated Claude Code refuses before any window exists, naming the sign-in URL
        # (FR-39, AD-25). The auth module owns the check.
        self._bus.execute(RequireLoginCommand())
        self._bus.execute(SyncStagingCommand())
        # The readiness grade of `staging`, now that the sync has brought it up to `main` (FR-32); it reads
        # the Blueprint at the path this start named.
        self._bus.execute(GradeReadinessCommand("start", request.blueprint_relative_path))
        # The runtime of `main` is what every launch runs: `CF604` while `main` holds none (Story 1.17).
        self._deploy_runtime.execute_for_start()
        stale_notes = self._prepare_work_clone(pin)
        # The Agents read `staging`, so the Blueprint must be there, not only in the User's checkout.
        self._check_pushed_blueprint(request)
        # A skill a Role names must exist before a Role discovers it is absent (CAP-6, FR-1, FR-42).
        skill_text = self._check_skills(request, stale_notes)
        # The app's secrets are written before any session exists: a missing key refuses the start once,
        # instead of failing every validation of every Story (AD-22, D5).
        self._load_app_env.execute()
        # A new run of the Factory is not the one an earlier `celestia stop` reported as stopped; a
        # `session` record still in flight is the tick's to finish and delete.
        if record is not None and not record.stopping:
            self._stop.clear()
        # Every shared Agent joins `general` before the first session starts (Story 2.8).
        self._bus.execute(EnsureGeneralChannelCommand())
        # The Operations Director's interview Channel exists before it can ask a question (Story 7.5).
        self._bus.execute(EnsureInterviewsChannelCommand())
        # Every started Agent has its contacts before the first session starts (Story 8.1, FR-41).
        self._bus.execute(SeedContactsCommand())
        # The three labels exist before an Agent opens its first issue; a refusal is not a start refusal.
        self._create_labels()
        running = self._launch_shared_agents(pin)
        # Every open Lab keeps its App Validator: a stop ends it, and the next start brings it back (D17).
        self._launch_open_labs(pin, running)
        self._hold_awake()
        started_on = request.blueprint_path or self._product_root(request)
        headline = f"Started on {started_on}. Agents running: {', '.join(running)}.{skill_text}{warning}"
        return FactoryStatusPresenter.running(headline, self._health.problems())

    def _hold_awake(self) -> None:
        """The Mac stays awake while the Factory runs; the `control` loop holds it again if this fails."""
        try:
            self._power.hold_awake(os.getpid())
        except FactoryError as error:
            logger.warning("the Mac is not held awake: %s", error.message)

    def _create_labels(self) -> None:
        """The three Factory labels (github.md); `--force` makes a repeat harmless and a failure is logged."""
        for name in FACTORY_LABELS:
            try:
                self._github.create_label(name)
            except FactoryError as error:
                logger.warning("the label %s was not created: %s", name, error.message)

    def _check_blueprint(self, request: StartFactoryRequest) -> str:
        """Refuse on a missing required part; return the one warning for missing optional parts.

        The parts are read in the User's checkout, under each part glob's folder (FR-1).
        """
        blueprint = request.blueprint_path
        if blueprint is not None and self._blueprints.files(blueprint) is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: {blueprint} is not a folder")
        self._refuse_outside_repo(request)
        parts = self._parts(request)
        check = check_blueprint(
            self._tree_files(parts, lambda root: self._local_folder(request, root)), parts
        )
        where = blueprint or self._product_root(request)
        if check.missing:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"The Blueprint at {where} has no {', no '.join(check.missing)}; add them and start again",
            )
        if not check.optional_missing:
            return ""
        pronoun = "it" if list(check.optional_missing) == ["spec"] else "them"
        warning = (
            f" Warning: the Blueprint has no {' and no '.join(check.optional_missing)}; "
            f"the Factory goes on without {pronoun}."
        )
        logger.warning("start on %s:%s", where, warning)
        return warning

    def _check_pushed_blueprint(self, request: StartFactoryRequest) -> None:
        """Refuse a Blueprint the Agents cannot read: they read `work/staging`, never the User's checkout.

        The local check keeps its exact path in its message; this one speaks for the pushed tree, where
        a part that exists only on the User's Mac is missing.
        """
        relative = request.blueprint_relative_path
        where = relative.as_posix() if relative is not None else self._layout.planning_artifacts
        parts = self._parts(request)
        staging = self._home.work / STAGING_WORKTREE
        missing = check_blueprint(self._tree_files(parts, lambda root: staging / root), parts).missing
        if missing:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"The Blueprint at {where} is not pushed: {REMOTE_STAGING_BRANCH} has no "
                f"{', no '.join(missing)}; commit and push them, then start again",
            )

    def _refuse_outside_repo(self, request: StartFactoryRequest) -> None:
        """A start path with no path below the repo root names a Blueprint the Agents can never read."""
        if request.blueprint_path is not None and request.blueprint_relative_path is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"The Blueprint at {request.blueprint_path} is outside the product repo; the Agents read "
                f"only {REMOTE_STAGING_BRANCH}, so move it inside the repo, commit and push it, then start "
                "again",
            )

    def _parts(self, request: StartFactoryRequest) -> tuple[BlueprintPart, ...]:
        """The `[layout]` parts; a start path replaces the planning folder in the default globs only."""
        relative = request.blueprint_relative_path
        if request.blueprint_path is None or relative is None:
            return self._layout.blueprint_parts()
        try:
            return self._layout.blueprint_parts(relative.as_posix())
        except ValueError as error:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: {error}") from None

    def _tree_files(self, parts: tuple[BlueprintPart, ...], folder: Callable[[str], Path]) -> list[str]:
        """The repo-relative files under the folders the part globs can match; `folder` places a root."""
        return repo_files({root: self._blueprints.files(folder(root)) for root in listing_roots(parts)})

    def _local_folder(self, request: StartFactoryRequest, root: str) -> Path:
        """Where a listing root sits in the User's checkout: below the Blueprint path the User named when
        the root is inside the start path's base, else below the product root."""
        relative = request.blueprint_relative_path
        if request.blueprint_path is not None and relative is not None:
            base, below = PurePosixPath(relative.as_posix()), PurePosixPath(root)
            if below.is_relative_to(base):
                return request.blueprint_path / below.relative_to(base)
        return self._product_root(request) / root

    def _check_skills(self, request: StartFactoryRequest, stale_notes: dict[Role, str]) -> str:
        """Refuse `CF614` when a skill a Role skill names is absent, before any Agent launches.

        The Agents load `--setting-sources project` from the worktrees of `origin/staging`: `staging/`
        and each Role worktree. The check reads that tree, never `_bmad/` and never a User-level skill.
        A refusal names the product root, the writable place to install and push; a skill the checkout
        holds but `origin/staging` lacks answers "commit and push". A product whose Role skills declare
        nothing is a pre-9.6 Factory install, not a pass. The pass text is one clause per checked need.
        """
        staging = self._home.work / STAGING_WORKTREE
        product = self._product_root(request)
        try:
            found = self._skills.read(staging)
        except (ValueError, OSError) as error:
            raise FactoryError(
                ErrorCode.SKILL_MISSING, f"The Role skills in {product} do not read: {error}"
            ) from None
        if not found.roles or not found.needs:
            checkout = self._checkout_skills(product)
            if checkout.roles and checkout.needs:
                raise FactoryError(ErrorCode.SKILL_MISSING, not_pushed_message(checkout.needs, product))
            raise FactoryError(ErrorCode.SKILL_MISSING, missing_factory_message(product))
        exists = lambda name: self._skills.exists(staging, name)
        missing = missing_skills(found.needs, exists)
        if missing:
            checkout_exists = lambda name: self._skills.exists(product, name)
            if not missing_skills(missing, checkout_exists):
                raise FactoryError(ErrorCode.SKILL_MISSING, not_pushed_message(missing, product))
            raise FactoryError(
                ErrorCode.SKILL_MISSING,
                missing_skill_message(
                    missing,
                    product,
                    action="commit and push the skills to origin/staging, then start again",
                ),
            )
        for role in SHARED_ROLES:
            worktree = self._home.work / role
            # A Role reads its own Role skill's needs; the Dev's and the Validator's trees are Lab worktrees.
            own = [need for need in found.needs if need.role == f"{ROLE_SKILL_PREFIX}{role}"]
            role_missing = missing_skills(
                own, lambda name, folder=worktree: self._skills.exists(folder, name)
            )
            if role_missing:
                raise FactoryError(
                    ErrorCode.SKILL_MISSING,
                    role_skill_message(role_missing, worktree, stale_notes.get(role)),
                )
        lines = skill_lines(found.needs, exists)
        if not lines:
            return ""
        return " Skills: " + "; ".join(lines) + "."

    def _checkout_skills(self, product: Path) -> ProductSkills:
        """The checkout's declarations; a checkout with no readable Role skill answers none."""
        try:
            return self._skills.read(product)
        except ValueError, OSError:
            return ProductSkills((), ())

    def _product_root(self, request: StartFactoryRequest) -> Path:
        """The User's product repo: `product_path`, else the Blueprint path without its relative path.

        A repo-root Blueprint (`relative` is `.`) is the product itself. A path that does not end with
        the relative path names no product root, so its own folder is the best answer; the
        pushed-Blueprint check handles that mismatch.
        """
        if request.product_path is not None:
            return request.product_path
        blueprint = request.blueprint_path
        if blueprint is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "control.start: product_path or blueprint_path is required"
            )
        relative = request.blueprint_relative_path
        if relative is None or not relative.parts:
            return blueprint
        if len(relative.parts) > len(blueprint.parts):
            return blueprint.parent
        tail = Path(*blueprint.parts[-len(relative.parts) :])
        if tail != relative:
            return blueprint.parent
        depth = len(relative.parts) - 1
        if depth >= len(blueprint.parents):
            return blueprint.parent
        return blueprint.parents[depth]

    def _prepare_work_clone(self, pin: str) -> dict[Role, str]:
        """`staging/` follows `origin/staging` with read-only files; a Role worktree is made once and then
        follows `origin/staging` on every start unless its Agent left work there or is running in it.

        The work clone is cloned from the gate clone, which the sync has just fetched, so only its fetch
        goes to GitHub. Every worktree is on a detached HEAD: an Agent commit then moves no shared branch,
        and each Agent makes its own `plan/`, `blueprint/`, `proposal/` or `retro/` branch there.
        Return, per Role, why its worktree was not moved: the skill check names it in a refusal.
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
        running = self._running_roles(pin)
        merged_heads = cache(self._merged_heads)
        notes: dict[Role, str] = {}
        for role in SHARED_ROLES:
            worktree = work / role
            problem = STALE_WORKTREE_PROBLEM.format(role=role)
            if not self._git.is_repository(worktree):
                try:
                    self._git.worktree_add_detached(work, worktree, REMOTE_STAGING_BRANCH)
                except FactoryError as error:
                    notes[role] = self._stale_worktree(
                        problem,
                        worktree,
                        f"a folder git cannot turn into a worktree ({error.message})",
                        REPAIR.format(path=worktree),
                    )
                    continue
                self._health.remove(problem)
                continue
            if role in running:
                notes[role] = (
                    f"Its Agent is running, so the start left {worktree} alone. It follows "
                    f"{REMOTE_STAGING_BRANCH} at the first start after that Agent ends."
                )
                logger.info("%s", notes[role])
                continue
            note = self._refresh_role_worktree(role, worktree, merged_heads)
            if note is not None:
                notes[role] = note
        return notes

    def _refresh_role_worktree(
        self, role: Role, worktree: Path, merged_heads: Callable[[], tuple[str, ...]]
    ) -> str | None:
        """Move a Role worktree to `origin/staging` when it holds nothing of its own (Story 1.20).

        An uncommitted change, a commit `origin/staging` lacks, or a git failure leaves the worktree as it
        is, and the start opens health problem `worktree-stale:<role>` that names the path, the blocker
        and the remedy. The next start that finds the worktree clean and contained in `origin/staging`
        closes it, and so does a start that creates the worktree. Return that message, or None after a reset.
        """
        problem = STALE_WORKTREE_PROBLEM.format(role=role)
        try:
            changes = self._git.status(worktree)
            if changes:
                count = len(changes)
                noun = "change" if count == 1 else "changes"
                return self._stale_worktree(
                    problem,
                    worktree,
                    f"{count} uncommitted {noun}",
                    f"Commit and merge the {noun}, or discard them with `git -C {worktree} reset --hard` "
                    f"and `git -C {worktree} clean -fd`, then start again.",
                )
            head = self._git.ref_sha(worktree, HEAD)
            staging = self._git.ref_sha(worktree, REMOTE_STAGING_BRANCH)
            if head is None or staging is None:
                return self._stale_worktree(
                    problem,
                    worktree,
                    "a HEAD or origin/staging this start cannot read",
                    REPAIR.format(path=worktree),
                )
            if head != staging:
                if not self._held_by_staging(worktree, head, merged_heads()):
                    return self._stale_worktree(
                        problem,
                        worktree,
                        f"a commit that origin/staging lacks ({head[:7]})",
                        "Push the commit and merge it, or, when its work is already merged, run "
                        f"`git -C {worktree} checkout --detach origin/staging`, then start again.",
                    )
                # A named branch the Agent left checked out keeps its commits: only a detached HEAD moves.
                self._git.worktree_detach(worktree)
                self._git.reset_hard(worktree, REMOTE_STAGING_BRANCH)
        except FactoryError as error:
            return self._stale_worktree(
                problem, worktree, f"a git failure ({error.message})", REPAIR.format(path=worktree)
            )
        self._health.remove(problem)
        return None

    def _held_by_staging(self, worktree: Path, head: str, merged_heads: tuple[str, ...]) -> bool:
        """True when `origin/staging` holds the work of `head`.

        Either `head` is an ancestor of `origin/staging`, or `head` is an ancestor of a PR head the runner
        squash-merged: a squash writes a new commit, so the Agent's own commit never becomes an ancestor.
        """
        if self._git.merge_base(worktree, REMOTE_STAGING_BRANCH, HEAD) == head:
            return True
        return any(self._git.merge_base(worktree, merged, HEAD) == head for merged in merged_heads)

    def _merged_heads(self) -> tuple[str, ...]:
        """The PR heads the runner merged, newest first, from its `request.done` records.

        A log that does not read answers none, so a worktree stays rather than loses work. Only the
        newest `MERGED_HEADS_SCANNED` count: one `merge-base` costs about 15 ms, so 50 heads for five
        Roles keep the start under the 30 s the CLI waits (measured: 300 heads took 22 s).
        """
        try:
            records = self._records.records(REQUESTS_LOG)
        except FactoryError, OSError, KeyError, TypeError, ValueError:
            return ()
        heads = (merged_head(record) for record in reversed(records))
        return tuple(dict.fromkeys(head for head in heads if head is not None))[:MERGED_HEADS_SCANNED]

    def _stale_worktree(self, problem: str, worktree: Path, blocker: str, remedy: str) -> str:
        """Keep the worktree and say why: an Agent's commit or dirty tree is never dropped."""
        message = (
            f"{worktree} was not reset to {REMOTE_STAGING_BRANCH}. It holds {blocker}. "
            f"The start left it alone. {remedy}"
        )
        logger.warning(message)
        self._health.add(problem, message, self._now())
        return message

    def _live_session_ids(self, pin: str) -> set[str]:
        return {agent.session_id for agent in self._claude.agents(pin) if agent.is_live}

    def _session_running(self, session: Session, live: set[str]) -> bool:
        # A held lock means a live `claude` that `claude agents` may not list yet.
        return session.session_id in live or self._lock_held(session.agent_id, session.session_id)

    def _running_roles(self, pin: str) -> set[str]:
        """The shared Roles whose registered session is live: a reset under them could drop an edit."""
        live = self._live_session_ids(pin)
        registered = {session.agent_id: session for session in self._registry.sessions()}
        return {
            role
            for role in SHARED_ROLES
            if role in registered and self._session_running(registered[role], live)
        }

    def _launch_shared_agents(self, pin: str) -> list[str]:
        """Keep each shared Agent whose registered session is live, resume a registered one that is not,
        and start the others (AD-1). Return the display names, in Role order.

        A refusal names the Agents launched before it, which keep running.
        """
        self._claude_config.trust([self._home.work / role for role in SHARED_ROLES])
        live = self._live_session_ids(pin)
        registered = {session.agent_id: session for session in self._registry.sessions()}
        running: list[str] = []
        for role in SHARED_ROLES:
            session = registered.get(role)
            if session is not None and self._session_running(session, live):
                running.append(session.display_name)
                continue
            try:
                running.append(self._bus.execute(self._launch_command(role, session)))
            except FactoryError as error:
                if not running:
                    raise
                raise FactoryError(
                    error.error_code, f"{error.message}. Agents running: {', '.join(running)}"
                ) from None
        return running

    def _launch_open_labs(self, pin: str, running: list[str]) -> None:
        """Bring every open Lab's App Validator back before the start answers (D17, AD-1).

        A live Validator stays; a dead one resumes the newest session its log holds, and one with no
        transcript starts fresh in `work/<lab>/validator`. A missing or empty worktree is one health
        problem and that Lab is skipped, never handed to tmux. A per-Lab refusal or unreadable lock is
        one problem and the next Lab still runs, so one Lab never cancels the start. A `labs.jsonl`
        that does not read, or holds a torn line, opens a health problem: a torn line means unknown, so
        only Labs whose records read whole are started, and a torn `lab.destroyed` removes its Lab.
        """
        torn, unsafe, all_unsafe = self._labs_damage()
        try:
            records = self._records.records(LABS_LOG)
        except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:
            message = (
                f"{LABS_LOG} could not be read, so no open Lab's App Validator was checked: {error}. "
                "Fix the file, then run `celestia start` again."
            )
            logger.warning(message)
            self._health.add(LAB_PROBLEM, message, self._now())
            return
        open_labs = live_labs(records)
        if not torn:
            self._health.remove(LAB_PROBLEM)
        started_before = len(running)
        names = {
            str(record.fields["lab_id"]): str(record.fields["validator_name"])
            for record in records
            if record.kind == "lab.created"
            and isinstance(record.fields.get("lab_id"), str)
            and isinstance(record.fields.get("validator_name"), str)
        }
        live = {agent.session_id for agent in self._claude.agents(pin) if agent.is_live}
        registered = {session.agent_id: session for session in self._registry.sessions()}
        for lab in open_labs:
            if all_unsafe or lab in unsafe:
                continue
            agent_id = f"{lab}-validator"
            session = registered.get(agent_id)
            try:
                logged_id = self._last_session_id(agent_id)
                session_id = session.session_id if session is not None else logged_id
                if session_id and (session_id in live or self._lock_held(agent_id, session_id)):
                    if self._git.is_repository(self._home.work / lab / "validator"):
                        self._health.remove(LAB_WORKTREE_PROBLEM.format(lab=lab))
                    self._health.remove(LAB_LAUNCH_PROBLEM.format(lab=lab))
                    continue
                command = relaunch_command(
                    agent_id,
                    Role.VALIDATOR,
                    session_id,
                    self._home,
                    self._claude_config,
                    session.holdout_read if session is not None else False,
                )
                if command is None:
                    continue
                if not self._git.is_repository(command.cwd):
                    message = (
                        f"{command.cwd} is gone or is not a git worktree, so {agent_id} was not "
                        "launched. Restore the Lab worktree, then run `celestia start` again."
                    )
                    logger.warning(message)
                    self._health.remove(LAB_LAUNCH_PROBLEM.format(lab=lab))
                    self._health.add(LAB_WORKTREE_PROBLEM.format(lab=lab), message, self._now())
                    continue
                self._health.remove(LAB_WORKTREE_PROBLEM.format(lab=lab))
                running.append(self._bus.execute(replace(command, display_name=names.get(lab))))
            except FactoryError as error:
                message = f"{agent_id} was not launched: {error.message}"
                logger.warning(message)
                self._health.add(LAB_LAUNCH_PROBLEM.format(lab=lab), message, self._now())
                continue
            self._clear_lab_problems(lab)
        if torn:
            message = self._labs_message(open_labs, len(running) - started_before)
            logger.warning(message)
            self._health.add(LAB_PROBLEM, message, self._now())
        for lab in self._closed_labs(records, open_labs):
            self._clear_lab_problems(lab)
            self._health.remove(SESSIONS_PROBLEM.format(agent=f"{lab}-validator"))

    def _labs_message(self, open_labs: tuple[str, ...], started: int) -> str:
        if not open_labs:
            detail = "no Lab is open"
        elif started:
            detail = f"the {started} readable Lab(s) were started"
        else:
            detail = "no App Validator was started"
        return (
            f"{LABS_LOG} holds a line that does not read, so {detail}. "
            "Fix the file, then run `celestia start` again."
        )

    def _clear_lab_problems(self, lab: str) -> None:
        self._health.remove(LAB_WORKTREE_PROBLEM.format(lab=lab))
        self._health.remove(LAB_LAUNCH_PROBLEM.format(lab=lab))

    def _closed_labs(self, records: list[Record], open_labs: tuple[str, ...]) -> set[str]:
        created = {
            str(record.fields["lab_id"])
            for record in records
            if record.kind == "lab.created" and isinstance(record.fields.get("lab_id"), str)
        }
        return created - set(open_labs)

    def _last_session_id(self, agent_id: str) -> str:
        """The newest session id this Agent's own log holds, or `""` when it holds none or is damaged.

        `control.stop` deletes the registry entry, so the sessions log is the only record a later start
        has of the session it must resume (AD-1, RD-4). A log with a torn or invalid line is unknown, so
        it starts fresh and opens `sessions:<agent>`; it never falls back to an older id.
        """
        path = record_source("sessions", agent_id=agent_id)
        if path is None:
            return ""
        problem = SESSIONS_PROBLEM.format(agent=agent_id)
        if self._sessions_damaged(path):
            message = (
                f"{path} holds a line that does not read, so {agent_id} starts a fresh session. "
                "Fix the file, then run `celestia start` again."
            )
            logger.warning(message)
            self._health.add(problem, message, self._now())
            return ""
        try:
            records = self._records.records(path)
        except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:
            message = f"{path} could not be read, so {agent_id} starts a fresh session: {error}"
            logger.warning(message)
            self._health.add(problem, message, self._now())
            return ""
        self._health.remove(problem)
        started = [
            record
            for record in records
            if record.kind == "session.started" and isinstance(record.fields.get("session_id"), str)
        ]
        if not started:
            return ""
        return str(max(started, key=lambda record: record.time).fields["session_id"])

    def _labs_damage(self) -> tuple[bool, set[str], bool]:
        """`(torn, unsafe Labs, every Lab unsafe)` from the raw `labs.jsonl`, as the store would read it.

        Read as bytes and parsed one line at a time, so a crash-torn multi-byte line is a torn line,
        never a `UnicodeDecodeError`. A torn line means its Lab's state is unknown: a named
        `lab.destroyed` removes that Lab, a line whose kind cannot be read removes every Lab.
        """
        path = self._home.factory_root / LABS_LOG
        try:
            lines = path.read_bytes().splitlines()
        except FileNotFoundError:
            return False, set(), False
        except OSError:
            return True, set(), True
        torn, unsafe, all_unsafe = False, set(), False
        for raw in lines:
            if not raw.strip():
                continue
            try:
                document = json.loads(raw)
            except ValueError, TypeError:
                torn = True
                all_unsafe = self._note_torn_line(raw.decode("utf-8", "replace"), unsafe) or all_unsafe
                continue
            if not isinstance(document, dict) or not all(field in document for field in ENVELOPE_FIELDS):
                torn = True
                all_unsafe = self._note_torn_line(raw.decode("utf-8", "replace"), unsafe) or all_unsafe
        return torn, unsafe, all_unsafe

    def _note_torn_line(self, text: str, unsafe: set[str]) -> bool:
        """Record what a torn line says; True only when a destroy hides every Lab.

        A tear that cuts the line before `kind` is an unknown tail, not a reason to distrust the whole
        log: the complete records are trusted and the torn tail is skipped. A torn destroy that names
        its Lab removes that Lab; one that cannot name it removes every Lab.
        """
        kind = TORN_KIND.search(text)
        if kind is None:
            return False
        if kind.group(1) != "destroyed":
            return False
        named = TORN_LAB_ID.search(text)
        if named is None:
            return True
        unsafe.add(named.group(1))
        return False

    def _sessions_damaged(self, path: str) -> bool:
        """True when the raw sessions log holds a line the store would skip or refuse."""
        try:
            lines = (self._home.factory_root / path).read_bytes().splitlines()
        except FileNotFoundError:
            return False
        except OSError:
            return True
        for raw in lines:
            if not raw.strip():
                continue
            try:
                document = json.loads(raw)
            except ValueError, TypeError:
                return True
            if not isinstance(document, dict) or not all(field in document for field in ENVELOPE_FIELDS):
                return True
        return False

    def _lock_held(self, agent_id: str, session_id: str) -> bool:
        """True when the lock is held; a lock this probe cannot read refuses the start."""
        try:
            return self._locks.is_held(session_id)
        except OSError as error:
            raise FactoryError(
                ErrorCode.SESSION_RUNNING,
                f"{agent_id}: {self._home.session_lock(session_id)} cannot be read as a lock ({error})",
            ) from None

    def _launch_command(self, role: Role, session: Session | None) -> LaunchSessionCommand:
        cwd = self._home.work / role
        resume_session_id = None
        if session is not None and session.holdout_read and role is not Role.VALIDATOR:
            # The transcript holds holdout text: a fresh session is the only resume AD-10 allows.
            logger.warning("%s: session %s read a holdout; a new session starts", role, session.session_id)
        elif session is not None:
            if self._claude_config.has_transcript(cwd, session.session_id):
                resume_session_id = session.session_id
            else:
                # `--resume` of a session with no transcript fails at once, start after start.
                logger.warning(
                    "%s: session %s left no transcript; a new session starts", role, session.session_id
                )
        return LaunchSessionCommand(role, role, cwd, first_prompt(role), resume_session_id)
