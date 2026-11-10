from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.shutdown import (
    Relaunch,
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.role import Role

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LATER = NOW.replace(second=30)


def _step(agent_id: str = "po", **changes) -> SessionShutdown:
    values = {"agent_id": agent_id, "phase": ShutdownPhase.NOTICE, "noticed_at": NOW} | changes
    return SessionShutdown(**values)


def test_should_read_a_notice_step_with_no_save_and_no_signal_when_the_document_round_trips():
    # Arrange
    shutdown = Shutdown(stopping=True, started_at=NOW, sessions=(_step(),))

    # Act
    result = Shutdown.from_document(shutdown.to_document())

    # Assert
    assert (result.stopping, result.finished_at, result.sessions) == (
        True,
        None,
        (_step(),),
    )


def test_should_keep_every_time_and_flag_when_a_finished_stop_round_trips():
    # Arrange
    shutdown = Shutdown(
        stopping=False,
        started_at=NOW,
        sessions=(
            _step(phase=ShutdownPhase.DONE, final_save_at=LATER, term_at=LATER),
            _step("architect", phase=ShutdownPhase.TERM, term_at=LATER),
        ),
        finished_at=LATER,
    )

    # Act
    result = Shutdown.from_document(shutdown.to_document())

    # Assert
    assert result == shutdown
    assert result.session("po").final_save is True


@pytest.mark.parametrize("document", [None, {}, [], "stop", {"started_at": 7}, {"started_at": "soon"}])
def test_should_read_no_stop_when_the_document_does_not_read(document):
    # Arrange
    target = Shutdown

    # Act
    result = target.from_document(document)

    # Assert
    assert result is None


def test_should_skip_a_bad_step_and_keep_the_good_one_when_the_document_is_loaded():
    # Arrange
    document = {
        "stopping": True,
        "mode": "stop",
        "started_at": "2026-11-02T09:00:00Z",
        "sessions": [
            {"agent_id": "po", "phase": "commute", "noticed_at": "2026-11-02T09:00:00Z"},
            {"agent_id": "architect", "phase": "notice", "noticed_at": "2026-11-02T09:00:00Z"},
            "not a step",
        ],
    }

    # Act
    result = Shutdown.from_document(document)

    # Assert
    assert [step.agent_id for step in result.sessions] == ["architect"]


def test_should_replace_the_step_of_one_agent_and_keep_the_others_when_a_session_is_saved():
    # Arrange
    shutdown = Shutdown(stopping=True, started_at=NOW, sessions=(_step("po"), _step("architect")))

    # Act
    result = shutdown.with_session(_step("po", final_save_at=LATER))

    # Assert
    assert [step.agent_id for step in result.sessions] == ["po", "architect"]
    assert result.session("po").final_save_at == LATER
    assert result.session("nobody") is None


def test_should_add_the_step_when_the_agent_was_not_listed_yet():
    # Arrange
    shutdown = Shutdown(stopping=True, started_at=NOW)

    # Act
    result = shutdown.with_session(_step("review-lead"))

    # Assert
    assert [step.agent_id for step in result.sessions] == ["review-lead"]


def test_should_keep_the_mode_and_the_restart_step_when_a_restart_record_round_trips():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            _step(
                end_reason="runtime-update",
                relaunch=Relaunch(Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"),
            ),
        ),
    )

    # Act
    result = Shutdown.from_document(shutdown.to_document())

    # Assert
    assert result == shutdown
    assert (result.mode, result.session("po").end_reason, result.session("po").relaunch) == (
        ShutdownMode.RESTART,
        "runtime-update",
        Relaunch(Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"),
    )


def test_should_keep_the_holdout_flag_of_a_restart_step_when_the_record_round_trips():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            _step(
                end_reason="signal-restart",
                relaunch=Relaunch(Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", True),
            ),
        ),
    )

    # Act
    result = Shutdown.from_document(shutdown.to_document())

    # Assert
    assert result == shutdown
    assert result.session("po").relaunch.holdout_read is True


def test_should_keep_the_holdout_key_absent_when_the_step_names_no_holdout():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(_step(end_reason="signal-restart", relaunch=Relaunch(Role.PO, "s-1")),),
    )

    # Act
    document = shutdown.to_document()

    # Assert
    assert "holdout_read" not in document["sessions"][0]["relaunch"]


def test_should_read_a_record_written_before_modes_existed_as_a_factory_stop():
    # Arrange
    document = {
        "stopping": True,
        "started_at": "2026-11-02T09:00:00Z",
        "sessions": [{"agent_id": "po", "phase": "notice", "noticed_at": "2026-11-02T09:00:00Z"}],
    }

    # Act
    result = Shutdown.from_document(document)

    # Assert
    assert (result.mode, result.session("po").end_reason) == (ShutdownMode.STOP, "stop")


@pytest.mark.parametrize("mode", ["stopping", 7])
def test_should_ignore_the_record_when_its_mode_does_not_read(mode):
    # Arrange
    document = {
        "stopping": True,
        "mode": mode,
        "started_at": "2026-11-02T09:00:00Z",
        "sessions": [{"agent_id": "po", "phase": "notice", "noticed_at": "2026-11-02T09:00:00Z"}],
    }

    # Act
    result = Shutdown.from_document(document)

    # Assert
    assert result is None


def test_should_keep_the_session_mode_and_its_end_reason_when_a_lab_destroy_record_round_trips():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.SESSION,
        sessions=(_step("lab-1-validator", end_reason="lab-destroyed"),),
    )

    # Act
    result = Shutdown.from_document(shutdown.to_document())

    # Assert
    assert result == shutdown
    assert (result.mode, result.session("lab-1-validator").end_reason) == (
        ShutdownMode.SESSION,
        "lab-destroyed",
    )


def test_should_drop_one_step_and_keep_the_rest_when_a_relaunched_session_leaves_the_record():
    # Arrange
    shutdown = Shutdown(
        stopping=True, started_at=NOW, sessions=(_step(), _step("architect")), mode=ShutdownMode.RESTART
    )

    # Act
    result = shutdown.without_session("po")

    # Assert
    assert [step.agent_id for step in result.sessions] == ["architect"]


def test_should_keep_the_fresh_flag_of_an_epic_restart_when_the_record_round_trips():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            _step(
                end_reason="epic-restart",
                relaunch=Relaunch(Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", fresh=True),
            ),
        ),
    )

    # Act
    result = Shutdown.from_document(shutdown.to_document())

    # Assert
    assert result == shutdown
    assert result.session("po").relaunch.fresh is True


def test_should_keep_the_fresh_key_absent_when_the_step_is_not_fresh():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(_step(end_reason="signal-restart", relaunch=Relaunch(Role.PO, "s-1")),),
    )

    # Act
    document = shutdown.to_document()

    # Assert
    assert "fresh" not in document["sessions"][0]["relaunch"]


def test_should_name_the_agents_with_no_save_when_the_stop_reads_its_saving_agents():
    # Arrange
    target = Shutdown(
        stopping=True,
        started_at=NOW,
        sessions=(
            _step("po", final_save_at=LATER),
            _step("architect"),
            _step("delivery-manager", phase=ShutdownPhase.TERM),
            _step("review-lead", phase=ShutdownPhase.DONE),
            _step("operations-director", phase=ShutdownPhase.DONE, final_save_at=LATER),
        ),
    )

    # Act
    result = target.saving

    # Assert
    assert result == ("architect", "delivery-manager")
