from datetime import UTC, datetime, timedelta

from celestia.modules.clocks.models.requests.apply_escalation_deadlines_request import (
    ApplyEscalationDeadlinesRequest,
)
from celestia.modules.clocks.usecases.apply_escalation_deadlines_usecase import (
    ApplyEscalationDeadlinesUseCase,
)
from celestia.modules.help.usecases.fakes import FakeClock, repository
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.rules.inbox import inbox_log

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
FIELDS = {
    "issue": 57,
    "escalation_kind": "decision",
    "question": "Raise the budget, or wait?",
    "context": "The day's budget is spent.",
    "options": ["Raise the budget", "Wait"],
    "recommendation": "Raise the budget",
    "default": "Wait for tomorrow",
    "default_safe": True,
    "deadline": "2026-11-03T09:00:00Z",
}


def _seed(records, opener="delivery-manager", **fields) -> Record:
    return records.append(
        ESCALATION_LOG,
        Record.create(
            opener,
            "escalation.opened",
            f"{opener}:escalation:1",
            {**FIELDS, **fields},
            NOW,
        ),
    )


def _bus(log):
    bus = CommandBus()
    bus.register(WakeAgentCommand, lambda command: log.append(command.agent_id))
    return bus


def _target(records, clock, log=()):
    return ApplyEscalationDeadlinesUseCase(records, _bus(log), clock)


def test_should_use_the_safe_default_and_wake_the_opener_when_a_whole_awake_day_passed(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records)
    clock = FakeClock(NOW + timedelta(hours=24))
    clock.awake = timedelta(hours=24)
    woken = []
    target = _target(records, clock, woken)

    # Act
    result = target.execute(ApplyEscalationDeadlinesRequest())

    # Assert
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    assert escalation.status == "default-used"
    assert escalation.default_used.fields == {
        "escalation_id": opened.id,
        "default": "Wait for tomorrow",
        "awake_hours": 24.0,
    }
    [item] = records.records(inbox_log("delivery-manager"))
    assert (item.fields["item"], item.fields["ref"]) == ("notice", opened.id)
    assert woken == ["delivery-manager"]
    assert result.to_data() == {"woken": ["delivery-manager"]}


def test_should_keep_the_default_when_the_mac_slept_through_the_deadline(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records)
    clock = FakeClock(NOW + timedelta(hours=30))
    clock.awake = timedelta(hours=6)
    target = _target(records, clock)

    # Act
    target.execute(ApplyEscalationDeadlinesRequest())

    # Assert
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    assert escalation.status == "open"


def test_should_leave_the_escalation_open_when_its_default_is_not_safe(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records, default_safe=False)
    clock = FakeClock(NOW + timedelta(hours=48))
    clock.awake = timedelta(hours=48)
    woken = []
    target = _target(records, clock, woken)

    # Act
    target.execute(ApplyEscalationDeadlinesRequest())

    # Assert
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    assert escalation.status == "open"
    assert records.records(inbox_log("delivery-manager")) == []
    assert woken == []


def test_should_skip_an_escalation_the_user_already_answered(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records)
    records.append(
        ESCALATION_LOG,
        Record.create(
            "delivery-manager",
            "escalation.answered",
            "delivery-manager:answer:1",
            {"escalation_id": opened.id, "decision_id": "0199a6f0-0300-7000-8000-000000000300"},
            NOW,
        ),
    )
    clock = FakeClock(NOW + timedelta(hours=48))
    clock.awake = timedelta(hours=48)
    target = _target(records, clock)

    # Act
    target.execute(ApplyEscalationDeadlinesRequest())

    # Assert
    [escalation] = escalations_from(records.records(ESCALATION_LOG))
    assert escalation.status == "answered"
    assert records.records(inbox_log("delivery-manager")) == []


def test_should_write_one_default_when_the_loop_runs_again(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records)
    clock = FakeClock(NOW + timedelta(hours=24))
    clock.awake = timedelta(hours=24)
    target = _target(records, clock)
    target.execute(ApplyEscalationDeadlinesRequest())

    # Act
    result = target.execute(ApplyEscalationDeadlinesRequest())

    # Assert
    kinds = [record.kind for record in records.records(ESCALATION_LOG)]
    assert kinds.count("escalation.default-used") == 1
    assert len(records.records(inbox_log("delivery-manager"))) == 1
    assert result.to_data() == {"woken": []}
