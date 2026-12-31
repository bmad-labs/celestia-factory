import logging
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath

from celestia.modules.github_writes.models.presenters.pull_request_presenter import PullRequestPresenter
from celestia.modules.github_writes.models.requests.agent_call import refuse_mention, refuse_mention_in_change
from celestia.modules.github_writes.models.requests.open_pull_request_request import (
    OpenPullRequestRequest,
)
from celestia.modules.github_writes.usecases.own_branch import own_worktree_for_branch
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import PLAN_BRANCH_PREFIX, REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.blueprint_review import review_at
from celestia.shared.domain.rules.board import BOARD, board_owner_of, story_issue
from celestia.shared.domain.rules.github_writes import (
    body_for,
    display_name_of,
    label_category,
    may_open_kind,
    outside_action_key,
    pr_base,
    pr_owner,
)
from celestia.shared.domain.rules.open_pr_limit import SHARED_PR_PREFIXES, plan_pr_units, shared_grade
from celestia.shared.domain.rules.plan_change import Entries
from celestia.shared.domain.rules.plan_pr_only import plan_pr_only
from celestia.shared.domain.rules.proposal import cost_proposal, proposal_problem
from celestia.shared.domain.rules.protected_path import BLUEPRINT_BRANCH
from celestia.shared.domain.rules.read_back import read_back
from celestia.shared.domain.rules.setup_worktree import (
    SETUP,
    WORKTREES,
    load_worktrees,
    recorded_setup_branch,
)
from celestia.shared.domain.rules.silver_review import drawn_change
from celestia.shared.domain.rules.story_spec import QUICK_FLOW
from celestia.shared.domain.rules.user_message import closed_fence
from celestia.shared.domain.types.github_objects import NewPullRequest, OpenPull, PullRequest
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN = "plan"
PROPOSAL = "proposal"
# Words that stay true for the life of the PR: nothing edits its body after it opens.
YOUR_TURN = "**Your turn:** only when the Factory asks you in a comment here."
# Only the User merges a Setup PR.
YOUR_TURN_SETUP = "**Your turn:** when the Factory asks you here, answer it, and then press **Merge**."
# Where the product repo keeps BMAD's spec skill, so the read-back states the fact the head tree holds.
BMAD_SKILL = ".claude/skills/bmad-spec/SKILL.md"

logger = logging.getLogger(__name__)


class OpenPrUseCase:
    """`agent.pr.open`: one PR of the caller's kind, its base from AD-23, and the key found before it writes.

    The lookup is the open PR whose head is the caller's own branch, so a retried call returns the PR that
    the first one opened and GitHub is asked nothing new (AD-16). Work of the same kind shares one PR
    (D34): a `plan/`, `blueprint/` or `proposal/` branch whose PR merged opens no new one, because a squash
    merge would apply its old commits again; a second Plan PR of a work unit, and a second Blueprint Change
    PR of one Role and grade, are `CF101` naming the open one. A Plan PR's body is the read-back FR-5
    asks for: the Agent writes what it understood and the gaps, the runner names the spec each added quick
    unit writes and where `bmad-spec` came from, and the always-review areas come from the config, so the
    User always sees the list the grade will use. A Plan PR is checked against the pushed head, the tree the
    User approves: a unit `path` the Plan row cannot carry, or the pushed head does not hold, answers
    `CF101` before the lookup, so a retry corrects the plan instead of opening a head that moves (FR-42). A
    Story PR names its Factory Story id first in the title and links the Story's issue, which the board
    cache is the only source of (D6). A Story and a Setup PR show the picture and the table of the change
    above the Agent's body. A Proposal PR is checked before GitHub: its body must carry the parts
    FR-25 asks for, and a change to what a Story costs must carry the cost section.
    """

    def __init__(
        self,
        github: GitHubApi,
        sessions: RegistryRepository,
        git: GitApi,
        work: Path,
        config: ConfigRepository,
        snapshots: SnapshotRepository,
        plan: PlanRepository,
        *,
        main_branch: MainBranch,
        app_token: AppTokenApi,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._app_token = app_token
        self._layout = layout
        self._github = github
        self._sessions = sessions
        self._git = git
        self._work = work
        self._config = config
        self._snapshots = snapshots
        self._plan = plan
        self._main_branch = main_branch

    def execute(self, request: OpenPullRequestRequest) -> PullRequestPresenter:
        if not may_open_kind(request.role, request.kind):
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED, f"Your Role cannot open a {request.kind} PR (AD-23)"
            )
        login = self._config.load().factory.user_github_login
        refuse_mention(login, title=request.title, summary=request.summary, body=request.body)
        if request.explanation is not None:
            refuse_mention_in_change(login, request.explanation)
        worktree = own_worktree_for_branch(
            self._git, self._work, request.agent_id, request.role, request.branch, self._snapshots
        )
        kind = self._kind(request.kind, worktree)
        base = pr_base(kind, self._main_branch)
        key = outside_action_key("pr", request.story_id or request.branch, request.request_id)
        existing = self._github.find_pr(request.branch)
        # Before any read of `origin/<branch>`: GitHub can delete it at the merge.
        if existing is None and request.branch.startswith(SHARED_PR_PREFIXES):
            merged = self._merged_pr_of_this_request(request.branch, key, base)
            if merged is not None:
                return PullRequestPresenter(merged.number, merged.url, base)
        if request.branch.startswith((PLAN_BRANCH_PREFIX, BLUEPRINT_BRANCH)):
            # The limit of one open PR compares this branch with the others as origin holds them now.
            with_token(self._app_token, lambda token: self._git.fetch(worktree, token))
        if request.kind == PROPOSAL:
            self._refuse_thin_proposal(worktree, base, request)
        spec_paths: tuple[str, ...] = ()
        bmad_installed = False
        if request.kind == PLAN:
            # The pushed branch tip is the head GitHub opens the PR at, so it is the tree the User
            # approves; a local commit the push never carried is not in it.
            head_ref = f"origin/{request.branch}"
            units = self._affected_units(worktree, head_ref)
            head = self._git.ls_tree(worktree, head_ref)
            self._refuse_unwritable_paths(units, head)
            spec_paths = tuple(_plan_path(unit.path).as_posix() for unit in units if unit.flow == QUICK_FLOW)
            bmad_installed = BMAD_SKILL in head
        if existing is not None:
            if request.story_id is not None:
                self._record_pr(worktree, existing.number)
            return PullRequestPresenter(existing.number, existing.url, base)
        if request.branch.startswith(PLAN_BRANCH_PREFIX):
            self._refuse_second_plan_pr(worktree, request.branch)
        elif request.branch.startswith(BLUEPRINT_BRANCH):
            self._refuse_second_blueprint_pr(worktree, base, request)
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        body = body_for(
            self._text(request, kind, spec_paths, bmad_installed),
            display_name,
            request.role,
            request.agent_id,
            key,
        )
        pr = self._github.open_pr(
            NewPullRequest(
                branch=request.branch,
                base=base,
                title=self._title(request),
                body=body,
                draft=request.draft,
                # GitHub sends every event of an assigned PR, so only a draft Plan PR, which holds the split
                # question, opens with an assignee. The watch assigns a Blueprint Change that waits.
                assignee=request.assignee if request.kind == PLAN and request.draft else None,
            )
        )
        if request.story_id is not None:
            self._record_pr(worktree, pr.number)
        label_category(self._github, pr.number, request.branch)
        return PullRequestPresenter(pr.number, pr.url, base)

    def _merged_pr_of_this_request(self, branch: str, key: str, base: str) -> PullRequest | None:
        """The merged PR this request opened, for a repeat of it; `CF101` for any other merged PR.

        A read that fails opens nothing: without the answer, old commits cannot be ruled out.
        """
        merged = self._github.merged_pulls(branch)
        for pull in merged:
            if key in pull.body:
                return PullRequest(pull.number, pull.url)
        if merged:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR #{merged[0].number} of the branch `{branch}` is merged; a squash merge would apply its "
                f"old commits again and bring back an undone change. Start a new branch from `{base}`, "
                "commit this change there and open the PR from it",
            )
        return None

    def _other_shared_pulls(self, prefix: str, branch: str) -> list[OpenPull]:
        return [
            pull
            for pull in self._github.open_pulls()
            if pull.by_factory and pull.branch.startswith(prefix) and pull.branch != branch
        ]

    def _refuse_second_plan_pr(self, worktree: Path, branch: str) -> None:
        """`CF101` when an open Plan PR already changes a work unit this one changes (FR-5, D34)."""
        pulls = self._other_shared_pulls(PLAN_BRANCH_PREFIX, branch)
        if not pulls:
            return
        units = self._plan_units(worktree, f"origin/{branch}")
        for pull in pulls:
            shared = units & self._plan_units(worktree, f"origin/{pull.branch}")
            if shared:
                raise _second_pr(pull, f"work unit {', '.join(sorted(shared))}")

    def _plan_units(self, worktree: Path, head_ref: str) -> frozenset[str]:
        """The work units one Plan branch changes since it parted from `staging`; none when unknown."""
        fork = self._git.merge_base(worktree, REMOTE_STAGING_BRANCH, head_ref)
        if fork is None:
            return frozenset()
        plans: list[Entries] = []
        for ref in (fork, head_ref):
            try:
                plans.append(self._entries_at(worktree, ref) or ([], []))
            except FactoryError as error:
                if error.error_code is not ErrorCode.PLAN_INVALID:
                    raise
                # A broken plan on another open PR names no unit; the changed files still do.
                logger.warning("the plan at %s did not read: %s", ref, error.message)
                plans = [([], []), ([], [])]
                break
        epics = (
            self._git.file_at(worktree, fork, self._layout.epics),
            self._git.file_at(worktree, head_ref, self._layout.epics),
        )
        changed = self._git.changed_paths(worktree, REMOTE_STAGING_BRANCH, head_ref)
        return plan_pr_units(plans[0], plans[1], changed, epics, self._layout)

    def _refuse_second_blueprint_pr(self, worktree: Path, base: str, request: OpenPullRequestRequest) -> None:
        """`CF101` when this Role already has an open Blueprint Change PR of the same grade (FR-26, D34)."""
        pulls = [
            pull
            for pull in self._other_shared_pulls(BLUEPRINT_BRANCH, request.branch)
            if pr_owner(self._github.read_pr(pull.number).body) == request.agent_id
        ]
        if not pulls:
            return
        changed = self._git.changed_paths(worktree, f"origin/{base}", f"origin/{request.branch}")
        for pull in pulls:
            grade = shared_grade(
                changed,
                self._github.pull_paths(pull.number),
                review_at(self._snapshots, pull.number, pull.head_sha),
                self._layout,
            )
            if grade is not None:
                raise _second_pr(pull, f"your Role at the {grade} grade")

    def _record_pr(self, worktree: Path, number: int) -> None:
        """Name the Story's PR in its worktree entry, so a later sync can answer for a moved head.

        The PR already exists on GitHub, so a store fault is logged and the call still answers; the next
        sync recovers the merge from the branch or the pushed SHA.
        """
        try:
            document = self._snapshots.read(WORKTREES)
            if not isinstance(document, Mapping):
                return
            entries = document.get("worktrees")
            if not isinstance(entries, list):
                return
            updated: list[object] = []
            changed = False
            for entry in entries:
                if isinstance(entry, Mapping) and entry.get("path") == str(worktree):
                    if entry.get("pr") != number:
                        updated.append({**entry, "pr": number})
                        changed = True
                    else:
                        updated.append(dict(entry))
                    continue
                updated.append(entry)
            if changed:
                self._snapshots.replace(WORKTREES, {**document, "worktrees": updated})
        except (FactoryError, OSError) as error:
            logger.warning(
                "PR %s opened, but %s did not record it; the next sync reads it by branch or SHA: %r",
                number,
                WORKTREES,
                error,
            )

    def _kind(self, kind: str, worktree: Path) -> str:
        """AD-23: the Story kind its worktree records picks the base, never the kind the Agent typed.

        A `kind: setup` worktree branches from `main`, so a setup PR targets `main` even when the Agent
        named `story`: the recorded kind is the one fact the runner holds.
        """
        document, _, _ = load_worktrees(self._snapshots)
        return SETUP if recorded_setup_branch(document, worktree) is not None else kind

    def _affected_units(self, worktree: Path, head_ref: str) -> list[WorkUnit]:
        """The units this PR adds or changes, against the plan at the commit `staging` and the head parted.

        The merge gate reads that same commit (`_merge_base`), so the body names the units it will ask a
        Decision Record for, and a unit that came in from `staging` is not named again.
        """
        base = {(unit.id, unit.path) for unit in self._fork_units(worktree, head_ref)}
        return [unit for unit in self._head_units(worktree, head_ref) if (unit.id, unit.path) not in base]

    def _head_units(self, worktree: Path, head_ref: str) -> list[WorkUnit]:
        """The plan units the pushed head holds; `CF101` when that head carries no plan text (FR-42)."""
        units = self._units_at(worktree, head_ref)
        if units is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"`{self._layout.plan_index}` is not in `{head_ref}`, so the plan this PR carries cannot be read; "
                "commit the plan and push the branch before `celestia pr open`",
            )
        return units

    def _fork_units(self, worktree: Path, head_ref: str) -> list[WorkUnit]:
        """The plan units at the commit the branch parted from `staging`; none when they share no history."""
        fork = self._git.merge_base(worktree, REMOTE_STAGING_BRANCH, head_ref)
        if fork is None:
            return []
        return self._units_at(worktree, fork) or []

    def _units_at(self, worktree: Path, ref: str) -> list[WorkUnit] | None:
        """The plan units one commit holds; None when that commit holds no plan text."""
        entries = self._entries_at(worktree, ref)
        return None if entries is None else entries[0]

    def _entries_at(self, worktree: Path, ref: str) -> Entries | None:
        text = self._git.file_at(worktree, ref, self._layout.plan_index)
        if text is None or not text.strip():
            return None
        return self._plan.entries(text)

    def _refuse_unwritable_paths(self, units: Sequence[WorkUnit], head: Sequence[str]) -> None:
        """`CF101` naming the path, before the wrong head opens, when the head cannot carry it (FR-42)."""
        for unit in units:
            path = _plan_path(unit.path)
            if (
                path.is_absolute()
                or ".." in path.parts
                or plan_pr_only((path.as_posix(),), self._layout) is not None
            ):
                raise FactoryError(
                    ErrorCode.INPUT_INVALID,
                    f"`{unit.path}` is not a Plan path, and work unit {unit.id} names it; a Plan PR carries "
                    f"only {', '.join(f'`{glob}`' for glob in self._layout.plan_paths)}. Correct the plan "
                    "and open the PR again",
                )
            named = path.as_posix()
            if unit.flow == QUICK_FLOW:
                # The read-back promises this file, so the pushed head must hold it: the path itself when
                # it names a `SPEC.md`, else the `SPEC.md` inside the folder it names.
                spec = self._layout.files.spec
                wanted = named if path.name == spec else f"{named}/{spec}"
                if wanted in head:
                    continue
                raise FactoryError(
                    ErrorCode.INPUT_INVALID,
                    f"`{wanted}` is the spec work unit {unit.id} names, and the pushed branch does not hold "
                    "it; commit that file and push the branch before `celestia pr open`, or correct the "
                    "plan",
                )
            if named in head or any(entry.startswith(f"{named}/") for entry in head):
                continue
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"`{named}` is the path work unit {unit.id} names, and the pushed branch does not hold it "
                "or a file under it; commit it and push the branch before `celestia pr open`, or correct "
                "the plan",
            )

    def _refuse_thin_proposal(self, worktree: Path, base: str, request: OpenPullRequestRequest) -> None:
        """`CF101` before the GitHub call when the body misses a part the User must read (FR-25)."""
        body = f"{request.summary}\n\n{request.body}"
        files = self._git.changed_paths(worktree, f"origin/{base}", "HEAD")
        problem = proposal_problem(body, cost=cost_proposal(files, body))
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, problem)

    def _title(self, request: OpenPullRequestRequest) -> str:
        """`<Story id>: <title>`: a Story and a Setup PR start with the Factory Story id (`github.md:55`)."""
        if request.story_id is None or request.title.startswith(request.story_id):
            return request.title
        return f"{request.story_id}: {request.title}"

    def _text(
        self, request: OpenPullRequestRequest, kind: str, spec_paths: Sequence[str], bmad_installed: bool
    ) -> str:
        """The Agent's own words with the Plan read-back or the drawn change, then the Story's issue link."""
        if request.kind == PLAN:
            areas = self._config.load().factory.always_review
            text = read_back(request.summary, request.body, areas, spec_paths, bmad_installed)
        elif request.explanation is not None:
            turn = YOUR_TURN_SETUP if kind == SETUP else YOUR_TURN
            text = "\n\n".join(
                (closed_fence(request.summary), turn, drawn_change(request.explanation), request.body)
            )
        else:
            text = f"{request.summary}\n\n{request.body}"
        issue = self._issue(request)
        return text if issue is None else f"{text}\n\nCloses #{issue}"

    def _issue(self, request: OpenPullRequestRequest) -> int | None:
        """The Story's issue from the board cache: the one Story → issue map the Factory holds (D6)."""
        if request.story_id is None:
            return None
        settings = self._config.load().factory
        return story_issue(
            self._snapshots.read(BOARD),
            board_owner_of(settings.board_owner, settings.user_github_login),
            settings.board_project_number,
            request.story_id,
        )


def _second_pr(pull: OpenPull, subject: str) -> FactoryError:
    return FactoryError(
        ErrorCode.INPUT_INVALID,
        f"PR #{pull.number} on branch `{pull.branch}` is already open for {subject}; commit this change "
        f"on `{pull.branch}`, push it, and open no new PR",
    )


def _plan_path(path: str) -> PurePosixPath:
    """The unit's `path` with `./` and a trailing `/` gone, so one spelling is checked and shown."""
    return PurePosixPath(path)
