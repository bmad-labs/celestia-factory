import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.models.presenters.request_presenter import ACCEPTED, RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import MERGE, ExecuteRequestRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import (
    IMPLEMENTATION_ARTIFACTS,
    PLAN_BRANCH_PREFIX,
    PLANNING_ARTIFACTS,
    REMOTE_STAGING_BRANCH,
    STAGING_BRANCH,
)
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.approved_by import done_diff_only, with_approved_by
from celestia.shared.domain.rules.decision import (
    DECISION,
    DECISIONS_LOG,
    PLAN_SUBJECTS,
    approves_plan,
)
from celestia.shared.domain.rules.inbox import ITEM, RUNNER, inbox_log, summary
from celestia.shared.domain.rules.plan_pr_only import PLAN_INDEX, plan_pr_only
from celestia.shared.domain.rules.staging_move import staging_move_harmless
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REQUESTS_LOG = "requests.jsonl"
SUBMITTED = "request.submitted"
DONE = "request.done"
REFUSED = "request.refused"
OUTCOME = "request-outcome"
CONTROL = "control.json"
CHECK_RUN = "factory/graded"
COMMIT_MESSAGE = "plan: {unit} approved by {decision}"

logger = logging.getLogger(__name__)


class ExecuteRequestUseCase:
    """`agent.request`: the DM's privileged ask, checked by the runner and carried out or refused (AD-16).

    A Plan PR takes AD-16's Plan branch: its head branch picks the branch, a Decision Record at the head
    SHA replaces the grade, `plan_pr_only` proves every path is a Ticket Tree file, one commit stamps
    `approved_by` on the work unit, and the check run follows before the squash merge. The answer is
    `accepted` in every case the runner took the request; the outcome is a record and an inbox item.
    """

    def __init__(
        self,
        github: GitHubApi,
        git: GitApi,
        app_token: AppTokenApi,
        config: ConfigRepository,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        bus: CommandBus,
        gate: Path,
        approve_worktree: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._git = git
        self._app_token = app_token
        self._config = config
        self._records = records
        self._snapshots = snapshots
        self._bus = bus
        self._gate = gate
        self._approve_worktree = approve_worktree
        self._now = now

    def execute(self, request: ExecuteRequestRequest) -> RequestPresenter:
        self._check_caller(request)
        self._check_built(request)
        self._check_running()
        now = self._now()
        submitted = self._records.append(
            REQUESTS_LOG,
            Record.create(request.agent_id, SUBMITTED, request.request_id, request.submitted_fields(), now),
        )
        earlier = self._outcome_of(submitted.id)
        if earlier is not None:
            return self._answer_again(submitted.id, earlier)
        try:
            outcome = self._merge(request, submitted, now)
        except FactoryError as error:
            refused = self._refuse(request, submitted, error, now)
            self._ring(request.agent_id, refused, error.message, now)
            logger.info("request %s refused with %s", submitted.id, error.error_code.code)
            return RequestPresenter(submitted.id, ACCEPTED, code=error.error_code.code)
        self._ring(request.agent_id, outcome, str(outcome.fields["outcome"]), now)
        return RequestPresenter(submitted.id, ACCEPTED, outcome=str(outcome.fields["outcome"]))

    def _check_caller(self, request: ExecuteRequestRequest) -> None:
        """Only the Delivery Manager asks; every other Role is refused before any record (D19)."""
        if request.role is not Role.DELIVERY_MANAGER:
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                "Only the Delivery Manager asks the runner for a privileged action",
            )

    def _check_built(self, request: ExecuteRequestRequest) -> None:
        """The actions a later Story owns answer `CF611`, so no record claims work nobody did."""
        if request.action != MERGE:
            raise FactoryError(
                ErrorCode.COMMAND_NOT_BUILT,
                f"`request {request.action}` is not built yet; a later Story adds it",
            )
        if request.story_id is not None:
            raise FactoryError(
                ErrorCode.COMMAND_NOT_BUILT,
                f"a `merge` of Story {request.story_id} is not built yet; a later Story adds it",
            )

    def _check_running(self) -> None:
        """A paused Factory takes no new privileged request (`CF410`)."""
        if ControlState.from_document(self._snapshots.read(CONTROL)).paused:
            raise FactoryError(ErrorCode.PAUSED)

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
            return self._done(request, submitted, now, f"PR {pr} was already merged")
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
        )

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

    def _done(self, request: ExecuteRequestRequest, submitted: Record, now: datetime, outcome: str) -> Record:
        """Step 8: what happened, keyed by the outside action so a replay finds it."""
        fields = {
            "request_ref": submitted.id,
            "action": request.action,
            "outcome": outcome,
            "outside_key": f"merge:{request.pr}:{request.sha}",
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
