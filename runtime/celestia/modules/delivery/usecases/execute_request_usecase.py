import hashlib
import logging
import shutil
import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from celestia.modules.delivery.commands.announce_retro_command import (
    RETRO_EDGE_FAILURES,
    AnnounceRetroCommand,
)
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.delivery.models.presenters.request_presenter import ACCEPTED, RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.blueprint_drift_report import (
    UNREADABLE,
    drift_at,
    read_drift,
    reconcile_drift,
)
from celestia.modules.delivery.usecases.gate_worktree import open_gate_worktree
from celestia.modules.delivery.usecases.merge_proposal_usecase import MergeProposalUseCase
from celestia.modules.delivery.usecases.pr_merge import (
    CHECK_RUN,
    approved_verdict,
    merge_at_head,
    refuse_open_finding,
    require_blueprint_review,
)
from celestia.modules.delivery.usecases.refresh_refs_usecase import RefreshRefsUseCase
from celestia.modules.delivery.usecases.refresh_worktrees_usecase import RefreshWorktreesUseCase
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.metering.commands.summarize_story_cost_command import (
    SummarizeStoryCostCommand,
)
from celestia.modules.sessions.commands.epic_restart_command import EpicRestartCommand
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
    PLAN_BRANCH_PREFIX,
    REMOTE_STAGING_BRANCH,
    RETRO_BRANCH_PREFIX,
    STAGING_BRANCH,
)
from celestia.shared.domain.constants.requests import (
    ACTION_ROLES,
    DONE,
    GRADE,
    MERGE,
    MERGE_PROPOSAL,
    REFRESH_REFS,
    REFUSED,
    REQUESTS_LOG,
    SUBMITTED,
    SYNC_STAGING,
)
from celestia.shared.domain.entities.config import (
    THEY_THEM,
    FactorySettings,
    name_of,
    pronouns_are_valid,
    pronouns_of,
)
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run, RunMoveRefused
from celestia.shared.domain.entities.shutdown import ShutdownMode
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules import done_commit
from celestia.shared.domain.rules.approved_by import done_diff_only, with_approved_by
from celestia.shared.domain.rules.blueprint_review import review_at
from celestia.shared.domain.rules.board import BOARD, BOARD_PROBLEM, belongs_to_board, board_owner_of
from celestia.shared.domain.rules.contacts_seed import lab_lists
from celestia.shared.domain.rules.decision import (
    DECISIONS_LOG,
    PLAN_SUBJECTS,
    SILVER_SUBJECT,
    approves_plan,
    approves_silver,
    refuses_silver,
)
from celestia.shared.domain.rules.escalation import (
    ESCALATION_LOG,
    NO_APPROVAL_NEEDED,
    closed_record,
    silver_escalations,
)
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.rules.health_digest import (
    DEPENDENCY_CHANGED,
    DEPENDENCY_KEY,
    DEPENDENCY_UNREADABLE,
)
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
from celestia.shared.domain.rules.live_session import is_live, live_dev_session
from celestia.shared.domain.rules.merge_record import already_merged_outcome, merge_key
from celestia.shared.domain.rules.plan_change import (
    DependencyChange,
    Entries,
    changed_dependencies,
    removed_running,
    running_specs,
    stay_refusal,
)
from celestia.shared.domain.rules.plan_pr_only import plan_pr_only
from celestia.shared.domain.rules.pr_grade import BRONZE, GOLD, SILVER, pr_grade, user_approves
from celestia.shared.domain.rules.protected_path import repo_path_matches, story_pr_offenders
from celestia.shared.domain.rules.quality_contract import CONTRACT_PATH, contract_of, is_test_file
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.retro_pr_only import retro_pr_only, retro_unit
from celestia.shared.domain.rules.review_packet import COMPLETED
from celestia.shared.domain.rules.review_verdict import verdict_path
from celestia.shared.domain.rules.risk_flags import (
    MANIFEST_NAMES,
    RiskFlag,
    always_review_flags,
    dependency_flags,
    finding_flags,
    quality_flags,
    risk_flags,
)
from celestia.shared.domain.rules.setup_worktree import load_worktrees, setup_branches
from celestia.shared.domain.rules.silver_review import CURRENT_STEP as SILVER_CURRENT_STEP
from celestia.shared.domain.rules.silver_review import EFFECTS as SILVER_EFFECTS
from celestia.shared.domain.rules.silver_review import (
    NO_RISK_RECOMMENDATION,
    RECOMMENDATION,
    SETUP_EFFECTS,
    SETUP_OPTIONS,
    SETUP_STEPS,
    escalation_context,
    quoted,
    quoted_paths,
)
from celestia.shared.domain.rules.silver_review import OPTIONS as SILVER_OPTIONS
from celestia.shared.domain.rules.silver_review import STEPS as SILVER_STEPS
from celestia.shared.domain.rules.staging_move import staging_move_offender
from celestia.shared.domain.rules.story_spec import spec_paths, spec_status
from celestia.shared.domain.rules.story_worktree import branch_is_ours, story_worktree
from celestia.shared.domain.types.change_explanation import ChangeExplanation
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError

OUTCOME = "request-outcome"
CONTROL = "control.json"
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
BUILT_ACTIONS = (
    MERGE,
    GRADE,
    SYNC_STAGING,
    LAB_CREATE,
    LAB_DESTROY,
    BOARD_STATUS,
    MERGE_PROPOSAL,
    REFRESH_REFS,
)
OWNER_NAMES = {
    Role.DELIVERY_MANAGER: "Delivery Manager",
    Role.OPERATIONS_DIRECTOR: "Operations Director",
    Role.PO: "PO",
}
RUN_STATE = "run-state"
HOLDOUTS = "holdouts"
GRADES = "grades"
GRADE_PR = "grade.pr"
STATE_CHANGED = "run.state-changed"
COST = "cost"
GRADE_SHORT_SHA = 12
MOVE_CODES = {"CF302": ErrorCode.STATE_MOVE_INVALID, "CF303": ErrorCode.NOT_OWNER}
# A code whose message says "call again": its refusal is no final outcome for the request id.
RETRYABLE = frozenset(
    code.code
    for code in ErrorCode
    if code.status is Status.FAILED
    or code in (ErrorCode.PLAN_INVALID, ErrorCode.GRADE_BLOCKS_MERGE, ErrorCode.REVIEW_COMMENT_OPEN)
)
MERGE_STATE = "runner:merge-state:{pr}:{sha}"
MERGED_STATE = "runner:merged-state:{pr}:{sha}"
MERGE_CLAIM = "runner:merge-claim:{pr}:{sha}"
HEALTH_LOG = "health.jsonl"
HEALTH_DIGEST = "health.digest"
CONTACTS = "contacts.json"
# D15: the one column a landed merge writes.
MERGED_COLUMN = "Merged"
DEV_AGENT = "dev"
# Both cost edges log these: a reading or a summary that fails never fails the move or the merge.
COST_EDGE_FAILURES = (FactoryError, OSError, LookupError)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Remedy:
    """The recovery a `CF402` names: a Plan PR records the User's answer again, a Story goes back to the Lab."""

    since: str
    no_history: str
    moved: str


PLAN_REMEDY = Remedy(
    since="this Plan PR's branch point",
    no_history="rebase the branch on `staging`, record the answer again at the new head, and ask again",
    moved="rebase the branch, record the answer again at the new head SHA, and ask again",
)
EPIC_REMEDY = Remedy(
    since="this Plan PR's branch point",
    no_history="rebase the branch on `staging`, get the Review Lead's verdict at the new head, and ask again",
    moved="rebase the branch, get the Review Lead's verdict at the new head SHA, and ask again",
)
STORY_REMEDY = Remedy(
    since="the grade",
    no_history="rebase the branch on `staging`, grade the new head and ask again",
    moved="the Lab rebases and the PR is validated, reviewed and graded again",
)
RETRO_REMEDY = Remedy(
    since="this Retro PR's branch point",
    no_history=(
        "re-run `bmad-retrospective` on the new `staging`, open the PR again and ask at its new head"
    ),
    moved="re-run `bmad-retrospective` on the new `staging` and ask at the new head",
)


@dataclass(frozen=True)
class LabCreate:
    """The slot, unit and three names a `lab-create` carries, checked before the request is recorded."""

    lab_id: str
    work_unit: str
    names: dict[str, str]
    pronouns: dict[str, str]


@dataclass(frozen=True)
class CachedBoard:
    """The ids one column write needs, read from the `board.json` the sync writes (D15)."""

    project_id: str
    status_field_id: str
    options: dict[str, str]
    item_id: str | None


class ExecuteRequestUseCase:
    """`agent.request`: a privileged ask, checked by the runner and carried out or refused (AD-16).

    The Delivery Manager asks for every action but `merge-proposal`, which is the Operations Director's,
    and `refresh-refs`, which is the PO's.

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
        merge_proposal: MergeProposalUseCase,
        refresh_refs: RefreshRefsUseCase,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        main_branch: MainBranch,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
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
        self._merge_proposal = merge_proposal
        self._refresh_refs = refresh_refs
        self._now = now
        self._main_branch = main_branch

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
            if request.action == SYNC_STAGING:
                return self._sync_staging(request, submitted, now)
            if request.action == LAB_CREATE:
                return self._create_lab(request, submitted, now, create)
            if request.action == LAB_DESTROY:
                return self._destroy_lab(request, submitted, now, closed)
            if request.action == BOARD_STATUS:
                return self._board_status(request, submitted, now)
            if request.action == GRADE:
                return self._grade(request, submitted, now)
            if request.action == MERGE_PROPOSAL:
                outcome, outside_key = self._merge_proposal.execute(request, now)
                return self._done(request, submitted, now, outcome, outside_key)
            if request.action == REFRESH_REFS:
                outcome, outside_key = self._refresh_refs.execute(request)
                done = self._done(request, submitted, now, outcome, outside_key)
                self._reconcile_blueprint(now)
                self._refresh_plan_tree()
                return done
            if request.story_id is not None:
                return self._merge_story(request, submitted, now)
            return self._merge_plan(request, submitted, now)
        except OSError as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"{request.action}: {error}") from error

    def _check_caller(self, request: ExecuteRequestRequest) -> None:
        """The one Role that owns the action asks; any other is refused before any record (D19, D32)."""
        owner = ACTION_ROLES.get(request.action, Role.DELIVERY_MANAGER)
        if request.role is not owner:
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                f"Only the {OWNER_NAMES[owner]} asks the runner for `{request.action}`",
            )

    def _check_built(self, request: ExecuteRequestRequest) -> None:
        """The actions a later Story owns answer `CF611`, so no record claims work nobody did."""
        if request.action not in BUILT_ACTIONS:
            raise FactoryError(
                ErrorCode.COMMAND_NOT_BUILT,
                f"`request {request.action}` is not built yet; a later Story adds it",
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
        """The outcome a retried request already produced, so a lost answer is not acted on twice.

        A transient GitHub or store failure is no outcome: `CF501`, `CF502`, a push refusal and a busy
        record all say "call again", so a retry with the same id runs the path again. `CF610` is retryable
        for the same reason: the plan was unreadable and the documented fix is to repair it. `CF401` is too:
        the User may approve the same SHA after the refusal. `CF415` ends when the comments are settled. Every other refusal is final for that id.
        """
        for record in self._records.records(REQUESTS_LOG):
            if record.kind not in (DONE, REFUSED) or record.fields.get("request_ref") != request_id:
                continue
            if record.kind == REFUSED and str(record.fields.get("code", "")) in RETRYABLE:
                continue
            return record
        return None

    def _answer_again(self, request_id: str, outcome: Record) -> RequestPresenter:
        """The first answer: the same fields, and no second merge, item or wake."""
        if outcome.kind == DONE:
            return RequestPresenter(request_id, ACCEPTED, outcome=str(outcome.fields["outcome"]))
        return RequestPresenter(request_id, ACCEPTED, code=str(outcome.fields["code"]))

    def _sync_staging(self, request: ExecuteRequestRequest, submitted: Record, now: datetime) -> Record:
        """AD-7: the Delivery Manager's retry of the `main` → `staging` sync.

        The command is the same one the watch and `start` send, so a refusal answers its `CF` code and
        a retry with a new request id runs it again.
        """
        self._bus.execute(SyncStagingCommand())
        head = self._git.ref_sha(self._gate, self._main_branch.remote_ref)
        staging = self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_STAGING_BRANCH}")
        short = head[:GRADE_SHORT_SHA] if head is not None else f"no {self._main_branch} head"
        staging_short = staging[:GRADE_SHORT_SHA] if staging is not None else "no staging head"
        return self._done(
            request,
            submitted,
            now,
            f"{self._main_branch} at {short}, staging at {staging_short}",
            f"sync-staging:{head}",
        )

    def _grade(self, request: ExecuteRequestRequest, submitted: Record, now: datetime) -> Record:
        """AD-16, FR-33: one PR Grade from results keyed by `sha`, then the move to `grading`.

        An existing `grade.pr` for this PR and SHA is the answer: the grade is a fact at a SHA, so a retry
        never reads a moved `staging` and never writes a second record. Every read is a record, a check run
        or a file at the one SHA, except the Blueprint drift, which is read at `origin/staging` because
        that is the Blueprint the Story must still match. The verdict and the checks must be settled, and a
        change of a design file must have its Blueprint review (`CF304`); a closed or merged PR, a moved head,
        or a run that is not `reviewing` is refused before
        either write. A grade that waits for the User opens one `silver-review` Escalation before the grade
        record, so the User hears about every flag.
        """
        story_id, pr, sha = request.story_id, request.pr, request.sha
        if story_id is None or pr is None or sha is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "story_id, pr, sha: a grade names the Story, the PR and the SHA it grades",
            )
        existing = self._existing_grade(story_id, pr, sha)
        if existing is not None:
            self._ask_again(request, existing, now)
            self._label_grade(pr, self._newest_grade(story_id, pr))
            self._converge(story_id, pr, sha, now)
            self._ensure_reading(
                story_id, RunState.GRADING, f"runner:grade-state:{pr}:{sha[:GRADE_SHORT_SHA]}"
            )
            return self._done(
                request,
                submitted,
                now,
                self._grade_outcome(pr, str(existing.fields["grade"]), sha),
                f"grade:{pr}:{sha}",
            )
        state = self._github.read_pr(pr)
        self._check_open(pr, state)
        if state.head_sha != sha:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"sha: PR {pr} is at {state.head_sha[:GRADE_SHORT_SHA]}, not at the graded "
                f"{sha[:GRADE_SHORT_SHA]}",
            )
        document = approved_verdict(self._snapshots, pr, sha, "it grades")
        refuse_open_finding(self._github, pr)
        run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story_id)))
        moved = self._grading(run)
        checks = self._settled_checks(sha, pr)
        base = self._grade_base(sha, state.base_branch)
        drifted = self._drifted(story_id)
        changed = self._git.changed_paths(self._gate, base, sha)
        blueprint_review = review_at(self._snapshots, pr, sha)
        if any(repo_path_matches(path, self._layout.technical_design) for path in changed):
            require_blueprint_review(blueprint_review, pr, sha, "it grades")
        settings = self._config.load().factory
        entry = self._planned(story_id)
        grade = pr_grade(
            checks,
            self._records.records(record_source(HOLDOUTS, story_id=story_id)),
            sha,
            str(document["verdict"]),
            risk_flags(
                always_review_flags(changed, settings.always_review),
                dependency_flags(
                    self._manifests(changed, base, sha), entry.dependencies if entry is not None else ()
                ),
                finding_flags(document.get("findings") or (), changed),
                self._quality_flags(changed, base, sha),
            ),
            story_pr_offenders(
                changed,
                story_id,
                state.head_branch,
                settings.user_priorities_path,
                settings.factory_wiki_path,
                self._layout,
                entry.touches if entry is not None else (),
            ),
            changed,
            drifted=drifted,
            blueprint_conflict=blueprint_review is not None and blueprint_review.conflicts,
        )
        setup = state.base_branch == self._main_branch.name
        if _waits_for_user(grade.grade, setup, settings):
            self._ask_approval(request, grade.risk_flags, base, changed, setup, now)
        elif not setup and grade.grade in (GOLD, SILVER):
            # The Factory approves this head, so a question about an earlier one has nothing left to decide.
            earlier = silver_escalations(self._records.records(ESCALATION_LOG), pr)
            self._close_superseded(
                tuple(question for question in earlier if question.is_watched), sha[:GRADE_SHORT_SHA], now
            )
        fields = {
            "story_id": story_id,
            "pr": pr,
            "sha": sha,
            "base_sha": base,
            "grade": grade.grade,
            "failed_checks": list(grade.failed_checks),
            "risk_flags": _flag_records(grade.risk_flags),
        }
        self._records.append(
            record_source(GRADES, story_id=story_id),
            Record.create(
                RUNNER,
                GRADE_PR,
                f"runner:grade:{pr}:{sha[:GRADE_SHORT_SHA]}",
                fields,
                now,
            ),
        )
        self._records.append(
            record_source(RUN_STATE, story_id=story_id),
            Record.create(
                RUNNER,
                STATE_CHANGED,
                f"runner:grade-state:{pr}:{sha[:GRADE_SHORT_SHA]}",
                _state_fields(story_id, run, moved, sha, pr),
                now,
            ),
        )
        self._label_grade(pr, grade.grade)
        self._cost(story_id, RunState.GRADING, f"runner:grade-state:{pr}:{sha[:GRADE_SHORT_SHA]}")
        return self._done(
            request,
            submitted,
            now,
            self._grade_outcome(pr, grade.grade, sha),
            f"grade:{pr}:{sha}",
        )

    def _grade_outcome(self, pr: int, grade: str, sha: str) -> str:
        """The answer the Delivery Manager acts on: the grade, and what the User still has to say or said."""
        decisions = self._records.records(DECISIONS_LOG)
        if refuses_silver(decisions, pr, sha):
            return f"PR {pr} graded {grade} at {sha[:GRADE_SHORT_SHA]}; the User did not approve it"
        waits = approves_silver(decisions, pr, sha) is None and any(
            escalation.sha == sha and escalation.is_watched and escalation.answer is None
            for escalation in silver_escalations(self._records.records(ESCALATION_LOG), pr)
        )
        ending = "; it waits for the approval of the User" if waits else ""
        return f"PR {pr} graded {grade} at {sha[:GRADE_SHORT_SHA]}{ending}"

    def _label_grade(self, pr: int, grade: str) -> None:
        """Show the grade in the PR list; the record is the grade, so a label that fails changes nothing."""
        try:
            self._github.set_grade_label(pr, grade)
        except FactoryError as error:
            logger.warning("PR %d did not get the label %s: %s", pr, grade, error.message)

    def _existing_grade(self, story_id: str, pr: int, sha: str) -> Record | None:
        """The `grade.pr` this PR and SHA already has; the same SHA always answers the same record."""
        for record in self._records.records(record_source(GRADES, story_id=story_id)):
            if record.kind == GRADE_PR and record.fields.get("pr") == pr and record.fields.get("sha") == sha:
                return record
        return None

    def _newest_grade(self, story_id: str, pr: int) -> str:
        """The grade the label shows; a repeated request may name an older SHA than the last graded one."""
        records = self._records.records(record_source(GRADES, story_id=story_id))
        return [
            str(record.fields["grade"])
            for record in records
            if record.kind == GRADE_PR and record.fields.get("pr") == pr
        ][-1]

    def _converge(self, story_id: str, pr: int, sha: str, now: datetime) -> None:
        """Write the state move a crash may have left out after the grade, under the same key."""
        run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story_id)))
        if run.state is not RunState.REVIEWING:
            return
        moved = run.move(RunState.GRADING, RUNNER)
        self._records.append(
            record_source(RUN_STATE, story_id=story_id),
            Record.create(
                RUNNER,
                STATE_CHANGED,
                f"runner:grade-state:{pr}:{sha[:GRADE_SHORT_SHA]}",
                _state_fields(story_id, run, moved, sha, pr),
                now,
            ),
        )

    def _check_open(self, pr: int, state: PullRequestState) -> None:
        """Only an open PR grades: a merged or closed one has no head to grade."""
        if state.merged_at is not None or state.state.upper() != "OPEN":
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {pr} is {state.state.lower()}; only an open PR grades",
            )

    def _settled_checks(self, sha: str, pr: int) -> tuple:
        """The SHA's checks, or `CF304` while any has not finished: a CI race is not a Bronze grade."""
        checks = self._github.check_runs(sha)
        unsettled = sorted(run.name for run in checks if run.status != COMPLETED)
        if unsettled:
            raise FactoryError(
                ErrorCode.REVIEW_NOT_READY,
                f"{', '.join(unsettled)} is not complete at `{sha[:GRADE_SHORT_SHA]}`; grade PR {pr} "
                "again when CI settles",
            )
        return checks

    def _ask_approval(
        self,
        request: ExecuteRequestRequest,
        flags: tuple[RiskFlag, ...],
        base: str,
        changed: Sequence[str],
        setup: bool,
        now: datetime,
    ) -> None:
        """One `silver-review` Escalation per PR, asked on the PR itself (AC 2).

        A PR graded again at a new SHA asks first, then closes the earlier record as `superseded by
        <sha12>`: a refused ask closes nothing, so the retry asks again. A record already open at this SHA
        stays: a retry writes no second comment and no second record. A SHA whose record was superseded
        earlier gets a fresh record. `setup` is a PR into the main branch, which only the User merges.
        """
        records = self._records.records(ESCALATION_LOG)
        mine = silver_escalations(records, request.pr)
        earlier = tuple(escalation for escalation in mine if escalation.is_watched)
        short = request.sha[:GRADE_SHORT_SHA]
        if any(escalation.sha == request.sha for escalation in earlier):
            # The ask landed on an earlier attempt and its close did not: retry the close alone.
            self._close_superseded(
                tuple(escalation for escalation in earlier if escalation.sha != request.sha), short, now
            )
            return
        generation = len([escalation for escalation in mine if escalation.sha == request.sha])
        quotes = {
            path: quoted(self._git.diff(self._gate, base, request.sha, (path,)))
            for path in quoted_paths(flags, changed)
        }
        self._bus.execute(
            OpenEscalationCommand(
                agent_id=RUNNER,
                role=Role.DELIVERY_MANAGER,
                request_id=(
                    f"runner:grade-escalation:{request.pr}:{short}" + (f":{generation}" if generation else "")
                ),
                escalation_kind=EscalationKind.SILVER_REVIEW,
                question=(
                    f"Do you approve pull request #{request.pr}?"
                    if setup
                    else f"May the Factory merge pull request #{request.pr}?"
                ),
                context=escalation_context(flags, quotes, self._explanation(request.pr, request.sha)),
                options=SETUP_OPTIONS if setup else SILVER_OPTIONS,
                recommendation=RECOMMENDATION if flags else NO_RISK_RECOMMENDATION,
                default="The pull request waits, and nothing is merged.",
                default_safe=True,
                story_id=request.story_id,
                pr=request.pr,
                sha=request.sha,
                work=self._silver_work(request, setup),
                steps=SETUP_STEPS if setup else SILVER_STEPS,
                current_step=SILVER_CURRENT_STEP,
                option_effects=SETUP_EFFECTS if setup else SILVER_EFFECTS,
                recommended_option=1,
            )
        )
        self._close_superseded(earlier, short, now)

    def _explanation(self, pr: int, sha: str) -> ChangeExplanation | None:
        """The Review Lead's words about this change; None for a verdict that an older release wrote."""
        document = self._snapshots.read(verdict_path(pr, sha)) or {}
        words = document.get("explanation")
        return ChangeExplanation.from_document(words) if words is not None else None

    def _silver_work(self, request: ExecuteRequestRequest, setup: bool) -> str:
        """What the pull request is for: the Story's title when the plan reads, else general words."""
        try:
            piece = f"“{self._plan.story(request.story_id).title}”"
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("Story %s: its title did not read: %r", request.story_id, error)
            piece = "one piece of your product"
        if setup:
            next_step = f"The next step is yours: you merge it into `{self._main_branch}`, your main branch."
        else:
            next_step = "The next step is to merge it into `staging`, the shared branch where you can try finished work."
        return f"The Factory built {piece}. The code is in pull request #{request.pr}. {next_step}"

    def _ask_again(self, request: ExecuteRequestRequest, existing: Record, now: datetime) -> None:
        """Ask at a graded SHA whose question was superseded, or that waits for the User only now (AC 2).

        A grade record is immutable, so a re-grade at the same SHA answers the first grade; the question
        it asked may already be closed as superseded. The ask repeats on the PR, and the record that stayed
        open at another SHA closes, so one PR still has one open question. A record the User or a merge
        ended is not reopened; one that ended because the PR was closed is, when the PR is open again. A PR that merged or closed asks nothing, and neither does a SHA that is no
        longer the head: the live question there is about newer code. A SHA graded while the Factory
        approved that grade has no question yet, so a changed key asks the first one here.
        """
        pr, sha, name = request.pr, request.sha, str(existing.fields.get("grade"))
        settings = self._config.load().factory
        if name == BRONZE or (name != SILVER and not user_approves(name, settings)):
            return
        records = self._records.records(ESCALATION_LOG)
        mine = silver_escalations(records, pr)
        at_sha = tuple(escalation for escalation in mine if escalation.sha == sha)
        state = self._github.read_pr(pr)
        if state.state.upper() != "OPEN" or state.head_sha != sha:
            return
        setup = state.base_branch == self._main_branch.name
        if not _waits_for_user(name, setup, settings):
            return
        if not at_sha:
            base = str(existing.fields["base_sha"])
            changed = self._git.changed_paths(self._gate, base, sha)
            flags = self._recorded_flags(request.story_id, existing, changed, base, sha)
            self._ask_approval(request, flags, base, changed, setup, now)
            return
        previous = at_sha[-1]
        short = sha[:GRADE_SHORT_SHA]
        if previous.is_watched:
            self._close_superseded(
                tuple(escalation for escalation in mine if escalation.is_watched and escalation.sha != sha),
                short,
                now,
            )
            return
        if previous.closed is None or not str(previous.closed.fields.get("outcome", "")).startswith(
            ("superseded by", NO_APPROVAL_NEEDED, f"PR {pr} closed")
        ):
            return
        self._bus.execute(
            OpenEscalationCommand(
                agent_id=RUNNER,
                role=Role.DELIVERY_MANAGER,
                request_id=f"runner:grade-escalation:{pr}:{short}:{len(at_sha)}",
                escalation_kind=previous.escalation_kind,
                question=previous.question,
                context=previous.context,
                options=previous.options,
                recommendation=previous.recommendation,
                default=previous.default,
                default_safe=previous.default_safe,
                story_id=previous.story_id,
                pr=pr,
                sha=sha,
                work=previous.work,
                steps=previous.steps,
                current_step=previous.current_step,
                option_effects=previous.option_effects,
                recommended_option=previous.recommended_option,
                details=previous.details,
            )
        )
        self._close_superseded(
            tuple(escalation for escalation in mine if escalation.is_watched and escalation.sha != sha),
            short,
            now,
        )

    def _recorded_flags(
        self, story_id: str, grade: Record, changed: Sequence[str], base: str, sha: str
    ) -> tuple[RiskFlag, ...]:
        """The grade's risk flags, with the package name and licence that `grade.pr` has no field for."""
        entry = self._planned(story_id)
        planned = entry.dependencies if entry is not None else ()
        kept = [(str(row["flag"]), str(row["path"])) for row in grade.fields["risk_flags"]]
        packages = [
            flag
            for flag in dependency_flags(self._manifests(changed, base, sha), planned)
            if (flag.flag, flag.path) in kept
        ]
        named = {(flag.flag, flag.path) for flag in packages}
        return (*packages, *(RiskFlag(flag, path) for flag, path in kept if (flag, path) not in named))

    def _close_superseded(self, earlier: Sequence[Escalation], short: str, now: datetime) -> None:
        """Close each earlier Silver record as `superseded by <sha12>` after the new ask landed.

        A question an older runner asked in an issue closes that issue too. An issue that does not close
        keeps its record open, so the next grade or the merge closes both.
        """
        for escalation in earlier:
            if not self._close_silver_issue(escalation):
                continue
            self._records.append(
                ESCALATION_LOG,
                closed_record(
                    escalation,
                    RUNNER,
                    f"superseded by {short}",
                    f"runner:escalation-superseded:{escalation.id}:{short}",
                    now,
                ),
            )

    def _grading(self, run: Run) -> Run:
        """The move the canon table allows only the runner to make, before any write (`CF302`)."""
        try:
            return run.move(RunState.GRADING, RUNNER)
        except RunMoveRefused as refused:
            raise FactoryError(MOVE_CODES[refused.code]) from None

    def _grade_base(self, sha: str, base_branch: str = STAGING_BRANCH) -> str:
        """The PR's merge base on its own base: `main` for a Setup PR, `staging` otherwise.

        A Setup PR targets `main` (AD-23), so measuring it from `staging` would put every `staging`-only
        commit into its diff and flag files the PR never touched.
        """
        base_name = self._main_branch.name if base_branch == self._main_branch.name else STAGING_BRANCH
        base_ref = self._main_branch.remote if base_name == self._main_branch.name else REMOTE_STAGING_BRANCH
        self._git.fetch(self._gate, self._app_token.current())
        base = self._git.merge_base(self._gate, base_ref, sha)
        if base is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"sha: PR head {sha[:GRADE_SHORT_SHA]} shares no history with `{base_name}`; "
                f"rebase it on `{base_name}` and grade again",
            )
        return base

    def _drifted(self, story_id: str) -> tuple[str, ...]:
        """This Story's recorded sections that moved on `staging`; an unreadable input refuses the grade.

        The drift is a fact at the `staging` tip, so it is read at grade time and never stored: a rebased
        SHA is graded again, and a Blueprint change refuses the stale merge first (`CF402`). A section or
        document that `staging` does not hold counts as drift; a plan or document that is present but
        does not read refuses with `PLAN_INVALID`, because a Bronze record would name an unproved cause.
        """
        try:
            drift = drift_at(
                self._git, self._plan, self._gate, REMOTE_STAGING_BRANCH, self._layout.plan_index
            )
        except (FactoryError, OSError) as error:
            logger.warning("Story %s: the Blueprint drift did not read: %r", story_id, error)
            raise FactoryError(ErrorCode.PLAN_INVALID, UNREADABLE) from error
        if drift is None:
            return ()
        return next((entry.sections for entry in drift if entry.story_id == story_id), ())

    def _planned(self, story_id: str) -> Story | None:
        """The Story's plan entry, whose `dependencies` and `touches` the grade reads; None when unread.

        The grade already fails closed on a plan it cannot read (`_drifted`), so None here lists no
        planned package and no design file.
        """
        try:
            return self._plan.story(story_id)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("Story %s: the plan entry did not read: %r", story_id, error)
            return None

    def _manifests(self, changed: tuple[str, ...], base: str, sha: str) -> dict[str, tuple[str, str]]:
        """Each changed manifest and its two texts, which `dependency_flags` compares by name."""
        manifests = {}
        for path in changed:
            if PurePosixPath(path).name not in MANIFEST_NAMES:
                continue
            manifests[path] = (
                self._git.file_at(self._gate, base, path) or "",
                self._git.file_at(self._gate, sha, path) or "",
            )
        return manifests

    def _quality_flags(self, changed: tuple[str, ...], base: str, sha: str) -> tuple:
        """The contract and test weakenings between the base and the head.

        A contract missing or unparsable on either side answers no flag: CI's gate check already fails that
        SHA, so the grade is Bronze on the check and names no weakening it cannot prove.
        """
        contract_base = self._contract(base)
        contract_head = self._contract(sha)
        if contract_base is None or contract_head is None:
            return ()
        return quality_flags(
            contract_base,
            contract_head,
            self._test_texts(changed, base),
            self._test_texts(changed, sha),
        )

    def _contract(self, ref: str):
        """One parsed `quality.toml`, or None when the file is absent or not valid TOML."""
        text = self._git.file_at(self._gate, ref, CONTRACT_PATH)
        if text is None:
            return None
        try:
            return contract_of(tomllib.loads(text))
        except tomllib.TOMLDecodeError:
            return None

    def _test_texts(self, changed: tuple[str, ...], ref: str) -> dict[str, str]:
        """Every changed test file's text at `ref`, keyed by its path."""
        texts = {}
        for path in changed:
            if not is_test_file(PurePosixPath(path).name):
                continue
            text = self._git.file_at(self._gate, ref, path)
            if text is not None:
                texts[path] = text
        return texts

    def _merge_plan(self, request: ExecuteRequestRequest, submitted: Record, now: datetime) -> Record:
        """AD-16's Plan branch, or AD-23's Retro row when the head branch says `retro/`.

        FR-5 makes the User approve the first split and each new work unit. A change that stays inside
        one approved unit merges on the verdict at the head SHA: no Decision Record, no `approved_by`
        commit, and the gate's check run carries the review. Everything else keeps the Decision Record
        path and its one `approved_by` commit. A spec change inside a running Story is refused `CF401`
        naming Bronze until the Delivery Manager parks that Story.
        """
        pr, sha = request.pr, request.sha
        if pr is None or sha is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "pr: a merge names the PR and the SHA it approved")
        state = self._github.read_pr(pr)
        if state.head_branch.startswith(RETRO_BRANCH_PREFIX):
            return self._merge_retro(request, submitted, now, state)
        unit = request.work_unit
        if unit is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "work_unit: a Plan merge names the unit it changes")
        # AD-16's lookup: a PR that already merged answers done, so a replay never merges twice.
        if state.merged_at is not None:
            # A crash after the merge and before these writes loses both reports, so a replay rebuilds
            # them from the PR head. It adds keys only: another Plan PR's keys are not its to close.
            self._reconcile_merged_dependencies(sha, state.merged_at, now)
            self._reconcile_blueprint(now)
            self._refresh_plan_tree()
            return self._done(request, submitted, now, already_merged_outcome(pr), merge_key(pr, sha))
        self._check_plan_pr(state)
        self._check_pr(state, sha)
        self._git.fetch(self._gate, self._app_token.current())
        remedy = EPIC_REMEDY if self._staging_approves(unit) else PLAN_REMEDY
        base = self._merge_base(sha, remedy)
        changed = self._check_paths(pr, base, sha)
        base_plan, head_plan = self._entries_at(base), self._entries_at(sha)
        dependencies = changed_dependencies(base_plan[1], head_plan[1])
        stay = stay_refusal(base_plan, head_plan, unit)
        self._refuse_running(pr, changed, base_plan, head_plan)
        if stay is None:
            return self._merge_inside(
                request, submitted, now, state, unit, base, sha, dependencies, head_plan[1]
            )
        decision = self._approval(pr, sha, unit, stay)
        self._check_harmless(base, PLAN_REMEDY)
        refuse_open_finding(self._github, state.number)
        # Ready after every check that can refuse, still before the approval commit moves the head: a
        # ready failure leaves the branch at this SHA, so a retry still finds the Decision Record (P2).
        self._ensure_ready(state, "Plan")
        head, before, after = self._approve(state, unit, decision)
        if not done_diff_only(before, after, unit):
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"the approval commit changes more than the `approved_by:` line of {unit}",
            )
        self._merge_pr(
            pr,
            head,
            f"{unit} approved",
            f"Decision Record {decision.id}; every path is a Ticket Tree file",
        )
        self._after_plan_merge(head_plan[1], dependencies, head, now)
        return self._done(
            request,
            submitted,
            now,
            f"PR {pr} squash-merged to {STAGING_BRANCH} with {unit} approved by {decision.id}",
            merge_key(pr, sha),
        )

    def _merge_retro(
        self, request: ExecuteRequestRequest, submitted: Record, now: datetime, state: PullRequestState
    ) -> Record:
        """AD-23's Retro row: the verdict at the head, then the squash merge at that head.

        A Retro PR carries no Ticket Tree change, so it needs no Decision Record, no `approved_by` commit,
        no grade and no dependency report: the Review Lead's `approve` verdict at the head SHA is the whole
        approval. `_check_harmless` runs before the verdict, so a stale PR answers `CF402`, not `CF304`,
        and it is also the one-at-a-time rule: a Plan PR or another Retro PR merged since the branch point
        is not a `done` status line.
        """
        pr, sha = request.pr, request.sha
        if state.merged_at is not None:
            self._epic_restart(request.work_unit or retro_unit(state.head_branch, (), self._layout))
            return self._done(request, submitted, now, already_merged_outcome(pr), merge_key(pr, sha))
        self._check_retro_pr(state)
        self._check_pr(state, sha)
        refuse_open_finding(self._github, state.number)
        self._ensure_ready(state, "Retro")
        self._git.fetch(self._gate, self._app_token.current())
        base = self._merge_base(sha, RETRO_REMEDY)
        changed = self._check_retro_paths(pr, base, sha)
        unit = self._retro_unit(pr, request, state, changed)
        self._check_harmless(base, RETRO_REMEDY)
        approved_verdict(self._snapshots, state.number, sha, "this Retro PR merges")
        try:
            self._merge_pr(
                pr,
                sha,
                f"{unit} retrospective",
                f"Review Lead approved {sha[:GRADE_SHORT_SHA]}; every path is a Retro output",
            )
        except FactoryError as error:
            if error.error_code is not ErrorCode.GRADE_BLOCKS_MERGE:
                raise
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"PR {pr} did not merge: {error.message}; {RETRO_REMEDY.moved}",
            ) from error
        self._epic_restart(unit)
        return self._done(
            request,
            submitted,
            now,
            f"PR {pr} squash-merged to {STAGING_BRANCH} with the {unit} retrospective reviewed by the "
            "Review Lead",
            merge_key(pr, sha),
        )

    def _retro_unit(
        self,
        pr: int,
        request: ExecuteRequestRequest,
        state: PullRequestState,
        changed: Sequence[str],
    ) -> str:
        """AD-23: the work unit this Retro PR ends, from the request, its branch, or its document.

        The request schema lets a Retro merge name no unit when it names a story, so the runner derives
        it: a merge that ends a unit without naming it could not start the Epic restart the edge owes,
        and the sessions would carry their context into the next Epic. That PR is refused before the
        merge, so nothing lands that the edge cannot follow.
        """
        unit = request.work_unit or retro_unit(state.head_branch, changed, self._layout)
        if unit is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {pr} names no work unit: neither its branch `{state.head_branch}` nor its "
                "retrospective document names one; name `work_unit` in the request",
            )
        return unit

    def _merge_inside(
        self,
        request: ExecuteRequestRequest,
        submitted: Record,
        now: datetime,
        state: PullRequestState,
        unit: str,
        base: str,
        sha: str,
        dependencies: tuple[DependencyChange, ...],
        stories: list[Story],
    ) -> Record:
        """The in-Epic path: the verdict at the head, then the merge at that head."""
        approved_verdict(self._snapshots, state.number, sha, "this Plan PR merges")
        self._check_harmless(base, EPIC_REMEDY)
        refuse_open_finding(self._github, state.number)
        self._ensure_ready(state, "Plan")
        self._merge_pr(
            request.pr,
            sha,
            f"{unit} reviewed",
            f"Review Lead approved {sha[:GRADE_SHORT_SHA]}; every path is a Ticket Tree file",
        )
        self._after_plan_merge(stories, dependencies, sha, now)
        return self._done(
            request,
            submitted,
            now,
            f"PR {request.pr} squash-merged to {STAGING_BRANCH} with {unit} reviewed by the Review Lead",
            merge_key(request.pr, sha),
        )

    def _after_plan_merge(
        self,
        stories: list[Story],
        changes: tuple[DependencyChange, ...],
        ref: str,
        now: datetime,
    ) -> None:
        """Record what this merge changed, then read the drift the merged tree now holds."""
        self._write_dependency_report(stories, changes, now, remove=True)
        self._reconcile_blueprint(now)
        self._refresh_plan_tree()

    def _refresh_plan_tree(self) -> None:
        """Reset `gate/merge` to the merged `staging` head, so the next claim reads this plan.

        The merge already landed, so an error here is logged and never raised: the write is maintenance, and
        the next sync repeats it. Every call site is idempotent.
        """
        try:
            self._bus.execute(SyncStagingCommand())
        except Exception as error:  # noqa: BLE001 -- the merge is a fact
            logger.warning("the plan tree was not refreshed after the merge: %s", error)

    def _write_dependency_report(
        self,
        stories: list[Story],
        changes: tuple[DependencyChange, ...],
        now: datetime,
        *,
        remove: bool,
    ) -> None:
        """Write the dependency report; a failed health write logs and leaves the merge done.

        The merge already landed, so a refusal here would strand the PR behind a stored refusal that
        every retry replays. The unreadable key is a sibling of the dependency prefix, so the digest
        never reports it as a dependency change.
        """
        head = {story.id for story in stories}
        try:
            self._reconcile_dependencies(stories, changes, now, remove=remove)
            for change in changes:
                self._health.remove(_unreadable_key(change.story_id))
            for problem in self._health.problems():
                story_id = _unreadable_story(problem.key)
                if story_id is not None and story_id not in head:
                    self._health.remove(problem.key)
        except (FactoryError, OSError) as error:
            logger.warning("the dependency report did not write: %r", error)
            for change in changes:
                try:
                    self._health.add(
                        _unreadable_key(change.story_id),
                        f"the dependency report for Story {change.story_id} did not write: {error}",
                        now,
                    )
                except (FactoryError, OSError) as second:
                    logger.warning("the dependency report's fault did not write: %r", second)

    def _reconcile_blueprint(self, now: datetime) -> None:
        """Fetch `origin/staging`, read the drift there, and write it; a failed read writes nothing.

        Always the tip, never a PR SHA: a stale replay must not replace the live drift with its own.
        """
        try:
            self._git.fetch(self._gate, self._app_token.current())
            drift = read_drift(
                self._git,
                self._plan,
                self._health,
                self._gate,
                REMOTE_STAGING_BRANCH,
                now,
                self._layout.plan_index,
            )
            if drift is not None:
                reconcile_drift(self._health, drift, now)
        except (FactoryError, OSError) as error:
            logger.warning("the Blueprint drift at %s did not write: %r", REMOTE_STAGING_BRANCH, error)

    def _consumed_dependencies(self, merged_at: str) -> set[str]:
        """The Stories a `health.digest` newer than the merge already reported as changed."""
        consumed: set[str] = set()
        merged = _instant(merged_at)
        for record in self._records.records(HEALTH_LOG):
            if record.kind != HEALTH_DIGEST or not _newer(record.time, merged):
                continue
            for problem in record.fields.get("problems", ()):
                if problem.get("check") == DEPENDENCY_CHANGED:
                    consumed.add(problem.get("subject"))
        return consumed

    def _reconcile_merged_dependencies(self, sha: str, merged_at: str, now: datetime) -> None:
        """Rebuild a lost dependency write from a PR that already merged, and write nothing on a bad read."""
        try:
            self._git.fetch(self._gate, self._app_token.current())
            base = self._git.merge_base(self._gate, REMOTE_STAGING_BRANCH, sha)
            if base is None:
                return
            stories = self._entries_at(sha)[1]
            changes = changed_dependencies(self._entries_at(base)[1], stories)
            consumed = self._consumed_dependencies(merged_at)
            changes = tuple(change for change in changes if change.story_id not in consumed)
            self._write_dependency_report(stories, changes, now, remove=False)
        except (FactoryError, OSError) as error:
            logger.warning("PR head %s: the dependency report did not read: %r", sha[:GRADE_SHORT_SHA], error)

    def _reconcile_dependencies(
        self,
        stories: list[Story],
        changes: tuple[DependencyChange, ...],
        now: datetime,
        *,
        remove: bool = True,
    ) -> None:
        """Open one `plan:depends-on:<id>:<digest>` problem per changed Story.

        A dependency change is an event: the digest consumes the key that reports it, so a Story holds
        one key at most and a second change replaces it. The normal path re-keys a changed Story and
        drops one whose Story left the plan. A replay passes `remove=False`: it only adds or refreshes
        the keys this PR records, and closes nothing another PR may own.
        """
        head = {story.id: story for story in stories}
        reported = tuple(change for change in changes if not change.is_new)
        wanted = {
            f"{DEPENDENCY_KEY}{change.story_id}:{_depends_digest(change.before)}": change
            for change in reported
        }
        changed_ids = _changed_ids(reported)
        for key, change in wanted.items():
            after = ", ".join(sorted(change.after)) or "none"
            detail = (
                f"Story {change.story_id} depends_on changed from "
                f"{', '.join(sorted(change.before))} to {after}"
                if change.before
                else f"Story {change.story_id} depends_on gained {after}"
            )
            self._health.add(key, detail, now)
        if remove:
            for problem in self._health.problems():
                if not problem.key.startswith(DEPENDENCY_KEY) or problem.key in wanted:
                    continue
                story_id = _dependency_story(problem.key)
                if story_id in changed_ids or story_id not in head:
                    self._health.remove(problem.key)

    def _refuse_running(self, pr: int, changed: tuple[str, ...], base: Entries, head: Entries) -> None:
        """`CF401` when the PR moves a running Story's spec or drops the Story from the plan.

        Both Plan paths pass here, because AC 3 has no unit condition: a new unit must not carry a
        running Story's spec either. A parked or merged Story holds nothing and may change.
        """
        runs = [Run.from_records(records) for records in self._run_states()]
        touched = running_specs(changed, runs, self._layout)
        if touched:
            story_id, path = touched[0]
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"PR {pr} changes `{path}`, the spec of Story {story_id}, which is running; the Plan PR "
                "is Bronze until the Delivery Manager parks that Story, then ask again",
            )
        removed = removed_running(base[1], head[1], runs)
        if removed:
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"PR {pr} removes Story {removed[0]} from the plan while it is running; the Plan PR is "
                "Bronze until the Delivery Manager parks that Story, then ask again",
            )

    def _staging_approves(self, unit: str) -> bool:
        """Whether `staging`'s plan holds this unit with `approved_by:`; only a hint for the remedy text."""
        units = {entry.id: entry for entry in self._entries_at(REMOTE_STAGING_BRANCH)[0]}
        found = units.get(unit)
        return found is not None and found.approved_by is not None

    def _entries_at(self, ref: str) -> Entries:
        """The plan units and Stories one commit holds; a commit with no plan file holds neither."""
        return self._plan.entries(self._git.file_at(self._gate, ref, self._layout.plan_index) or "")

    def _merge_story(self, request: ExecuteRequestRequest, submitted: Record, now: datetime) -> Record:
        """AD-16's Story branch: the PR's shape, the grade at X, the head, then `merging` and the commit.

        The run moves to `merging` before the stale-base check, so a refusal that changes nothing leaves the
        Delivery Manager the canon's `merging → claimed`, which spends no Review Cycle
        (`designs/README.md:178`).
        """
        story_id, pr, sha = request.story_id, request.pr, request.sha
        if story_id is None or pr is None or sha is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "story_id, pr, sha: a Story merge names the Story, the PR and the graded SHA",
            )
        state = self._github.read_pr(pr)
        run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story_id)))
        # The branch proves the PR is this Story's before the merged short-circuit, so another Story's
        # merged PR answers `CF101` and writes no retrospective item.
        setup_merged = self._story_branch(state, story_id)
        # AD-16's lookup: a PR that already merged answers done, and the last two steps a crash took with it
        # are written first, so the run never sits at `merging` with its worktree still on disk.
        if state.merged_at is not None:
            return self._answer_merged(request, submitted, now, run, story_id, pr, sha, setup_merged)
        self._story_pr(state, story_id)
        started = run.state is RunState.MERGING and run.sha == sha
        grade = self._merge_grade(story_id, pr, sha, started)
        if state.head_sha != sha and not self._own_done_commit(state, story_id, sha):
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"PR {pr} is at {state.head_sha[:GRADE_SHORT_SHA]}, not at the graded "
                f"{sha[:GRADE_SHORT_SHA]}; grade the head and ask again",
            )
        if not started:
            refuse_open_finding(self._github, pr)
        merging = self._merging(run, story_id, pr, sha, now)
        try:
            # A User's draft is a hold: refuse it before the `done` commit pushes a head, or the hold
            # moves the PR and the run is stranded at `merging` (Q2).
            self._ensure_ready(state, "Story")
        except FactoryError:
            self._hand_back(merging, story_id, pr, sha, now)
            raise
        self._moved_base(sha, STORY_REMEDY)
        head = self._done_commit(state, story_id, sha)
        self._merge_story_pr(pr, head, grade, state, story_id, merging, sha, now)
        if self._merged(merging, story_id, pr, sha, now):
            self._board_merged(story_id)
            self._close_silver_escalations(
                pr, f"PR {pr} merged at {sha[:GRADE_SHORT_SHA]}", sha[:GRADE_SHORT_SHA], now
            )
            self._retro(story_id, "merged")
        self._summarize(story_id)
        self._remove_story_worktree(story_id, merging)
        # The next claim reads this Story's `done` in `gate/merge`; without a board no timer moves that tree
        # after a Story merge.
        self._refresh_plan_tree()
        return self._done(
            request,
            submitted,
            now,
            f"PR {pr} squash-merged to {STAGING_BRANCH} at {sha[:GRADE_SHORT_SHA]}",
            merge_key(pr, sha),
        )

    def _answer_merged(
        self,
        request: ExecuteRequestRequest,
        submitted: Record,
        now: datetime,
        run: Run,
        story_id: str,
        pr: int,
        sha: str,
        setup_merged: bool = False,
    ) -> Record:
        """A merged PR answers done, after the `merged` record and the worktree removal a crash may have lost.

        The retrospective command is sent whenever the answer is `merged`: a run already at `MERGED` wrote
        its record on the first call, and the item key makes this call write no second notice.

        A Setup PR is the User's merge on `main`; the canon has its six `… → merged` rows and no `merging`
        one (AD-7, R14). It writes the single move, keeps the setup worktree the next dispatch or
        `lab-destroy` owns, and boards the Story once when the move is new.
        """
        if setup_merged:
            if run.state is not None and self._merged(run, story_id, pr, sha, now):
                self._board_merged(story_id)
            self._retro(story_id, "merged")
            self._summarize(story_id)
            return self._done(request, submitted, now, already_merged_outcome(pr), merge_key(pr, sha))
        if run.state is RunState.MERGING:
            merging = run
        elif run.state is RunState.MERGED:
            merging = None
        else:
            merging = self._merging(run, story_id, pr, sha, now)
        if merging is not None and self._merged(merging, story_id, pr, sha, now):
            self._board_merged(story_id)
        self._retro(story_id, "merged")
        self._summarize(story_id)
        self._remove_story_worktree(story_id, run)
        # A PR that the User merged by hand carries no `done`; the sync writes it for a `merged` run.
        self._refresh_plan_tree()
        return self._done(request, submitted, now, already_merged_outcome(pr), merge_key(pr, sha))

    def _own_done_commit(self, state: PullRequestState, story_id: str, sha: str) -> bool:
        """True when the PR head is the one status-only commit this merge already made on X.

        A cut after the push leaves exactly that: a head whose parent is X and whose diff is the two status
        lines. Any other head past X is a move, and answers `CF402` in the caller.
        """
        try:
            self._git.fetch(self._gate, self._app_token.current())
            head = state.head_sha
            if self._git.ref_sha(self._gate, f"{head}~1") != sha:
                return False
            specs = spec_paths(self._git.ls_tree(self._gate, head), story_id, self._layout)
            if len(specs) != 1:
                return False
            return done_commit.status_lines_only(
                self._git.diff(self._gate, sha, head), specs[0], self._layout.sprint_status
            )
        except (FactoryError, OSError) as error:
            logger.warning("PR %s: the head was not read: %r", state.number, error)
            return False

    def _story_pr(self, state: PullRequestState, story_id: str) -> None:
        """The PR's own shape: open and into `staging` (`CF101`); the branch is already proved."""
        if state.state != "OPEN" or state.base_branch != STAGING_BRANCH:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is {state.state.lower()} from {state.head_branch} into "
                f"{state.base_branch}; a Story PR is open, from `story/{story_id}-…`, into "
                f"`{STAGING_BRANCH}`",
            )

    def _story_branch(self, state: PullRequestState, story_id: str) -> bool:
        """True when a merged PR comes from this Story's recorded `setup/` branch; a Story branch is False.

        A merged PR skips the rest of the shape check, so this runs first: a PR merged for another Story
        must not ring that Story's retrospective. An open Setup PR still answers `CF101`, because only the
        User merges to `main` (AD-24); a `setup/` branch the `worktrees.json` record does not give this
        Story is refused too.
        """
        recorded = setup_branches(load_worktrees(self._snapshots)[0]).get(story_id)
        if recorded is not None and state.head_branch == recorded:
            if state.merged_at is not None:
                return True
            if state.state == "OPEN":
                raise FactoryError(
                    ErrorCode.INPUT_INVALID,
                    f"PR {state.number} comes from {recorded}, an open setup branch; the runner never "
                    "merges a setup PR, because only the User merges to `main`",
                )
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is {state.state.lower()} from {recorded}, a setup branch, and it did "
                "not merge; a Setup PR merges only on `main`, by the User",
            )
        if not branch_is_ours(story_id, state.head_branch):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} comes from {state.head_branch}, not from `story/{story_id}-…`; a "
                "Story PR merges the Story it names",
            )
        return False

    def _merge_grade(self, story_id: str, pr: int, sha: str, started: bool) -> Record:
        """`CF403` when this SHA has no grade, `CF401` when the grade it has does not allow a merge.

        `gold_approver` and `silver_approver` say whether the grade waits for the User. A grade that does
        merges only with the User's `silver-pr` Decision Record at that PR and SHA (AD-16 step 1). A "no"
        of the User at that SHA counts whatever the keys say. A merge that `started` passed this check, so a
        key changed since then does not strand it.
        """
        grade = self._existing_grade(story_id, pr, sha)
        if grade is None:
            raise FactoryError(
                ErrorCode.SHA_NOT_GRADED,
                f"PR {pr} has no grade at {sha[:GRADE_SHORT_SHA]}; request `grade` at that SHA first",
            )
        name = grade.fields.get("grade")
        if name not in (GOLD, SILVER):
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"PR {pr} is {name} at {sha[:GRADE_SHORT_SHA]}; only a Gold or a Silver grade merges",
            )
        if started:
            return grade
        decisions = self._records.records(DECISIONS_LOG)
        if refuses_silver(decisions, pr, sha):
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"The User did not approve PR {pr} at {sha[:GRADE_SHORT_SHA]}; act on the answer of the User first",
            )
        if approves_silver(decisions, pr, sha) is not None:
            return grade
        if not user_approves(name, self._config.load().factory):
            return grade
        raise FactoryError(
            ErrorCode.GRADE_BLOCKS_MERGE,
            f"PR {pr} is {name} at {sha[:GRADE_SHORT_SHA]} and `{name}_approver` is `user`; the merge needs the "
            f"User's `{SILVER_SUBJECT}` Decision Record for PR {pr} at that SHA. Request `grade` at that SHA "
            "when the PR holds no question to the User",
        )

    def _merging(self, run: Run, story_id: str, pr: int, sha: str, now: datetime) -> Run:
        """`grading → merging`, or the `merging` a crash left; any other state is `CF302`."""
        if run.state is RunState.MERGING:
            self._ensure_reading(
                story_id, RunState.MERGING, MERGE_STATE.format(pr=pr, sha=sha[:GRADE_SHORT_SHA])
            )
            return run
        try:
            moved = run.move(RunState.MERGING, RUNNER)
        except RunMoveRefused as refused:
            raise FactoryError(MOVE_CODES[refused.code]) from None
        self._records.append(
            record_source(RUN_STATE, story_id=story_id),
            Record.create(
                RUNNER,
                STATE_CHANGED,
                MERGE_STATE.format(pr=pr, sha=sha[:GRADE_SHORT_SHA]),
                _state_fields(story_id, run, moved, sha, pr),
                now,
            ),
        )
        self._cost(story_id, RunState.MERGING, MERGE_STATE.format(pr=pr, sha=sha[:GRADE_SHORT_SHA]))
        return moved

    def _merged(self, run: Run, story_id: str, pr: int, sha: str, now: datetime) -> bool:
        """`merging → merged`: after the squash merge, so the log never claims a merge that failed.

        True when this call appended the record, which is the key the board write and a replay share.
        """
        if run.state is RunState.MERGED:
            self._ensure_reading(
                story_id, RunState.MERGED, MERGED_STATE.format(pr=pr, sha=sha[:GRADE_SHORT_SHA])
            )
            return False
        try:
            moved = run.move(RunState.MERGED, RUNNER)
        except RunMoveRefused as refused:
            raise FactoryError(MOVE_CODES[refused.code]) from None
        self._records.append(
            record_source(RUN_STATE, story_id=story_id),
            Record.create(
                RUNNER,
                STATE_CHANGED,
                MERGED_STATE.format(pr=pr, sha=sha[:GRADE_SHORT_SHA]),
                _state_fields(story_id, run, moved, sha, pr),
                now,
            ),
        )
        self._cost(story_id, RunState.MERGED, MERGED_STATE.format(pr=pr, sha=sha[:GRADE_SHORT_SHA]))
        return True

    def _epic_restart(self, work_unit: str | None) -> None:
        """Start the Epic restart once the ending unit's Retro PR merged (FR-35).

        The merge is a fact, so a refusal here is logged and never raised: a replay of the merged request
        sends the command again, and the restart's own key keeps the repeated ask from writing twice. The
        guard's own refusals are not lost either: `EpicRestartUseCase` keeps the ask and the `loop` entry
        retries it. A request that names no unit still merges the Retro PR; the restart then waits for a
        replay that names the unit its guard reads.
        """
        if work_unit is None:
            logger.warning("the Retro PR merged with no work_unit; the Epic restart was not sent")
            return
        try:
            self._bus.execute(EpicRestartCommand(work_unit))
        except Exception as error:  # noqa: BLE001 -- the merge is a fact
            logger.warning("the Epic restart after the %s retrospective was refused: %s", work_unit, error)

    def _retro(self, story_id: str, ending: str) -> None:
        """Ring the DM when this Story ends its work unit, so the retrospective runs (FR-31).

        The notice is the delivery module's to write, and it decides whether the Story ends its unit. The
        merge already landed, so a refusal here is logged and never raised.
        """
        try:
            self._bus.execute(AnnounceRetroCommand(story_id, ending))
        except RETRO_EDGE_FAILURES as error:
            logger.warning("%s: the retrospective notice after the merge was refused: %s", story_id, error)

    def _cost(self, story_id: str, state: RunState, request_id: str) -> None:
        """AD-13: take the Story's cost reading after a runner-written move, keyed by that move.

        The move is already a fact, so a failed write is logged and never raised; a replay of the move
        finds the reading it wrote and writes no second one.
        """
        try:
            self._bus.execute(RecordRunCostCommand(story_id, str(state), request_id))
        except COST_EDGE_FAILURES as error:
            logger.warning("%s: the cost reading after the %s move was not taken: %s", story_id, state, error)

    def _ensure_reading(self, story_id: str, state: RunState, request_id: str) -> None:
        """Take a reading a crash lost: a replay finds no record for that move, so it writes one.

        The record store answers whether the move already wrote its reading; a store that cannot answer
        is a write the metering module retries or refuses, and its own health problem names it.
        """
        path = record_source(COST, story_id=story_id) or ""
        try:
            if self._records.find_by_request_id(path, f"runner:cost:{request_id}") is not None:
                return
        except (FactoryError, OSError) as error:
            logger.warning("%s: the cost log did not answer for %s: %s", story_id, request_id, error)
        self._cost(story_id, state, request_id)

    def _summarize(self, story_id: str) -> None:
        """AD-13, FR-23: write the merged Story's cost summary; a failure never fails the merge."""
        try:
            self._bus.execute(SummarizeStoryCostCommand(story_id))
        except COST_EDGE_FAILURES as error:
            logger.warning("%s: the cost summary after the merge was not written: %s", story_id, error)

    def _close_silver_escalations(self, pr: int, outcome: str, token: str, now: datetime) -> None:
        """Close the runner's watched Silver record of the PR, and every Silver issue it has (AC 2).

        The runner opened these questions, so the runner closes them: `close_escalation_usecase` refuses
        an Agent that is not the opener. A question on the PR closes its record only. An earlier record
        already closed as superseded keeps its own record, but its issue closes too, so the legacy #84/#89
        shape leaves no open issue. A close that fails leaves the record open, and the watch closes it on
        the next loop, so a crash between the merge and this write heals.
        """
        closed_issues: set[int] = set()
        for escalation in silver_escalations(self._records.records(ESCALATION_LOG), pr):
            if escalation.issue not in closed_issues:
                if not self._close_silver_issue(escalation):
                    continue
                closed_issues.add(escalation.issue)
            if not escalation.is_watched:
                continue
            self._records.append(
                ESCALATION_LOG,
                closed_record(
                    escalation,
                    RUNNER,
                    outcome,
                    f"runner:silver-closed:{escalation.id}:{token}",
                    now,
                ),
            )

    def _close_silver_issue(self, escalation: Escalation) -> bool:
        """True when no open issue holds the question: it closed now, or the question is on the PR.

        `gh issue close` with a PR number would close the User's PR.
        """
        if escalation.on_pr:
            return True
        try:
            self._github.close_issue(escalation.issue)
        except FactoryError as error:
            logger.warning(
                "issue %d of PR %s did not close: %s", escalation.issue, escalation.pr, error.message
            )
            return False
        return True

    def _board_merged(self, story_id: str) -> None:
        """AC 1's board move: the Story's column becomes `Merged` once, and never fails the merge."""
        try:
            settings = self._config.load().factory
            if settings.board_project_number == 0:
                return
            board = _cached_board(
                self._snapshots.read(BOARD),
                story_id,
                board_owner_of(settings.board_owner, settings.user_github_login),
                settings.board_project_number,
            )
            if board is None or board.item_id is None:
                logger.warning("Story %s: the board cache holds no item; the merge continues", story_id)
                return
            option = board.options.get(MERGED_COLUMN)
            if option is None:
                logger.warning(
                    "Story %s: the board holds no %r column; the merge continues", story_id, MERGED_COLUMN
                )
                return
            self._github.board_set_single_select(
                board.item_id, board.project_id, board.status_field_id, option
            )
        except (FactoryError, OSError) as error:
            logger.warning("Story %s: the board status was not written: %r", story_id, error)

    def _done_commit(self, state: PullRequestState, story_id: str, sha: str) -> str:
        """AD-16 step 2: one commit on top of the graded SHA that moves the status lines to `done`.

        It works at the PR's head, not at X, and reads the files before it writes: when every line already
        says `done`, a crash's second pass answers that head and commits nothing. `done_diff_only` runs
        before the push (`CF404`), so a third change never reaches GitHub.
        """
        self._open_worktree(state.head_sha)
        found = self._git.ls_tree(self._approve_worktree, HEAD)
        specs = spec_paths(found, story_id, self._layout)
        if len(specs) != 1:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} holds {len(specs)} specs for Story {story_id}; a Story PR carries "
                "exactly one",
            )
        spec = specs[0]
        path = self._approve_worktree / spec
        spec_text = path.read_text(encoding="utf-8")
        if spec_status(spec_text) is None:
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"the spec of Story {story_id} has no `status:` line to move to `done`",
            )
        after = done_commit.spec_status_done(spec_text)
        edited = self._sprint_edit(found, story_id, sha)
        if after is None and edited is None:
            return state.head_sha
        if after is not None:
            path.write_text(after, encoding="utf-8")
        keys: tuple[str, ...] = ()
        if edited is not None:
            text, keys, _ = edited
            (self._approve_worktree / self._layout.sprint_status).write_text(text, encoding="utf-8")
        head = self._git.commit_all(
            self._approve_worktree,
            done_commit.MESSAGE.format(story_id=story_id),
            self._app_token.identity(),
            done_commit.TRAILER,
        )
        changed = self._git.changed_paths(self._approve_worktree, sha, head)
        if set(changed) - ({spec} | ({self._layout.sprint_status} if edited else set())):
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"the `done` commit of Story {story_id} changes more than its status lines",
            )
        moved = self._git.diff(self._approve_worktree, sha, head, (spec,))
        if after is not None and not done_commit.done_diff_only(
            moved, spec, keys, self._layout.sprint_status
        ):
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"the `done` commit of Story {story_id} changes more than its status lines",
            )
        if edited is not None and not done_commit.done_diff_only(
            self._git.diff(self._approve_worktree, edited[2], head, (self._layout.sprint_status,)),
            spec,
            keys,
            self._layout.sprint_status,
        ):
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"the `done` commit of Story {story_id} changes more than its status lines",
            )
        self._git.push(self._approve_worktree, state.head_branch, self._app_token.current())
        return head

    def _sprint_edit(
        self, found: tuple[str, ...], story_id: str, sha: str
    ) -> tuple[str, tuple[str, ...], str] | None:
        """The project flow's sprint edit, read as the file will stand after this merge.

        The base is `staging`'s copy, so a Story of the same Epic merged a moment ago already shows its
        `done` line and the Epic flips with this one. The third element is the commit to diff that block
        against: `staging` when it holds the file, the graded SHA when the PR carries the first copy. None
        when the PR holds no such file; `CF404` when it holds one with no line for this Story.
        """
        if self._layout.sprint_status not in found:
            return None
        staged = self._git.file_at(self._approve_worktree, REMOTE_STAGING_BRANCH, self._layout.sprint_status)
        path = self._approve_worktree / self._layout.sprint_status
        if staged is None:
            text, base = path.read_text(encoding="utf-8"), sha
        else:
            text, base = staged, REMOTE_STAGING_BRANCH
        if not done_commit.sprint_has_story(text, story_id):
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"`{self._layout.sprint_status}` holds no line for Story {story_id}; the `done` commit "
                "cannot move it",
            )
        edited = done_commit.sprint_status_done(text, story_id)
        return None if edited is None else (*edited, base)

    def _merge_story_pr(
        self,
        pr: int,
        head: str,
        grade: Record,
        state: PullRequestState,
        story_id: str,
        run: Run,
        sha: str,
        now: datetime,
    ) -> None:
        """AD-16 steps 4 and 5: the gate's check on the new head, then the squash merge at that head."""
        # The base is read again right here: a retarget to `main` between the first read and this call
        # must never reach `gh pr merge`, which merges into whatever base the PR names.
        current = self._github.read_pr(pr)
        self._story_pr(current, story_id)
        self._github.post_check_run(
            CHECK_RUN,
            head,
            f"merge:{pr}:{head}",
            str(grade.fields.get("grade", "")),
            f"Story {story_id} graded {grade.fields.get('grade')} at {sha[:GRADE_SHORT_SHA]}; the commit "
            "moves status lines only",
        )
        try:
            self._github.merge_pr(pr, head, f"{story_id}: {state.title} (#{pr})")
        except FactoryError as error:
            self._merge_story_refused(pr, head, error, run, story_id, sha, now)

    def _merge_story_refused(
        self, pr: int, head: str, error: FactoryError, run: Run, story_id: str, sha: str, now: datetime
    ) -> None:
        """A refusal re-reads the PR: merged is done, a moved head is `CF402`, else `CF401` and the Lab has it."""
        state = self._github.read_pr(pr)
        if state.merged_at is not None:
            return
        if state.head_sha != head:
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"PR {pr} moved to {state.head_sha[:GRADE_SHORT_SHA]} after the `done` commit; the Lab "
                "rebases and the PR is graded again",
            ) from error
        self._hand_back(run, story_id, pr, sha, now)
        raise FactoryError(
            ErrorCode.GRADE_BLOCKS_MERGE,
            f"GitHub did not merge PR {pr}: {error.message}; Story {story_id} is back with the Lab, which "
            "re-dispatches it on the next loop",
        ) from error

    def _hand_back(self, run: Run, story_id: str, pr: int, sha: str, now: datetime) -> None:
        """`merging → claimed` after a refusal that is not stale: the Lab takes the Story back, no cycle.

        The canon gives that move to the Delivery Manager, whose request this is; the runner writes it so
        a refused merge never strands the Story at `merging`, where no allowed move can grade it again.
        """
        try:
            moved = run.move(RunState.CLAIMED, Role.DELIVERY_MANAGER.value)
        except RunMoveRefused as refused:
            raise FactoryError(MOVE_CODES[refused.code]) from None
        self._records.append(
            record_source(RUN_STATE, story_id=story_id),
            Record.create(
                RUNNER,
                STATE_CHANGED,
                MERGE_CLAIM.format(pr=pr, sha=sha[:GRADE_SHORT_SHA]),
                _state_fields(story_id, run, moved, sha, pr),
                now,
            ),
        )
        self._cost(story_id, RunState.CLAIMED, MERGE_CLAIM.format(pr=pr, sha=sha[:GRADE_SHORT_SHA]))

    def _remove_story_worktree(self, story_id: str, run: Run) -> None:
        """AD-8: drop the Story worktree when no work is in it and no live session holds it.

        A dirty tree, an ignored file, or a live Dev Agent session keeps it: the removal is the one write
        here that can destroy work, so every doubt answers "keep", and no failure fails the merge.
        """
        if run.lab_id is None:
            return
        worktree = story_worktree(self._home.work, run.lab_id, story_id)
        try:
            if not worktree.exists():
                return
            if self._git.status(worktree) or self._git.worktree_ignored(worktree):
                logger.info(
                    "%s: the worktree holds uncommitted or ignored work; the merge keeps it", worktree
                )
                return
            if self._dev_session_lives(story_id, run.lab_id):
                logger.info("%s: a live Dev Agent session holds the worktree; the merge keeps it", worktree)
                return
            self._git.worktree_remove(worktree)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the worktree was not removed: %r", worktree, error)

    def _dev_session_lives(self, story_id: str, lab_id: str) -> bool:
        """True when the Lab's Dev Agent is still live; a registry that does not read counts as live."""
        try:
            sessions = self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read; the worktree stays: %r", error)
            return True
        return (
            live_dev_session(sessions, story_id, f"{lab_id}-{DEV_AGENT}", self._locks, self._process)
            is not None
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
            "dev_pronouns": create.pronouns["dev"],
            "validator_name": names["validator"],
            "validator_pronouns": create.pronouns["validator"],
            "port_base": port_base(lab_id),
        }
        record = Record.create(RUNNER, LAB_CREATED, f"runner:lab-create:{lab_id}", fields, now)
        self._records.append(LABS_LOG, record)
        self._add_lab_contacts(lab_id, now)
        try:
            self._launch_validator(lab_id, names["validator"], worktree)
        except FactoryError, OSError:
            # A Lab with no App Validator is closed again, so the DM can open a fresh slot.
            self._close_lab(lab_id, unit, now, REFUSED_LAUNCH_SUFFIX)
            raise
        return self._done(request, submitted, now, f"Lab {lab_id} opened for {unit}", f"lab-create:{lab_id}")

    def _add_lab_contacts(self, lab_id: str, now: datetime) -> None:
        """AD-3: top the Lab's two members and the Delivery Manager up; a list already there stays whole.

        A `lab-create` adds only the entries that are missing, so the DM's own list keeps every contact it
        chose. A snapshot that cannot be written logs; the Lab exists and the DM can repair the lists with
        `celestia contacts set`.
        """
        try:
            current = self._snapshots.read(CONTACTS)
            document = dict(current) if isinstance(current, dict) else {}
            may_message = document.get("may_message")
            existing = dict(may_message) if isinstance(may_message, dict) else {}
            changed = False
            for agent, contacts in lab_lists(lab_id).items():
                members = existing.get(agent)
                current_list = list(members) if isinstance(members, list) else []
                missing = [contact for contact in contacts if contact not in current_list]
                if agent not in existing or missing:
                    existing[agent] = current_list + missing
                    changed = True
            if not changed:
                return
            document.update(
                {
                    "updated_at": now.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
                    "updated_by": RUNNER,
                    "may_message": dict(sorted(existing.items())),
                }
            )
            self._snapshots.replace(CONTACTS, document)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not write after %s: %s", CONTACTS, lab_id, error)

    def _check_same_lab(self, opened: Record, create: LabCreate) -> None:
        """A retry names the same unit, three names and two pronoun values as the record (`CF101`)."""
        recorded = (
            opened.fields.get("work_unit"),
            opened.fields.get("lab_name"),
            opened.fields.get("dev_name"),
            opened.fields.get("validator_name"),
            opened.fields.get("dev_pronouns") or THEY_THEM,
            opened.fields.get("validator_pronouns") or THEY_THEM,
        )
        asked = (
            create.work_unit,
            create.names["lab"],
            create.names["dev"],
            create.names["validator"],
            create.pronouns["dev"],
            create.pronouns["validator"],
        )
        if recorded != asked:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"lab_id: Lab {create.lab_id} is recorded for {recorded[0]} as "
                f"{recorded[1]}/{recorded[2]} ({recorded[4]})/{recorded[3]} ({recorded[5]}), and this "
                f"retry names {asked[0]} as {asked[1]}/{asked[2]} ({asked[4]})/{asked[3]} ({asked[5]})",
            )

    def _reserved_names(self, config, records: list[Record], lab_id: str) -> list[str]:
        """Names a Lab may not take: the Term Set's names, the fixed Agent ids and every slot's ids."""
        names = [*config.term_set.display_names.values(), *(role.value for role in Role)]
        slots = [lab_id]
        slots += [
            lab
            for record in records
            if record.kind == LAB_CREATED and isinstance(lab := record.fields.get("lab_id"), str)
        ]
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

        A product with no board answers done `no board is set` before any cache read, and clears the
        `board:sync` problem, as the sync use case does. The column is checked before the Story, so a name
        the board lacks answers `CF101` naming the columns it has. A cache for another board, a cache the
        sync has not caught up with, and a cache with no item for the Story each answer `CF411` and open
        the `board:sync` problem, so `celestia status` says why nothing moved.
        """
        column = request.board_status
        if column is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "board_status: a board status names the column to set"
            )
        settings = self._config.load().factory
        if settings.board_project_number == 0:
            self._health.remove(BOARD_PROBLEM)
            return self._done(
                request, submitted, now, "no board is set", f"board-status:{request.story_id}:off"
            )
        board = _cached_board(
            self._snapshots.read(BOARD),
            request.story_id,
            board_owner_of(settings.board_owner, settings.user_github_login),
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
        names, pronouns = self._lab_names(request)
        return LabCreate(request.lab_id, request.work_unit, names, pronouns)

    def _lab_id(self, request: ExecuteRequestRequest) -> str:
        if request.lab_id is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "lab_id: a lab-destroy names the Lab it closes")
        return request.lab_id

    def _lab_names(self, request: ExecuteRequestRequest) -> tuple[dict[str, str], dict[str, str]]:
        names = request.names
        if not isinstance(names, dict):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "names: a lab-create carries an object with lab, dev and validator",
            )
        chosen: dict[str, str] = {}
        pronouns: dict[str, str] = {}
        blank = []
        for key in LAB_NAME_KEYS:
            value = names.get(key)
            name = name_of(value)
            if not name or not lab_name_key(name):
                blank.append(key)
                continue
            if key in ("dev", "validator") and ("(" in name or ")" in name):
                raise FactoryError(
                    ErrorCode.INPUT_INVALID,
                    f"names.{key}: a member name may not hold parentheses; the prose form reads "
                    "`Name (pronouns)`",
                )
            if (
                isinstance(value, Mapping)
                and "pronouns" in value
                and not pronouns_are_valid(value["pronouns"])
            ):
                raise FactoryError(
                    ErrorCode.INPUT_INVALID,
                    f"names.{key}.pronouns: {value['pronouns']!r} must be a string of 1 to 40 characters",
                )
            chosen[key] = name.strip()
            pronouns[key] = pronouns_of(value)
        if blank:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"names: a lab-create names {', '.join(blank)}; the DM generates them",
            )
        if len({lab_name_key(name) for name in chosen.values()}) < len(LAB_NAME_KEYS):
            raise FactoryError(
                ErrorCode.LAB_NAME_USED, "names: the three generated names must differ; generate new names"
            )
        return chosen, pronouns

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

    def _check_plan_pr(self, state: PullRequestState) -> None:
        """Step 1's shape: the PR is open, targets `staging`, and comes from a `plan/*` branch."""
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

    def _check_retro_pr(self, state: PullRequestState) -> None:
        """AD-23's Retro row: the PR is open and targets `staging`.

        The `retro/*` head is the route `_merge_plan` already took, so testing it again would be dead code.
        """
        if state.state != "OPEN" or state.base_branch != STAGING_BRANCH:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is {state.state.lower()} from {state.head_branch} into "
                f"{state.base_branch}; a Retro PR is open, from `retro/<slug>`, into `{STAGING_BRANCH}`",
            )

    def _check_pr(self, state: PullRequestState, sha: str) -> None:
        """Step 1's last clause: the PR stands at the SHA the request names, before any git or plan read."""
        if state.head_sha != sha:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is at {state.head_sha[:7]}, not at the approved {sha[:7]}; ask again "
                "at the head SHA",
            )

    def _approval(self, pr: int, sha: str, work_unit: str, reason: str | None = None) -> Record:
        """Step 2: the Decision Record the User made at this PR and head SHA, for this unit."""
        record = approves_plan(self._records.records(DECISIONS_LOG), pr, sha, work_unit)
        if record is not None:
            return record
        subjects = " or ".join(f"`{subject}`" for subject in PLAN_SUBJECTS)
        why = f" because {reason}" if reason is not None else ""
        raise FactoryError(
            ErrorCode.GRADE_BLOCKS_MERGE,
            f"no Decision Record approves PR {pr} at {sha[:7]} for {work_unit}{why}; "
            f"the PO records the User's answer with subject {subjects}, this PR, this SHA and the unit",
        )

    def _merge_base(self, sha: str, remedy: Remedy) -> str:
        """Step 3's base: the commit the PR branched from, since a Plan PR has no grade."""
        base = self._git.merge_base(self._gate, REMOTE_STAGING_BRANCH, sha)
        if base is None:
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"PR head {sha[:7]} shares no history with `{STAGING_BRANCH}`; {remedy.no_history}",
            )
        return base

    def _check_harmless(self, base: str, remedy: Remedy, ticket_tree: bool = False) -> None:
        """`staging` may move past the branch point by harmless commits only, and no more.

        `ticket_tree` is the Story path's wider rule (RD-12); Plan, Epic and Retro PRs keep the `done`-line
        and Wiki rule.
        """
        wiki = self._config.load().factory.factory_wiki_path
        moved = self._git.diff(self._gate, base, REMOTE_STAGING_BRANCH)
        offender = staging_move_offender(moved, wiki, ticket_tree, layout=self._layout)
        if offender is None:
            return
        if ticket_tree:
            message = (
                f"`{STAGING_BRANCH}` moved since {remedy.since} {base[:7]} by {offender}, which is not a "
                f"`done` line or a Ticket Tree file; {remedy.moved}"
            )
        else:
            message = (
                f"`{STAGING_BRANCH}` moved since {remedy.since} {base[:7]}, with more than `done` status "
                f"lines; {remedy.moved}"
            )
        raise FactoryError(ErrorCode.STALE_BASE, message)

    def _moved_base(self, sha: str, remedy: Remedy) -> str:
        """The Story path's base: the PR's merge base on `staging`, refused when `staging` moved."""
        self._git.fetch(self._gate, self._app_token.current())
        base = self._merge_base(sha, remedy)
        self._check_harmless(base, remedy, ticket_tree=True)
        return base

    def _check_paths(self, pr: int, base: str, sha: str) -> tuple[str, ...]:
        """Step 4: every path the PR changes is a Ticket Tree file."""
        changed = self._git.changed_paths(self._gate, base, sha)
        offender = plan_pr_only(changed, self._layout)
        if offender is not None:
            raise FactoryError(
                ErrorCode.PLAN_PATH_REFUSED,
                f"PR {pr} changes {offender}, which is not a Ticket Tree file; "
                "move that change to a Story PR",
            )
        return changed

    def _check_retro_paths(self, pr: int, base: str, sha: str) -> tuple[str, ...]:
        """AD-23's Retro row: every changed path is a Retro output, with a document the head still holds."""
        changed = self._git.changed_paths(self._gate, base, sha)
        tree = self._git.ls_tree(self._gate, sha)
        offender = retro_pr_only(changed, tree, self._layout)
        if offender is None:
            return changed
        sprint = self._layout.sprint_status
        files = self._layout.files
        keeps = (
            f"adds or updates at least one retrospective document (`{files.epic_retro}` or "
            f"`{files.retrospective}`), and carries nothing else. Keep that change out of the Retro PR"
        )
        if offender == sprint and sprint not in tree:
            raise FactoryError(
                ErrorCode.PLAN_PATH_REFUSED,
                f"PR {pr} changes {offender}; its head drops `{sprint}`. A Retro PR keeps "
                f"`{files.sprint_status}` when it has one, {keeps}",
            )
        raise FactoryError(
            ErrorCode.PLAN_PATH_REFUSED,
            f"PR {pr} changes {offender}; a Retro PR keeps `{files.sprint_status}`, {keeps}",
        )

    def _approve(self, state: PullRequestState, work_unit: str, decision: Record) -> tuple[str, str, str]:
        """Step 5: one commit on the PR head that stamps `approved_by` on the unit, pushed by the gate."""
        self._open_worktree(state.head_sha)
        path = self._approve_worktree / self._layout.plan_index
        before = path.read_text(encoding="utf-8")
        after = with_approved_by(before, work_unit, decision.id)
        if after is None:
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"`{self._layout.plan_index}` has no work unit {work_unit}; the Decision Record names a unit this "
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
        open_gate_worktree(self._git, self._gate, self._approve_worktree, sha)

    def _merge_pr(self, pr: int, head: str, title: str, detail: str) -> None:
        merge_at_head(self._github, pr, head, title, detail, "the Delivery Manager")

    def _ensure_ready(self, state: PullRequestState, kind: str) -> None:
        """Ready a draft Plan PR; refuse a draft of any other kind (RD-6, clause 14).

        Only the PO's Plan PR opens as a draft. A Story or Retro PR a User marked draft is a hold, and
        clearing it and merging would override the hold, so the request is refused and names the kind.
        """
        if not state.is_draft:
            return
        if kind != "Plan":
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is a draft; only a Plan PR opens as a draft (RD-6), so a {kind} PR "
                "waits until it is marked ready",
            )
        self._github.ready_pr(state.number)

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
        base_id = f"{RUNNER}:request-refused:{submitted.id}"
        existing = next(
            (record for record in self._records.records(REQUESTS_LOG) if record.request_id == base_id),
            None,
        )
        refusal = Record.create(RUNNER, REFUSED, base_id, fields, now)
        if existing is not None:
            if existing.same_content(refusal):
                return existing
            attempt = hashlib.sha256(f"{fields['code']}\n{fields['message']}".encode()).hexdigest()[:12]
            refusal = Record.create(RUNNER, REFUSED, f"{base_id}:{attempt}", fields, now)
        return self._records.append(REQUESTS_LOG, refusal)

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


def _instant(text: str) -> datetime | None:
    """The moment an ISO-8601 record time names, or None when it does not parse."""
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _newer(text: str, moment: datetime | None) -> bool:
    """True when `text` names an instant after `moment`; a bad time or a missing moment is not newer."""
    if moment is None:
        return False
    parsed = _instant(text)
    return parsed is not None and parsed > moment


def _unreadable_key(story_id: str) -> str:
    return f"{DEPENDENCY_UNREADABLE}:{story_id}"


def _unreadable_story(key: str) -> str | None:
    prefix = f"{DEPENDENCY_UNREADABLE}:"
    return key.removeprefix(prefix) if key.startswith(prefix) else None


def _depends_digest(dependencies: tuple[str, ...]) -> str:
    """12 hex characters of the sorted dependency list, or of `none` when it is empty."""
    text = "\n".join(sorted(dependencies)) if dependencies else "none"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def _dependency_story(key: str) -> str:
    """The Story id a `plan:depends-on:` key names, with or without the digest segment."""
    rest = key.removeprefix(DEPENDENCY_KEY)
    return rest.rsplit(":", 1)[0] if ":" in rest else rest


def _changed_ids(changes: tuple[DependencyChange, ...]) -> set[str]:
    return {change.story_id for change in changes}


def _state_fields(story_id: str, run: Run, moved: Run, sha: str, pr: int) -> dict[str, object]:
    """The `run.state-changed` fields of a grade: the move, the graded SHA, the PR and both counters."""
    fields: dict[str, object] = {
        "story_id": story_id,
        "from": str(run.state),
        "to": str(moved.state),
        "lab_loop": moved.lab_loop,
        "review_cycle": moved.review_cycle,
        "sha": sha,
        "pr": pr,
    }
    if moved.lab_id is not None:
        fields["lab_id"] = moved.lab_id
    return fields


def _waits_for_user(grade: str, setup: bool, settings: FactorySettings) -> bool:
    """Whether this grade asks the User; the keys do not move a Setup PR, which only the User merges (AD-24).

    A Bronze Story PR goes back to the Lab, so it asks nobody.
    """
    if setup:
        return grade == SILVER
    return grade != BRONZE and user_approves(grade, settings)


def _flag_records(flags: Iterable[RiskFlag]) -> list[dict[str, str]]:
    """`grade.pr`'s `{flag, path}` rows, one per distinct pair.

    The Silver text names every package; the record keeps the shape its schema allows and cannot tell
    two packages on one path apart, so two such flags write one row rather than the same row twice.
    """
    seen: set[tuple[str, str]] = set()
    rows: list[dict[str, str]] = []
    for flag in flags:
        key = (flag.flag, flag.path)
        if key in seen:
            continue
        seen.add(key)
        rows.append({"flag": flag.flag, "path": flag.path})
    return rows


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
