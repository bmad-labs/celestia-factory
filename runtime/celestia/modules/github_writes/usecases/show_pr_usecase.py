from celestia.modules.github_writes.models.presenters.pull_request_text_presenter import (
    PullRequestTextPresenter,
)
from celestia.shared.domain.apis.github_api import GitHubApi


class ShowPrUseCase:
    """`agent.pr.show`: read one PR for an Agent, because no Agent has a GitHub login.

    The Review Lead judges the text of a Proposal or a design PR against its diff, so the text comes from
    GitHub and never from the Agent who asks for the review. The Role is checked by `may_call`.
    """

    def __init__(self, github: GitHubApi) -> None:
        self._github = github

    def execute(self, number: int) -> PullRequestTextPresenter:
        return PullRequestTextPresenter(self._github.read_pr(number))
