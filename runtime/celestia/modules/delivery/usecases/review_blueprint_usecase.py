import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.delivery.models.presenters.blueprint_review_presenter import BlueprintReviewPresenter
from celestia.modules.delivery.models.requests.review_blueprint_request import (
    REVIEW_TEXTS,
    ReviewBlueprintRequest,
)
from celestia.modules.github_writes.models.requests.agent_call import refuse_mention
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.blueprint_grade import blueprint_grade
from celestia.shared.domain.rules.blueprint_review import (
    SHORT_SHA,
    BlueprintReview,
    changes_blueprint,
    review_at,
    review_key,
    review_key_prefix,
    review_path,
)
from celestia.shared.domain.rules.github_writes import agent_marker, body_for, display_name_of
from celestia.shared.domain.rules.protected_path import BLUEPRINT_BRANCH
from celestia.shared.domain.rules.user_message import technical_details
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.shared.domain.types.product_layout import ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

BLUEPRINT_REVIEW = "blueprint.review"
_BOT_SUFFIX = "[bot]"


class ReviewBlueprintUseCase:
    """`agent.blueprint.review`: one review per PR and head SHA, and one comment per PR (AD-16, D34).

    A review of a new head replaces the words of the comment. The record comes before the comment, because
    the grade and the merge read the record. A cut between the two is repaired by the same call: it writes
    nothing twice and shows the review that is missing.
    """

    def __init__(
        self,
        github: GitHubApi,
        snapshots: SnapshotRepository,
        sessions: RegistryRepository,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        layout: ProductLayout,
    ) -> None:
        self._github = github
        self._snapshots = snapshots
        self._sessions = sessions
        self._config = config
        self._now = now
        self._layout = layout

    def execute(self, request: ReviewBlueprintRequest) -> BlueprintReviewPresenter:
        words = {name: str(value) for name, value in request.review.recorded().items()}
        login = self._config.load().factory.user_github_login
        refuse_mention(login, **words)
        refuse_mention(login, **{REVIEW_TEXTS: request.review.text})
        state = self._github.read_pr(request.pr)
        self._check_pull(state, request)
        paths = self._github.pull_paths(request.pr)
        if not changes_blueprint(state.head_branch, paths, self._layout):
            end = (
                f"and does not belong on a `{BLUEPRINT_BRANCH}` branch"
                if state.head_branch.startswith(BLUEPRINT_BRANCH)
                else "so it needs no review"
            )
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"pr: PR {request.pr} changes no Blueprint file, {end}"
            )
        self._record(request)
        url = self._comment(request, request.review)
        if not state.head_branch.startswith(BLUEPRINT_BRANCH):
            return BlueprintReviewPresenter(request.pr, request.sha, url)
        grade = blueprint_grade(paths, self._layout, request.review)
        if state.by_factory:
            self._label(request.pr, grade)
        return BlueprintReviewPresenter(request.pr, request.sha, url, grade)

    def _check_pull(self, state: PullRequestState, request: ReviewBlueprintRequest) -> None:
        if state.state.upper() != "OPEN":
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"pr: PR {request.pr} is {state.state.lower()}; only an open PR gets a Blueprint review",
            )
        if state.head_sha != request.sha:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"sha: PR {request.pr} is at {state.head_sha[:SHORT_SHA]}, not at {request.sha[:SHORT_SHA]}; "
                "review the head",
            )

    def _record(self, request: ReviewBlueprintRequest) -> None:
        """Write the review once; `CF104` when this PR SHA already has another one.

        The first call can end before its comment, and the next one can come with other words. So the comment
        of the stored review is posted before the refusal.
        """
        path = review_path(request.pr, request.sha)
        stored = review_at(self._snapshots, request.pr, request.sha)
        if stored is None:
            fields = {"pr": request.pr, "sha": request.sha, **request.review.recorded()}
            record = Record.create(
                request.agent_id, BLUEPRINT_REVIEW, request.request_id, fields, self._now()
            )
            self._snapshots.replace(path, record.to_dict())
        elif stored != request.review:
            self._comment(request, stored)
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"sha: {path} already holds a review with other input, and the first review of a head stays; to "
                "change it, get a new commit on the PR and review the new head",
            )

    def _comment(self, request: ReviewBlueprintRequest, review: BlueprintReview) -> str:
        """The link of the one Blueprint review comment of this PR, which shows `review` after this call."""
        key = review_key(request.pr, request.sha)
        marker = agent_marker(request.agent_id, key)
        # `gh` names the App without the ending that the REST API adds.
        bot = self._github.bot_login().removesuffix(_BOT_SUFFIX)
        reviews = [
            comment
            for comment in self._github.pull_comments(request.pr)
            if comment.author.removesuffix(_BOT_SUFFIX) == bot and _is_review(comment.body, request.pr)
        ]
        if reviews and marker in _last_line(reviews[-1].body):
            return reviews[-1].url
        display = display_name_of(request.agent_id, self._sessions.sessions())
        text = f"{review.text}\n\n{technical_details({'Reviewed commit': request.sha[:SHORT_SHA]})}"
        body = body_for(text, display, request.role, request.agent_id, key)
        if reviews:
            return self._github.edit_comment(reviews[-1].id, body).url
        return self._github.comment(request.pr, body).url

    def _label(self, pr: int, grade: str) -> None:
        """Show the grade now; the watch sets a label that failed here on its next loop."""
        try:
            self._github.set_grade_label(pr, grade)
        except FactoryError as error:
            logger.warning("PR %d did not get its grade label: %s", pr, error.message)


def _is_review(body: str, pr: int) -> bool:
    """True when the comment ends with the marker of a review of this PR; one that only quotes it does not."""
    return f"; key={review_key_prefix(pr)}" in _last_line(body)


def _last_line(body: str) -> str:
    return body.rstrip().rpartition("\n")[2]
