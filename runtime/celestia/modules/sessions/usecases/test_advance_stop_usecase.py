import logging
from datetime import UTC, datetime, timedelta

from celestia.modules.sessions.models.requests.advance_stop_request import AdvanceStopRequest
from celestia.modules.sessions.usecases.advance_stop_usecase import AdvanceStopUseCase
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRecords, FakeRegistry, FakeStops
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownPhase
from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PID = 48211
PO = make_session("po", Role.PO, "s-po", PID, display_name="Nahida", compactions=2)


class Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def _stop(**step_changes) -> Shutdown:
    values = {
        "agent_id": "po",
        "phase": ShutdownPhase.NOTICE,
        "noticed_at": NOW,
    } | step_changes
    return Shutdown(stopping=True, started_at=NOW, sessions=(SessionShutdown(**values),))


def _target(shutdown=None, registry=None, process=None, clock=None):
    return AdvanceStopUseCase(
        FakeStops(shutdown),
        registry or FakeRegistry([PO]),
        FakeRecords(),
        process or FakeProcess(),
        now=clock or Clock(),
    )


def test_should_do_nothing_when_no_stop_is_recorded():
    # Arrange
    process = FakeProcess()
    target = _target(process=process)

    # Act
    result = target.execute(AdvanceStopRequest())

    # Assert
    assert (result.checked, process.terminated) == (0, [])


def test_should_do_nothing_when_the_stop_already_finished():
    # Arrange
    shutdown = Shutdown(stopping=False, started_at=NOW, finished_at=NOW)
    process = FakeProcess()
    target = _target(shutdown, process=process)

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert process.terminated == []


def test_should_wait_for_the_final_save_when_the_timeout_has_not_run_out():
    # Arrange
    clock = Clock(NOW + timedelta(seconds=10))
    process = FakeProcess()
    target = _target(_stop(), process=process, clock=clock)

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert process.terminated == []


def test_should_send_sigterm_when_the_agent_saved_its_work():
    # Arrange
    process = FakeProcess()
    stops = FakeStops(_stop(final_save_at=NOW + timedelta(seconds=5)))
    target = AdvanceStopUseCase(
        stops, FakeRegistry([PO]), FakeRecords(), process, now=Clock(NOW + timedelta(seconds=10))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert process.terminated == [PID]
    assert stops.shutdown.session("po").phase is ShutdownPhase.TERM


def test_should_send_sigterm_and_log_the_missed_save_when_the_timeout_runs_out(caplog):
    # Arrange
    process = FakeProcess()
    target = _target(_stop(), process=process, clock=Clock(NOW + timedelta(seconds=181)))

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(AdvanceStopRequest())

    # Assert
    assert process.terminated == [PID]
    assert "no final save within 180 s" in caplog.text


def test_should_send_the_sigterm_once_when_the_next_tick_runs_too():
    # Arrange
    process = FakeProcess()
    stops = FakeStops(_stop(final_save_at=NOW))
    clock = Clock(NOW + timedelta(seconds=1))
    target = AdvanceStopUseCase(stops, FakeRegistry([PO]), FakeRecords(), process, now=clock)

    # Act
    target.execute(AdvanceStopRequest())
    clock.now = NOW + timedelta(seconds=2)
    target.execute(AdvanceStopRequest())

    # Assert
    assert process.terminated == [PID]


def test_should_wait_the_grace_before_the_sigkill_when_sigterm_was_sent():
    # Arrange
    process, registry = FakeProcess(), FakeRegistry([PO])
    stop = _stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW)
    target = _target(stop, registry=registry, process=process, clock=Clock(NOW + timedelta(seconds=5)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert process.killed == []
    assert [session.agent_id for session in registry.sessions()] == ["po"]


def test_should_kill_children_remove_the_registry_entry_and_record_the_end_after_the_grace():
    # Arrange
    process = FakeProcess(children_of={PID: [50000, 50001]})
    registry, records = FakeRegistry([PO]), FakeRecords()
    stops = FakeStops(_stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW))
    target = AdvanceStopUseCase(stops, registry, records, process, now=Clock(NOW + timedelta(seconds=11)))

    # Act
    result = target.execute(AdvanceStopRequest())

    # Assert
    assert process.killed == [PID, 50000, 50001]
    assert registry.sessions() == []
    [ended] = [record for _, record in records.appended]
    assert ended.kind == "session.ended"
    assert ended.fields == {
        "agent_id": "po",
        "session_id": "s-po",
        "end_reason": "stop",
        "compactions": 2,
        "final_save": True,
    }
    assert result.ended == ("po",)
    assert stops.shutdown.stopping is False
    assert stops.shutdown.finished_at == NOW + timedelta(seconds=11)


def test_should_record_the_missed_save_when_the_session_timed_out():
    # Arrange
    process = FakeProcess()
    records = FakeRecords()
    stop = _stop(phase=ShutdownPhase.TERM, term_at=NOW)
    target = AdvanceStopUseCase(
        FakeStops(stop), FakeRegistry([PO]), records, process, now=Clock(NOW + timedelta(seconds=11))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    [ended] = [record for _, record in records.appended]
    assert ended.fields["final_save"] is False


def test_should_wait_for_the_next_tick_when_a_signal_fails():
    # Arrange
    process = FakeProcess(error=FactoryError(ErrorCode.UNKNOWN, "no such process table"))
    stops = FakeStops(_stop(final_save_at=NOW))
    target = AdvanceStopUseCase(
        stops, FakeRegistry([PO]), FakeRecords(), process, now=Clock(NOW + timedelta(seconds=1))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert stops.shutdown.session("po").phase is ShutdownPhase.NOTICE


def test_should_finish_the_step_when_the_registry_entry_is_already_gone():
    # Arrange
    stops = FakeStops(_stop())
    target = AdvanceStopUseCase(
        stops, FakeRegistry(), FakeRecords(), FakeProcess(), now=Clock(NOW + timedelta(seconds=1))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert stops.shutdown.session("po").phase is ShutdownPhase.DONE
    assert stops.shutdown.stopping is False


def test_should_record_the_end_path_beside_the_agent_when_the_session_ends():
    # Arrange
    records = FakeRecords()
    stop = _stop(phase=ShutdownPhase.TERM, term_at=NOW)
    target = AdvanceStopUseCase(
        FakeStops(stop), FakeRegistry([PO]), records, FakeProcess(), now=Clock(NOW + timedelta(seconds=11))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert [path for path, _ in records.appended] == ["agents/po/sessions.jsonl"]
