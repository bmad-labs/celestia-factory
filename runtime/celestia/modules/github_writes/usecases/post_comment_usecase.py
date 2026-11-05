from celestia.modules.github_writes.models.presenters.comment_presenter import CommentPresenter
from celestia.modules.github_writes.models.requests.post_comment_request import PostCommentRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.github_writes import (
    comment_once,
    display_name_of,
)


class PostCommentUseCase:
    """`agent.comment`: one comment on a PR or an issue, or one reply in a review thread.

    The lookup reads the comments for the key first, so a retried call returns the comment the first one
    wrote instead of posting a second (AD-16). A review thread reply is looked up in the review comments.
    """

    def __init__(self, github: GitHubApi, sessions: RegistryRepository) -> None:
        self._github = github
        self._sessions = sessions

    def execute(self, request: PostCommentRequest) -> CommentPresenter:
        comment = comment_once(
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
        return CommentPresenter(comment.id, comment.url)
