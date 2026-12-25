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
)
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.labels import MANUAL_LABEL
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.change_issue import (
    CHANGE_ISSUES,
    Change,
    issues_document,
    issues_from,
    time_text,
    with_change,
)
from celestia.shared.domain.rules.merge_record import already_merged_outcome, merge_key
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
    """`merge-proposal`: merge a Proposal or a design change without the User, in AD-16's order of checks.

    A path AD-9 keeps for the User never merges here, whatever the verdict says. `try_runtime` runs the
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
        if pr is None or sha is None or request.change is None or request.reason is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "pr, sha, change, reason: a merge-proposal names the PR, its head, what changed and why",
            )
        if not self._config.load().factory.director_merges_proposals:
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"`{SWITCH}` is false in factory.toml, so the User merges PR {pr}",
            )
        state = self._github.read_pr(pr)
        if state.merged_at is not None:
            # The gate's check run tells its own merge, cut before its row was written, from the User's.
            if state.head_sha == sha and any(run.name == CHECK_RUN for run in self._github.check_runs(sha)):
                self._add_change(request, state.merged_at, now)
            return already_merged_outcome(pr), merge_key(pr, sha)
        self._check_pull(state, sha)
        self._git.fetch(self._gate, self._app_token.current())
        changed = self._git.changed_paths(self._gate, self._main_branch.remote_ref, sha)
        kept = user_only_path(state.head_branch, changed, self._layout)
        if kept is not None:
            raise FactoryError(
                ErrorCode.PROTECTED_PATH, f"PR {pr} changes `{kept}`, which only the User may merge"
            )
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
            f"Review Lead approved {sha[:MESSAGE_SHA]}; no path is kept for the User",
            "the Operations Director",
        )
        self._add_change(request, time_text(now), now)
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
        if state.head_sha != sha:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PR {state.number} is at {state.head_sha[:MESSAGE_SHA]}, not at {sha[:MESSAGE_SHA]}; ask "
                "again at the head SHA, after a verdict there",
            )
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

    def _add_change(self, request: ExecuteRequestRequest, merged_at: str, now: datetime) -> None:
        """One row for the User's daily issue; `ReportChangesUseCase` posts it on the next loop."""
        issues = issues_from(self._snapshots.read(CHANGE_ISSUES))
        change = Change(request.pr, request.change, request.reason, merged_at)
        updated = with_change(issues, change, now)
        if updated != issues:
            self._snapshots.replace(CHANGE_ISSUES, issues_document(updated))
