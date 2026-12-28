import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.github_writes.models.requests.agent_call import refuse_mention
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.story.models.presenters.verdict_presenter import VerdictPresenter
from celestia.modules.story.models.requests.submit_verdict_request import SubmitVerdictRequest
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.github_api import GitHubApi, ReviewLineRefused
from celestia.shared.domain.constants.branches import PLAN_BRANCH_PREFIX, RETRO_BRANCH_PREFIX
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.github_writes import agent_marker, display_name_of
from celestia.shared.domain.rules.inbox import ITEM, inbox_log
from celestia.shared.domain.rules.protected_path import BLUEPRINT_BRANCH, PROPOSAL_BRANCH
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.review_findings import open_finding_refusal
from celestia.shared.domain.rules.review_packet import review_refusal
from celestia.shared.domain.rules.review_verdict import (
    APPROVE,
    SEND_BACK,
    SHORT_SHA,
    VERDICT_ITEM,
    Finding,
    citation_refusal,
    comment_body,
    comment_key,
    comment_text,
    has_line,
    inline_body,
    review_id,
    summary_refusal,
    verdict_item_request_id,
    verdict_item_summary,
    verdict_line,
    verdict_path,
)
from celestia.shared.domain.types.github_objects import NewReview, PullRequestState, Review, ReviewComment
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUN_STATE = "run-state"
HOLDOUTS = "holdouts"
REVIEW_VERDICT = "review.verdict"
RUNNER = "runner"
DM = Role.DELIVERY_MANAGER.value
DIRECTOR = Role.OPERATIONS_DIRECTOR.value
# The PRs a verdict names with no Story id. The Operations Director merges the second pair (AD-16).
DM_PREFIXES = (PLAN_BRANCH_PREFIX, RETRO_BRANCH_PREFIX)
DIRECTOR_PREFIXES = (PROPOSAL_BRANCH, BLUEPRINT_BRANCH)
COMMENT_ID = "comment_id"


class SubmitVerdictUseCase:
    """`agent.review.verdict`: one verdict of one PR SHA (AD-21, `modules.md`).

    The two content rules come first, because a call the runner cannot accept touches no file and no
    GitHub. A retried call answers its file, or adopts the review whose `commit_id` and body are this
    call's, without reading CI, so a repair still works after CI turns red. A Story verdict compares the
    recorded `validating` SHA first, before any `gh` read, so `CF304` is refused even when GitHub is down;
    a plan/retro verdict has no run, so it reads its PR first and the branch kind answers `CF101`. CI and
    the holdouts are read only for a call that will post. The review is posted before the verdict file,
    because `review_url` is a required field of the document. The review's own comments are read next, so
    the file names each finding's thread; then the Role that asks for the merge is rung once, and the PR
    comments come last and are best effort, so a post that fails leaves the file and the item behind for
    the next call.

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
        bus: CommandBus,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._records = records
        self._snapshots = snapshots
        self._sessions = sessions
        self._bus = bus
        self._config = config
        self._now = now

    def execute(self, request: SubmitVerdictRequest) -> VerdictPresenter:
        path = verdict_path(request.pr, request.sha)
        document = self._snapshots.read(path)
        numbered = list(enumerate(request.findings, start=1))
        if document is not None:
            # A stored file answers even when this Story's rule would refuse a fresh call.
            return self._answer_file(path, document, request, numbered)
        self._check_contents(request)
        # A Story verdict proves the run locally before any `gh` read, so `CF304` is refused even when
        # GitHub is down. A verdict with no Story is the plan/retro path: it has no run, so its PR is read
        # first, and the branch kind refuses `CF101` before the review write.
        if request.story_id is None:
            state = self._check_kind(request)
            before = None
        else:
            before = self._validated(request)
            state = self._check_kind(request)
        self._check_head(request, state)
        posted = self._github.find_review(request.pr, request.sha, _review_body(request))
        if posted is not None:
            # A cut between the review and the file, or inside the comment loop, is repaired here: the
            # file is written from the review, then the comments it left missing are posted.
            logger.warning("%s: the review of %s is already posted; no second one", _owner(request), path)
            self._record(path, request, posted, numbered, _merger(state))
            return VerdictPresenter(path, posted.url)
        # CI and the holdouts are read only for a Story PR that will post.
        if before is not None:
            self._check_checks(request, before)
        if request.verdict == APPROVE or not request.findings:
            self._check_earlier(request)
        review = self._post(request, numbered)
        self._record(path, request, review, numbered, _merger(state))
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
        # A cut between the file and its item is repaired here: the retry rings this verdict once.
        if not self._has_item(request):
            self._ring(request, path, _merger(self._github.read_pr(request.pr)))
        if stored is not None:
            # Best effort: a file that points at a review GitHub no longer serves is still the answer.
            self._finish(request, Review(stored, url), numbered, strict=False)
        return VerdictPresenter(path, url)

    def _same_input(self, document: dict, request: SubmitVerdictRequest) -> bool:
        """True when the file holds this call's whole input; the envelope and the runner's ids are not."""
        recorded = [finding.recorded(number) for number, finding in enumerate(request.findings, start=1)]
        stored = document.get("findings")
        if not isinstance(stored, list):
            return False
        plain = [
            {name: value for name, value in entry.items() if name != COMMENT_ID}
            for entry in stored
            if isinstance(entry, dict)
        ]
        asked = {
            "story_id": request.story_id,
            "pr": request.pr,
            "sha": request.sha,
            "verdict": request.verdict,
        }
        return (
            len(plain) == len(stored)
            and plain == recorded
            and all(document.get(name) == value for name, value in asked.items())
            and document.get("explanation") == _recorded_explanation(request)
            and request.summary == verdict_line(str(document.get("verdict")), len(plain))
        )

    def _check_contents(self, request: SubmitVerdictRequest) -> None:
        """The summary line, every citation and the explanation, before anything is read or written."""
        refusal = summary_refusal(request.summary, request.verdict, len(request.findings))
        if refusal is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, refusal)
        refusal = citation_refusal(request.findings)
        if refusal is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, refusal)
        login = self._config.load().factory.user_github_login
        for number, finding in enumerate(request.findings, start=1):
            refuse_mention(login, **{f"finding {number}": inline_body(number, finding)})
        if request.explanation is not None:
            for text in request.explanation.texts():
                refuse_mention(login, explanation=text)
        elif request.verdict == APPROVE and request.story_id is not None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "explanation: the User may have to approve this PR and has not read this code; say what it "
                "changes with `headline`, `before`, `after` and `changes`",
            )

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

    def _check_earlier(self, request: SubmitVerdictRequest) -> None:
        """An approval needs every earlier finding settled, `CF415`; a send-back with no new one needs one open."""
        refusal = open_finding_refusal(
            self._github.review_threads(request.pr), self._github.bot_login(), request.pr
        )
        if request.verdict == APPROVE and refusal is not None:
            raise FactoryError(ErrorCode.REVIEW_COMMENT_OPEN, refusal)
        if request.verdict == SEND_BACK and refusal is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "findings: a send-back with no finding needs an earlier one that is still open; "
                "approve the PR or name the findings",
            )

    def _check_kind(self, request: SubmitVerdictRequest) -> PullRequestState:
        """The PR's branch kind against the Story id: `CF101` when the two disagree.

        A verdict with no `story_id` skips the run and CI checks, so it may only name a PR kind that has
        no Story: a Story PR that sent none would otherwise skip `CF304` and the holdouts. A Story id
        on one of those PR kinds would skip them the other way, so it is refused too.
        """
        state = self._github.read_pr(request.pr)
        prefixes = (*DM_PREFIXES, *DIRECTOR_PREFIXES)
        kinds = ", ".join(f"`{prefix}<slug>`" for prefix in prefixes)
        if request.story_id is None and not state.head_branch.startswith(prefixes):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"story_id: PR {request.pr} comes from {state.head_branch}; only a PR from {kinds} "
                "may carry a verdict with no Story id",
            )
        if request.story_id is not None and state.head_branch.startswith(prefixes):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"story_id: PR {request.pr} comes from {state.head_branch}; a PR from {kinds} "
                "carries no Story id",
            )
        return state

    def _check_head(self, request: SubmitVerdictRequest, state: PullRequestState) -> None:
        """The PR stands at the reviewed SHA; `CF414` otherwise.

        The verdict is the approval and a stale SHA approves nothing.
        """
        if state.head_sha != request.sha:
            raise FactoryError(
                ErrorCode.VERDICT_SHA_NOT_HEAD,
                f"PR {request.pr} is at {state.head_sha[:SHORT_SHA]}, not at the reviewed "
                f"{request.sha[:SHORT_SHA]}; review the head, or ask the Delivery Manager to re-grade",
            )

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

    def _record(
        self,
        path: str,
        request: SubmitVerdictRequest,
        review: Review,
        numbered: list[tuple[int, Finding]],
        merger: str,
    ) -> None:
        """Read the review's comments, write their ids, ring the merger once, then post the PR comments.

        The read is strict: a review whose comments do not read answers `CF502` with no file, and the
        retry adopts the review and writes the file then. The PR comments stay last, so their failure
        still finds the file and its item in place.
        """
        comments = self._github.review_comments(request.pr, review.id)
        numbered = _with_ids(numbered, comments)
        self._write(path, request, review, numbered)
        if not self._has_item(request):
            self._ring(request, path, merger)
        self._finish(request, review, numbered, comments, strict=True)

    def _has_item(self, request: SubmitVerdictRequest) -> bool:
        """Whether this verdict's item is written already; the inbox tells it without a read of the PR."""
        key = _item_key(request)
        return any(
            self._records.find_by_request_id(inbox_log(merger), key) is not None for merger in (DM, DIRECTOR)
        )

    def _ring(self, request: SubmitVerdictRequest, path: str, merger: str) -> None:
        """One `verdict` item to the Role that asks for the merge, then one wake; a failed wake never hides a written verdict."""
        item = Record.create(
            RUNNER,
            ITEM,
            _item_key(request),
            {
                "to": merger,
                "item": VERDICT_ITEM,
                "ref": path,
                "summary": verdict_item_summary(request.verdict, len(request.findings)),
            },
            self._now(),
        )
        self._records.append(inbox_log(merger), item)
        try:
            self._bus.execute(WakeAgentCommand(merger, VERDICT_ITEM))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the verdict wake failed: %r", merger, error)

    def _finish(
        self,
        request: SubmitVerdictRequest,
        review: Review,
        numbered: list[tuple[int, Finding]],
        comments: tuple | None = None,
        *,
        strict: bool,
    ) -> None:
        """Post each finding's PR comment that the review and the PR do not already carry.

        Strict after a post: a failure is the caller's to retry, and the file is already there for it. On a
        stored-file answer a failure is logged and the record still answers.
        """
        try:
            self._complete(request, review, numbered, comments)
        except FactoryError as failed:
            logger.warning("%s: the PR comments were not completed: %s", request.story_id, failed)
            if strict:
                raise

    def _complete(
        self,
        request: SubmitVerdictRequest,
        review: Review,
        numbered: list[tuple[int, Finding]],
        comments: tuple | None,
    ) -> None:
        """One marker comment per finding the review left without an inline anchor and the PR without one.

        A finding is anchored when the review holds an inline comment on its line, or one whose body is its
        rendered inline body; the body match keeps an outdated comment anchored when GitHub names no line.
        A finding with no line is never anchored, so it always reaches its own marker comment. A marker
        counts only from the Factory bot, so a marker a person pastes, or a comment of another SHA,
        suppresses nothing. The caller that already read the review passes its comments in; a stored-file
        answer reads them here, best effort.
        """
        if comments is None:
            comments = self._github.review_comments(request.pr, review.id)
        anchors = {(path, line) for _, path, line, _ in comments}
        bodies = {body for _, _, _, body in comments}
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
        fields: dict[str, object] = {
            "pr": request.pr,
            "sha": request.sha,
            "verdict": request.verdict,
            "review_url": review.url,
            "findings": [finding.recorded(number) for number, finding in numbered],
        }
        if request.story_id is not None:
            fields = {"story_id": request.story_id, **fields}
        if request.explanation is not None:
            fields["explanation"] = request.explanation.recorded()
        record = Record.create(request.agent_id, REVIEW_VERDICT, request.request_id, fields, self._now())
        self._snapshots.replace(path, record.to_dict())


def _merger(state: PullRequestState) -> str:
    """The Role that asks the runner to merge this PR kind, so the verdict goes to it (AD-16)."""
    return DIRECTOR if state.head_branch.startswith(DIRECTOR_PREFIXES) else DM


def _recorded_explanation(request: SubmitVerdictRequest) -> dict[str, object] | None:
    return request.explanation.recorded() if request.explanation is not None else None


def _owner(request: SubmitVerdictRequest) -> str:
    """The key's `story-or-pr` part: a Plan PR has no Story id, so its own number stands in (AD-16)."""
    return request.story_id if request.story_id is not None else str(request.pr)


def _item_key(request: SubmitVerdictRequest) -> str:
    """The one item key of this call; the call's request id keeps a re-issue distinct from a retry."""
    return verdict_item_request_id(
        _owner(request), request.pr, request.sha, request.verdict, request.request_id
    )


def _with_ids(
    numbered: list[tuple[int, Finding]],
    comments: tuple[tuple[int | None, str, int | None, str], ...],
) -> list[tuple[int, Finding]]:
    """Each lined finding with its comment's id, matched by the body this call rendered for it.

    GitHub may answer the comments in any order, and its entry order says nothing about the finding's
    number, so the rendered `inline_body` is the only stable key. A finding whose body no answer holds
    stays bare.
    """
    answered = {body: identifier for identifier, _, _, body in comments if identifier is not None}
    recorded = []
    for number, finding in numbered:
        if not has_line(finding):
            recorded.append((number, finding))
            continue
        recorded.append((number, replace(finding, comment_id=answered.get(inline_body(number, finding)))))
    return recorded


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
    key = comment_key(_owner(request), request.pr, request.sha, number)
    return comment_body(comment_text(number, finding), display, request.role, request.agent_id, key)


def _marker(request: SubmitVerdictRequest, number: int) -> str:
    """The canon marker of this finding's PR comment, which a retry looks for."""
    return agent_marker(request.agent_id, comment_key(_owner(request), request.pr, request.sha, number))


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
