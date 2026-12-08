from datetime import UTC, datetime

from celestia.modules.control.models.requests.pause_factory_request import PauseFactoryRequest
from celestia.modules.control.usecases.fakes import (
    FakeBus,
    FakeHealth,
    FakePower,
    FakeRegistry,
    FakeSnapshots,
)
from celestia.modules.control.usecases.pause_factory_usecase import PauseFactoryUseCase, PauseTerms
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeRecords
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = make_session("po", Role.PO, "s-po", 48211, display_name="Nahida")
OTHER = make_session("architect", Role.ARCHITECT, "s-arch", 48212, display_name="Alhaitham")
RUNNING = {"paused": False, "holds": ["review-lead"], "updated_at": "2026-11-02T08:00:00Z"}


def _target(snapshots=None, power=None, registry=None, records=None, bus=None, health=None):
    return PauseFactoryUseCase(
        power or FakePower(),
        snapshots or FakeSnapshots(),
        registry or FakeRegistry(),
        records or FakeRecords(),
        bus or FakeBus(),
        health or FakeHealth(),
        now=lambda: NOW,
    )


def test_should_record_the_pause_when_pause_runs():
    # Arrange
    snapshots = FakeSnapshots({"control.json": RUNNING})
    target = _target(snapshots)

    # Act
    target.execute(PauseFactoryRequest())

    # Assert
    assert snapshots.documents["control.json"] == {
        "paused": True,
        "holds": ["review-lead"],
        "updated_at": "2026-11-02T09:00:00Z",
        "paused_at": "2026-11-02T09:00:00Z",
        "pause_reason": "User asked",
    }


def test_should_release_the_mac_at_once_when_pause_runs():
    # Arrange
    power = FakePower()
    target = _target(power=power)

    # Act
    target.execute(PauseFactoryRequest())

    # Assert
    assert power.released == 1


def test_should_send_one_notice_to_every_agent_and_ring_it_when_pause_runs():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target(registry=FakeRegistry([SESSION, OTHER]), records=records, bus=bus)

    # Act
    target.execute(PauseFactoryRequest())

    # Assert
    notices = [record for path, record in records.appended]
    assert [(record.fields["to"], record.fields["item"], record.fields["ref"]) for record in notices] == [
        ("po", "notice", "control.json"),
        ("architect", "notice", "control.json"),
    ]
    assert [path for path, _ in records.appended] == [inbox_log("po"), inbox_log("architect")]
    assert [command.agent_id for command in bus.commands] == ["po", "architect"]
    assert all(isinstance(command, WakeAgentCommand) for command in bus.commands)


def test_should_ask_for_no_final_save_when_the_user_pauses():
    # Arrange
    records = FakeRecords()
    target = _target(registry=FakeRegistry([SESSION]), records=records)

    # Act
    target.execute(PauseFactoryRequest())

    # Assert
    [notice] = [record for _, record in records.appended]
    assert notice.fields["summary"] == "The Factory is pausing: finish your current step, then wait."
    assert "final-save" not in notice.fields["summary"]


def test_should_write_one_notice_per_minute_when_pause_runs_twice():
    # Arrange
    records = FakeRecords()
    target = _target(registry=FakeRegistry([SESSION]), records=records)

    # Act
    target.execute(PauseFactoryRequest())
    target.execute(PauseFactoryRequest())

    # Assert
    assert len(records.appended) == 1


def test_should_answer_paused_with_the_health_problems_when_pause_runs():
    # Arrange
    target = _target()

    # Act
    result = target.execute(PauseFactoryRequest())

    # Assert
    assert result.to_data()["state"] == "paused"
    assert result.to_data()["summary"].startswith("Paused.")


def test_should_pause_anyway_when_the_release_fails():
    # Arrange
    power = FakePower(error=FactoryError(ErrorCode.UNKNOWN, "caffeinate refused to end"))
    snapshots = FakeSnapshots()
    target = _target(snapshots=snapshots, power=power)

    # Act
    result = target.execute(PauseFactoryRequest())

    # Assert
    assert result.to_data()["state"] == "paused"
    assert snapshots.documents["control.json"]["paused"] is True


def test_should_record_the_senders_words_when_pause_runs_for_another_reason():
    # Arrange
    snapshots, records, bus = FakeSnapshots(), FakeRecords(), FakeBus()
    target = _target(snapshots, registry=FakeRegistry([SESSION]), records=records, bus=bus)
    terms = PauseTerms("rate-limit", "The plan rate limit was reached.", "Wait for the reset.")

    # Act
    target.execute(PauseFactoryRequest(), terms)

    # Assert
    assert snapshots.documents["control.json"]["pause_reason"] == "The plan rate limit was reached."
    notice = records.appended[0][1]
    assert notice.fields["summary"] == "Wait for the reset."
    assert notice.request_id == "runner:notice:rate-limit:2026-11-02T09:00"


def test_should_keep_the_user_reason_when_a_runner_handover_asks_to_replace_it():
    # Arrange
    snapshots = FakeSnapshots(
        {
            "control.json": {
                "paused": True,
                "holds": [],
                "paused_at": "2026-11-02T08:00:00Z",
                "pause_reason": "User asked",
            }
        }
    )
    target = _target(snapshots)
    terms = PauseTerms(
        "claude-login", "Claude Code is not logged in.", "Wait for the login.", replace_existing=True
    )

    # Act
    target.execute(PauseFactoryRequest(), terms)

    # Assert
    assert snapshots.documents["control.json"]["pause_reason"] == "User asked"


def test_should_keep_the_user_reason_when_a_runner_pause_comes_second():
    # Arrange
    snapshots = FakeSnapshots(
        {
            "control.json": {
                "paused": True,
                "holds": [],
                "paused_at": "2026-11-02T08:00:00Z",
                "pause_reason": "User asked",
            }
        }
    )
    target = _target(snapshots)
    terms = PauseTerms("claude-login", "Claude Code is not logged in.", "Wait for the login.")

    # Act
    target.execute(PauseFactoryRequest(), terms)

    # Assert
    assert snapshots.documents["control.json"]["pause_reason"] == "User asked"


def test_should_overwrite_a_login_reason_when_the_user_pauses_during_it():
    # Arrange
    snapshots = FakeSnapshots(
        {
            "control.json": {
                "paused": True,
                "holds": [],
                "paused_at": "2026-11-02T08:00:00Z",
                "pause_reason": "Claude Code is not logged in.",
            }
        }
    )
    target = _target(snapshots)

    # Act
    target.execute(PauseFactoryRequest())

    # Assert
    assert snapshots.documents["control.json"]["pause_reason"] == "User asked"


def test_should_write_the_same_reason_once_when_the_same_pause_runs_twice():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target(snapshots)
    terms = PauseTerms("claude-login", "Claude Code is not logged in.", "Wait for the login.")

    # Act
    target.execute(PauseFactoryRequest(), terms)
    target.execute(PauseFactoryRequest(), terms)

    # Assert
    assert snapshots.documents["control.json"]["pause_reason"] == "Claude Code is not logged in."


def test_should_keep_the_plan_reason_when_the_login_pauses_second():
    # Arrange
    snapshots = FakeSnapshots(
        {
            "control.json": {
                "paused": True,
                "holds": [],
                "paused_at": "2026-11-02T08:00:00Z",
                "pause_reason": "The plan rate limit was reached.",
            }
        }
    )
    target = _target(snapshots)
    terms = PauseTerms("claude-login", "Claude Code is not logged in.", "Wait for the login.")

    # Act
    target.execute(PauseFactoryRequest(), terms)

    # Assert
    assert snapshots.documents["control.json"]["pause_reason"] == "The plan rate limit was reached."
