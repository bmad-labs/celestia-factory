import logging
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.sessions.models.requests.confirm_final_save_request import (
    ConfirmFinalSaveRequest,
)
from celestia.modules.sessions.usecases.confirm_final_save_usecase import ConfirmFinalSaveUseCase
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeRegistry, FakeStops
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import agent_dir, record_source
from celestia.shared.domain.rules.session_end import session_end_fields, session_end_request_id
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LATER = NOW + timedelta(seconds=5)
REQUEST = ConfirmFinalSaveRequest("po:final-save:1", "po")
EPIC_REQUEST = ConfirmFinalSaveRequest("delivery-manager:final-save:1", "delivery-manager")
EPIC_NOTE = record_source("handover", agent_id="delivery-manager")
DEV_SESSION_ID = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
DEV_REQUEST = ConfirmFinalSaveRequest("lab-1-dev:final-save:1", "lab-1-dev", DEV_SESSION_ID)
DEV_LOG = f"{agent_dir('lab-1-dev')}/sessions.jsonl"


def _dev_session():
    return make_session("lab-1-dev", Role.DEV, DEV_SESSION_ID, 48211, story_id="4-5")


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


def _target(shutdown=None, now=NOW, records=None, sessions=()):
    return ConfirmFinalSaveUseCase(
        FakeStops(shutdown), records or FakeRecords(), FakeRegistry(sessions), now=lambda: now
    )


def test_should_mark_the_save_when_the_caller_is_in_a_stop():
    # Arrange
    stops = FakeStops(_stop())
    target = ConfirmFinalSaveUseCase(stops, FakeRecords(), FakeRegistry(), now=lambda: LATER)

    # Act
    result = target.execute(REQUEST)

    # Assert
    assert stops.shutdown.session("po").final_save_at == LATER
    assert result.to_data() == {"acknowledged": True}


def test_should_keep_the_first_save_when_the_agent_calls_twice():
    # Arrange
    stops = FakeStops(_stop(final_save_at=LATER))
    target = ConfirmFinalSaveUseCase(stops, FakeRecords(), FakeRegistry(), now=lambda: NOW)

    # Act
    target.execute(REQUEST)

    # Assert
    assert stops.shutdown.session("po").final_save_at == LATER
    assert stops.saves == []


def test_should_answer_acknowledged_when_no_stop_runs():
    # Arrange
    stops = FakeStops()
    target = ConfirmFinalSaveUseCase(stops, FakeRecords(), FakeRegistry())

    # Act
    result = target.execute(REQUEST)

    # Assert
    assert result.to_data() == {"acknowledged": True}
    assert stops.saves == []


def test_should_leave_another_agent_step_alone_when_the_caller_has_no_step():
    # Arrange
    stops = FakeStops(_stop(agent_id="architect"))
    target = ConfirmFinalSaveUseCase(stops, FakeRecords(), FakeRegistry(), now=lambda: LATER)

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


def test_should_record_story_end_when_a_dev_session_saves_with_no_stop_in_progress():
    # Arrange
    entry = _dev_session()
    records = FakeRecords()
    target = _target(records=records, sessions=[entry], now=LATER)

    # Act
    target.execute(DEV_REQUEST)

    # Assert
    [record] = records.records(DEV_LOG)
    assert (record.kind, record.agent) == ("session.ended", "runner")
    assert record.request_id == session_end_request_id(entry)
    assert record.fields == {
        "agent_id": "lab-1-dev",
        "session_id": DEV_SESSION_ID,
        "end_reason": "story-end",
        "compactions": entry.compactions,
        "final_save": True,
    }


def test_should_keep_the_story_end_record_when_the_window_closed_tick_names_the_same_launch():
    # Arrange
    entry = _dev_session()
    records = FakeRecords()
    target = _target(records=records, sessions=[entry], now=LATER)
    target.execute(DEV_REQUEST)

    # Act
    act = lambda: records.append(
        DEV_LOG,
        Record.create(
            "runner",
            "session.ended",
            session_end_request_id(entry),
            session_end_fields(entry, "window-closed", final_save=False),
            LATER,
        ),
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    first = records.find_by_request_id(DEV_LOG, session_end_request_id(entry))
    assert (first.fields["end_reason"], first.fields["final_save"]) == ("story-end", True)


def test_should_write_no_end_when_a_non_dev_session_saves_with_no_stop():
    # Arrange
    po = make_session("po", Role.PO, "po-session", 411, display_name="Nahida")
    records = FakeRecords()
    target = _target(records=records, sessions=[po], now=LATER)

    # Act
    target.execute(REQUEST)

    # Assert
    assert records.appended == []


def test_should_keep_the_stop_save_when_a_dev_session_saves_inside_a_stop():
    # Arrange
    stops = FakeStops(_stop(agent_id="lab-1-dev"))
    records = FakeRecords()
    target = ConfirmFinalSaveUseCase(stops, records, FakeRegistry([_dev_session()]), now=lambda: LATER)

    # Act
    target.execute(DEV_REQUEST)

    # Assert
    assert stops.shutdown.session("lab-1-dev").final_save_at == LATER
    assert records.appended == []


def test_should_write_no_end_when_the_save_names_another_session_of_the_same_agent():
    # Arrange
    entry = _dev_session()
    records = FakeRecords()
    stale = ConfirmFinalSaveRequest(
        "lab-1-dev:final-save:2", "lab-1-dev", "00000000-0000-4000-8000-000000000000"
    )
    target = _target(records=records, sessions=[entry], now=LATER)

    # Act
    target.execute(stale)

    # Assert
    assert records.appended == []


def test_should_keep_the_first_save_when_the_same_session_saves_twice():
    # Arrange
    entry = _dev_session()
    records = FakeRecords()
    target = _target(records=records, sessions=[entry], now=LATER)
    target.execute(DEV_REQUEST)

    # Act
    target.execute(DEV_REQUEST)

    # Assert
    assert len(records.records(DEV_LOG)) == 1


def test_should_write_no_end_when_a_stop_starts_before_the_write():
    # Arrange
    class RacingStops(FakeStops):
        """The stop appears after the caller's first read, as a stop that starts mid-call would."""

        def __init__(self):
            super().__init__()
            self.reads = 0

        def read(self):
            self.reads += 1
            return None if self.reads == 1 else _stop(agent_id="lab-1-dev")

    records = FakeRecords()
    target = ConfirmFinalSaveUseCase(
        RacingStops(), records, FakeRegistry([_dev_session()]), now=lambda: LATER
    )

    # Act
    target.execute(DEV_REQUEST)

    # Assert
    assert records.appended == []
