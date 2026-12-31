from datetime import UTC, datetime

import pytest

from celestia.shared.domain.rules.github_watch import (
    blueprint_prs,
    cursor,
    issue_item,
    issues_since,
    last_issue_seen,
    last_seen,
    main_cursor,
    main_moved,
    new_comments,
    new_issues,
    new_reviews,
    plan_cursor,
    plan_reply_item,
    reply_item,
    review_item,
    silver_comment_item,
    silver_cursor,
    silver_last_seen,
    watch_document,
)
from celestia.shared.domain.types.github_objects import IssueComment, PullReview, UserIssue

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
EARLIER = datetime(2026, 11, 2, 8, 30, tzinfo=UTC)
LATER = datetime(2026, 11, 2, 8, 45, tzinfo=UTC)
MAIN = "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912"
DOCUMENT = {
    "issues_since": "2026-11-02T08:00:00Z",
    "escalations": [
        {"issue": 57, "seen_until": "2026-11-02T08:30:00Z"},
        {"issue": 58, "seen_until": "2026-11-02T08:45:00Z"},
    ],
    "silver_prs": [],
    "plan_prs": [{"pr": 51, "seen_until": "2026-11-02T08:40:00Z"}],
    "updated_at": "2026-11-02T08:45:00Z",
}


def _comment(
    number: int = 1003,
    author: str = "octocat",
    created_at: datetime = LATER,
    body: str = "",
) -> IssueComment:
    return IssueComment(
        number, author, created_at, f"https://github.com/acme/shop/issues/57#issuecomment-{number}", body
    )


def test_should_read_the_last_time_of_each_issue_when_the_cursor_is_read():
    # Arrange
    target = cursor

    # Act
    seen = target(DOCUMENT)

    # Assert
    assert seen == {57: EARLIER, 58: LATER}


def test_should_read_no_entry_when_the_cursor_document_is_not_one():
    # Arrange
    documents = [None, {}, {"escalations": "57"}, {"escalations": [{"issue": "57"}, {"issue": 57}]}]

    # Act
    seen = [cursor(document) for document in documents]

    # Assert
    assert seen == [{}, {}, {}, {}]


def test_should_start_the_issue_time_at_now_when_no_cursor_exists():
    # Arrange
    target = issues_since

    # Act
    since = target(None, NOW)

    # Assert
    assert since == NOW


def test_should_write_every_cursor_of_the_watch_document_when_one_moves():
    # Arrange
    target = watch_document

    # Act
    document = target({58: LATER, 57: EARLIER}, {52: EARLIER}, {51: EARLIER}, {83, 81}, EARLIER, MAIN, NOW)

    # Assert
    assert document == {
        "issues_since": "2026-11-02T08:30:00Z",
        "main_sha": MAIN,
        "escalations": [
            {"issue": 57, "seen_until": "2026-11-02T08:30:00Z"},
            {"issue": 58, "seen_until": "2026-11-02T08:45:00Z"},
        ],
        "silver_prs": [{"pr": 52, "seen_until": "2026-11-02T08:30:00Z"}],
        "plan_prs": [{"pr": 51, "seen_until": "2026-11-02T08:30:00Z"}],
        "blueprint_prs": [81, 83],
        "updated_at": "2026-11-02T09:00:00Z",
    }


@pytest.mark.parametrize(
    ("document", "expected"),
    [(None, set()), (DOCUMENT, set()), (DOCUMENT | {"blueprint_prs": [81, 83]}, {81, 83})],
    ids=["no file", "an older release", "this release"],
)
def test_should_read_the_open_blueprint_prs_when_the_file_has_them(document, expected):
    # Arrange
    target = blueprint_prs

    # Act
    numbers = target(document)

    # Assert
    assert numbers == expected


def test_should_write_no_silver_cursor_when_no_silver_pr_waits():
    # Arrange
    target = watch_document

    # Act
    document = target({}, {}, {}, (), EARLIER, MAIN, NOW)

    # Assert
    assert (document["silver_prs"], document["plan_prs"]) == ([], [])


def test_should_answer_only_the_users_comments_when_another_account_also_wrote():
    # Arrange
    comments = [
        _comment(1001, "celestia-factory[bot]"),
        _comment(1002, "octocat"),
        _comment(1003, "OctoCat"),
    ]

    # Act
    fresh = new_comments(comments, "octocat", EARLIER)

    # Assert
    assert [comment.id for comment in fresh] == [1002, 1003]


def test_should_answer_a_comment_at_the_cursor_time_when_github_times_are_whole_seconds():
    # Arrange
    comments = [_comment(1001, created_at=EARLIER), _comment(1002, created_at=LATER)]
    target = new_comments

    # Act
    fresh = target(comments, "octocat", EARLIER)

    # Assert
    assert [comment.id for comment in fresh] == [1001, 1002]


def test_should_answer_every_user_comment_when_no_cursor_was_read():
    # Arrange
    comments = [_comment(1001, created_at=EARLIER), _comment(1002, created_at=LATER)]
    target = new_comments

    # Act
    fresh = target(comments, "octocat", None)

    # Assert
    assert [comment.id for comment in fresh] == [1001, 1002]


def test_should_keep_the_cursor_when_no_comment_is_new():
    # Arrange
    target = last_seen

    # Act
    moment = target((), EARLIER)

    # Assert
    assert moment == EARLIER


def test_should_carry_the_users_words_in_text_when_a_reply_item_is_written():
    # Arrange
    # The User's answer to Silver Escalation #44 (tests/uat/run/2026-12-03-journey/log.md:28).
    words = "yes, approve the merge"
    target = reply_item
    comment = _comment(body=words)

    # Act
    item = target(57, comment, "delivery-manager", NOW)

    # Assert
    assert item.fields["text"] == words
    assert item.fields["ref"] == comment.url
    assert len(item.fields["text"]) <= 4000
    assert item.request_id == "runner:user-reply:1003"


def test_should_send_the_reply_to_the_row_owner_when_the_escalation_is_an_obligation_escalation():
    # Arrange
    target = reply_item
    request_id = "runner:obligation:owner:operations-director:item:asmoday-1:escalation"

    # Act
    item = target(57, _comment(), "runner", NOW, request_id)

    # Assert
    assert item.fields["to"] == "operations-director"


def test_should_write_no_text_when_the_reply_holds_no_words():
    # Arrange
    target = reply_item

    # Act
    item = target(57, _comment(), "delivery-manager", NOW)

    # Assert
    assert item.kind == "inbox.item"
    assert item.agent == "runner"
    assert item.request_id == "runner:user-reply:1003"
    assert item.fields["to"] == "delivery-manager"
    assert item.fields["item"] == "user-reply"
    assert item.fields["ref"] == "https://github.com/acme/shop/issues/57#issuecomment-1003"
    assert item.fields["summary"] == (
        "The User replied on Escalation issue 57. Read the comment, then record the decision."
    )
    assert "text" not in item.fields


def test_should_cut_the_text_at_four_thousand_characters_when_the_words_are_longer():
    # Arrange
    target = reply_item
    words = "x" * 4001

    # Act
    item = target(57, _comment(body=words), "delivery-manager", NOW)

    # Assert
    assert len(item.fields["text"]) == 4000
    assert item.fields["text"] == words[:3999] + "…"
    assert item.fields["text"].endswith("…")


def test_should_keep_every_word_at_the_cap_when_the_body_holds_exactly_four_thousand():
    # Arrange
    target = reply_item
    words = "y" * 4000

    # Act
    item = target(57, _comment(body=words), "delivery-manager", NOW)

    # Assert
    assert item.fields["text"] == words


def test_should_send_the_reply_to_the_delivery_manager_when_the_runner_opened_the_escalation():
    # Arrange
    target = reply_item

    # Act
    item = target(57, _comment(), "runner", NOW)

    # Assert
    assert item.fields["to"] == "delivery-manager"


def test_should_read_the_last_time_of_each_plan_pr_when_the_plan_cursor_is_read():
    # Arrange
    target = plan_cursor

    # Act
    seen = target(DOCUMENT)

    # Assert
    assert seen == {51: datetime(2026, 11, 2, 8, 40, tzinfo=UTC)}


def test_should_read_no_plan_entry_when_the_document_has_none():
    # Arrange
    documents = [None, {}, {"plan_prs": [{"pr": "51"}]}]

    # Act
    seen = [plan_cursor(document) for document in documents]

    # Assert
    assert seen == [{}, {}, {}]


def test_should_point_the_plan_item_at_the_comment_and_send_it_to_the_po():
    # Arrange
    target = plan_reply_item

    # Act
    item = target(51, _comment(), NOW)

    # Assert
    assert item.request_id == "runner:user-reply:1003"
    assert item.fields == {
        "to": "po",
        "item": "user-reply",
        "ref": "https://github.com/acme/shop/issues/57#issuecomment-1003",
        "summary": "The User replied on Plan PR #51. Read the comment, then record the decision.",
    }


def test_should_carry_the_users_words_when_the_plan_reply_item_is_written():
    # Arrange
    target = plan_reply_item

    # Act
    item = target(51, _comment(body="Yes. Unit two is fine; drop unit three."), NOW)

    # Assert
    assert item.fields["text"] == "Yes. Unit two is fine; drop unit three."


def _review(
    review_id: str = "PRR_kwDOA",
    author: str = "octocat",
    submitted_at: datetime = LATER,
    pull_url: str = "https://github.com/acme/shop/pull/52",
    state: str = "APPROVED",
    body: str = "",
) -> PullReview:
    return PullReview(review_id, author, state, submitted_at, pull_url, body)


def test_should_read_the_last_time_of_each_silver_pr_when_the_cursor_is_read():
    # Arrange
    document = {"silver_prs": [{"pr": 52, "seen_until": "2026-11-02T08:30:00Z"}]}
    target = silver_cursor

    # Act
    seen = target(document)

    # Assert
    assert seen == {52: EARLIER}


def test_should_answer_the_users_own_review_when_it_was_submitted_after_the_cursor():
    # Arrange
    reviews = [_review("PRR_kwDOA", "octocat", LATER), _review("PRR_kwDOB", "hubber", LATER)]
    target = new_reviews

    # Act
    fresh = target(reviews, "octocat", EARLIER)

    # Assert
    assert [review.id for review in fresh] == ["PRR_kwDOA"]


def test_should_answer_a_review_at_the_cursor_second_when_github_times_are_whole_seconds():
    # Arrange
    reviews = [_review("PRR_kwDOA", "OctoCat", EARLIER)]
    target = new_reviews

    # Act
    fresh = target(reviews, "octocat", EARLIER)

    # Assert
    assert [review.id for review in fresh] == ["PRR_kwDOA"]


def test_should_answer_no_review_when_another_account_wrote_it():
    # Arrange
    reviews = [_review("PRR_kwDOA", "celestia-factory[bot]", LATER)]
    target = new_reviews

    # Act
    fresh = target(reviews, "octocat", None)

    # Assert
    assert fresh == ()


def test_should_point_the_review_item_at_the_pr_and_send_it_to_the_dm():
    # Arrange
    target = review_item

    # Act
    item = target(52, _review(), NOW)

    # Assert
    assert item.request_id == "runner:user-review:PRR_kwDOA"
    assert item.fields == {
        "to": "delivery-manager",
        "item": "user-review",
        "ref": "https://github.com/acme/shop/pull/52",
        "summary": (
            "The User's review PRR_kwDOA on PR #52 is APPROVED. Read that review, then record the decision."
        ),
    }


def test_should_carry_the_review_body_in_text_when_the_user_reviewed():
    # Arrange
    target = review_item
    body = "Approved, but rename the flag before the next Story."

    # Act
    item = target(52, _review(body=body), NOW)

    # Assert
    assert item.fields["text"] == body
    assert item.fields["item"] == "user-review"
    assert item.fields["ref"] == "https://github.com/acme/shop/pull/52"


def test_should_write_no_text_when_the_review_holds_no_body():
    # Arrange
    target = review_item

    # Act
    item = target(52, _review(), NOW)

    # Assert
    assert "text" not in item.fields


def test_should_tell_two_reviews_of_one_pr_apart_when_their_states_differ():
    # Arrange
    target = review_item

    # Act
    approved = target(52, _review("PRR_kwDOA"), NOW)
    changes = target(52, _review("PRR_kwDOB", state="CHANGES_REQUESTED"), NOW)

    # Assert
    approved_text = (
        "The User's review PRR_kwDOA on PR #52 is APPROVED. Read that review, then record the decision."
    )
    changes_text = (
        "The User's review PRR_kwDOB on PR #52 is CHANGES_REQUESTED. Read that review, then record "
        "the decision."
    )
    assert (approved.fields["summary"], changes.fields["summary"]) == (approved_text, changes_text)
    assert (approved.request_id, changes.request_id) == (
        "runner:user-review:PRR_kwDOA",
        "runner:user-review:PRR_kwDOB",
    )


def test_should_name_the_same_review_when_two_reads_of_it_ask_for_an_item():
    # Arrange
    target = review_item

    # Act
    first, second = target(52, _review(), NOW), target(52, _review(), NOW)

    # Assert
    assert first.request_id == second.request_id == "runner:user-review:PRR_kwDOA"


def test_should_point_the_silver_comment_item_at_the_comment_and_send_it_to_the_dm():
    # Arrange
    target = silver_comment_item

    # Act
    item = target(52, _comment(), NOW)

    # Assert
    assert item.request_id == "runner:user-review:1003"
    assert item.fields == {
        "to": "delivery-manager",
        "item": "user-review",
        "ref": "https://github.com/acme/shop/issues/57#issuecomment-1003",
        "summary": "The User commented on PR #52. Read the comment, then record the decision.",
    }


def test_should_carry_the_comment_words_when_the_silver_comment_item_is_written():
    # Arrange
    target = silver_comment_item
    words = "Approve it, but not the lockfile bump."

    # Act
    item = target(52, _comment(body=words), NOW)

    # Assert
    assert item.fields["text"] == words


def test_should_take_the_newest_of_both_reads_when_the_silver_cursor_moves():
    # Arrange
    target = silver_last_seen

    # Act
    moment = target((_comment(created_at=EARLIER),), (_review(submitted_at=LATER),), EARLIER)

    # Assert
    assert moment == LATER


def test_should_keep_the_cursor_when_neither_read_answered_a_new_message():
    # Arrange
    target = silver_last_seen

    # Act
    moment = target((), (), EARLIER)

    # Assert
    assert moment == EARLIER


def test_should_answer_the_stored_head_when_the_watch_document_holds_one():
    # Arrange
    document = {"main_sha": MAIN}

    # Act
    kept = main_cursor(document)

    # Assert
    assert kept == MAIN


def test_should_answer_no_head_when_the_watch_document_is_missing_or_names_no_sha():
    # Arrange
    documents = (None, {}, {"main_sha": "9d4e0f1"}, {"main_sha": 7})

    # Act
    kept = [main_cursor(document) for document in documents]

    # Assert
    assert kept == [None, None, None, None]


def test_should_answer_no_head_when_the_stored_head_is_all_zero():
    # Arrange
    document = {"main_sha": "0" * 40}

    # Act
    kept = main_cursor(document)

    # Assert
    assert kept is None


@pytest.mark.parametrize(
    ("document", "head", "expected"),
    [
        (None, MAIN, True),
        ({}, MAIN, True),
        ({"main_sha": MAIN}, MAIN, False),
        ({"main_sha": MAIN}, "a" * 40, True),
        ({"main_sha": "9d4e0f1"}, MAIN, True),
        ({"main_sha": 7}, MAIN, True),
        ({"main_sha": "0" * 40}, MAIN, True),
    ],
)
def test_should_answer_whether_main_moved_when_the_stored_cursor_is_compared(document, head, expected):
    # Arrange
    target = main_moved

    # Act
    moved = target(document, head)

    # Assert
    assert moved is expected


def _issue(
    number: int = 63,
    created_at: datetime = LATER,
    excerpt: str = "The login page is blank.",
    factory: bool = False,
    title: str = "Login is blank",
    body: str = "",
):
    return UserIssue(
        number,
        f"https://github.com/acme/shop/issues/{number}",
        title,
        created_at,
        excerpt,
        factory,
        body,
    )


def test_should_answer_each_issue_the_user_filed_after_the_cursor_when_the_watch_reads():
    # Arrange
    target = new_issues

    # Act
    fresh = target(
        (
            _issue(63, LATER),
            _issue(62, EARLIER),
            _issue(61, NOW),
            _issue(60, datetime(2026, 11, 2, 8, 0, tzinfo=UTC)),
        ),
        EARLIER,
    )

    # Assert
    assert [issue.number for issue in fresh] == [63, 62, 61]


def test_should_answer_an_issue_at_the_cursor_second_when_github_times_are_whole_seconds():
    # Arrange
    target = new_issues

    # Act
    fresh = target((_issue(63, LATER),), LATER)

    # Assert
    assert [issue.number for issue in fresh] == [63]


def test_should_drop_an_issue_whose_body_carries_the_factory_marker_when_the_watch_reads():
    # Arrange
    target = new_issues
    report = _issue(64, LATER, "The login flow is ready to try.", factory=True)

    # Act
    fresh = target((report, _issue(63, LATER)), EARLIER)

    # Assert
    assert [issue.number for issue in fresh] == [63]


def test_should_point_the_issue_item_at_the_issue_and_send_it_to_the_dm():
    # Arrange
    target = issue_item

    # Act
    item = target(_issue(body="The login page is blank."), NOW)

    # Assert
    assert item.request_id == "runner:user-issue:63"
    assert item.fields == {
        "to": "delivery-manager",
        "item": "user-issue",
        "ref": "https://github.com/acme/shop/issues/63",
        "summary": (
            "The User filed issue #63: Login is blank. Read it, then ask the PO for a fix Story. — "
            "The login page is blank."
        ),
        "text": "The login page is blank.",
    }


def test_should_carry_the_issue_body_in_text_when_the_issue_item_is_written():
    # Arrange
    target = issue_item
    body = "The login page is blank.\n\nSteps:\n1. open /login\n2. submit an empty form"
    issue = _issue(63, body=body)

    # Act
    item = target(issue, NOW)

    # Assert
    assert item.fields["text"] == body


def test_should_cut_the_summary_to_the_cap_when_the_title_and_body_are_long():
    # Arrange
    target = issue_item
    issue = _issue(63, LATER, "x" * 400)

    # Act
    item = target(issue, NOW)

    # Assert
    assert len(item.fields["summary"]) == 200


def test_should_name_the_newest_issue_when_the_issue_cursor_moves():
    # Arrange
    target = last_issue_seen

    # Act
    seen = target((_issue(63, LATER), _issue(61, NOW)), EARLIER)

    # Assert
    assert seen == NOW


def test_should_keep_the_cursor_when_no_issue_is_new():
    # Arrange
    target = last_issue_seen

    # Act
    seen = target((), EARLIER)

    # Assert
    assert seen == EARLIER


def test_should_count_a_factory_issue_when_the_issue_cursor_moves():
    # Arrange
    target = last_issue_seen

    # Act
    seen = target((_issue(64, NOW, factory=True),), EARLIER)

    # Assert
    assert seen == NOW


def test_should_keep_a_non_empty_excerpt_when_the_title_is_long():
    # Arrange
    target = issue_item
    issue = _issue(63, LATER, "Details here.", title="Login is blank " + "x" * 300)

    # Act
    item = target(issue, NOW)

    # Assert
    assert len(item.fields["summary"]) <= 200
    assert item.fields["summary"].endswith("Details here.")
