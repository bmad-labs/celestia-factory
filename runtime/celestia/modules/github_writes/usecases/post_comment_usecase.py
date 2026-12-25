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
from celestia.shared.domain.types.github_objects import Comment
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class PostCommentUseCase:
    """`agent.comment`: one comment on a PR or an issue, or one reply in a review thread.

    The lookup reads the comments for the key first, so a retried call returns the comment the first one
    wrote instead of posting a second (AD-16). A review thread reply is looked up in the review comments.
    A question to the User edits the open question comment of the place while the User has not answered.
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
        return comment_once(
            self._github,
            request.number,
            request.target,
            request.text,
            display_name_of(request.agent_id, self._sessions.sessions()),
            request.role,
            request.agent_id,
            request.request_id,
            request.in_reply_to,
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
