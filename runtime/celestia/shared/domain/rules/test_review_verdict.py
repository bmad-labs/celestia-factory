from dataclasses import replace

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.review_verdict import (
    Finding,
    citation_refusal,
    comment_body,
    comment_key,
    comment_text,
    inline_body,
    review_id,
    summary_refusal,
    verdict_item_request_id,
    verdict_item_summary,
    verdict_line,
    verdict_path,
)

SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
LOCK = Finding(
    severity="blocking",
    cites="PRD FR-12 AC2",
    text="The lock never ends; FR-12 AC2 says the User decides the unlock rule.",
    path="src/auth/lock.py",
    line=18,
)
COUNT = Finding(
    severity="should-fix",
    cites="architecture §4.3",
    text="Keep the counter in the session store, not a new table.",
)


def test_should_name_the_verdict_file_of_the_pr_sha_when_the_path_is_computed():
    # Arrange
    target = verdict_path

    # Act
    path = target(42, SHA)

    # Assert
    assert path == f"reviews/42/{SHA}.json"


@pytest.mark.parametrize(
    ("verdict", "findings", "line"),
    [
        ("approve", 0, "Approve."),
        ("send-back", 0, "Send back: earlier comments are still open."),
        ("send-back", 1, "Send back: 1 finding."),
        ("send-back", 2, "Send back: 2 findings."),
    ],
)
def test_should_render_the_verdict_and_the_count_when_the_line_is_built(verdict, findings, line):
    # Arrange
    target = verdict_line

    # Act
    rendered = target(verdict, findings)

    # Assert
    assert rendered == line


@pytest.mark.parametrize(
    ("summary", "verdict", "findings", "refusal"),
    [
        ("Approve.", "approve", 0, None),
        ("Send back: 2 findings.", "send-back", 2, None),
        (
            "Send back: 0 findings.",
            "send-back",
            0,
            "summary: this call's summary is `Send back: earlier comments are still open.`; send that line",
        ),
        ("Send back: earlier comments are still open.", "send-back", 0, None),
        ("Approve. ", "approve", 0, "summary: this call's summary is `Approve.`; send that line"),
        ("Summary is custom.", "approve", 0, "summary: this call's summary is `Approve.`; send that line"),
    ],
)
def test_should_name_the_line_it_expects_when_the_summary_is_checked(summary, verdict, findings, refusal):
    # Arrange
    target = summary_refusal

    # Act
    answer = target(summary, verdict, findings)

    # Assert
    assert answer == refusal


@pytest.mark.parametrize(
    ("findings", "refusal"),
    [
        ([LOCK], None),
        ([LOCK, COUNT], None),
        ([], None),
        (
            [Finding(severity="blocking", cites="", text="No rule held.")],
            (
                "cites: finding 1 names no citation; cite a Blueprint section, a Story criterion or a "
                "failed holdout id"
            ),
        ),
        (
            [LOCK, Finding(severity="suggestion", cites="  ", text="Only spaces.")],
            (
                "cites: finding 2 names no citation; cite a Blueprint section, a Story criterion or a "
                "failed holdout id"
            ),
        ),
    ],
)
def test_should_name_the_finding_without_a_citation_when_every_citation_is_checked(findings, refusal):
    # Arrange
    target = citation_refusal

    # Act
    answer = target(findings)

    # Assert
    assert answer == refusal


def test_should_write_the_findings_number_severity_citation_and_text_when_an_inline_body_is_built():
    # Arrange
    target = inline_body

    # Act
    body = target(1, LOCK)

    # Assert
    assert body == (
        "1. [blocking] PRD FR-12 AC2: The lock never ends; FR-12 AC2 says the User decides the unlock rule."
    )


def test_should_prefix_the_anchor_when_a_lined_finding_becomes_a_pr_comment():
    # Arrange
    target = comment_text

    # Act
    text = target(1, LOCK)

    # Assert
    assert text == (
        "src/auth/lock.py:18\n\n"
        "1. [blocking] PRD FR-12 AC2: The lock never ends; FR-12 AC2 says the User decides the unlock rule."
    )


def test_should_write_the_body_alone_when_a_finding_without_a_line_becomes_a_pr_comment():
    # Arrange
    target = comment_text

    # Act
    text = target(2, COUNT)

    # Assert
    assert (
        text == "2. [should-fix] architecture §4.3: Keep the counter in the session store, not a new table."
    )


def test_should_name_the_file_when_a_finding_before_the_whole_pr_names_a_path_but_no_line():
    # Arrange
    target = comment_text
    finding = Finding(
        severity="should-fix",
        cites="architecture §4.3",
        text="Keep the counter in the session store.",
        path="src/auth/session.py",
    )

    # Act
    text = target(1, finding)

    # Assert
    assert text == (
        "src/auth/session.py\n\n1. [should-fix] architecture §4.3: Keep the counter in the session store."
    )


def test_should_name_the_pr_the_short_sha_the_story_and_the_finding_when_the_key_is_built():
    # Arrange
    target = comment_key

    # Act
    key = target("1-2", 42, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", 2)

    # Assert
    assert key == "review.verdict:1-2:42-3f9a1c2b7d4e#2"


def test_should_end_with_the_canon_marker_when_a_pr_comment_body_is_built():
    # Arrange
    target = comment_body
    text = "2. [should-fix] architecture §4.3: Keep the counter in the session store, not a new table."

    # Act
    body = target(text, "Aether", Role.REVIEW_LEAD, "review-lead", "review.verdict:1-2:42-3f9a1c2b7d4e#2")

    # Assert
    assert body == (
        "**[Aether · Review Lead]**\n\n"
        f"{text}\n\n"
        "<!-- factory-agent=review-lead; key=review.verdict:1-2:42-3f9a1c2b7d4e#2 -->"
    )


def test_should_put_the_marker_first_when_the_text_may_hold_an_unclosed_fence():
    # Arrange
    target = comment_body
    text = "1. [blocking] PRD FR-12 AC2: the sample is\n```\nlock.acquire()"

    # Act
    body = target(text, "Aether", Role.REVIEW_LEAD, "review-lead", "review.verdict:1-2:42-3f9a1c2b7d4e#1")

    # Assert
    assert body == (
        "**[Aether · Review Lead]**\n\n"
        "<!-- factory-agent=review-lead; key=review.verdict:1-2:42-3f9a1c2b7d4e#1 -->\n\n"
        f"{text}"
    )


def test_should_read_the_review_id_from_a_review_url():
    # Arrange
    target = review_id

    # Act
    found = target("https://github.com/acme/shop/pull/42#pullrequestreview-1000")

    # Assert
    assert found == 1000


def test_should_answer_no_review_id_when_the_url_names_no_review():
    # Arrange
    target = review_id

    # Act
    found = target("https://github.com/acme/shop/pull/42")

    # Assert
    assert found is None


def test_should_number_the_finding_and_keep_its_place_when_the_file_records_it():
    # Arrange
    target = COUNT

    # Act
    document = target.recorded(2)

    # Assert
    assert document == {
        "n": 2,
        "severity": "should-fix",
        "cites": "architecture §4.3",
        "text": "Keep the counter in the session store, not a new table.",
    }


def test_should_keep_the_path_and_the_line_when_the_file_records_a_lined_finding():
    # Arrange
    target = LOCK

    # Act
    document = target.recorded(1)

    # Assert
    assert document == {
        "n": 1,
        "path": "src/auth/lock.py",
        "line": 18,
        "severity": "blocking",
        "cites": "PRD FR-12 AC2",
        "text": "The lock never ends; FR-12 AC2 says the User decides the unlock rule.",
    }


def test_should_record_the_thread_id_when_the_runner_read_it_from_the_review():
    # Arrange
    target = Finding(
        severity="blocking",
        cites="PRD FR-12 AC2",
        text="The lock never ends.",
        path="src/auth/lock.py",
        line=18,
        comment_id=1001,
    )

    # Act
    document = target.recorded(1)

    # Assert
    assert document == {
        "n": 1,
        "path": "src/auth/lock.py",
        "line": 18,
        "severity": "blocking",
        "cites": "PRD FR-12 AC2",
        "text": "The lock never ends.",
        "comment_id": 1001,
    }


def test_should_record_no_thread_id_when_the_review_answered_none():
    # Arrange
    target = LOCK

    # Act
    document = target.recorded(1)

    # Assert
    assert "comment_id" not in document


@pytest.mark.parametrize(
    ("verdict", "findings", "line"),
    [
        ("approve", 0, "Review verdict: approve, 0 findings."),
        ("send-back", 1, "Review verdict: send-back, 1 finding."),
        ("send-back", 2, "Review verdict: send-back, 2 findings."),
    ],
)
def test_should_name_the_verdict_and_the_count_when_the_item_summary_is_built(verdict, findings, line):
    # Arrange
    target = verdict_item_summary

    # Act
    rendered = target(verdict, findings)

    # Assert
    assert rendered == line


def test_should_build_a_bounded_stable_key_when_the_item_key_is_built():
    # Arrange
    target = verdict_item_request_id

    # Act
    key = target("4-2", 42, SHA, "send-back", "review-lead:verdict:42:3f9a1c2b7d4e")
    other = target("4-2", 42, SHA, "send-back", "review-lead:verdict:42:3f9a1c2b7d4e:again")

    # Assert
    assert key.startswith(f"runner:verdict:{SHA[:12]}:")
    assert len(key) < 128
    assert key != other


def test_should_record_the_breaking_mark_when_the_finding_has_it():
    # Arrange
    target = replace(COUNT, breaking=True)

    # Act
    document = target.recorded(2)

    # Assert
    assert document["breaking"] is True
