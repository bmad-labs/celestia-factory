from typing import Any

from celestia.modules.github_writes.models.requests.close_pull_request_request import (
    ClosePullRequestRequest,
)
from celestia.modules.github_writes.models.requests.open_issue_request import OpenIssueRequest
from celestia.modules.github_writes.models.requests.open_pull_request_request import (
    OpenPullRequestRequest,
)
from celestia.modules.github_writes.models.requests.post_comment_request import PostCommentRequest
from celestia.modules.github_writes.models.requests.push_branch_request import PushBranchRequest
from celestia.modules.github_writes.usecases.close_pr_usecase import ClosePrUseCase
from celestia.modules.github_writes.usecases.open_issue_usecase import OpenIssueUseCase
from celestia.modules.github_writes.usecases.open_pr_usecase import OpenPrUseCase
from celestia.modules.github_writes.usecases.post_comment_usecase import PostCommentUseCase
from celestia.modules.github_writes.usecases.push_own_branch_usecase import PushOwnBranchUseCase
from celestia.modules.github_writes.usecases.show_pr_usecase import ShowPrUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class GithubWritesController:
    """JSON-RPC `agent.push`, `agent.pr.open`, `agent.pr.show`, `agent.pr.close`, `agent.comment` and
    `agent.issue.open` (modules.md)."""

    def __init__(
        self,
        push: PushOwnBranchUseCase,
        open_pr: OpenPrUseCase,
        post_comment: PostCommentUseCase,
        open_issue: OpenIssueUseCase,
        show_pr: ShowPrUseCase,
        close_pr: ClosePrUseCase,
    ) -> None:
        self._push = push
        self._open_pr = open_pr
        self._post_comment = post_comment
        self._open_issue = open_issue
        self._show_pr = show_pr
        self._close_pr = close_pr

    def agent_push(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._push.execute(PushBranchRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_pr_open(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._open_pr.execute(OpenPullRequestRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_pr_show(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._show_pr.execute(params["number"])
        return Response.ok(presenter.message, presenter.to_data())

    def agent_pr_close(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._close_pr.execute(ClosePullRequestRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_comment(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._post_comment.execute(PostCommentRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_issue_open(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._open_issue.execute(OpenIssueRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
