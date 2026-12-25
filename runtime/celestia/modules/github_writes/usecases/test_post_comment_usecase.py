from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.github_writes.models.requests.post_comment_request import PostCommentRequest
from celestia.modules.github_writes.usecases.fakes import COMMENT, FakeConfig, FakeGitHub, FakeSessions
from celestia.modules.github_writes.usecases.post_comment_usecase import PostCommentUseCase
from celestia.shared.domain.apis.fakes import finding_thread
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.github_writes import outside_action_key, question_marker
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import Comment as CommentObject
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LEAD = Caller("review-lead", Role.REVIEW_LEAD, "7a1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "delivery-manager:comment:42:1001",
    "target": "pr",
    "number": 42,
    "text": "The Story has no audit criterion.",
}


def _target(github, records=None):
    sessions = FakeSessions(
        (make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid", 4321, display_name="Domain Keeper"),)
    )
    return PostCommentUseCase(github, sessions, records or FakeRecords(), FakeConfig())


def _request(caller=DM, **changes):
    return PostCommentRequest.from_params({**PARAMS, **changes}, caller)


def test_should_comment_on_a_pr_with_the_header_and_the_marker_when_a_plain_comment_runs():
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    result = target.execute(_request())

    # Assert
    assert (result.comment_id, result.url) == (COMMENT.id, COMMENT.url)
    [(number, body, in_reply_to)] = github.commented
    assert (number, in_reply_to) == (42, None)
    assert body.startswith("**[Domain Keeper · Delivery Manager]**\n\nThe Story has no audit criterion.")
    assert body.endswith("-->")
    assert "key=comment:pr-42:" in body


def test_should_look_the_key_up_in_the_issue_comments_when_no_review_thread_is_named():
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    target.execute(_request())

    # Assert
    [(kind, number, key, review_thread)] = github.lookups
    assert (kind, number, review_thread) == ("comment", 42, False)
    assert key.startswith("comment:pr-42:")


def test_should_reply_in_the_review_thread_and_look_it_up_there_when_in_reply_to_is_set():
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    target.execute(_request(in_reply_to=1001))

    # Assert
    [(_, _, _, review_thread)] = github.lookups
    assert review_thread is True
    [(_, _, in_reply_to)] = github.commented
    assert in_reply_to == 1001


def test_should_return_the_existing_comment_and_write_nothing_when_the_lookup_finds_it():
    # Arrange
    existing = CommentObject(1009, "https://github.com/acme/shop/pull/42#discussion_r1009")
    github = FakeGitHub(existing_comment=existing)
    target = _target(github)

    # Act
    result = target.execute(_request())

    # Assert
    assert (result.comment_id, result.url) == (1009, existing.url)
    assert github.commented == []


def test_should_refuse_cf101_when_a_review_thread_reply_names_an_issue():
    # Arrange
    target = PostCommentRequest

    # Act
    act = lambda: target.from_params({**PARAMS, "target": "issue", "in_reply_to": 1001}, DM)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "in_reply_to" in raised.value.message


def test_should_refuse_cf207_when_the_caller_is_outside_every_factory_session():
    # Arrange
    target = PostCommentRequest

    # Act
    act = lambda: target.from_params(PARAMS, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_post_twice_when_two_replies_to_one_thread_use_distinct_request_ids():
    # Arrange
    github = FakeGitHub()
    target = _target(github)
    first = _request(in_reply_to=1001, request_id="delivery-manager:comment:42:1001:1")
    second = _request(in_reply_to=1001, request_id="delivery-manager:comment:42:1001:2")

    # Act
    target.execute(first)
    target.execute(second)

    # Assert
    assert len(github.commented) == 2
    assert [in_reply_to for _, _, in_reply_to in github.commented] == [1001, 1001]
    keys = [key for _, _, key, _ in github.lookups]
    assert keys[0] != keys[1]


def test_should_post_twice_when_two_review_lead_answers_use_distinct_exchange_ids():
    # Arrange
    lead = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")
    github = FakeGitHub()
    target = _target(github)
    first = _request(caller=lead, in_reply_to=1001, request_id="review-lead:comment:42:1001:1")
    second = _request(caller=lead, in_reply_to=1001, request_id="review-lead:comment:42:1001:2")

    # Act
    target.execute(first)
    target.execute(second)

    # Assert
    assert len(github.commented) == 2
    assert [in_reply_to for _, _, in_reply_to in github.commented] == [1001, 1001]
    keys = [key for _, _, key, _ in github.lookups]
    assert keys[0] != keys[1]


def test_should_edit_the_same_comment_when_an_agent_repeats_a_question_without_an_answer():
    # Arrange
    github = FakeGitHub()
    target = _target(github)
    target.execute(_request(question=True))

    # Act
    target.execute(_request(question=True, request_id="delivery-manager:comment:42:again", text="Again?"))

    # Assert
    assert (len(github.commented), len(github.edited)) == (1, 1)
    assert "Again?" in github.issue_comments(42)[0].body
    assert github.assigned[-1] == (42, "phanes")


def test_should_write_nothing_when_one_question_request_is_retried():
    # Arrange
    github = FakeGitHub()
    target = _target(github)
    target.execute(_request(question=True))

    # Act
    target.execute(_request(question=True))

    # Assert
    assert (len(github.commented), github.edited, len(github.assigned)) == (1, [], 1)


def test_should_refuse_cf101_when_a_question_names_a_review_thread():
    # Arrange
    target = PostCommentRequest

    # Act
    act = lambda: target.from_params({**PARAMS, "question": True, "in_reply_to": 1001}, DM)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID


def test_should_refuse_cf101_when_a_question_would_replace_an_open_escalation():
    # Arrange
    github = FakeGitHub()
    fields = {
        "issue": 42,
        "pr": 42,
        "escalation_kind": "rescue",
        "question": "Which rule is right?",
        "context": "Two rules.",
        "options": ["A", "B"],
        "recommendation": "A",
        "default": "Wait",
    }
    opened = Record.create("review-lead", "escalation.opened", "rl:escalation:1", fields, NOW)
    key = outside_action_key("comment", "pr-42", "rl:escalation:1")
    github.write(42, f"Which rule is right?\n\n{question_marker('review-lead', (key,))}")
    target = _target(github, SimpleNamespace(records=lambda path: [opened]))

    # Act
    act = lambda: target.execute(_request(question=True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "Which rule is right?" in raised.value.message
    assert github.commented == []


@pytest.mark.parametrize("target_kind", ["pr", "issue"])
def test_should_refuse_cf101_when_a_comment_that_asks_nothing_mentions_the_user(target_kind):
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    act = lambda: target.execute(_request(target=target_kind, text="@phanes please merge this."))

    # Assert
    with pytest.raises(FactoryError, match="text: the text mentions the User") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (github.lookups, github.commented) == ([], [])


def test_should_post_the_question_when_it_mentions_the_user():
    # Arrange
    github = FakeGitHub()
    target = _target(github)

    # Act
    target.execute(_request(text="@phanes which rule is right?", question=True))

    # Assert
    assert len(github.commented) == 1


@pytest.mark.parametrize("author", ["celestia-factory[bot]", "octocat"])
def test_should_link_the_comment_when_a_comment_at_pr_level_has_no_thread(author):
    # Arrange
    finding = finding_thread(100, inline=False, author=author)
    github = FakeGitHub(threads=(finding,))
    target = _target(github)

    # Act
    target.execute(_request(in_reply_to=100, text="Done in 3f9a1c2."))

    # Assert
    [(_, body, in_reply_to)] = github.commented
    assert in_reply_to is None
    assert f"Answer to [this comment]({finding.first.url}):\n\nDone in 3f9a1c2." in body
    assert github.lookups[0][3] is False


@pytest.mark.parametrize(
    ("inline", "thread", "resolved", "hidden"),
    [(True, 1001, ["NODE_1001"], []), (False, None, [], ["NODE_1001"])],
)
def test_should_reply_and_settle_when_the_review_lead_resolves_a_finding(inline, thread, resolved, hidden):
    # Arrange
    github = FakeGitHub(threads=(finding_thread(inline=inline),))
    target = _target(github)

    # Act
    target.execute(_request(LEAD, resolves=1001, text="The lock ends now."))

    # Assert
    [(_, body, in_reply_to)] = github.commented
    assert ("The lock ends now." in body, in_reply_to) == (True, thread)
    assert (github.resolved, github.hidden) == (resolved, hidden)


def test_should_reply_in_the_thread_when_the_owner_answers_an_inline_finding():
    # Arrange
    github = FakeGitHub(threads=(finding_thread(),))
    target = _target(github)

    # Act
    target.execute(_request(in_reply_to=1001, text="Done in 3f9a1c2."))

    # Assert
    [(_, body, in_reply_to)] = github.commented
    assert ("Answer to" in body, in_reply_to) == (False, 1001)
    assert (github.resolved, github.hidden) == ([], [])


def test_should_reply_to_each_finding_when_one_request_id_settles_two():
    # Arrange
    github = FakeGitHub(threads=(finding_thread(1001), finding_thread(1002)))
    target = _target(github)

    # Act
    target.execute(_request(LEAD, resolves=1001))
    target.execute(_request(LEAD, resolves=1002))

    # Assert
    first, second = (key for _, _, key, _ in github.lookups)
    assert first != second
    assert [thread for _, _, thread in github.commented] == [1001, 1002]


@pytest.mark.parametrize(
    ("inline", "settled", "resolved", "hidden"),
    [(True, False, ["NODE_1001"], []), (False, False, [], ["NODE_1001"]), (True, True, [], [])],
)
def test_should_settle_without_a_second_reply_when_the_first_call_was_cut(inline, settled, resolved, hidden):
    # Arrange
    threads = (finding_thread(inline=inline, settled=settled),)
    github = FakeGitHub(threads=threads, existing_comment=COMMENT)
    target = _target(github)

    # Act
    target.execute(_request(LEAD, resolves=1001))

    # Assert
    assert (github.commented, github.resolved, github.hidden) == ([], resolved, hidden)


@pytest.mark.parametrize("inline", [True, False])
def test_should_leave_the_finding_open_when_the_reply_fails(inline):
    # Arrange
    error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "down")
    github = FakeGitHub(threads=(finding_thread(inline=inline),), comment_error=error)
    target = _target(github)

    # Act
    act = lambda: target.execute(_request(LEAD, resolves=1001))

    # Assert
    with pytest.raises(FactoryError, match="down"):
        act()
    assert (github.resolved, github.hidden) == ([], [])


@pytest.mark.parametrize("threads", [(), (finding_thread(1002),), (finding_thread(author="octocat"),)])
def test_should_refuse_and_write_nothing_when_resolves_names_no_finding(threads):
    # Arrange
    github = FakeGitHub(threads=threads)
    target = _target(github)

    # Act
    act = lambda: target.execute(_request(LEAD, resolves=1001))

    # Assert
    with pytest.raises(FactoryError, match="1001 is no finding") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (github.commented, github.resolved, github.hidden) == ([], [], [])


def test_should_refuse_cf201_when_another_role_resolves_a_finding():
    # Arrange
    target = _request

    # Act
    act = lambda: target(DM, resolves=1001)

    # Assert
    with pytest.raises(FactoryError, match="only the Review Lead") as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED


@pytest.mark.parametrize("changes", [{"target": "issue"}, {"in_reply_to": 1001}, {"question": True}])
def test_should_refuse_cf101_when_resolves_comes_with_another_kind_of_comment(changes):
    # Arrange
    target = _request

    # Act
    act = lambda: target(LEAD, resolves=1001, **changes)

    # Assert
    with pytest.raises(FactoryError, match="resolves") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
