from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.decision import (
    DECISION,
    SILVER_SUBJECT,
    approves_plan,
    approves_silver,
    copy_text,
    decision_fields,
    same_decision,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
COPY_URL = "https://github.com/acme/shop/issues/57#issuecomment-2002"
WORDS = "unlock after 15 min is fine"


def test_should_carry_the_four_fields_and_the_links_when_the_call_names_them():
    # Arrange
    target = decision_fields
    links = {
        "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
        "pr": None,
        "sha": None,
        "work_unit": None,
    }

    # Act
    fields = target("escalation", "Should it unlock?", WORDS, "issue 57", links)

    # Assert
    assert fields == {
        "subject": "escalation",
        "question": "Should it unlock?",
        "user_words": WORDS,
        "where": "issue 57",
        "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
    }


def test_should_leave_out_every_link_the_call_did_not_name():
    # Arrange
    target = decision_fields

    # Act
    fields = target(
        "silver-pr",
        "Merge it?",
        "yes",
        "PR 43",
        {"escalation_id": None, "pr": 43, "sha": "a" * 40, "work_unit": None},
    )

    # Assert
    assert sorted(fields) == ["pr", "question", "sha", "subject", "user_words", "where"]


def test_should_put_the_users_own_words_first_when_the_copy_is_written():
    # Arrange
    target = copy_text

    # Act
    body = target("Should it unlock?", f"{WORDS}\nthanks", "issue 57")

    # Assert
    assert body == (
        "**The User's answer, recorded**\n\n"
        "> unlock after 15 min is fine\n"
        "> thanks\n\n"
        "**Question:** Should it unlock?\n\n"
        "**Said at:** issue 57"
    )


def test_should_match_a_retry_when_only_the_copy_url_differs():
    # Arrange
    fields = decision_fields("escalation", "Should it unlock?", WORDS, "issue 57", {"escalation_id": "e-1"})
    record = Record.create(
        "delivery-manager",
        DECISION,
        "delivery-manager:decision:57",
        {**fields, "copy_url": COPY_URL},
        NOW,
    )
    target = same_decision

    # Act
    same = target(record, "delivery-manager", fields)

    # Assert
    assert same


def test_should_not_match_when_another_agent_or_other_words_came_with_the_same_id():
    # Arrange
    fields = decision_fields("escalation", "Should it unlock?", WORDS, "issue 57", {"escalation_id": "e-1"})
    record = Record.create(
        "delivery-manager",
        DECISION,
        "delivery-manager:decision:57",
        {**fields, "copy_url": COPY_URL},
        NOW,
    )
    target = same_decision
    changed = {**fields, "user_words": "no, only an admin"}

    # Act
    other_agent = target(record, "review-lead", fields)
    other_words = target(record, "delivery-manager", changed)

    # Assert
    assert (other_agent, other_words) == (False, False)


def _plan_record(subject="split", **changes):
    fields = {
        "subject": subject,
        "question": "Approve the Epic 3 plan?",
        "user_words": "yes",
        "where": "https://github.com/acme/shop/pull/51",
        "pr": 51,
        "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "work_unit": "epic-3",
        "copy_url": COPY_URL,
    }
    fields.update(changes)
    return Record.create("po", DECISION, "po:decision:plan-51", fields, NOW)


def test_should_approve_the_plan_when_the_record_names_that_pr_sha_and_unit():
    # Arrange
    target = approves_plan
    record = _plan_record()

    # Act
    result = target((record,), 51, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "epic-3")

    # Assert
    assert result is record


def test_should_approve_a_new_epic_when_the_subject_names_one():
    # Arrange
    target = approves_plan
    record = _plan_record("new-epic")

    # Act
    result = target((record,), 51, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "epic-3")

    # Assert
    assert result is record


def test_should_not_approve_when_another_sha_pr_or_unit_is_named():
    # Arrange
    target = approves_plan
    record = _plan_record()

    # Act
    answers = (
        target((record,), 51, "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d", "epic-3"),
        target((record,), 52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "epic-3"),
        target((record,), 51, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "epic-4"),
    )

    # Assert
    assert answers == (None, None, None)


def test_should_not_approve_a_merge_when_the_subject_is_not_a_plan_answer():
    # Arrange
    target = approves_plan
    records = (_plan_record("silver-pr"), _plan_record("escalation"), _plan_record(None))

    # Act
    answers = tuple(
        target((record,), 51, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "epic-3") for record in records
    )

    # Assert
    assert answers == (None, None, None)


def _silver_record(**changes):
    fields = {
        "subject": SILVER_SUBJECT,
        "question": "Merge the Silver PR?",
        "user_words": "yes, the migration is safe",
        "where": "https://github.com/acme/shop/pull/52#pullrequestreview-1001",
        "pr": 52,
        "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "copy_url": COPY_URL,
    }
    fields.update(changes)
    return Record.create("delivery-manager", DECISION, "delivery-manager:decision:52", fields, NOW)


def test_should_answer_the_record_when_the_silver_pr_and_sha_match():
    # Arrange
    target = approves_silver
    record = _silver_record()

    # Act
    approval = target((record,), 52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345")

    # Assert
    assert approval is record


def test_should_answer_none_when_another_sha_pr_or_subject_is_named():
    # Arrange
    target = approves_silver
    record = _silver_record()

    # Act
    approvals = (
        target((record,), 52, "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"),
        target((record,), 53, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"),
        target((_silver_record(subject="split"),), 52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"),
    )

    # Assert
    assert approvals == (None, None, None)


def test_should_answer_none_when_the_record_is_not_a_decision():
    # Arrange
    target = approves_silver
    other = Record.create("runner", "inbox.item", "runner:user-review:PRR_kwDOA", {"pr": 52}, NOW)

    # Act
    approval = target((other,), 52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345")

    # Assert
    assert approval is None


def test_should_say_what_a_number_means_when_the_reply_is_known():
    # Arrange
    target = copy_text

    # Act
    text = target("Which one?", "2", "issue 57", "Admin unlocks only")

    # Assert
    assert "> 2\n\n**This means:** Admin unlocks only\n\n**Question:** Which one?" in text


@pytest.mark.parametrize(
    ("answers", "approved"),
    [((True,), True), ((False,), False), ((True, False), False), ((False, True), True), ((None,), True)],
)
def test_should_let_the_newest_answer_decide_when_the_user_answered_more_than_once(answers, approved):
    # Arrange: None is a record from before the field, and every such record was an approval.
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    fields = [{} if answer is None else {"approves": answer} for answer in answers]
    plans = [_plan_record(**field) for field in fields]
    silvers = [_silver_record(**field) for field in fields]

    # Act
    plan = approves_plan(plans, 51, sha, "epic-3")
    silver = approves_silver(silvers, 52, sha)

    # Assert
    assert (plan, silver) == ((plans[-1], silvers[-1]) if approved else (None, None))


@pytest.mark.parametrize(("approves", "word"), [(True, "yes"), (False, "no")])
def test_should_say_whether_the_answer_approves_when_the_copy_is_about_a_merge(approves, word):
    # Arrange
    target = copy_text

    # Act
    text = target("Merge it?", "let me look first", "PR 43", approves=approves)

    # Assert
    assert f"**Counts as your approval:** {word}\n\n**Question:** Merge it?" in text


def test_should_keep_a_recorded_no_in_the_fields_when_the_call_names_it():
    # Arrange
    target = decision_fields

    # Act
    fields = target("silver-pr", "Merge it?", "no", "PR 43", {"pr": 43, "sha": "a" * 40, "approves": False})

    # Assert
    assert fields["approves"] is False
