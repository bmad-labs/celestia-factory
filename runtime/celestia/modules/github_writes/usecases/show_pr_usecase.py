from celestia.modules.github_writes.models.presenters.pull_request_text_presenter import (
    PullRequestTextPresenter,
)
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.rules.review_findings import review_findings


class ShowPrUseCase:
    """`agent.pr.show`: read one PR for an Agent, because no Agent has a GitHub login.

    The Review Lead judges the text of a Proposal or a design PR against its diff, so the text comes from
    GitHub and never from the Agent who asks for the review. The open findings say what still blocks the
    merge, and who wrote last says who is next. The Role is checked by `may_call`.
    """

    def __init__(self, github: GitHubApi) -> None:
        self._github = github

    def execute(self, number: int) -> PullRequestTextPresenter:
        state = self._github.read_pr(number)
        findings = review_findings(self._github.review_threads(number), self._github.bot_login())
        return PullRequestTextPresenter(state, tuple(finding for finding in findings if not finding.settled))
