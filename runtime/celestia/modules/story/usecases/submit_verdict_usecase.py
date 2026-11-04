import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.story.models.presenters.verdict_presenter import VerdictPresenter
from celestia.modules.story.models.requests.submit_verdict_request import SubmitVerdictRequest
from celestia.shared.domain.apis.github_api import GitHubApi, ReviewLineRefused
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.github_writes import agent_marker, display_name_of
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.review_packet import review_refusal
from celestia.shared.domain.rules.review_verdict import (
    Finding,
    citation_refusal,
    comment_body,
    comment_key,
    comment_text,
    inline_body,
    review_id,
    summary_refusal,
    verdict_path,
)
from celestia.shared.domain.types.github_objects import NewReview, Review, ReviewComment
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUN_STATE = "run-state"
HOLDOUTS = "holdouts"
REVIEW_VERDICT = "review.verdict"


class SubmitVerdictUseCase:
    """`agent.review.verdict`: one verdict of one PR SHA (AD-21, `modules.md`).

    The two content rules come first, because a call the runner cannot accept touches no file and no
    GitHub. A retried call answers its file, or adopts the review whose `commit_id` and body are this
    call's, without reading CI, so a repair still works after CI turns red. The recorded `validating` SHA
    is compared first, before any `gh` read, so `CF304` is refused even when GitHub is down; CI and the
    holdouts are read only for a call that will post. The review is posted before the verdict file, because
    `review_url` is a required field of the document; the PR comments come last and are best effort, so a
    read or post that fails leaves the file behind and the next call finishes the comments from it.

    Every PR comment carries the canon marker of `github.md:21`, whose key names this PR, the short SHA,
    the Story and the finding: it is stable across retries with any `request_id`, so the completion step
    finds the comments the first call posted. A finding counts as commented only when that marker comes
    from the Factory bot, so a marker a person pastes suppresses nothing.

    A `HTTP 422` on a review that carried inline comments is retried once with every inline comment
    dropped: GitHub names no comment index, so the whole review's comments become PR comments. A `422` on
    a review with no inline comment, or a second `422`, is `CF502`.
    """

    def __init__(
        self,
        github: GitHubApi,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        sessions: RegistryRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._records = records
        self._snapshots = snapshots
        self._sessions = sessions
        self._now = now

    def execute(self, request: SubmitVerdictRequest) -> VerdictPresenter:
        self._check_contents(request)
        path = verdict_path(request.pr, request.sha)
        document = self._snapshots.read(path)
        numbered = list(enumerate(request.findings, start=1))
        if document is not None:
            return self._answer_file(path, document, request, numbered)
        # The local SHA compare comes before any `gh` read: `CF304` is refused even when GitHub is down.
        before = self._validated(request)
        posted = self._github.find_review(request.pr, request.sha, _review_body(request))
        if posted is not None:
            # A cut between the review and the file, or inside the comment loop, is repaired here: the
            # file is written from the review, then the comments it left missing are posted.
            logger.warning("%s: the review of %s is already posted; no second one", request.story_id, path)
            self._write(path, request, posted, numbered)
            self._finish(request, posted, numbered, strict=True)
            return VerdictPresenter(path, posted.url)
        # CI and the holdouts are read only for a call that will post.
        self._check_checks(request, before)
        review = self._post(request, numbered)
        self._write(path, request, review, numbered)
        self._finish(request, review, numbered, strict=True)
        return VerdictPresenter(path, review.url)

    def _answer_file(
        self,
        path: str,
        document: dict,
        request: SubmitVerdictRequest,
        numbered: list[tuple[int, Finding]],
    ) -> VerdictPresenter:
        """The stored verdict, after finishing any comment an earlier attempt could not post."""
        if document.get("request_id") != request.request_id:
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"sha: {path} already holds the verdict of request {document.get('request_id')}; "
                f"one verdict stands per PR and SHA ({request.sha})",
            )
        if not self._same_input(document, request):
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"request_id: {request.request_id} was used with other input in {path}; use a new request id",
            )
        url = _written_url(document, path)
        stored = review_id(url)
        if stored is not None:
            # Best effort: a file that points at a review GitHub no longer serves is still the answer.
            self._finish(request, Review(stored, url), numbered, strict=False)
        return VerdictPresenter(path, url)

    def _same_input(self, document: dict, request: SubmitVerdictRequest) -> bool:
        """True when the file holds this call's whole input; the review URL and the envelope are not input."""
        recorded = [finding.recorded(number) for number, finding in enumerate(request.findings, start=1)]
        asked = {
            "story_id": request.story_id,
            "pr": request.pr,
            "sha": request.sha,
            "verdict": request.verdict,
            "findings": recorded,
        }
        return all(document.get(name) == value for name, value in asked.items())

    def _check_contents(self, request: SubmitVerdictRequest) -> None:
        """The summary line and every citation, in that order, before anything is read or written."""
        refusal = summary_refusal(request.summary, request.verdict, len(request.findings))
        if refusal is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, refusal)
        refusal = citation_refusal(request.findings)
        if refusal is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, refusal)

    def _validated(self, request: SubmitVerdictRequest) -> Run:
        """The run, after `CF304` proves a `validating` move recorded this very SHA; no `gh` call yet."""
        before = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=request.story_id)))
        if before.validated_sha != request.sha:
            raise FactoryError(
                ErrorCode.REVIEW_NOT_READY,
                review_refusal((), (), request.sha, before.validated_sha),
            )
        return before

    def _check_checks(self, request: SubmitVerdictRequest, before: Run) -> None:
        """`CF304` on the CI and holdout evidence: the two `gh` and record reads a posting call makes."""
        checks = self._github.check_runs(request.sha)
        holdouts = self._records.records(record_source(HOLDOUTS, story_id=request.story_id))
        refusal = review_refusal(checks, holdouts, request.sha, before.validated_sha)
        if refusal is not None:
            raise FactoryError(ErrorCode.REVIEW_NOT_READY, refusal)

    def _post(self, request: SubmitVerdictRequest, numbered: list[tuple[int, Finding]]) -> Review:
        """One `COMMENT` review; the PR comments follow it in `_finish`.

        A refused inline comment demotes the whole review once: the retry carries no inline comment, and
        `_finish` then gives every finding a marker comment.
        """
        review = NewReview(request.sha, _review_body(request), _inline_comments(numbered))
        try:
            return self._github.create_review(request.pr, review)
        except ReviewLineRefused as refused:
            return self._demoted(request, refused)

    def _demoted(self, request: SubmitVerdictRequest, refused: ReviewLineRefused) -> Review:
        """The one retry without inline comments."""
        logger.warning(
            "%s: GitHub refused the inline comments of %s: %s", request.story_id, request.pr, refused
        )
        try:
            return self._github.create_review(request.pr, NewReview(request.sha, _review_body(request)))
        except ReviewLineRefused as again:
            raise FactoryError(ErrorCode.GITHUB_REJECTED, str(again)) from None

    def _finish(
        self,
        request: SubmitVerdictRequest,
        review: Review,
        numbered: list[tuple[int, Finding]],
        *,
        strict: bool,
    ) -> None:
        """Post each finding's PR comment that the review and the PR do not already carry.

        Strict after a post: a failure is the caller's to retry, and the file is already there for it. On a
        stored-file answer a failure is logged and the record still answers.
        """
        try:
            self._complete(request, review, numbered)
        except FactoryError as failed:
            logger.warning("%s: the PR comments were not completed: %s", request.story_id, failed)
            if strict:
                raise

    def _complete(
        self, request: SubmitVerdictRequest, review: Review, numbered: list[tuple[int, Finding]]
    ) -> None:
        """One marker comment per finding the review left without an inline anchor and the PR without one.

        A finding is anchored when the review holds an inline comment on its line, or one whose body is its
        rendered inline body; the body match keeps an outdated comment anchored when GitHub names no line.
        A finding with no line is never anchored, so it always reaches its own marker comment. A marker
        counts only from the Factory bot, so a marker a person pastes, or a comment of another SHA,
        suppresses nothing.
        """
        comments = self._github.review_comments(request.pr, review.id)
        anchors = {(path, line) for path, line, _ in comments}
        bodies = {body for _, _, body in comments}
        ours = self._github.bot_login()
        present = self._github.pull_comment_bodies(request.pr)
        missing = [
            (number, finding)
            for number, finding in numbered
            if not _anchored(number, finding, anchors, bodies)
            and not any(login == ours and _marker(request, number) in body for login, body in present)
        ]
        self._comment(request, missing)

    def _comment(self, request: SubmitVerdictRequest, numbered: list[tuple[int, Finding]]) -> None:
        """One Agent PR comment per finding, once each, with this Story-PR-SHA-finding key."""
        display = display_name_of(request.agent_id, self._sessions.sessions())
        for number, finding in numbered:
            self._github.comment(request.pr, _comment_body(request, display, number, finding))

    def _write(
        self,
        path: str,
        request: SubmitVerdictRequest,
        review: Review,
        numbered: list[tuple[int, Finding]],
    ) -> None:
        """The verdict file, written once, after the review exists; the record's envelope is its header."""
        fields = {
            "story_id": request.story_id,
            "pr": request.pr,
            "sha": request.sha,
            "verdict": request.verdict,
            "review_url": review.url,
            "findings": [finding.recorded(number) for number, finding in numbered],
        }
        record = Record.create(request.agent_id, REVIEW_VERDICT, request.request_id, fields, self._now())
        self._snapshots.replace(path, record.to_dict())


def _anchored(
    number: int,
    finding: Finding,
    anchors: set[tuple[str | None, int | None]],
    bodies: set[str],
) -> bool:
    """True only when an inline comment covers this finding; a finding with no line is never anchored."""
    if finding.line is None:
        return False
    return (finding.path, finding.line) in anchors or inline_body(number, finding) in bodies


def _comment_body(request: SubmitVerdictRequest, display: str, number: int, finding: Finding) -> str:
    """One Agent PR comment: the canon marker keyed by this Story, PR, SHA and finding."""
    key = comment_key(request.story_id, request.pr, request.sha, number)
    return comment_body(comment_text(number, finding), display, request.role, request.agent_id, key)


def _marker(request: SubmitVerdictRequest, number: int) -> str:
    """The canon marker of this finding's PR comment, which a retry looks for."""
    return agent_marker(request.agent_id, comment_key(request.story_id, request.pr, request.sha, number))


def _inline_comments(numbered: list[tuple[int, Finding]]) -> tuple[ReviewComment, ...]:
    """One inline comment per finding that names a line; a finding with no line waits for a PR comment."""
    comments = []
    for number, finding in numbered:
        if finding.path is not None and finding.line is not None:
            comments.append(ReviewComment(finding.path, finding.line, inline_body(number, finding)))
    return tuple(comments)


def _review_body(request: SubmitVerdictRequest) -> str:
    """The verdict and the finding count alone: a review body carries no marker and no Agent header."""
    return request.summary


def _written_url(document: dict, path: str) -> str:
    url = document.get("review_url")
    if not isinstance(url, str) or not url:
        raise FactoryError(ErrorCode.UNKNOWN, f"{path} holds no review_url; delete it and call again")
    return url
