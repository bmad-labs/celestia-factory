from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.pr_merge import (
    CHECK_RUN,
    MESSAGE_SHA,
    approved_verdict,
    merge_at_head,
    refuse_open_finding,
    require_blueprint_review,
)
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.labels import MANUAL_LABEL
from celestia.shared.domain.entities.config import FactorySettings
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.blueprint_grade import blueprint_grade
from celestia.shared.domain.rules.blueprint_review import BlueprintReview, review_at
from celestia.shared.domain.rules.change_issue import Change, add_changes, time_text
from celestia.shared.domain.rules.merge_record import already_merged_outcome, merge_key
from celestia.shared.domain.rules.pr_grade import user_approves
from celestia.shared.domain.rules.protected_path import (
    BLUEPRINT_BRANCH,
    PROPOSAL_BRANCH,
    changes_runtime,
    user_only_path,
)
from celestia.shared.domain.rules.review_packet import COMPLETED, newest_checks
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# A skipped job is one the repo's own workflow left out for these paths, so it is not red here.
NOT_RED = ("success", "neutral", "skipped")
SWITCH = "director_merges_proposals"


class MergeProposalUseCase:
    """`merge-proposal`: merge a Proposal or a Blueprint Change without the User, in AD-16's order of checks.

    `director_merges_proposals` decides for a Proposal, the approver key of its grade for a Blueprint
    Change. A path AD-9 keeps for the User never merges here, whatever a key or the verdict says. The
    grade comes from the head this call merges and its Blueprint review, never from the label. `try_runtime` runs the
    start check on the runtime of a PR head and raises when that runtime does not start.
    """

    def __init__(
        self,
        github: GitHubApi,
        git: GitApi,
        app_token: AppTokenApi,
        config: ConfigRepository,
        snapshots: SnapshotRepository,
        gate: Path,
        try_runtime: Callable[[str], None],
        *,
        main_branch: MainBranch,
        layout: ProductLayout,
    ) -> None:
        self._github = github
        self._git = git
        self._app_token = app_token
        self._config = config
        self._snapshots = snapshots
        self._gate = gate
        self._try_runtime = try_runtime
        self._main_branch = main_branch
        self._layout = layout

    def execute(self, request: ExecuteRequestRequest, now: datetime) -> tuple[str, str]:
        """The outcome text and the outside key of the merge."""
        pr, sha = request.pr, request.sha
        if pr is None or sha is None or not request.changes:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "pr, sha, changes: a merge-proposal names the PR, its head, and what changed and why "
                "for each change",
            )
        state = self._github.read_pr(pr)
        if state.merged_at is not None:
            # The gate's check run tells its own merge, cut before its row was written, from the User's.
            if state.head_sha == sha and any(run.name == CHECK_RUN for run in self._github.check_runs(sha)):
                self._add_rows(request, state.merged_at, now)
            return already_merged_outcome(pr), merge_key(pr, sha)
        settings = self._config.load().factory
        blueprint = state.head_branch.startswith(BLUEPRINT_BRANCH)
        if not blueprint and not settings.director_merges_proposals:
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"`{SWITCH}` is false in factory.toml, so the User merges PR {pr}",
            )
        self._check_pull(state, sha)
        self._git.fetch(self._gate, self._app_token.current())
        changed = self._git.changed_paths(self._gate, self._main_branch.remote_ref, sha)
        # Before the label: the watch puts `Manual` on a PR whose grade waits, and the key says more.
        review = review_at(self._snapshots, pr, sha) if blueprint else None
        grade = self._approved_grade(pr, changed, settings, review) if blueprint else None
        self._refuse_manual(state)
        kept = user_only_path(state.head_branch, changed)
        if kept is not None:
            raise FactoryError(
                ErrorCode.PROTECTED_PATH, f"PR {pr} changes `{kept}`, which only the User may merge"
            )
        if blueprint:
            require_blueprint_review(review, pr, sha, "it merges")
        self._check_runs(pr, sha)
        approved_verdict(self._snapshots, pr, sha, "this PR merges")
        refuse_open_finding(self._github, pr)
        if changes_runtime(changed):
            self._try_runtime(sha)
        merge_at_head(
            self._github,
            pr,
            sha,
            "Approved by the Review Lead",
            f"Review Lead approved {sha[:MESSAGE_SHA]}; "
            + (f"the grade is {grade}; " if blueprint else "")
            + "no path is kept for the User",
            "the Operations Director",
        )
        self._add_rows(request, time_text(now), now)
        return f"PR {pr} squash-merged to {self._main_branch}", merge_key(pr, sha)

    def _check_pull(self, state: PullRequestState, sha: str) -> None:
        """The PR is one this action may merge, and it stands at the SHA the request names."""
        prefixes = (PROPOSAL_BRANCH, BLUEPRINT_BRANCH)
        base = self._main_branch.name
        if state.state.upper() != "OPEN" or state.is_draft or state.base_branch != base:
            condition = "a draft" if state.is_draft else state.state.lower()
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is {condition} into {state.base_branch}; this action merges an open, "
                f"ready PR into {base}",
            )
        if not state.head_branch.startswith(prefixes):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} comes from {state.head_branch}; this action merges a `proposal/<slug>` "
                "or `blueprint/<slug>` branch only",
            )
        if not state.by_factory:
            # The watch gives such a PR no grade label and no `Manual`, so the User would not see it wait.
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"The Factory did not open PR {state.number}; this action merges a Proposal or a Blueprint "
                "Change PR of the Factory only",
            )
        if state.head_sha != sha:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is at {state.head_sha[:MESSAGE_SHA]}, not at {sha[:MESSAGE_SHA]}; ask "
                "again at the head SHA, after a verdict there",
            )

    def _approved_grade(
        self, pr: int, changed: tuple[str, ...], settings: FactorySettings, review: BlueprintReview | None
    ) -> str:
        """The grade of a Blueprint Change at the head; `CF401` while the User approves that grade."""
        grade = blueprint_grade(changed, self._layout, review)
        if user_approves(grade, settings):
            conflict = review is not None and review.conflicts
            cause = "; its Blueprint review found a conflict with the User's direction" if conflict else ""
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"PR {pr} is {grade} and `{grade}_approver` is `user` in factory.toml, so the User merges it"
                f"{cause}",
            )
        return grade

    def _refuse_manual(self, state: PullRequestState) -> None:
        # The label may stand in any case, as GitHub compares names without it.
        if MANUAL_LABEL.casefold() in (label.casefold() for label in state.labels):
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"PR {state.number} has the label {MANUAL_LABEL}, so the User merges it",
            )

    def _check_runs(self, pr: int, sha: str) -> None:
        """Every check, of the Factory, the repo and any other app, is complete and none is red."""
        runs = (
            *newest_checks(self._github.check_runs(sha)),
            *newest_checks(self._github.repo_check_runs(sha)),
            *newest_checks(self._github.other_check_runs(sha)),
        )
        bad = [
            f"{run.name}: {run.conclusion if run.status == COMPLETED else run.status}"
            for run in runs
            if run.status != COMPLETED or run.conclusion not in NOT_RED
        ]
        if bad:
            raise FactoryError(
                ErrorCode.REVIEW_NOT_READY,
                f"PR {pr} does not merge while a check is red or not finished: {', '.join(sorted(bad))}",
            )

    def _add_rows(self, request: ExecuteRequestRequest, merged_at: str, now: datetime) -> None:
        """One row per change for the User's daily issue; `ReportChangesUseCase` posts them on the next loop."""
        review = review_at(self._snapshots, request.pr, request.sha)
        rows = [
            Change(request.pr, words.change, words.reason, merged_at, review if index == 0 else None)
            for index, words in enumerate(request.changes)
        ]
        add_changes(self._snapshots, rows, now)
