from celestia.modules.github_writes.models.presenters.comment_presenter import CommentPresenter
from celestia.modules.github_writes.models.requests.agent_call import display_name_of
from celestia.modules.github_writes.models.requests.post_comment_request import PostCommentRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.github_writes import body_for, outside_action_key


class PostCommentUseCase:
    """`agent.comment`: one comment on a PR or an issue, or one reply in a review thread.

    The lookup reads the comments for the key first, so a retried call returns the comment the first one
    wrote instead of posting a second (AD-16). A review thread reply is looked up in the review comments.
    """

    def __init__(self, github: GitHubApi, sessions: RegistryRepository) -> None:
        self._github = github
        self._sessions = sessions

    def execute(self, request: PostCommentRequest) -> CommentPresenter:
        key = outside_action_key("comment", f"{request.target}-{request.number}", request.request_id)
        existing = self._github.find_comment(
            request.number, key, review_thread=request.in_reply_to is not None
        )
        if existing is not None:
            return CommentPresenter(existing.id, existing.url)
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        body = body_for(request.text, display_name, request.role, request.agent_id, key)
        comment = self._github.comment(request.number, body, request.in_reply_to)
        return CommentPresenter(comment.id, comment.url)
