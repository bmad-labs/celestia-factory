from dataclasses import replace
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
    opened_record,
    place_url,
    reply_target,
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


def test_should_read_the_owner_from_the_obligation_request_key():
    # Act
    owner = reply_target("runner", "runner:obligation:owner:operations-director:item:asmoday-1:escalation")
    runner = reply_target("runner", "runner:escalation:1")
    agent = reply_target("delivery-manager", "dm:escalation:1")

    # Assert
    assert (owner, runner, agent) == ("operations-director", "delivery-manager", "delivery-manager")


def test_should_keep_the_request_id_when_the_escalation_is_rebuilt():
    # Arrange
    opened = _opened()

    # Act
    escalation = escalations_from([opened])[0]

    # Assert
    assert escalation.request_id == "dm:escalation:1"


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


def test_should_follow_the_shared_order_when_the_ask_has_every_field():
    # Arrange
    target = replace(
        ASK,
        work="The Factory builds the sign-in page.",
        steps=("Write the code", "You decide", "Merge the code"),
        current_step=2,
        option_effects=("A locked user waits.", "A locked user asks you."),
        recommended_option=1,
        details="- Record: `r-1`",
    )

    # Act
    body = target.body({"Asked by": "delivery-manager"})

    # Assert
    parts = [
        "**The question**",
        "| Reply | Your choice | What happens |",
        "**Why we recommend reply 1**",
        "**If you do not answer**",
        "```mermaid",
        "**What the Factory was doing**",
        "**The problem**",
        "<details>",
    ]
    places = [body.index(part) for part in parts]
    assert places == sorted(places)
    assert body.startswith(f"**The question**\n\n{ASK.question}\n\n**Your reply**")
    assert "```py\nif attempts >= 5: lock_until = now + delta\n```" in body
    visible, _, block = body.partition("<details>")
    assert "2026-11-03T09:00:00Z" in block
    assert "2026-11-03T09:00:00Z" not in visible
    assert "the time on your Mac" in visible
    assert "- Asked by: `delivery-manager`" in block
    assert "- Record: `r-1`" in block


def test_should_render_an_older_ask_when_it_has_none_of_the_layout_fields():
    # Arrange
    target = ASK

    # Act
    body = target.body()

    # Assert
    assert body.startswith(f"**The question**\n\n{ASK.question}\n\n**Your reply**")
    assert "**The problem**\n\nPR 42 failed review 5 times." in body
    assert "**What the Factory was doing**" not in body
    assert "1. Unlock after 15 minutes\n2. Admin unlocks only" in body
    assert "```mermaid" not in body
    assert "so the work waits for your answer" in body


@pytest.mark.parametrize("field", ["question", "recommendation", "default"])
def test_should_keep_the_parts_below_visible_when_a_text_leaves_a_code_fence_open(field):
    # Arrange
    target = replace(ASK, **{field: "See:\n```py\nlock()"})

    # Act
    body = target.body()

    # Assert
    before, _, _ = body.partition("**The problem**")
    assert before.count("```") == 2


@pytest.mark.parametrize(
    ("default", "shown"),
    [
        ("Run this:\n```sh\nmake", "After that: Run this:\n```sh\nmake\n```\n\nThe Factory does not decide"),
        ("```make", "After that: ```make\n\nThe Factory does not decide"),
    ],
    ids=["an open fence", "a fence mark behind words"],
)
def test_should_keep_the_runner_sentence_out_of_the_code_when_the_default_holds_a_fence(default, shown):
    # Arrange
    target = replace(ASK, default=default)

    # Act
    body = target.body()

    # Assert
    assert shown in body


def test_should_read_the_layout_fields_back_when_the_record_holds_them():
    # Arrange
    ask = replace(
        ASK,
        work="The Factory builds.",
        steps=("Build", "Merge"),
        current_step=1,
        option_effects=("One.", "Two."),
        recommended_option=2,
        details="- Record: `r-1`",
    )
    record = opened_record(ask, "delivery-manager", "dm:escalation:9", 57, NOW, "rescue", {})

    # Act
    [target] = escalations_from([record])

    # Assert
    assert (target.work, target.steps, target.current_step) == (ask.work, ask.steps, ask.current_step)
    assert (target.option_effects, target.recommended_option) == (ask.option_effects, 2)
    assert target.details == ask.details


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
    assert "After that: Wait for tomorrow\n\nThis is safe, so the Factory does it without you." in body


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


def test_should_name_only_the_silver_escalations_of_the_pr():
    # Arrange
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    records = [*_silver(61, 51, sha), *_silver(61, 52, "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d")]
    records += _rescue(62, 51)

    # Act
    found = silver_escalations(records, 51)

    # Assert
    assert [escalation.pr for escalation in found] == [51]
    assert [escalation.issue for escalation in found] == [61]


@pytest.mark.parametrize(
    ("links", "on_pr", "url"),
    [
        ({}, False, "https://github.com/acme/shop/issues/57"),
        ({"pr": 42}, False, "https://github.com/acme/shop/issues/57"),
        ({"pr": 57}, True, "https://github.com/acme/shop/pull/57"),
    ],
)
def test_should_place_a_question_on_its_pr_only_when_the_record_holds_the_pr_number_twice(links, on_pr, url):
    # Arrange
    [target] = escalations_from([_opened(**links)])

    # Act
    place = place_url(REPO, target)

    # Assert
    assert (target.on_pr, place) == (on_pr, url)


def test_should_answer_the_operations_director_when_the_owner_is_a_lab_agent():
    # Arrange
    request_id = "runner:obligation:owner:lab-1-dev:item:1:escalation"

    # Act
    target = reply_target("runner", request_id)

    # Assert
    assert target == "operations-director"
