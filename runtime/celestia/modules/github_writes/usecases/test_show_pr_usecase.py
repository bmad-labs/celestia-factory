from dataclasses import replace

from celestia.modules.github_writes.usecases.fakes import FakeGitHub
from celestia.modules.github_writes.usecases.show_pr_usecase import ShowPrUseCase
from celestia.shared.domain.apis.fakes import finding_thread


class TextGitHub(FakeGitHub):
    """A PR whose text and labels GitHub holds."""

    def read_pr(self, number):
        return replace(super().read_pr(number), labels=("Manual",), body="## Built\nThe page.")


def test_should_answer_the_pr_with_its_text_when_an_agent_asks():
    # Arrange
    target = ShowPrUseCase(
        TextGitHub(head_sha="abc123", threads=(finding_thread(1001, settled=True), finding_thread(1002)))
    )

    # Act
    data = target.execute(42).to_data()

    # Assert
    assert data == {
        "pr": 42,
        "url": "https://github.com/acme/shop/pull/42",
        "state": "closed",
        "merged_at": "2026-11-02T08:45:00Z",
        "draft": False,
        "head_sha": "abc123",
        "head": "story/5-9",
        "base": "staging",
        "labels": ["Manual"],
        "title": "5-9: readiness",
        "body": "## Built\nThe page.",
        "open_findings": [
            {
                "comment_id": 1002,
                "url": "https://github.com/acme/shop/pull/42#discussion_r1002",
                "text": "1. [blocking] FR-12: finding 1002",
                "last_writer": "review-lead",
            }
        ],
    }
