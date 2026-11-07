import logging
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.sessions.models.requests.confirm_final_save_request import (
    ConfirmFinalSaveRequest,
)
from celestia.modules.sessions.usecases.confirm_final_save_usecase import ConfirmFinalSaveUseCase
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeStops
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownPhase
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LATER = NOW + timedelta(seconds=5)
REQUEST = ConfirmFinalSaveRequest("po:final-save:1", "po")
EPIC_REQUEST = ConfirmFinalSaveRequest("delivery-manager:final-save:1", "delivery-manager")
EPIC_NOTE = record_source("handover", agent_id="delivery-manager")


def _epic_stop(**step_changes) -> Shutdown:
    values = {
        "agent_id": "delivery-manager",
        "phase": ShutdownPhase.NOTICE,
        "noticed_at": NOW,
        "end_reason": "epic-restart",
    } | step_changes
    return Shutdown(stopping=True, started_at=NOW, sessions=(SessionShutdown(**values),), finished_at=None)


def _note(now: datetime) -> Record:
    return Record.create(
        "delivery-manager", "handover.written", "delivery-manager:handover:epic-6", {"scope": "epic"}, now
    )


def _stop(**step_changes) -> Shutdown:
    values = {"agent_id": "po", "phase": ShutdownPhase.NOTICE, "noticed_at": NOW} | step_changes
    return Shutdown(stopping=True, started_at=NOW, sessions=(SessionShutdown(**values),), finished_at=None)


def _target(shutdown=None, now=NOW, records=None):
    return ConfirmFinalSaveUseCase(FakeStops(shutdown), records or FakeRecords(), now=lambda: now)


def test_should_mark_the_save_when_the_caller_is_in_a_stop():
    # Arrange
    stops = FakeStops(_stop())
    target = ConfirmFinalSaveUseCase(stops, FakeRecords(), now=lambda: LATER)

    # Act
    result = target.execute(REQUEST)

    # Assert
    assert stops.shutdown.session("po").final_save_at == LATER
    assert result.to_data() == {"acknowledged": True}


def test_should_keep_the_first_save_when_the_agent_calls_twice():
    # Arrange
    stops = FakeStops(_stop(final_save_at=LATER))
    target = ConfirmFinalSaveUseCase(stops, FakeRecords(), now=lambda: NOW)

    # Act
    target.execute(REQUEST)

    # Assert
    assert stops.shutdown.session("po").final_save_at == LATER
    assert stops.saves == []


def test_should_answer_acknowledged_when_no_stop_runs():
    # Arrange
    stops = FakeStops()
    target = ConfirmFinalSaveUseCase(stops, FakeRecords())

    # Act
    result = target.execute(REQUEST)

    # Assert
    assert result.to_data() == {"acknowledged": True}
    assert stops.saves == []


def test_should_leave_another_agent_step_alone_when_the_caller_has_no_step():
    # Arrange
    stops = FakeStops(_stop(agent_id="architect"))
    target = ConfirmFinalSaveUseCase(stops, FakeRecords(), now=lambda: LATER)

    # Act
    target.execute(REQUEST)

    # Assert
    assert stops.shutdown.session("architect").final_save_at is None
    assert stops.saves == []


def test_should_refuse_with_cf101_when_the_request_id_is_missing():
    # Arrange
    target = ConfirmFinalSaveRequest

    # Act
    act = lambda: target.from_params({}, Caller(agent_id="po", session_id="s-po"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID


def test_should_log_a_missed_handover_when_an_epic_restart_saves_with_no_epic_note(caplog):
    # Arrange
    target = _target(_epic_stop(), records=FakeRecords())

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(EPIC_REQUEST)

    # Assert
    assert "no Epic Handover Note" in caplog.text


def test_should_log_no_missed_handover_when_the_epic_note_precedes_the_save(caplog):
    # Arrange
    records = FakeRecords()
    records.append(EPIC_NOTE, _note(LATER))
    target = _target(_epic_stop(), records=records)

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(EPIC_REQUEST)

    # Assert
    assert "Handover Note" not in caplog.text


def test_should_keep_an_epic_restart_step_out_of_the_handover_check_when_the_reason_is_another(caplog):
    # Arrange
    target = _target(_stop(), records=FakeRecords())

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(REQUEST)

    # Assert
    assert "Handover Note" not in caplog.text
