from datetime import UTC, datetime, timedelta

from celestia.modules.control.models.requests.stop_factory_request import StopFactoryRequest
from celestia.modules.control.usecases.fakes import FakeBus, FakeHealth, FakeRegistry
from celestia.modules.control.usecases.stop_factory_usecase import StopFactoryUseCase
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeStops
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownMode, ShutdownPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.shutdown_notice import shutdown_notice

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PO = make_session("po", Role.PO, "s-po", 48211, display_name="Nahida")
ARCHITECT = make_session("architect", Role.ARCHITECT, "s-arch", 48212, display_name="Alhaitham")


def _target(registry=None, records=None, bus=None, stops=None):
    return StopFactoryUseCase(
        stops or FakeStops(),
        registry or FakeRegistry(),
        records or FakeRecords(),
        bus or FakeBus(),
        FakeHealth(),
        now=lambda: NOW,
    )


def test_should_record_one_notice_step_per_session_when_stop_runs():
    # Arrange
    stops = FakeStops()
    target = _target(registry=FakeRegistry([PO, ARCHITECT]), stops=stops)

    # Act
    target.execute(StopFactoryRequest())

    # Assert
    shutdown = stops.shutdown
    assert shutdown.stopping is True
    assert [(step.agent_id, step.phase) for step in shutdown.sessions] == [
        ("po", ShutdownPhase.NOTICE),
        ("architect", ShutdownPhase.NOTICE),
    ]
    assert shutdown.finished_at is None


def test_should_send_one_shutdown_notice_to_every_session_and_ring_it_when_stop_runs():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target(registry=FakeRegistry([PO, ARCHITECT]), records=records, bus=bus)

    # Act
    target.execute(StopFactoryRequest())

    # Assert
    notices = [record for _, record in records.appended]
    assert [record.fields["to"] for record in notices] == ["po", "architect"]
    assert {record.fields["item"] for record in notices} == {"notice"}
    assert {record.fields["summary"] for record in notices} == {shutdown_notice("stop")}
    assert [record.request_id for record in notices] == [
        "runner:notice:stop:s-po",
        "runner:notice:stop:s-arch",
    ]
    assert [command.agent_id for command in bus.commands] == ["po", "architect"]


def test_should_put_the_session_id_in_every_stop_notice_when_five_sessions_live():
    # Arrange
    sessions = [
        make_session(role.value, role, f"s-{role.value}", 48211 + index)
        for index, role in enumerate(
            [Role.PO, Role.ARCHITECT, Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR]
        )
    ]
    records = FakeRecords()
    target = _target(registry=FakeRegistry(sessions), records=records)

    # Act
    target.execute(StopFactoryRequest())

    # Assert
    notices = [record for _, record in records.appended]
    assert [record.fields["session_id"] for record in notices] == [session.session_id for session in sessions]


def test_should_answer_stopping_at_once_when_stop_runs():
    # Arrange
    target = _target(registry=FakeRegistry([PO]))

    # Act
    result = target.execute(StopFactoryRequest())

    # Assert
    assert result.to_data()["summary"].startswith("Stopping.")


def test_should_record_a_finished_stop_when_no_session_runs():
    # Arrange
    stops = FakeStops()
    target = _target(stops=stops)

    # Act
    result = target.execute(StopFactoryRequest())

    # Assert
    assert (stops.shutdown.stopping, stops.shutdown.finished_at) == (False, NOW)
    assert result.to_data()["state"] == "stopped"


def test_should_keep_the_finished_stop_record_when_a_retry_finds_no_live_session():
    # Arrange
    ended = SessionShutdown("po", ShutdownPhase.DONE, NOW, term_at=NOW)
    finished = Shutdown(stopping=False, started_at=NOW, sessions=(ended,), finished_at=NOW)
    stops = FakeStops(finished)
    target = _target(registry=FakeRegistry(), stops=stops)

    # Act
    result = target.execute(StopFactoryRequest())

    # Assert
    assert stops.saves == []
    assert stops.shutdown == finished
    assert [step.agent_id for step in stops.shutdown.sessions] == ["po"]
    assert result.to_data()["state"] == "stopped"


def test_should_keep_a_destroy_step_in_flight_when_the_factory_stop_joins_it():
    # Arrange
    dying = SessionShutdown(
        "po",
        ShutdownPhase.TERM,
        NOW,
        final_save_at=NOW,
        term_at=NOW,
        end_reason="lab-destroyed",
    )
    stops = FakeStops(Shutdown(True, NOW, (dying,), mode=ShutdownMode.SESSION))
    target = _target(registry=FakeRegistry([PO, ARCHITECT]), stops=stops)

    # Act
    target.execute(StopFactoryRequest())

    # Assert
    shutdown = stops.shutdown
    assert shutdown.session("po") == dying
    assert (shutdown.mode, shutdown.session("architect").phase) == (ShutdownMode.STOP, ShutdownPhase.NOTICE)


def test_should_keep_the_earlier_notice_time_when_both_steps_notice_the_same_agent():
    # Arrange
    earlier = SessionShutdown("po", ShutdownPhase.NOTICE, NOW - timedelta(minutes=3))
    stops = FakeStops(Shutdown(True, NOW - timedelta(minutes=3), (earlier,), mode=ShutdownMode.SESSION))
    target = _target(registry=FakeRegistry([PO]), stops=stops)

    # Act
    target.execute(StopFactoryRequest())

    # Assert
    assert stops.shutdown.session("po").noticed_at == earlier.noticed_at
