import logging
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.sessions.models.requests.advance_stop_request import AdvanceStopRequest
from celestia.modules.sessions.usecases.advance_stop_usecase import AdvanceStopUseCase
from celestia.modules.sessions.usecases.fakes import (
    FakeProcess,
    FakeRecords,
    FakeRegistry,
    FakeStops,
    FakeTmux,
)
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import (
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.pane_end_line import FINISHED_REASONS
from celestia.shared.domain.types.session_verdict import END_REASONS
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PID = 48211
PO = make_session("po", Role.PO, "s-po", PID, display_name="Nahida", window_id="@7", compactions=2)


class Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def _stop(mode=ShutdownMode.STOP, **step_changes) -> Shutdown:
    values = {
        "agent_id": "po",
        "phase": ShutdownPhase.NOTICE,
        "noticed_at": NOW,
    } | step_changes
    return Shutdown(stopping=True, started_at=NOW, sessions=(SessionShutdown(**values),), mode=mode)


def _target(shutdown=None, stops=None, registry=None, process=None, clock=None, tmux=None, records=None):
    return AdvanceStopUseCase(
        stops or FakeStops(shutdown),
        registry or FakeRegistry([PO]),
        records or FakeRecords(),
        process or FakeProcess(),
        tmux or FakeTmux(),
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
    target = _target(stops=stops, process=process, clock=Clock(NOW + timedelta(seconds=10)))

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
    assert "po: no final save within 180 s before stop" in caplog.text


def test_should_send_the_sigterm_once_when_the_next_tick_runs_too():
    # Arrange
    process = FakeProcess()
    stops = FakeStops(_stop(final_save_at=NOW))
    clock = Clock(NOW + timedelta(seconds=1))
    target = _target(stops=stops, process=process, clock=clock)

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
    target = _target(
        stops=stops,
        registry=registry,
        records=records,
        process=process,
        clock=Clock(NOW + timedelta(seconds=11)),
    )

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
    target = _target(stop, records=records, process=process, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    [ended] = [record for _, record in records.appended]
    assert ended.fields["final_save"] is False


def test_should_wait_for_the_next_tick_when_a_signal_fails():
    # Arrange
    process = FakeProcess(error=FactoryError(ErrorCode.UNKNOWN, "no such process table"))
    stops = FakeStops(_stop(final_save_at=NOW))
    target = _target(stops=stops, process=process, clock=Clock(NOW + timedelta(seconds=1)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert stops.shutdown.session("po").phase is ShutdownPhase.NOTICE


def test_should_finish_the_step_when_the_registry_entry_is_already_gone():
    # Arrange
    stops = FakeStops(_stop())
    target = _target(stops=stops, registry=FakeRegistry(), clock=Clock(NOW + timedelta(seconds=1)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert stops.shutdown.session("po").phase is ShutdownPhase.DONE
    assert stops.shutdown.stopping is False


def test_should_record_the_end_path_beside_the_agent_when_the_session_ends():
    # Arrange
    records = FakeRecords()
    stop = _stop(phase=ShutdownPhase.TERM, term_at=NOW)
    target = _target(stop, records=records, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert [path for path, _ in records.appended] == ["agents/po/sessions.jsonl"]


@pytest.mark.parametrize("reason", sorted(END_REASONS - FINISHED_REASONS - {"lab-destroyed"}))
def test_should_keep_the_pane_and_print_the_end_line_when_a_session_ends(reason):
    # Arrange
    tmux = FakeTmux()
    stop = _stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW, end_reason=reason)
    target = _target(stop, tmux=tmux, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert tmux.killed == []
    assert tmux.printed == [("@7", "s-po", f"session ended {reason} at 2026-11-02T09:00:11Z")]


@pytest.mark.parametrize("reason", sorted(FINISHED_REASONS))
def test_should_close_the_pane_when_the_session_finished_its_work(reason):
    # Arrange
    tmux = FakeTmux()
    stop = _stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW, end_reason=reason)
    target = _target(stop, tmux=tmux, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert tmux.closed == [("@7", "s-po")]
    assert tmux.printed == []


def test_should_close_the_panes_when_the_lab_is_destroyed():
    # Arrange: the ended Dev pane and the Validator's pane both carry their sessions' options.
    dev, validator = "s-dev", "s-validator"
    registry = FakeRegistry([make_session("lab-1-validator", Role.VALIDATOR, validator, PID, window_id="@9")])
    records = FakeRecords()
    for agent_id, session_id in (("lab-1-dev", dev), ("lab-1-validator", validator)):
        records.append(
            f"labs/lab-1/agents/{agent_id}/sessions.jsonl",
            Record.create(
                "runner",
                "session.started",
                f"runner:session:{session_id}:start",
                {"agent_id": agent_id, "session_id": session_id},
                NOW,
            ),
        )
    tmux = FakeTmux(
        session_panes=(
            ("%8", dev, 48211),
            ("%9", validator, PID),
            ("%10", "s-other", 48213),
            ("%11", "", PID),
        )
    )
    stop = _stop(
        agent_id="lab-1-validator",
        mode=ShutdownMode.SESSION,
        phase=ShutdownPhase.TERM,
        final_save_at=NOW,
        term_at=NOW,
        end_reason="lab-destroyed",
    )
    target = _target(
        stop, registry=registry, records=records, tmux=tmux, clock=Clock(NOW + timedelta(seconds=11))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert sorted(tmux.killed) == sorted(["%8", "%9", "%11"])
    assert tmux.printed == []


def test_should_not_close_a_recycled_pane_id_owned_by_another_agent():
    # Arrange: the recorded id `%9` now names a pane the Lab's option and pid do not claim.
    validator = "s-validator"
    registry = FakeRegistry([make_session("lab-1-validator", Role.VALIDATOR, validator, PID, window_id="%9")])
    records = FakeRecords()
    records.append(
        "labs/lab-1/agents/lab-1-validator/sessions.jsonl",
        Record.create(
            "runner",
            "session.started",
            f"runner:session:{validator}:start",
            {"agent_id": "lab-1-validator", "session_id": validator},
            NOW,
        ),
    )
    tmux = FakeTmux(session_panes=(("%9", "s-foreign", 9999),))
    stop = _stop(
        agent_id="lab-1-validator",
        mode=ShutdownMode.SESSION,
        phase=ShutdownPhase.TERM,
        final_save_at=NOW,
        term_at=NOW,
        end_reason="lab-destroyed",
    )
    target = _target(
        stop, registry=registry, records=records, tmux=tmux, clock=Clock(NOW + timedelta(seconds=11))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert tmux.killed == []


def test_should_close_the_lab_panes_when_an_earlier_record_says_crash():
    # Arrange: the step's reason decides; the earlier record only supplies the printed line's text.
    validator = "s-validator"
    registry = FakeRegistry([make_session("lab-1-validator", Role.VALIDATOR, validator, PID, window_id="@9")])
    records = FakeRecords()
    records.append(
        "labs/lab-1/agents/lab-1-validator/sessions.jsonl",
        Record.create(
            "runner",
            "session.started",
            f"runner:session:{validator}:start",
            {"agent_id": "lab-1-validator", "session_id": validator},
            NOW,
        ),
    )
    records.append(
        "labs/lab-1/agents/lab-1-validator/sessions.jsonl",
        Record.create(
            "runner",
            "session.ended",
            f"runner:session:{validator}:end:{registry.sessions()[0].marker}",
            {"agent_id": "lab-1-validator", "session_id": validator, "end_reason": "crash"},
            NOW,
        ),
    )
    tmux = FakeTmux(session_panes=(("%9", validator, PID),))
    stop = _stop(
        agent_id="lab-1-validator",
        mode=ShutdownMode.SESSION,
        phase=ShutdownPhase.TERM,
        final_save_at=NOW,
        term_at=NOW,
        end_reason="lab-destroyed",
    )
    target = _target(
        stop, registry=registry, records=records, tmux=tmux, clock=Clock(NOW + timedelta(seconds=11))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert "%9" in tmux.killed
    assert tmux.printed == []


def test_should_close_the_lab_panes_when_the_registry_entry_is_gone():
    # Arrange: a destroy racing a crash end loses the entry, but the panes' options still name the Lab.
    session_id = "s-validator"
    records = FakeRecords()
    records.append(
        "labs/lab-1/agents/lab-1-validator/sessions.jsonl",
        Record.create(
            "runner",
            "session.started",
            f"runner:session:{session_id}:start",
            {"agent_id": "lab-1-validator", "session_id": session_id},
            NOW,
        ),
    )
    tmux = FakeTmux(session_panes=(("%9", session_id, PID), ("%10", "s-other", 48213)))
    stop = _stop(
        agent_id="lab-1-validator",
        mode=ShutdownMode.SESSION,
        end_reason="lab-destroyed",
    )
    target = _target(
        stop, registry=FakeRegistry(), records=records, tmux=tmux, clock=Clock(NOW + timedelta(seconds=1))
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert tmux.killed == ["%9"]


def test_should_finish_the_step_and_warn_when_a_destroyed_labs_pane_cannot_close(caplog):
    # Arrange
    session_id = "s-validator"
    records = FakeRecords()
    records.append(
        "labs/lab-1/agents/lab-1-validator/sessions.jsonl",
        Record.create(
            "runner",
            "session.started",
            f"runner:session:{session_id}:start",
            {"agent_id": "lab-1-validator", "session_id": session_id},
            NOW,
        ),
    )
    tmux = FakeTmux(
        session_panes=(("%9", session_id, PID),),
        kill_error=FactoryError(ErrorCode.UNKNOWN, "tmux kill-pane failed: server hung"),
    )
    stop = _stop(
        agent_id="lab-1-validator",
        mode=ShutdownMode.SESSION,
        phase=ShutdownPhase.TERM,
        final_save_at=NOW,
        term_at=NOW,
        end_reason="lab-destroyed",
    )
    target = _target(stop, records=records, tmux=tmux, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute(AdvanceStopRequest())

    # Assert
    assert result.ended == ()
    assert "pane %9 was not closed" in caplog.text


def test_should_finish_the_step_and_log_at_debug_when_the_window_is_already_gone(caplog):
    # Arrange
    tmux = FakeTmux(gone={"@7"})
    stops = FakeStops(_stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW))
    records = FakeRecords()
    target = _target(stops=stops, tmux=tmux, records=records, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    with caplog.at_level(logging.DEBUG):
        result = target.execute(AdvanceStopRequest())

    # Assert
    assert result.ended == ("po",)
    assert stops.shutdown.session("po").phase is ShutdownPhase.DONE
    [ended] = [record for _, record in records.appended]
    assert ended.kind == "session.ended"
    assert "window @7 was already gone" in caplog.text


def test_should_finish_the_step_and_warn_when_the_window_cannot_be_closed(caplog):
    # Arrange
    tmux = FakeTmux(print_error=FactoryError(ErrorCode.UNKNOWN, "tmux respawn-pane failed: server hung"))
    stops = FakeStops(_stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW))
    records = FakeRecords()
    target = _target(stops=stops, tmux=tmux, records=records, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute(AdvanceStopRequest())

    # Assert
    assert result.ended == ("po",)
    assert stops.shutdown.session("po").phase is ShutdownPhase.DONE
    assert [record.kind for _, record in records.appended] == ["session.ended"]
    assert "window @7 was not kept" in caplog.text


def test_should_record_the_restart_reason_and_keep_the_step_when_a_restart_step_ends():
    # Arrange
    stops = FakeStops(
        _stop(
            mode=ShutdownMode.RESTART,
            phase=ShutdownPhase.TERM,
            final_save_at=NOW,
            term_at=NOW,
            end_reason="runtime-update",
        )
    )
    records = FakeRecords()
    target = _target(stops=stops, records=records, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    [ended] = [record for _, record in records.appended]
    assert ended.fields["end_reason"] == "runtime-update"
    [step] = stops.shutdown.sessions
    assert step.phase is ShutdownPhase.DONE
    assert stops.shutdown.stopping is True
    assert stops.shutdown.finished_at is None


def test_should_write_a_lab_agents_end_record_in_its_lab_folder_when_the_stop_ends_it():
    # Arrange
    lab = make_session("lab-1-dev", Role.DEV, "s-dev", PID, display_name="Albedo", window_id="@9")
    step = SessionShutdown(agent_id="lab-1-dev", phase=ShutdownPhase.TERM, noticed_at=NOW, term_at=NOW)
    records = FakeRecords()
    target = _target(
        stops=FakeStops(Shutdown(True, NOW, (step,))),
        registry=FakeRegistry([lab]),
        records=records,
        clock=Clock(NOW + timedelta(seconds=11)),
    )

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    [(path, _)] = records.appended
    assert path == "labs/lab-1/agents/lab-1-dev/sessions.jsonl"


def test_should_close_the_tmux_session_when_the_last_step_ends():
    # Arrange
    tmux = FakeTmux()
    clock = Clock(NOW + timedelta(seconds=1))
    target = _target(stops=FakeStops(_stop(final_save_at=NOW)), tmux=tmux, clock=clock)

    # Act
    target.execute(AdvanceStopRequest())
    clock.now = NOW + timedelta(seconds=30)
    target.execute(AdvanceStopRequest())

    # Assert
    assert tmux.ended == 1


def test_should_delete_the_session_record_and_keep_the_tmux_session_when_its_one_step_ends():
    # Arrange
    tmux, stops = (
        FakeTmux(),
        FakeStops(
            _stop(
                mode=ShutdownMode.SESSION,
                phase=ShutdownPhase.TERM,
                final_save_at=NOW,
                term_at=NOW,
                end_reason="lab-destroyed",
            )
        ),
    )
    records = FakeRecords()
    target = _target(stops=stops, tmux=tmux, records=records, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    result = target.execute(AdvanceStopRequest())

    # Assert
    [ended] = [record for _, record in records.appended]
    assert (ended.fields["end_reason"], stops.cleared) == ("lab-destroyed", 1)
    assert (tmux.ended, stops.shutdown) == (0, None)
    assert result.checked == 1


def test_should_keep_the_session_record_until_its_step_is_done_when_the_save_is_still_pending():
    # Arrange
    stops = FakeStops(_stop(mode=ShutdownMode.SESSION, end_reason="lab-destroyed"))
    target = _target(stops=stops, clock=Clock(NOW + timedelta(seconds=10)))

    # Act
    target.execute(AdvanceStopRequest())

    # Assert
    assert (stops.cleared, stops.shutdown.session("po").phase) == (0, ShutdownPhase.NOTICE)


def test_should_signal_every_session_when_the_stop_holds_two_steps():
    # Arrange
    architect = make_session("architect", Role.ARCHITECT, "s-arch", 48212, display_name="Zhongli")
    both = Shutdown(
        stopping=True,
        started_at=NOW,
        sessions=(
            SessionShutdown("po", ShutdownPhase.NOTICE, NOW, final_save_at=NOW),
            SessionShutdown("architect", ShutdownPhase.NOTICE, NOW, final_save_at=NOW),
        ),
    )
    process = FakeProcess()
    target = _target(
        both, registry=FakeRegistry([PO, architect]), process=process, clock=Clock(NOW + timedelta(seconds=1))
    )

    # Act
    result = target.execute(AdvanceStopRequest())

    # Assert
    assert (process.terminated, result.checked) == ([PID, 48212], 2)


def test_should_finish_the_stop_when_a_joined_record_carries_a_done_step_beside_a_live_one():
    # Arrange
    steps = (
        SessionShutdown("lab-1-validator", ShutdownPhase.DONE, NOW, end_reason="lab-destroyed"),
        SessionShutdown("po", ShutdownPhase.TERM, NOW, final_save_at=NOW, term_at=NOW),
    )
    stops = FakeStops(Shutdown(True, NOW, steps))
    registry, records = FakeRegistry([PO]), FakeRecords()
    target = _target(
        stops=stops, registry=registry, records=records, clock=Clock(NOW + timedelta(seconds=11))
    )

    # Act
    result = target.execute(AdvanceStopRequest())

    # Assert
    assert (result.ended, registry.sessions(), stops.shutdown.stopping) == (("po",), [], False)


def test_should_finish_the_step_when_another_tick_already_recorded_that_end():
    # Arrange
    records = FakeRecords()
    earlier = Record.create(
        "runner",
        "session.ended",
        f"runner:session:s-po:end:{PO.marker}",
        {
            "agent_id": "po",
            "session_id": "s-po",
            "end_reason": "crash",
            "compactions": 0,
            "final_save": False,
        },
        NOW,
    )
    records.append("agents/po/sessions.jsonl", earlier)
    stops = FakeStops(_stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW))
    tmux = FakeTmux()
    target = _target(stops=stops, records=records, tmux=tmux, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    result = target.execute(AdvanceStopRequest())

    # Assert
    assert (result.ended, stops.shutdown.stopping) == (("po",), False)
    assert [record.request_id for _, record in records.appended] == [earlier.request_id]
    # The record's own reason and time, not this tick's `stop` at 09:00:11.
    assert tmux.printed == [("@7", "s-po", "session ended crash at 2026-11-02T09:00:00Z")]


class RacingRecords(FakeRecords):
    """One write that another tick won: `find` misses, `append` refuses, then the record is there."""

    def __init__(self):
        super().__init__()
        self.races = 1

    def find_by_request_id(self, path, request_id):
        if self.races > 0:
            return None
        return super().find_by_request_id(path, request_id)

    def append(self, path, record):
        if self.races > 0:
            self.races -= 1
            self._first[(path, record.request_id)] = record
            raise FactoryError(ErrorCode.REQUEST_ID_REUSED, f"{path}: another tick wrote this id")
        return super().append(path, record)


def test_should_finish_the_step_when_another_tick_raced_the_end_record():
    # Arrange
    records = RacingRecords()
    stops = FakeStops(_stop(phase=ShutdownPhase.TERM, final_save_at=NOW, term_at=NOW))
    target = _target(stops=stops, records=records, clock=Clock(NOW + timedelta(seconds=11)))

    # Act
    result = target.execute(AdvanceStopRequest())

    # Assert
    assert (result.ended, stops.shutdown.stopping) == (("po",), False)
