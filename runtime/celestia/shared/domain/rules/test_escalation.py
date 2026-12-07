from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_status import EscalationStatus
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import (
    ELLIPSIS,
    ESCALATION_LABEL,
    QUESTION_TITLE_LIMIT,
    EscalationAsk,
    closed_record,
    deadline_after,
    default_used_record,
    escalations_from,
    issue_url,
    may_escalate,
    open_silver_escalations,
    opened_record,
    same_ask,
    silver_escalations,
)
from celestia.shared.domain.types.github_repo import GitHubRepo

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
REPO = GitHubRepo("acme", "shop")
DEADLINE = datetime(2026, 11, 3, 9, 0, tzinfo=UTC)
ASK = EscalationAsk(
    question="Should a locked account unlock by itself after 15 minutes, or only by an admin?",
    context="PR 42 failed review 5 times. The Lab built a timer:\n```py\nif attempts >= 5: lock_until = now + delta\n```",
    options=("Unlock after 15 minutes", "Admin unlocks only"),
    recommendation="Unlock after 15 minutes",
    default="Story 1-2 waits; other Stories go on",
    default_safe=False,
    deadline=DEADLINE,
)
LINKS = {"story_id": "1-2", "pr": 42, "sha": None, "help_id": None}


def _opened(**extra) -> Record:
    fields = {
        "issue": 57,
        "escalation_kind": "rescue",
        "question": ASK.question,
        "context": ASK.context,
        "options": list(ASK.options),
        "recommendation": ASK.recommendation,
        "default": ASK.default,
        "default_safe": False,
        "deadline": "2026-11-03T09:00:00Z",
        **extra,
    }
    return Record.create("delivery-manager", "escalation.opened", "dm:escalation:1", fields, NOW)


def test_should_keep_the_issue_title_on_one_line_when_the_question_is_short():
    # Arrange
    ask = EscalationAsk(
        question="Raise the budget,\nor wait?",
        context="x",
        options=("a", "b"),
        recommendation="a",
        default="a",
        default_safe=True,
        deadline=DEADLINE,
    )

    # Act
    title = ask.title()

    # Assert
    assert title == "Raise the budget, or wait?"


def test_should_cut_the_issue_title_when_the_question_is_longer_than_the_limit():
    # Arrange
    ask = EscalationAsk(
        question="x" * 300,
        context="x",
        options=("a", "b"),
        recommendation="a",
        default="a",
        default_safe=True,
        deadline=DEADLINE,
    )

    # Act
    title = ask.title()

    # Assert
    assert len(title) == QUESTION_TITLE_LIMIT
    assert title.endswith(ELLIPSIS)


def test_should_put_what_happened_first_and_quote_the_code_when_the_body_is_written():
    # Arrange
    target = ASK

    # Act
    body = target.body()

    # Assert
    assert body.startswith("**What happened**\n\nPR 42 failed review 5 times.")
    assert "```py\nif attempts >= 5: lock_until = now + delta\n```" in body
    assert body.index("**What I need**") < body.index("**Options**")
    assert body.index("**Options**") < body.index("**Recommendation**")
    assert "- Unlock after 15 minutes\n- Admin unlocks only" in body
    assert "**Default if you do not answer by 2026-11-03T09:00:00Z**" in body
    assert "Story 1-2 waits; other Stories go on (not safe: the work waits for you)" in body


def test_should_call_a_safe_default_safe_when_the_body_is_written():
    # Arrange
    ask = EscalationAsk(
        question="Raise the budget, or wait?",
        context="The day is spent.",
        options=("Raise the budget", "Wait"),
        recommendation="Raise the budget",
        default="Wait for tomorrow",
        default_safe=True,
        deadline=DEADLINE,
    )

    # Act
    body = ask.body()

    # Assert
    assert "Wait for tomorrow (safe: the Factory uses it)" in body


@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (Role.DELIVERY_MANAGER, True),
        (Role.REVIEW_LEAD, True),
        (Role.OPERATIONS_DIRECTOR, True),
        (Role.PO, False),
        (Role.ARCHITECT, False),
        (Role.DEV, False),
        (Role.VALIDATOR, False),
    ],
)
def test_should_allow_only_the_three_roles_to_ask_the_user_when_the_role_is_checked(role, allowed):
    # Arrange
    target = may_escalate

    # Act
    answer = target(role)

    # Assert
    assert answer is allowed


def test_should_use_twenty_four_hours_when_the_call_names_no_deadline():
    # Arrange
    target = deadline_after

    # Act
    deadline = target(NOW, None)

    # Assert
    assert deadline == NOW + timedelta(hours=24)


def test_should_use_the_hours_the_call_names_when_it_states_them():
    # Arrange
    target = deadline_after

    # Act
    deadline = target(NOW, 2)

    # Assert
    assert deadline == NOW + timedelta(hours=2)


def test_should_write_the_fr17_fields_and_the_links_when_the_opening_record_is_built():
    # Arrange
    target = opened_record

    # Act
    record = target(ASK, "delivery-manager", "dm:escalation:1", 57, NOW, "rescue", LINKS)

    # Assert
    assert (record.kind, record.agent) == ("escalation.opened", "delivery-manager")
    assert record.fields["issue"] == 57
    assert record.fields["deadline"] == "2026-11-03T09:00:00Z"
    assert record.fields["story_id"] == "1-2"
    assert record.fields["pr"] == 42
    assert "sha" not in record.fields
    assert "help_id" not in record.fields
    assert ESCALATION_LABEL == "factory:escalation"


def test_should_keep_the_open_and_close_of_an_escalation_apart_when_the_log_is_read():
    # Arrange
    opened = _opened()
    answered = Record.create(
        "delivery-manager",
        "escalation.answered",
        "dm:answer:1",
        {"escalation_id": opened.id, "decision_id": "d"},
        NOW,
    )
    used = Record.create(
        "runner",
        "escalation.default-used",
        "runner:escalation-default:1",
        {"escalation_id": opened.id, "default": "Story 1-2 waits", "awake_hours": 24.0},
        NOW,
    )

    # Act
    escalation = escalations_from([opened, answered, used])[0]

    # Assert
    assert escalation.status is EscalationStatus.ANSWERED
    assert escalation.answer == answered
    assert escalation.default_used == used


def test_should_skip_a_damaged_line_when_the_log_holds_one():
    # Arrange
    damaged = Record.create(
        "delivery-manager",
        "escalation.opened",
        "dm:escalation:broken",
        {"issue": "not a number", "escalation_kind": "rescue"},
        NOW,
    )
    target = [damaged, _opened()]

    # Act
    escalations = escalations_from(target)

    # Assert
    assert [escalation.question for escalation in escalations] == [ASK.question]


def test_should_answer_no_escalation_when_every_line_is_damaged():
    # Arrange
    damaged = Record.create("delivery-manager", "escalation.opened", "dm:escalation:broken", {}, NOW)

    # Act
    escalations = escalations_from([damaged])

    # Assert
    assert escalations == ()


def test_should_write_the_safe_default_used_when_the_deadline_passed():
    # Arrange
    escalation = escalations_from([_opened()])[0]
    target = default_used_record

    # Act
    record = target(escalation, 24.0, "runner:escalation-default:1", NOW)

    # Assert
    assert (record.kind, record.agent) == ("escalation.default-used", "runner")
    assert record.fields == {
        "escalation_id": escalation.id,
        "default": "Story 1-2 waits; other Stories go on",
        "awake_hours": 24.0,
    }


def test_should_name_the_escalation_and_the_outcome_when_the_close_record_is_built():
    # Arrange
    escalation = escalations_from([_opened()])[0]
    target = closed_record

    # Act
    record = target(escalation, "delivery-manager", "Story 1-2 re-dispatched", "dm:close:1", NOW)

    # Assert
    assert (record.kind, record.agent) == ("escalation.closed", "delivery-manager")
    assert record.fields == {
        "escalation_id": escalation.id,
        "outcome": "Story 1-2 re-dispatched",
    }


def test_should_find_the_same_ask_when_a_retry_comes_with_the_same_words():
    # Arrange
    record = opened_record(ASK, "delivery-manager", "dm:escalation:1", 57, NOW, "rescue", LINKS)
    target = same_ask

    # Act
    answer = target(record, ASK, "delivery-manager", "rescue", LINKS)

    # Assert
    assert answer


def test_should_refuse_a_reused_request_id_when_the_words_changed():
    # Arrange
    record = opened_record(ASK, "delivery-manager", "dm:escalation:1", 57, NOW, "rescue", LINKS)
    other = EscalationAsk(
        question="Another question?",
        context=ASK.context,
        options=ASK.options,
        recommendation=ASK.recommendation,
        default=ASK.default,
        default_safe=ASK.default_safe,
        deadline=ASK.deadline,
    )
    target = same_ask

    # Act
    answer = target(record, other, "delivery-manager", "rescue", LINKS)

    # Assert
    assert not answer


def test_should_compose_the_issue_page_when_the_record_holds_the_number():
    # Arrange
    target = issue_url

    # Act
    url = target(REPO, 57)

    # Assert
    assert url == "https://github.com/acme/shop/issues/57"


def _silver(issue: int, pr: int, sha: str, closed: bool = False) -> list[Record]:
    """One runner-opened `silver-review` Escalation of that PR, closed when the test ends it."""
    opened = Record.create(
        "runner",
        "escalation.opened",
        f"runner:grade-escalation:{pr}:{sha[:12]}",
        {
            "issue": issue,
            "escalation_kind": "silver-review",
            "question": f"Approve merging PR {pr}? It is Silver.",
            "context": "One flag.",
            "options": ["Approve the merge", "Send it back to the Lab"],
            "recommendation": "Read every flag.",
            "default": "The PR waits; no merge runs.",
            "default_safe": True,
            "deadline": "2026-11-03T09:00:00Z",
            "pr": pr,
            "sha": sha,
        },
        NOW,
    )
    if not closed:
        return [opened]
    return [
        opened,
        Record.create(
            "runner",
            "escalation.closed",
            f"runner:silver-closed:{opened.id}:closed",
            {"escalation_id": opened.id, "outcome": "PR closed"},
            NOW,
        ),
    ]


def _rescue(issue: int, pr: int) -> list[Record]:
    """One DM-opened `rescue` Escalation of that PR: not a Silver question."""
    return [
        Record.create(
            "delivery-manager",
            "escalation.opened",
            f"delivery-manager:escalation:rescue-{issue}",
            {
                "issue": issue,
                "escalation_kind": "rescue",
                "question": "The build is stuck. How should I go on?",
                "context": "One attempt failed.",
                "options": ["Retry", "Stop"],
                "recommendation": "Retry",
                "default": "The Story waits.",
                "default_safe": True,
                "deadline": "2026-11-03T09:00:00Z",
                "pr": pr,
            },
            NOW,
        )
    ]


def _agent_silver(issue: int, pr: int, sha: str) -> list[Record]:
    """One DM-opened `silver-review` Escalation: the opener, not the runner, closes it."""
    opened = _silver(issue, pr, sha)
    return [Record.create("delivery-manager", opened[0].kind, opened[0].request_id, opened[0].fields, NOW)]


def test_should_answer_only_the_open_silver_escalations_of_the_pr():
    # Arrange
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    records = [*_silver(61, 51, sha), *_silver(61, 52, "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d")]
    records += _rescue(62, 51)

    # Act
    found = open_silver_escalations(records, 51)

    # Assert
    assert [escalation.pr for escalation in found] == [51]
    assert [escalation.issue for escalation in found] == [61]


def test_should_name_every_silver_record_of_the_pr_including_a_closed_one():
    # Arrange
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    records = [*_silver(84, 51, sha, closed=True), *_silver(89, 51, sha), *_rescue(88, 51)]

    # Act
    found = silver_escalations(records, 51)

    # Assert
    assert [escalation.issue for escalation in found] == [84, 89]


def test_should_leave_an_agents_silver_escalation_to_its_opener():
    # Arrange
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    records = [*_silver(61, 51, sha), *_agent_silver(62, 51, sha)]

    # Act
    found = open_silver_escalations(records, 51)

    # Assert
    assert [escalation.issue for escalation in found] == [61]


def test_should_ignore_a_closed_silver_escalation_of_the_pr():
    # Arrange
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    records = _silver(61, 51, sha, closed=True)

    # Act
    found = open_silver_escalations(records, 51)

    # Assert
    assert found == ()
