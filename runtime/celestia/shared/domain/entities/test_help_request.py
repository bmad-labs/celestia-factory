from datetime import UTC, datetime, timedelta

from celestia.shared.domain.entities.help_request import HelpRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_status import HelpStatus
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.types.awake_duration import AwakeDuration

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def _opened(**changes):
    fields = {
        "step": "lab",
        "helpers": ["lab-1-validator"],
        "blocked": "The e2e test cannot log in.",
        "tried": "Seeded users from fixtures; all get 401.",
        "looked": ["architecture §5: no seed user named"],
        "options": ["Create a seed user", "Use the validator's"],
        "recommendation": "Use the validator's seed user.",
    }
    return Record.create("lab-1-dev", "help.opened", "lab-1-dev:help:0001", fields | changes, NOW)


def _reply(reply, minutes=None, when=NOW):
    fields = {"help_id": "0199a6f0-0100-7000-8000-000000000100", "reply": reply, "text": "words"}
    if minutes is not None:
        fields["wait_minutes"] = minutes
    return Record.create("lab-1-validator", "help.replied", f"reply:{reply}:{minutes}", fields, when)


def test_should_read_open_and_its_five_fields_when_the_opening_record_is_the_only_one():
    # Arrange
    opened = _opened()

    # Act
    target = HelpRequest.of(opened)

    # Assert
    assert target.status is HelpStatus.OPEN
    assert target.is_open
    assert target.step is HelpStep.LAB
    assert target.helpers == ("lab-1-validator",)
    assert target.requester == "lab-1-dev"
    assert target.ask_fields() == {
        "blocked": "The e2e test cannot log in.",
        "tried": "Seeded users from fixtures; all get 401.",
        "looked": ["architecture §5: no seed user named"],
        "options": ["Create a seed user", "Use the validator's"],
        "recommendation": "Use the validator's seed user.",
    }


def test_should_read_answered_when_a_helper_answers():
    # Arrange
    opened = _opened()

    # Act
    target = HelpRequest.of(opened, [_reply("answer")])

    # Assert
    assert target.status is HelpStatus.ANSWERED
    assert not target.is_open


def test_should_read_moved_up_when_the_step_closed():
    # Arrange
    opened = _opened()
    moved = Record.create(
        "runner",
        "help.moved-up",
        "runner:help-move:0100",
        {"help_id": opened.id, "reason": "timeout", "next_help_id": "0199a6f0-0101-7000-8000-000000000101"},
        NOW,
    )

    # Act
    target = HelpRequest.of(opened, moved_up=moved)

    # Assert
    assert target.status is HelpStatus.MOVED_UP
    assert not target.is_open


def test_should_keep_the_five_minute_step_when_no_wait_reply_came():
    # Arrange
    target = HelpRequest.of(_opened())

    # Act
    base, length = target.deadline_base, target.deadline_length

    # Assert
    assert base == NOW
    assert length == timedelta(minutes=5)


def test_should_restart_the_clock_at_the_wait_when_a_helper_asks_for_more_minutes():
    # Arrange
    waited_at = NOW + timedelta(minutes=3)
    target = HelpRequest.of(_opened(), [_reply("wait", 10, waited_at)])

    # Act
    base, length = target.deadline_base, target.deadline_length

    # Assert
    assert base == waited_at
    assert length == timedelta(minutes=10)
    assert target.is_open


def test_should_expire_only_on_awake_time_when_the_mac_slept():
    # Arrange
    target = HelpRequest.of(_opened())

    # Act
    asleep = target.step_expired(AwakeDuration(timedelta(minutes=1).total_seconds()))
    awake = target.step_expired(AwakeDuration(timedelta(minutes=5).total_seconds()))

    # Assert
    assert asleep is False
    assert awake is True


def test_should_name_the_first_request_as_the_root_when_the_step_has_a_parent():
    # Arrange
    opened = _opened()

    # Act
    first = HelpRequest.of(opened)
    later = HelpRequest.of(_opened(parent_id="0199a6f0-0100-7000-8000-000000000100"))

    # Assert
    assert first.root_id == opened.id
    assert later.root_id == "0199a6f0-0100-7000-8000-000000000100"
