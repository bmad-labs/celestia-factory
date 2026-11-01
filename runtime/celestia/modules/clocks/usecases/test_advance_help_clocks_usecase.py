from datetime import UTC, datetime, timedelta

from celestia.modules.clocks.models.requests.advance_help_clocks_request import (
    AdvanceHelpClocksRequest,
)
from celestia.modules.clocks.usecases.advance_help_clocks_usecase import AdvanceHelpClocksUseCase
from celestia.modules.help.usecases.fakes import FakeClock, repository
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.rules.help_ladder import HELP_LOG, open_record, requests_from
from celestia.shared.domain.rules.inbox import inbox_log

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
WAITED_AT = NOW + timedelta(minutes=2)


def _bus(log):
    bus = CommandBus()
    bus.register(WakeAgentCommand, lambda command: log.append(command.agent_id))
    return bus


def _seed(records, agent="lab-1-dev", step=HelpStep.LAB, helpers=("lab-1-validator",)):
    fields = {
        "blocked": "The e2e test cannot log in.",
        "tried": "Seeded users; all get 401.",
        "looked": ["architecture §5: no seed user named"],
        "options": ["Create a seed user"],
        "recommendation": "Use the validator's seed user.",
    }
    return records.append(HELP_LOG, open_record(agent, step, helpers, fields, NOW, f"{agent}:help:0001"))


def _wait_reply(records, help_id, minutes=10):
    fields = {
        "help_id": help_id,
        "reply": "wait",
        "text": "Checking with the Architect.",
        "wait_minutes": minutes,
    }
    return records.append(
        HELP_LOG,
        Record.create("lab-1-validator", "help.replied", "lab-1-validator:reply:0001", fields, WAITED_AT),
    )


def test_should_leave_the_request_open_when_its_step_has_not_run_out(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records)
    clock = FakeClock(NOW + timedelta(minutes=4))
    clock.awake = timedelta(minutes=4)
    target = AdvanceHelpClocksUseCase(records, _bus([]), clock)

    # Act
    result = target.execute(AdvanceHelpClocksRequest())

    # Assert
    [request] = requests_from(records.records(HELP_LOG))
    assert request.id == opened.id
    assert request.is_open
    assert result.to_data() == {"woken": []}
    assert clock.asked == [request.opened_at]


def test_should_move_the_request_to_the_dm_when_five_awake_minutes_pass(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records)
    clock = FakeClock(NOW + timedelta(minutes=5))
    clock.awake = timedelta(minutes=5)
    woken = []
    target = AdvanceHelpClocksUseCase(records, _bus(woken), clock)

    # Act
    result = target.execute(AdvanceHelpClocksRequest())

    # Assert
    first, second = requests_from(records.records(HELP_LOG))
    assert first.id == opened.id
    assert first.status == "moved-up"
    assert first.moved_up.agent == "runner"
    assert first.moved_up.fields["reason"] == "timeout"
    assert first.moved_up.fields["next_help_id"] == second.id
    assert second.step == "delivery-manager"
    assert second.parent_id == opened.id
    assert second.requester == "lab-1-dev"
    [item] = records.records(inbox_log("delivery-manager"))
    assert item.fields["ref"] == second.id
    assert woken == ["delivery-manager"]
    assert result.to_data() == {"woken": ["delivery-manager"]}


def test_should_skip_a_sleep_when_the_wall_clock_passed_but_the_awake_time_did_not(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records)
    clock = FakeClock(NOW + timedelta(hours=2))
    clock.awake = timedelta(minutes=1)
    target = AdvanceHelpClocksUseCase(records, _bus([]), clock)

    # Act
    target.execute(AdvanceHelpClocksRequest())

    # Assert
    assert len(requests_from(records.records(HELP_LOG))) == 1


def test_should_wait_for_the_wait_reply_minutes_when_a_helper_asked_for_them(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records)
    _wait_reply(records, opened.id, 20)
    early = FakeClock(NOW + timedelta(minutes=10))
    early.awake = timedelta(minutes=10)
    target = AdvanceHelpClocksUseCase(records, _bus([]), early)

    # Act
    target.execute(AdvanceHelpClocksRequest())

    # Assert
    assert requests_from(records.records(HELP_LOG))[0].is_open
    assert early.asked == [WAITED_AT]


def test_should_move_up_with_wait_expired_when_the_wait_minutes_ran_out(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records)
    _wait_reply(records, opened.id, 10)
    clock = FakeClock(NOW + timedelta(minutes=12))
    clock.awake = timedelta(minutes=10)
    target = AdvanceHelpClocksUseCase(records, _bus([]), clock)

    # Act
    target.execute(AdvanceHelpClocksRequest())

    # Assert
    first = requests_from(records.records(HELP_LOG))[0]
    assert first.status == "moved-up"
    assert first.moved_up.fields["reason"] == "wait-expired"


def test_should_leave_an_answered_request_alone_when_its_step_runs_out(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records)
    fields = {"help_id": opened.id, "reply": "answer", "text": "Use the seed user."}
    records.append(
        HELP_LOG,
        Record.create("lab-1-validator", "help.replied", "lab-1-validator:reply:0002", fields, NOW),
    )
    clock = FakeClock(NOW + timedelta(minutes=30))
    clock.awake = timedelta(minutes=30)
    target = AdvanceHelpClocksUseCase(records, _bus([]), clock)

    # Act
    target.execute(AdvanceHelpClocksRequest())

    # Assert
    assert len(requests_from(records.records(HELP_LOG))) == 1
    assert records.tail(HELP_LOG, 1)[0].kind == "help.replied"


def test_should_ask_the_dm_to_escalate_when_the_higher_step_runs_out(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = _seed(records, "review-lead", HelpStep.HIGHER, ("delivery-manager",))
    clock = FakeClock(NOW + timedelta(minutes=5))
    clock.awake = timedelta(minutes=5)
    woken = []
    target = AdvanceHelpClocksUseCase(records, _bus(woken), clock)

    # Act
    target.execute(AdvanceHelpClocksRequest())

    # Assert
    [request] = requests_from(records.records(HELP_LOG))
    assert request.id == opened.id
    assert request.status == "moved-up"
    assert request.moved_up.fields == {"help_id": opened.id, "reason": "timeout"}
    [item] = records.records(inbox_log("delivery-manager"))
    assert item.fields["item"] == "notice"
    assert item.fields["ref"] == opened.id
    assert woken == ["delivery-manager"]


def test_should_write_the_moved_line_before_the_next_request_when_a_step_runs_out(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records)
    clock = FakeClock(NOW + timedelta(minutes=5))
    clock.awake = timedelta(minutes=5)
    target = AdvanceHelpClocksUseCase(records, _bus([]), clock)

    # Act
    target.execute(AdvanceHelpClocksRequest())

    # Assert
    assert [record.kind for record in records.records(HELP_LOG)] == [
        "help.opened",
        "help.moved-up",
        "help.opened",
    ]
    assert len(records.records(inbox_log("delivery-manager"))) == 1


def test_should_keep_the_move_when_no_wake_handler_is_registered(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    _seed(records)
    clock = FakeClock(NOW + timedelta(minutes=5))
    clock.awake = timedelta(minutes=5)
    target = AdvanceHelpClocksUseCase(records, CommandBus(), clock)

    # Act
    result = target.execute(AdvanceHelpClocksRequest())

    # Assert
    assert result.to_data() == {"woken": []}
    assert requests_from(records.records(HELP_LOG))[0].status == "moved-up"
    assert len(records.records(inbox_log("delivery-manager"))) == 1
