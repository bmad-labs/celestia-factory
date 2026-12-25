from celestia.modules.github_writes.models.presenters.comment_presenter import CommentPresenter
from celestia.modules.github_writes.models.requests.agent_call import refuse_mention
from celestia.modules.github_writes.models.requests.post_comment_request import PostCommentRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.rules.github_writes import (
    QuestionOpen,
    ask_once,
    comment_once,
    display_name_of,
)
from celestia.shared.domain.rules.review_findings import answer_text, pr_level_url, review_findings
from celestia.shared.domain.types.github_objects import Comment
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class PostCommentUseCase:
    """`agent.comment`: one comment on a PR or an issue, or one reply in a review thread.

    The lookup reads the comments for the key first, so a retried call returns the comment the first one
    wrote instead of posting a second (AD-16). A review thread reply is looked up in the review comments.
    A question to the User edits the open question comment of the place while the User has not answered.
    A comment at PR level has no thread, so an answer to it is a PR comment that links it. `resolves` writes
    the reply first and settles the finding last, so a cut call settles it on the retry.
    """

    def __init__(
        self,
        github: GitHubApi,
        sessions: RegistryRepository,
        records: RecordRepository,
        config: ConfigRepository,
    ) -> None:
        self._github = github
        self._sessions = sessions
        self._records = records
        self._config = config

    def execute(self, request: PostCommentRequest) -> CommentPresenter:
        comment = self._ask(request) if request.question else self._comment(request)
        return CommentPresenter(comment.id, comment.url)

    def _comment(self, request: PostCommentRequest) -> Comment:
        refuse_mention(self._config.load().factory.user_github_login, text=request.text)
        if request.resolves is not None:
            return self._settle(request, request.resolves)
        text, thread = request.text, request.in_reply_to
        if thread is not None:
            url = pr_level_url(self._github.review_threads(request.number), thread)
            if url is not None:
                text, thread = answer_text(url, text), None
        return self._post(request, text, thread, request.request_id)

    def _settle(self, request: PostCommentRequest, comment_id: int) -> Comment:
        """The reply, then the finding's state on GitHub.

        The key of the reply holds the finding too: a request id that settled another finding does not answer
        that finding's reply here, which would settle this one with no word in it.
        """
        findings = review_findings(self._github.review_threads(request.number), self._github.bot_login())
        finding = next((finding for finding in findings if finding.comment_id == comment_id), None)
        if finding is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"resolves: comment {comment_id} is no finding of the Review Lead on PR {request.number}; "
                f"`celestia pr show --number {request.number}` lists the open ones",
            )
        key = f"{request.request_id}:resolves:{comment_id}"
        if finding.inline:
            comment = self._post(request, request.text, comment_id, key)
        else:
            comment = self._post(request, answer_text(finding.url, request.text), None, key)
        if not finding.settled:
            settle = self._github.resolve_thread if finding.inline else self._github.hide_comment
            settle(finding.node_id)
        return comment

    def _post(self, request: PostCommentRequest, text: str, thread: int | None, request_id: str) -> Comment:
        return comment_once(
            self._github,
            request.number,
            request.target,
            text,
            display_name_of(request.agent_id, self._sessions.sessions()),
            request.role,
            request.agent_id,
            request_id,
            thread,
        )

    def _ask(self, request: PostCommentRequest) -> Comment:
        try:
            return ask_once(
                self._github,
                request.number,
                request.target,
                request.text,
                display_name_of(request.agent_id, self._sessions.sessions()),
                request.role,
                request.agent_id,
                request.request_id,
                self._config.load().factory.user_github_login,
                escalations_from(self._records.records(ESCALATION_LOG)),
            )
        except QuestionOpen as waiting:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"question: {waiting}") from None
