from dataclasses import replace
from datetime import timedelta

import pytest

from celestia.shared.domain.apis.fakes import APP_SLUG, ASKED_AT, finding_thread
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.review_findings import open_finding_refusal, review_findings
from celestia.shared.domain.rules.review_verdict import comment_body
from celestia.shared.domain.types.github_objects import IssueComment, ReviewThread

BOT = f"{APP_SLUG}[bot]"
DEV_MARKER = "<!-- factory-agent=lab-1-dev; key=comment:pr-42:0a1b2c3d4e5f -->"


def _comment(comment_id: int, author: str, body: str, minutes: int = 1) -> IssueComment:
    url = f"https://github.com/acme/shop/pull/42#issuecomment-{comment_id}"
    return IssueComment(comment_id, author, ASKED_AT + timedelta(minutes=minutes), url, body)


def _pr_comment(comment: IssueComment) -> ReviewThread:
    return ReviewThread(f"NODE_{comment.id}", False, False, comment, comment)


@pytest.mark.parametrize("inline", [True, False])
def test_should_list_a_finding_with_its_words_when_the_review_lead_wrote_it(inline):
    # Arrange
    threads = (finding_thread(1001, inline=inline),)
    target = review_findings

    # Act
    [finding] = target(threads, BOT)

    # Assert
    assert (finding.comment_id, finding.inline, finding.settled) == (1001, inline, False)
    assert finding.last_writer == "review-lead"
    assert finding.text == "1. [blocking] FR-12: finding 1001"


@pytest.mark.parametrize(
    "text", ["1. [blocking] FR-12: it locks.", "1. [blocking] FR-12:\n```\nlock()\n```\nIt locks."]
)
def test_should_read_the_finding_when_the_verdict_wrote_it_at_pr_level(text):
    # Arrange
    key = "review.verdict:1-2:42-3f9a1c2b7d4e#2"
    body = comment_body(text, "Neuvillette", Role.REVIEW_LEAD, "review-lead", key)
    target = review_findings

    # Act
    [finding] = target((_pr_comment(_comment(100, BOT, body)),), BOT)

    # Assert
    assert (finding.text, finding.last_writer) == (text, "review-lead")


@pytest.mark.parametrize(
    "thread",
    [
        finding_thread(author="octocat"),
        finding_thread(inline=False, author="octocat"),
        _pr_comment(_comment(7, BOT, f"The PR is ready.\n\n{DEV_MARKER}")),
        _pr_comment(_comment(7, BOT, f"It says: {finding_thread(inline=False).first.body}\n\n{DEV_MARKER}")),
        _pr_comment(_comment(7, APP_SLUG, finding_thread(inline=False).first.body)),
        replace(finding_thread(), first=_comment(1002, BOT, f"Done.\n\n{DEV_MARKER}")),
    ],
)
def test_should_list_nothing_when_the_comment_is_no_finding_of_the_factory(thread):
    # Arrange
    target = review_findings

    # Act
    found = target((thread,), BOT)

    # Assert
    assert found == ()


@pytest.mark.parametrize(("author", "writer"), [(BOT, "lab-1-dev"), ("octocat", "octocat")])
def test_should_name_who_wrote_last_when_an_inline_finding_has_a_reply(author, writer):
    # Arrange
    reply = _comment(1002, author, f"Done in 3f9a1c2.\n\n{DEV_MARKER}")
    target = review_findings

    # Act
    [finding] = target((finding_thread(last=reply),), BOT)

    # Assert
    assert finding.last_writer == writer


def test_should_name_who_wrote_last_when_a_comment_links_the_finding_at_pr_level():
    # Arrange
    finding = finding_thread(100, inline=False)
    answer = _pr_comment(_comment(102, BOT, f"Answer to [this]({finding.first.url}): done\n\n{DEV_MARKER}"))
    other = _pr_comment(_comment(103, "octocat", f"See {finding.first.url}9", minutes=2))
    target = review_findings

    # Act
    [found] = target((finding, answer, other), BOT)

    # Assert
    assert found.last_writer == "lab-1-dev"


def test_should_name_every_open_finding_when_a_merge_is_refused():
    # Arrange
    threads = (finding_thread(1001, settled=True), finding_thread(1002), finding_thread(1003, inline=False))
    target = open_finding_refusal

    # Act
    refusal = target(threads, BOT, 42)

    # Assert
    assert refusal.startswith("PR 42 has 2 open review comment(s): 1002, 1003.")
    assert "#discussion_r1002 the last word is from review-lead" in refusal


def test_should_refuse_nothing_when_every_finding_is_settled():
    # Arrange
    threads = (finding_thread(settled=True), finding_thread(author="octocat"))
    target = open_finding_refusal

    # Act
    refusal = target(threads, BOT, 42)

    # Assert
    assert refusal is None
