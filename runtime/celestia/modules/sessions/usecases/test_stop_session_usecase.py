import logging
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeRegistry, FakeStops
from celestia.modules.sessions.usecases.stop_session_usecase import StopSessionUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.shutdown import (
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.shutdown_notice import SAVE
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
VALIDATOR = make_session("lab-1-validator", Role.VALIDATOR, "s-val", 48211, display_name="Ganyu")


class Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def _target(registry=None, stops=None, records=None, bus=None, now=None) -> StopSessionUseCase:
    return StopSessionUseCase(
        stops or FakeStops(),
        registry or FakeRegistry([VALIDATOR]),
        records or FakeRecords(),
        bus or FakeBus(),
        now=now or Clock(),
    )


def test_should_record_one_notice_step_when_the_lab_validator_session_exists():
    # Arrange
    stops = FakeStops()
    target = _target(stops=stops)

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    [shutdown] = stops.saves
    assert shutdown == Shutdown(
        stopping=True,
        started_at=NOW,
        sessions=(
            SessionShutdown(
                agent_id="lab-1-validator",
                phase=ShutdownPhase.NOTICE,
                noticed_at=NOW,
                end_reason="lab-destroyed",
            ),
        ),
        mode=ShutdownMode.SESSION,
    )


def test_should_write_one_notice_item_and_ring_the_agent_when_the_step_is_saved():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target(records=records, bus=bus)

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    [(path, item)] = records.appended
    assert path == "labs/lab-1/agents/lab-1-validator/inbox.jsonl"
    assert (item.fields["to"], item.fields["item"]) == ("lab-1-validator", "notice")
    assert item.fields["session_id"] == "s-val"
    assert SAVE in item.fields["summary"]
    [ring] = bus.commands
    assert (ring.agent_id, ring.item) == ("lab-1-validator", "notice")
    assert isinstance(ring, WakeAgentCommand)


def test_should_add_its_step_to_an_open_session_record_when_another_session_stops_too():
    # Arrange
    other = SessionShutdown(
        agent_id="lab-1-dev", phase=ShutdownPhase.NOTICE, noticed_at=NOW, end_reason="story-end"
    )
    stops = FakeStops(Shutdown(True, NOW, (other,), mode=ShutdownMode.SESSION))
    target = _target(stops=stops)

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    [shutdown] = stops.saves
    assert [step.agent_id for step in shutdown.sessions] == ["lab-1-dev", "lab-1-validator"]


@pytest.mark.parametrize("mode", [ShutdownMode.STOP, ShutdownMode.RESTART])
def test_should_join_the_running_record_and_keep_its_other_steps_and_mode(tmp_path, mode):
    # Arrange
    other = SessionShutdown(agent_id="po", phase=ShutdownPhase.NOTICE, noticed_at=NOW, end_reason="stop")
    stops = FakeStops(Shutdown(True, NOW, (other,), mode=mode))
    target = _target(stops=stops)

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    [shutdown] = stops.saves
    assert shutdown.mode is mode
    assert [step.agent_id for step in shutdown.sessions] == ["po", "lab-1-validator"]
    assert shutdown.stopping is True


def test_should_write_nothing_and_ring_nobody_when_the_agent_has_no_session(caplog):
    # Arrange
    stops, records, bus = FakeStops(), FakeRecords(), FakeBus()
    target = _target(registry=FakeRegistry(), stops=stops, records=records, bus=bus)

    # Act
    with caplog.at_level(logging.INFO):
        target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    assert (stops.saves, records.appended, bus.commands) == ([], [], [])
    assert "lab-1-validator: no session to stop" in caplog.text


def test_should_keep_a_step_that_is_past_its_notice_when_the_destroy_comes_again():
    # Arrange
    dying = SessionShutdown(
        "lab-1-validator",
        ShutdownPhase.TERM,
        NOW,
        final_save_at=NOW,
        term_at=NOW,
        end_reason="lab-destroyed",
    )
    stops = FakeStops(Shutdown(True, NOW, (dying,), mode=ShutdownMode.SESSION))
    target = _target(stops=stops)

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    [shutdown] = stops.saves
    assert shutdown.session("lab-1-validator") == dying


def test_should_drop_the_relaunch_when_a_restart_step_is_already_done():
    # Arrange
    from celestia.shared.domain.entities.shutdown import Relaunch

    done = SessionShutdown(
        "lab-1-validator",
        ShutdownPhase.DONE,
        NOW,
        end_reason="runtime-update",
        relaunch=Relaunch(Role.VALIDATOR, "s-val"),
    )
    stops = FakeStops(Shutdown(True, NOW, (done,), mode=ShutdownMode.RESTART))
    target = _target(stops=stops)

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    [shutdown] = stops.saves
    [step] = shutdown.sessions
    assert (step.phase, step.relaunch, shutdown.mode) == (ShutdownPhase.DONE, None, ShutdownMode.RESTART)


def test_should_leave_a_finished_stop_record_as_it_is_when_a_destroy_comes():
    # Arrange
    finished = Shutdown(stopping=False, started_at=NOW, finished_at=NOW)
    stops = FakeStops(finished)
    records, bus = FakeRecords(), FakeBus()
    target = _target(stops=stops, records=records, bus=bus)

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    assert (stops.saves, stops.shutdown, records.appended, bus.commands) == ([], finished, [], [])


def test_should_save_the_step_when_the_notice_cannot_be_written(caplog):
    # Arrange
    records = FakeRecords(error=FactoryError(ErrorCode.INPUT_INVALID, "inbox: the log refused the item"))
    stops = FakeStops()
    target = _target(stops=stops, records=records)

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    assert [step.agent_id for step in stops.shutdown.sessions] == ["lab-1-validator"]
    assert "the stop notice did not reach the session" in caplog.text


def test_should_keep_the_notice_time_and_the_save_when_the_join_finds_a_notice_step():
    # Arrange
    waiting = SessionShutdown(
        "lab-1-validator", ShutdownPhase.NOTICE, NOW, final_save_at=NOW + timedelta(seconds=30)
    )
    stops = FakeStops(Shutdown(True, NOW, (waiting,), mode=ShutdownMode.SESSION))
    target = _target(stops=stops, now=Clock(NOW + timedelta(minutes=3)))

    # Act
    target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    assert stops.shutdown.session("lab-1-validator") == waiting


def test_should_name_the_story_end_in_the_notice_when_the_story_run_ends():
    # Arrange
    records = FakeRecords()
    target = _target(records=records)

    # Act
    target.execute("lab-1-validator", "story-end")

    # Assert
    [(_, item)] = records.appended
    assert item.fields["summary"] == (
        "The Story run is ending. Write your Diary, Agent Memory and a Wiki Proposal, then run "
        "`celestia final-save`."
    )


def test_should_save_the_step_when_the_wake_raises_an_os_error(caplog):
    # Arrange
    stops, bus = FakeStops(), FakeBus()
    bus.failures = [OSError("the doorbell file is gone")]
    target = _target(stops=stops, bus=bus)

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute("lab-1-validator", "lab-destroyed")

    # Assert
    assert [step.agent_id for step in stops.shutdown.sessions] == ["lab-1-validator"]
    assert "the stop notice did not reach the session" in caplog.text
