"""The steps the gate merges and the grade share: the approval, the Blueprint review, the merge at that head (AD-16)."""

from collections.abc import Mapping

from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.blueprint_review import BlueprintReview
from celestia.shared.domain.rules.review_findings import open_finding_refusal
from celestia.shared.domain.rules.review_verdict import APPROVE, verdict_path
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

CHECK_RUN = "factory/graded"
MESSAGE_SHA = 12


def approved_verdict(snapshots: SnapshotRepository, pr: int, sha: str, then: str) -> Mapping[str, object]:
    """The `approve` verdict at `sha`, or `CF304` when it is absent or does not approve.

    A Story PR grades on this file; a Plan PR and a Proposal merge on it, and `then` names which.
    """
    path = verdict_path(pr, sha)
    document = snapshots.read(path)
    if not isinstance(document, Mapping):
        raise FactoryError(
            ErrorCode.REVIEW_NOT_READY,
            f"no verdict at `{path}`; the Review Lead must approve `{sha[:MESSAGE_SHA]}` before {then}",
        )
    if document.get("verdict") != APPROVE:
        raise FactoryError(
            ErrorCode.REVIEW_NOT_READY,
            f"the verdict at `{path}` is `{document.get('verdict')}`, not `approve`; the Review Lead "
            f"must approve `{sha[:MESSAGE_SHA]}` before {then}",
        )
    return document


def require_blueprint_review(review: BlueprintReview | None, pr: int, sha: str, then: str) -> None:
    """`CF304` when nobody compared this Blueprint change with the User's direction at `sha` (D34)."""
    if review is None:
        raise FactoryError(
            ErrorCode.REVIEW_NOT_READY,
            f"PR {pr} changes the Blueprint and has no Blueprint review at `{sha[:MESSAGE_SHA]}`; the Operations "
            f"Director must call `celestia blueprint review` for PR {pr} at that SHA before {then}",
        )


def refuse_open_finding(github: GitHubApi, pr: int) -> None:
    """`CF415` while one finding of the Review Lead on this PR is open (FR-10); no grade and no merge passes it."""
    refusal = open_finding_refusal(github.review_threads(pr), github.bot_login(), pr)
    if refusal is not None:
        raise FactoryError(ErrorCode.REVIEW_COMMENT_OPEN, refusal)


def merge_at_head(github: GitHubApi, pr: int, head: str, title: str, detail: str, decider: str) -> None:
    """The gate's check run on the head, then the squash merge at that head.

    `decider` is the Role that decides what to do when GitHub refuses the merge.
    """
    github.post_check_run(CHECK_RUN, head, f"merge:{pr}:{head}", title, detail)
    try:
        github.merge_pr(pr, head)
    except FactoryError as error:
        state = github.read_pr(pr)
        # The merge may have gone through and only its answer been lost; a merged PR is done, not refused.
        if state.merged_at is not None:
            return
        if state.head_sha != head:
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"PR {pr} moved past the SHA this request asked for; ask again at the new head",
            ) from error
        raise FactoryError(
            ErrorCode.GRADE_BLOCKS_MERGE,
            f"GitHub did not merge PR {pr}: {error.message}; {decider} decides",
        ) from error
