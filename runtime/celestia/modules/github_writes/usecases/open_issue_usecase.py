from celestia.modules.github_writes.models.presenters.issue_presenter import IssuePresenter
from celestia.modules.github_writes.models.requests.agent_call import refuse_mention
from celestia.modules.github_writes.models.requests.open_issue_request import OpenIssueRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.github_writes import (
    body_for,
    display_name_of,
    may_assign_user,
    outside_action_key,
)
from celestia.shared.domain.types.github_objects import NewIssue
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class OpenIssueUseCase:
    """`agent.issue.open`: one issue of the caller's own key, assigned to the User only when allowed.

    The lookup lists the issues the Factory App opened and returns the one whose body carries this call's
    key, so a retried call returns the issue the first one opened (AD-16).
    """

    def __init__(
        self,
        github: GitHubApi,
        sessions: RegistryRepository,
        config: ConfigRepository,
    ) -> None:
        self._github = github
        self._sessions = sessions
        self._config = config

    def execute(self, request: OpenIssueRequest) -> IssuePresenter:
        if request.assign_user and not may_assign_user(request.role):
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                "Only the Delivery Manager, the Review Lead and the Operations Director assign the User",
            )
        login = self._config.load().factory.user_github_login
        refuse_mention(login, title=request.title, body=request.body)
        key = outside_action_key("issue", request.agent_id, request.request_id)
        existing = self._github.find_issue(key)
        if existing is not None:
            return IssuePresenter(existing.number, existing.url)
        assignee = login if request.assign_user else None
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        body = body_for(request.body, display_name, request.role, request.agent_id, key)
        issue = self._github.open_issue(
            NewIssue(title=request.title, body=body, labels=request.labels, assignee=assignee)
        )
        return IssuePresenter(issue.number, issue.url)
