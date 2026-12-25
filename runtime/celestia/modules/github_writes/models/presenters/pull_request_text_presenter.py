from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.rules.review_findings import ReviewFinding
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class PullRequestTextPresenter:
    """`data` of `agent.pr.show`: one PR as GitHub holds it now, its text included."""

    state: PullRequestState
    findings: tuple[ReviewFinding, ...] = ()
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {
            "pr": self.state.number,
            "url": self.state.url,
            "state": self.state.state,
            "merged_at": self.state.merged_at,
            "draft": self.state.is_draft,
            "head_sha": self.state.head_sha,
            "head": self.state.head_branch,
            "base": self.state.base_branch,
            "labels": list(self.state.labels),
            "title": self.state.title,
            "body": self.state.body,
            "open_findings": [
                {
                    "comment_id": finding.comment_id,
                    "url": finding.url,
                    "text": finding.text,
                    "last_writer": finding.last_writer,
                }
                for finding in self.findings
            ],
        }
