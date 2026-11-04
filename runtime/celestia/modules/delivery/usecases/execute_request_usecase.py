import logging
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.modules.delivery.models.presenters.request_presenter import ACCEPTED, RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.refresh_worktrees_usecase import RefreshWorktreesUseCase
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.talk.commands.ensure_lab_channel_command import EnsureLabChannelCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.constants.branches import (
    IMPLEMENTATION_ARTIFACTS,
    PLAN_BRANCH_PREFIX,
    PLANNING_ARTIFACTS,
    REMOTE_STAGING_BRANCH,
    STAGING_BRANCH,
)
from celestia.shared.domain.constants.requests import DONE, MERGE, REFUSED, REQUESTS_LOG, SUBMITTED
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import ShutdownMode
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.approved_by import done_diff_only, with_approved_by
from celestia.shared.domain.rules.board import BOARD, BOARD_PROBLEM, belongs_to_board
from celestia.shared.domain.rules.decision import (
    DECISION,
    DECISIONS_LOG,
    PLAN_SUBJECTS,
    approves_plan,
)
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.rules.inbox import ITEM, RUNNER, inbox_log, summary
from celestia.shared.domain.rules.lab_slot import (
    lab_name_free,
    lab_name_key,
    lab_story_held,
    live_labs,
    next_lab_id,
    port_base,
    used_names,
)
from celestia.shared.domain.rules.live_session import is_live
from celestia.shared.domain.rules.plan_pr_only import PLAN_INDEX, plan_pr_only
from celestia.shared.domain.rules.staging_move import staging_move_harmless
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

OUTCOME = "request-outcome"
CONTROL = "control.json"
CHECK_RUN = "factory/graded"
COMMIT_MESSAGE = "plan: {unit} approved by {decision}"
LAB_CREATE = "lab-create"
LAB_DESTROY = "lab-destroy"
LAB_CREATED = "lab.created"
LAB_DESTROYED = "lab.destroyed"
LAB_DESTROYED_REASON: EndReason = "lab-destroyed"
LABS_LOG = "labs.jsonl"
RUN_STATES = "runs/*/state.jsonl"
LAB_FOLDER = "labs"
VALIDATOR_WORKTREE = "validator"
HEAD = "HEAD"
LAB_NAME_KEYS = ("lab", "dev", "validator")
VALIDATOR_AGENT = "validator"
REFUSED_LAUNCH_SUFFIX = ":launch-refused"
BOARD_STATUS = "board-status"
BUILT_ACTIONS = (MERGE, LAB_CREATE, LAB_DESTROY, BOARD_STATUS)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LabCreate:
    """The slot, unit and three names a `lab-create` carries, checked before the request is recorded."""

    lab_id: str
    work_unit: str
    names: dict[str, str]


@dataclass(frozen=True)
class CachedBoard:
    """The ids one column write needs, read from the `board.json` the sync writes (D15)."""

    project_id: str
    status_field_id: str
    options: dict[str, str]
    item_id: str | None


class ExecuteRequestUseCase:
    """`agent.request`: the DM's privileged ask, checked by the runner and carried out or refused (AD-16).

    A Plan PR takes AD-16's Plan branch: its head branch picks the branch, a Decision Record at the head
    SHA replaces the grade, `plan_pr_only` proves every path is a Ticket Tree file, one commit stamps
    `approved_by` on the work unit, and the check run follows before the squash merge. A Lab action takes
    AD-16's Lab branch: the slot, the three names the DM generated, the folder, the App Validator's
    worktree, the Lab `general` Channel and its session. A board status write takes D15's one column on
    the Story's own board item. The answer is `accepted` in every case the runner took the request; the
    outcome is a record and an inbox item.
    """

    def __init__(
        self,
        github: GitHubApi,
        git: GitApi,
        app_token: AppTokenApi,
        config: ConfigRepository,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        registry: RegistryRepository,
        locks: SessionLockApi,
        stop: StopRepository,
        process: ProcessApi,
        bus: CommandBus,
        gate: Path,
        approve_worktree: Path,
        home: FactoryHome,
        plan: PlanRepository,
        health: HealthProblemRepository,
        worktrees: RefreshWorktreesUseCase,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._git = git
        self._app_token = app_token
        self._config = config
        self._records = records
        self._snapshots = snapshots
        self._registry = registry
        self._locks = locks
        self._stop = stop
        self._process = process
        self._bus = bus
        self._gate = gate
        self._approve_worktree = approve_worktree
        self._home = home
        self._plan = plan
        self._health = health
        self._worktrees = worktrees
        self._now = now

    def execute(self, request: ExecuteRequestRequest) -> RequestPresenter:
        self._check_caller(request)
        self._check_built(request)
        self._check_running(request.action)
        create = self._lab_create(request) if request.action == LAB_CREATE else None
        closed = self._lab_id(request) if request.action == LAB_DESTROY else ""
        now = self._now()
        submitted = self._records.append(
            REQUESTS_LOG,
            Record.create(request.agent_id, SUBMITTED, request.request_id, request.submitted_fields(), now),
        )
        earlier = self._outcome_of(submitted.id)
        if earlier is not None:
            return self._answer_again(submitted.id, earlier)
        try:
            outcome = self._outcome(request, submitted, now, create, closed)
        except FactoryError as error:
            refused = self._refuse(request, submitted, error, now)
            self._ring(request.agent_id, refused, error.message, now)
            logger.info("request %s refused with %s", submitted.id, error.error_code.code)
            return RequestPresenter(submitted.id, ACCEPTED, code=error.error_code.code)
        self._ring(request.agent_id, outcome, str(outcome.fields["outcome"]), now)
        return RequestPresenter(submitted.id, ACCEPTED, outcome=str(outcome.fields["outcome"]))

    def _outcome(
        self, request: ExecuteRequestRequest, submitted: Record, now: datetime, create, closed: str
    ) -> Record:
        """The action's record; a folder this Mac will not write is a refusal, not an answer lost."""
        try:
            if request.action == LAB_CREATE:
                return self._create_lab(request, submitted, now, create)
            if request.action == LAB_DESTROY:
                return self._destroy_lab(request, submitted, now, closed)
            if request.action == BOARD_STATUS:
                return self._board_status(request, submitted, now)
            return self._merge(request, submitted, now)
        except OSError as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"{request.action}: {error}") from error

    def _check_caller(self, request: ExecuteRequestRequest) -> None:
        """Only the Delivery Manager asks; every other Role is refused before any record (D19)."""
        if request.role is not Role.DELIVERY_MANAGER:
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                "Only the Delivery Manager asks the runner for a privileged action",
            )

    def _check_built(self, request: ExecuteRequestRequest) -> None:
        """The actions a later Story owns answer `CF611`, so no record claims work nobody did."""
        if request.action not in BUILT_ACTIONS:
            raise FactoryError(
                ErrorCode.COMMAND_NOT_BUILT,
                f"`request {request.action}` is not built yet; a later Story adds it",
            )
        if request.action == MERGE and request.story_id is not None:
            raise FactoryError(
                ErrorCode.COMMAND_NOT_BUILT,
                f"a `merge` of Story {request.story_id} is not built yet; a later Story adds it",
            )

    def _check_running(self, action: str) -> None:
        """A paused Factory, one still stopping, or a restart, takes no new request (`CF410`).

        A `session` record is one Lab session ending: it neither pauses the Factory nor blocks a request.
        A board status write is the DM catching the board up with a Story that already moved, so a pause
        still lets it run; a stop or a restart does not, because the runner is leaving.
        """
        if action != BOARD_STATUS and self._paused():
            raise FactoryError(ErrorCode.PAUSED)
        shutdown = self._stop.read()
        if shutdown is None or not shutdown.stopping or shutdown.mode is ShutdownMode.SESSION:
            return
        if shutdown.mode is ShutdownMode.RESTART:
            reasons = ", ".join(sorted({step.end_reason for step in shutdown.sessions}))
            raise FactoryError(
                ErrorCode.PAUSED, f"Sessions are restarting ({reasons}); ask again when they run"
            )
        raise FactoryError(ErrorCode.PAUSED, "The Factory is still stopping; wait for it to report `stopped`")

    def _paused(self) -> bool:
        """Whether the Factory is paused; a control file that cannot be read refuses as paused (`CF410`).

        `ControlState.from_document` fails closed, so this read answers what the claim path answers for the
        same file: two readers of one `control.json` never disagree about whether work may start.
        """
        try:
            return ControlState.from_document(self._snapshots.read(CONTROL)).paused
        except (OSError, ValueError) as error:
            raise FactoryError(
                ErrorCode.PAUSED,
                f"{CONTROL} cannot be read ({error}); fix it or let `celestia resume` write it, then ask again",
            ) from None

    def _outcome_of(self, request_id: str) -> Record | None:
        """The outcome a retried request already produced, so a lost answer is not acted on twice."""
        for record in self._records.records(REQUESTS_LOG):
            if record.kind in (DONE, REFUSED) and record.fields.get("request_ref") == request_id:
                return record
        return None

    def _answer_again(self, request_id: str, outcome: Record) -> RequestPresenter:
        """The first answer: the same fields, and no second merge, item or wake."""
        if outcome.kind == DONE:
            return RequestPresenter(request_id, ACCEPTED, outcome=str(outcome.fields["outcome"]))
        return RequestPresenter(request_id, ACCEPTED, code=str(outcome.fields["code"]))

    def _merge(self, request: ExecuteRequestRequest, submitted: Record, now: datetime) -> Record:
        """AD-16's Plan branch, steps 1 to 8, in the order the spine states them."""
        pr, sha = request.pr, request.sha
        if pr is None or sha is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "pr: a merge names the PR and the SHA it approved")
        unit = request.work_unit
        if unit is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "work_unit: a Plan merge names the unit it adds")
        state = self._github.read_pr(pr)
        # AD-16's lookup: a PR that already merged answers done, so a replay never merges twice.
        if state.merged_at is not None:
            return self._done(request, submitted, now, f"PR {pr} was already merged", f"merge:{pr}:{sha}")
        self._check_pr(state, sha)
        decision = self._approval(pr, sha, unit)
        base = self._branch_point(sha)
        self._check_paths(pr, base, sha)
        head, before, after = self._approve(state, unit, decision)
        if not done_diff_only(before, after, unit):
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"the approval commit changes more than the `approved_by:` line of {unit}",
            )
        self._merge_pr(pr, head, decision, unit)
        return self._done(
            request,
            submitted,
            now,
            f"PR {pr} squash-merged to {STAGING_BRANCH} with {unit} approved by {decision.id}",
            f"merge:{pr}:{sha}",
        )

    def _create_lab(
        self, request: ExecuteRequestRequest, submitted: Record, now: datetime, create: LabCreate
    ) -> Record:
        """AD-16's Lab branch, in the order the matrix checks it: limit, slot, names, then the five writes.

        A `lab.created` record for this slot is the finished work: a retry answers it and creates nothing,
        because the folder, worktree and Channel below can run again but a second launch cannot. The
        record goes before the launch, so a crash there leaves a slot the retry finds instead of a `CF101`.
        """
        lab_id, unit, names = create.lab_id, create.work_unit, create.names
        config = self._config.load()
        records = self._records.records(LABS_LOG)
        opened = next(
            (
                record
                for record in records
                if record.kind == LAB_CREATED and record.fields.get("lab_id") == lab_id
            ),
            None,
        )
        if opened is not None:
            if any(
                record.kind == LAB_DESTROYED and record.fields.get("lab_id") == lab_id for record in records
            ):
                raise FactoryError(
                    ErrorCode.INPUT_INVALID, f"lab_id: Lab {lab_id} is closed; open the next free slot"
                )
            self._check_same_lab(opened, create)
            unit = str(opened.fields.get("work_unit", ""))
            self._ensure_validator(lab_id, str(opened.fields.get("validator_name", "")))
            return self._done(
                request, submitted, now, f"Lab {lab_id} opened for {unit}", f"lab-create:{lab_id}"
            )
        if len(live_labs(records)) >= config.factory.max_labs:
            raise FactoryError(ErrorCode.LAB_LIMIT)
        expected = next_lab_id(records)
        if lab_id != expected:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"lab_id: {lab_id} is not the next free slot; the next free slot is {expected}",
            )
        used = used_names(records)
        reserved = self._reserved_names(config, records, lab_id)
        if any(not lab_name_free(name, used, reserved) for name in names.values()):
            raise FactoryError(ErrorCode.LAB_NAME_USED)
        self._bus.execute(EnsureLabChannelCommand(lab_id))
        (self._home.factory_root / LAB_FOLDER / lab_id).mkdir(parents=True, exist_ok=True)
        worktree = self._validator_worktree(lab_id)
        fields = {
            "lab_id": lab_id,
            "work_unit": unit,
            "term_set": config.term_set.name,
            "lab_name": names["lab"],
            "dev_name": names["dev"],
            "validator_name": names["validator"],
            "port_base": port_base(lab_id),
        }
        record = Record.create(RUNNER, LAB_CREATED, f"runner:lab-create:{lab_id}", fields, now)
        self._records.append(LABS_LOG, record)
        try:
            self._launch_validator(lab_id, names["validator"], worktree)
        except FactoryError, OSError:
            # A Lab with no App Validator is closed again, so the DM can open a fresh slot.
            self._close_lab(lab_id, unit, now, REFUSED_LAUNCH_SUFFIX)
            raise
        return self._done(request, submitted, now, f"Lab {lab_id} opened for {unit}", f"lab-create:{lab_id}")

    def _check_same_lab(self, opened: Record, create: LabCreate) -> None:
        """A retry names the same unit and the three names as the record it replays (`CF101`)."""
        recorded = (
            opened.fields.get("work_unit"),
            opened.fields.get("lab_name"),
            opened.fields.get("dev_name"),
            opened.fields.get("validator_name"),
        )
        asked = (create.work_unit, create.names["lab"], create.names["dev"], create.names["validator"])
        if recorded != asked:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"lab_id: Lab {create.lab_id} is recorded for {recorded[0]} as "
                f"{recorded[1]}/{recorded[2]}/{recorded[3]}, and this retry names {asked[0]} as "
                f"{asked[1]}/{asked[2]}/{asked[3]}",
            )

    def _reserved_names(self, config, records: list[Record], lab_id: str) -> list[str]:
        """Names a Lab may not take: the Term Set's names, the fixed Agent ids and every slot's ids."""
        names = [*config.term_set.names.values(), *(role.value for role in Role)]
        slots = [lab_id]
        slots += [str(record.fields["lab_id"]) for record in records if record.kind == LAB_CREATED]
        for slot in slots:
            names += [slot, f"{slot}-dev", f"{slot}-validator"]
        return names

    def _ensure_validator(self, lab_id: str, display_name: str) -> None:
        """A replay starts the App Validator a crash left behind, unless its process still runs (AD-1).

        Its registry entry can outlive the process, so the `factory-exec` lock of its session id and its
        pid are read; a missing lock file alone would start a second `claude` on the same worktree.
        """
        agent_id = f"{lab_id}-{VALIDATOR_AGENT}"
        if any(
            session.agent_id == agent_id and is_live(session, self._locks, self._process)
            for session in self._registry.sessions()
        ):
            return
        self._launch_validator(lab_id, display_name, self._validator_worktree(lab_id))

    def _launch_validator(self, lab_id: str, display_name: str, worktree: Path) -> None:
        self._bus.execute(
            LaunchSessionCommand(
                agent_id=f"{lab_id}-{VALIDATOR_AGENT}",
                role=Role.VALIDATOR,
                cwd=worktree,
                first_prompt=first_prompt(Role.VALIDATOR),
                display_name=display_name or None,
            )
        )

    def _close_lab(self, lab_id: str, unit: str, now: datetime, suffix: str) -> None:
        record = Record.create(
            RUNNER,
            LAB_DESTROYED,
            f"runner:lab-destroy:{lab_id}{suffix}",
            {"lab_id": lab_id, "work_unit": unit},
            now,
        )
        self._records.append(LABS_LOG, record)

    def _destroy_lab(
        self, request: ExecuteRequestRequest, submitted: Record, now: datetime, lab_id: str
    ) -> Record:
        """`lab-destroy`: refuse while a Story holds the Lab, else stop its App Validator, then record it.

        The record goes after the stop order, so it can never claim a destroy that left the session
        running. The Lab folder stays: D24 keeps its Channels, Wiki and Agent records.
        """
        records = self._records.records(LABS_LOG)
        created = next(
            (
                record
                for record in records
                if record.kind == LAB_CREATED and record.fields.get("lab_id") == lab_id
            ),
            None,
        )
        if created is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"lab_id: no Lab {lab_id} was created in this project"
            )
        if any(record.kind == LAB_DESTROYED and record.fields.get("lab_id") == lab_id for record in records):
            raise FactoryError(ErrorCode.INPUT_INVALID, f"lab_id: Lab {lab_id} is already closed")
        unit = str(created.fields.get("work_unit", ""))
        if lab_story_held(self._run_states(), lab_id):
            raise FactoryError(ErrorCode.LAB_BUSY)
        self._bus.execute(
            StopSessionCommand(agent_id=f"{lab_id}-{VALIDATOR_AGENT}", end_reason=LAB_DESTROYED_REASON)
        )
        self._close_lab(lab_id, unit, now, "")
        return self._done(request, submitted, now, f"Lab {lab_id} closed", f"lab-destroy:{lab_id}")

    def _board_status(self, request: ExecuteRequestRequest, submitted: Record, now: datetime) -> Record:
        """D15: one column write on the Story's own board item, from the sync's `board.json` cache.

        The column is checked before the Story, so a name the board lacks answers `CF101` naming the
        columns it has. A cache for another board, a cache the sync has not caught up with, and a cache
        with no item for the Story each answer `CF411` and open the `board:sync` problem, so
        `celestia status` says why nothing moved.
        """
        column = request.board_status
        if column is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "board_status: a board status names the column to set"
            )
        settings = self._config.load().factory
        board = _cached_board(
            self._snapshots.read(BOARD),
            request.story_id,
            settings.user_github_login,
            settings.board_project_number,
        )
        if board is None:
            message = (
                "the board cache names no board this Factory writes, or holds no Story item for "
                f"{request.story_id}; wait for the next board sync, then set the column again"
            )
            self._health.add(BOARD_PROBLEM, message, now)
            raise FactoryError(ErrorCode.UNKNOWN_STORY, message)
        option = board.options.get(column)
        if option is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"board_status: {column!r} is not a column of the board; it has "
                f"{', '.join(sorted(board.options))}",
            )
        story = self._plan.story(request.story_id)
        if board.item_id is None:
            message = (
                f"the board cache has no item for Story {story.id}; wait for the next board sync, "
                "then set the column again"
            )
            self._health.add(BOARD_PROBLEM, message, now)
            raise FactoryError(ErrorCode.UNKNOWN_STORY, message)
        self._github.board_set_single_select(board.item_id, board.project_id, board.status_field_id, option)
        return self._done(
            request,
            submitted,
            now,
            f"Story {story.id} is {column} on the board",
            f"board-status:{story.id}:{column}",
        )

    def _lab_create(self, request: ExecuteRequestRequest) -> LabCreate:
        """The three fields a create cannot run without; a bad one refuses before any record (`CF101`)."""
        if request.lab_id is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "lab_id: a lab-create names its next free slot")
        if request.work_unit is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "work_unit: a lab-create names the work unit the Lab builds"
            )
        return LabCreate(request.lab_id, request.work_unit, self._lab_names(request))

    def _lab_id(self, request: ExecuteRequestRequest) -> str:
        if request.lab_id is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "lab_id: a lab-destroy names the Lab it closes")
        return request.lab_id

    def _lab_names(self, request: ExecuteRequestRequest) -> dict[str, str]:
        names = request.names
        if not isinstance(names, dict):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "names: a lab-create carries an object with lab, dev and validator",
            )
        blank = [
            key
            for key in LAB_NAME_KEYS
            if not isinstance(names.get(key), str) or not lab_name_key(names[key])
        ]
        if blank:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"names: a lab-create names {', '.join(blank)}; the DM generates them",
            )
        chosen = {key: str(names[key]).strip() for key in LAB_NAME_KEYS}
        if len({lab_name_key(name) for name in chosen.values()}) < len(LAB_NAME_KEYS):
            raise FactoryError(
                ErrorCode.LAB_NAME_USED, "names: the three generated names must differ; generate new names"
            )
        return chosen

    def _validator_worktree(self, lab_id: str) -> Path:
        """`work/<lab>/validator/`, detached at `origin/staging`: AD-7 names no validator branch.

        An existing worktree stays as it is, so a retried create keeps the Validator's work; a folder with
        no `.git` is a crash's leftover, and git refuses to add a worktree over it. The work clone is
        fetched first: only `control.start` fetches it, so its `origin/staging` is stale by the time a Lab
        opens, and AD-8 means the commit the gate holds. Either way the entry is recorded, so a replay
        records the same one and a shared Agent can read what the Validator tests.
        """
        worktree = self._home.work / lab_id / VALIDATOR_WORKTREE
        if not (worktree / ".git").exists():
            self._git.fetch(self._home.work, self._app_token.current())
            self._git.worktree_prune(self._home.work)
            if worktree.is_file() or worktree.is_symlink():
                worktree.unlink()
            elif worktree.exists():
                shutil.rmtree(worktree)
            self._git.worktree_add_detached(self._home.work, worktree, REMOTE_STAGING_BRANCH)
        self._record_validator(lab_id, worktree)
        return worktree

    def _record_validator(self, lab_id: str, worktree: Path) -> None:
        """The App Validator's worktree in `worktrees.json` (AD-8); its HEAD is detached, so no branch.

        The record is best effort: a git read or a write that fails must not fail the Lab create, because
        the worktree itself is already in place and a create replay records it again.
        """
        try:
            self._worktrees.record(
                {
                    "path": str(worktree),
                    "kind": VALIDATOR_WORKTREE,
                    "owner": f"{lab_id}-{VALIDATOR_AGENT}",
                    "lab_id": lab_id,
                    "branch": self._git.current_branch(worktree) or REMOTE_STAGING_BRANCH,
                    "head": self._git.ref_sha(worktree, HEAD),
                    "dirty": bool(self._git.status(worktree)),
                }
            )
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: the validator worktree was not recorded (%r); the Lab create continues",
                worktree,
                error,
            )

    def _run_states(self) -> list[list[Record]]:
        """Every Story's live run state, which `CF405` reads to see what a Lab still holds."""
        return [self._records.records(path) for path in self._records.log_paths(RUN_STATES)]

    def _check_pr(self, state: PullRequestState, sha: str) -> None:
        """Step 1: the PR is open, targets `staging`, comes from a `plan/*` branch, at the asked SHA."""
        if state.state != "OPEN" or state.base_branch != STAGING_BRANCH:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is {state.state.lower()} from {state.head_branch} into "
                f"{state.base_branch}; a Plan PR is open, from `plan/<slug>`, into `{STAGING_BRANCH}`",
            )
        if not state.head_branch.startswith(PLAN_BRANCH_PREFIX):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} comes from {state.head_branch}, not from a `plan/<slug>` branch",
            )
        if state.head_sha != sha:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is at {state.head_sha[:7]}, not at the approved {sha[:7]}; "
                "ask the User for a Decision Record at the head SHA",
            )

    def _approval(self, pr: int, sha: str, work_unit: str) -> Record:
        """Step 2: the Decision Record the User made at this PR and head SHA, for this unit."""
        for record in self._records.records(DECISIONS_LOG):
            if record.kind == DECISION and approves_plan(record, pr, sha, work_unit):
                return record
        subjects = " or ".join(f"`{subject}`" for subject in PLAN_SUBJECTS)
        raise FactoryError(
            ErrorCode.GRADE_BLOCKS_MERGE,
            f"no Decision Record approves PR {pr} at {sha[:7]} for {work_unit}; "
            f"the PO records the User's answer with subject {subjects}, this PR, this SHA and the unit",
        )

    def _branch_point(self, sha: str) -> str:
        """Step 3's base: the commit the Plan PR branched from, since a Plan PR has no grade."""
        self._git.fetch(self._gate, self._app_token.current())
        base = self._git.merge_base(self._gate, REMOTE_STAGING_BRANCH, sha)
        if base is None:
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"PR head {sha[:7]} shares no history with `{STAGING_BRANCH}`; rebase the branch on "
                f"`{STAGING_BRANCH}`, record the answer again at the new head, and ask again",
            )
        wiki = self._config.load().factory.factory_wiki_path
        moved = self._git.diff(self._gate, base, REMOTE_STAGING_BRANCH)
        if not staging_move_harmless(moved, wiki):
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"`{STAGING_BRANCH}` moved since this Plan PR's branch point {base[:7]}, with more than "
                "`done` status lines; rebase the branch, record the answer again at the new head SHA, "
                "and ask again",
            )
        return base

    def _check_paths(self, pr: int, base: str, sha: str) -> None:
        """Step 4: every path the PR changes is a Ticket Tree file."""
        changed = self._git.changed_paths(self._gate, base, sha)
        offender = plan_pr_only(changed, PLANNING_ARTIFACTS, IMPLEMENTATION_ARTIFACTS)
        if offender is not None:
            raise FactoryError(
                ErrorCode.PLAN_PATH_REFUSED,
                f"PR {pr} changes {offender}, which is not a Ticket Tree file; "
                "move that change to a Story PR",
            )

    def _approve(self, state: PullRequestState, work_unit: str, decision: Record) -> tuple[str, str, str]:
        """Step 5: one commit on the PR head that stamps `approved_by` on the unit, pushed by the gate."""
        self._open_worktree(state.head_sha)
        path = self._approve_worktree / PLAN_INDEX
        before = path.read_text(encoding="utf-8")
        after = with_approved_by(before, work_unit, decision.id)
        if after is None:
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"`{PLAN_INDEX}` has no work unit {work_unit}; the Decision Record names a unit this "
                "plan does not hold",
            )
        path.write_text(after, encoding="utf-8")
        head = self._git.commit_all(
            self._approve_worktree,
            COMMIT_MESSAGE.format(unit=work_unit, decision=decision.id),
            self._app_token.identity(),
        )
        self._git.push(self._approve_worktree, state.head_branch, self._app_token.current())
        return head, before, after

    def _open_worktree(self, sha: str) -> None:
        """The gate's own worktree at the PR head: the runner never commits in an Agent's worktree."""
        if (self._approve_worktree / ".git").exists():
            self._git.reset_hard(self._approve_worktree, sha)
            return
        self._git.worktree_prune(self._gate)
        self._git.worktree_add_detached(self._gate, self._approve_worktree, sha)

    def _merge_pr(self, pr: int, head: str, decision: Record, work_unit: str) -> None:
        """Step 7: the gate's check run on the new head, then the squash merge at that head."""
        self._github.post_check_run(
            CHECK_RUN,
            head,
            f"merge:{pr}:{head}",
            f"{work_unit} approved",
            f"Decision Record {decision.id}; every path is a Ticket Tree file",
        )
        try:
            self._github.merge_pr(pr, head)
        except FactoryError as error:
            state = self._github.read_pr(pr)
            # The merge may have gone through and only its answer been lost; a merged PR is done, not refused.
            if state.merged_at is not None:
                return
            if state.head_sha != head:
                raise FactoryError(
                    ErrorCode.STALE_BASE,
                    f"PR {pr} moved after the approval commit; rebase, record the answer again at the "
                    "new head SHA, and ask again",
                ) from error
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"GitHub did not merge PR {pr}: {error.message}; the Delivery Manager decides",
            ) from error

    def _done(
        self, request: ExecuteRequestRequest, submitted: Record, now: datetime, outcome: str, outside_key: str
    ) -> Record:
        """Step 8: what happened, keyed by the outside action so a replay finds it."""
        fields = {
            "request_ref": submitted.id,
            "action": request.action,
            "outcome": outcome,
            "outside_key": outside_key,
        }
        return self._records.append(
            REQUESTS_LOG,
            Record.create(RUNNER, DONE, f"{RUNNER}:request-done:{submitted.id}", fields, now),
        )

    def _refuse(
        self, request: ExecuteRequestRequest, submitted: Record, error: FactoryError, now: datetime
    ) -> Record:
        fields = {
            "request_ref": submitted.id,
            "action": request.action,
            "code": error.error_code.code,
            "message": error.message,
        }
        return self._records.append(
            REQUESTS_LOG,
            Record.create(RUNNER, REFUSED, f"{RUNNER}:request-refused:{submitted.id}", fields, now),
        )

    def _ring(self, agent_id: str, outcome: Record, text: str, now: datetime) -> None:
        """One `request-outcome` item, then one wake; a failed wake never hides a written outcome."""
        item = Record.create(
            RUNNER,
            ITEM,
            f"{RUNNER}:{OUTCOME}:{outcome.id}",
            {"to": agent_id, "item": OUTCOME, "ref": outcome.id, "summary": summary(text)},
            now,
        )
        self._records.append(inbox_log(agent_id), item)
        try:
            self._bus.execute(WakeAgentCommand(agent_id, OUTCOME))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the request-outcome wake failed: %r", agent_id, error)


def _cached_board(document: Any, story_id: str, owner: str, project_number: int) -> CachedBoard | None:
    """One Story's board ids from the `board.json` cache; None when the cache names no board.

    A cache whose owner or project number is not the configured one holds another project's item ids,
    so it answers None like an absent cache (`board.py` `belongs_to_board`). `item_id` stays None when
    the cache holds no item for the Story, so the caller can name the columns the board has first.
    """
    if not belongs_to_board(document, owner, project_number):
        return None
    project_id = document.get("project_id")
    field_id = document.get("status_field_id")
    options = document.get("status_options")
    if not isinstance(project_id, str) or not isinstance(field_id, str):
        return None
    if not isinstance(options, Mapping):
        return None
    return CachedBoard(
        project_id=project_id,
        status_field_id=field_id,
        options={str(name): str(value) for name, value in options.items()},
        item_id=_item_id(document.get("items"), story_id),
    )


def _item_id(entries: Any, story_id: str) -> str | None:
    """The board item id one Story's cache entry holds."""
    if not isinstance(entries, list):
        return None
    for entry in entries:
        if isinstance(entry, Mapping) and entry.get("story_id") == story_id:
            item = entry.get("item_id")
            return item if isinstance(item, str) and item else None
    return None
