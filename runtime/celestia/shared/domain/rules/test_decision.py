from datetime import UTC, datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.decision import (
    DECISION,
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
