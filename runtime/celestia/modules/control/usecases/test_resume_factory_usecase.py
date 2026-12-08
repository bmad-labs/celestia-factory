from datetime import UTC, datetime

from celestia.modules.control.models.requests.resume_factory_request import ResumeFactoryRequest
from celestia.modules.control.usecases.fakes import (
    FakeBus,
    FakeHealth,
    FakePower,
    FakeRegistry,
    FakeSnapshots,
)
from celestia.modules.control.usecases.resume_factory_usecase import ResumeFactoryUseCase
from celestia.modules.sessions.usecases.fakes import FakeRecords
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = make_session("po", Role.PO, "s-po", 48211, display_name="Nahida")
PAUSED = {
    "paused": True,
    "holds": ["review-lead"],
    "updated_at": "2026-11-02T08:00:00Z",
    "paused_at": "2026-11-02T08:00:00Z",
    "pause_reason": "User asked",
}


def _target(snapshots=None, power=None, registry=None, records=None, bus=None):
    return ResumeFactoryUseCase(
        power or FakePower(),
        snapshots or FakeSnapshots(),
        registry or FakeRegistry(),
        records or FakeRecords(),
        bus or FakeBus(),
        FakeHealth(),
        now=lambda: NOW,
        pid=lambda: 48211,
    )


def test_should_clear_the_pause_and_keep_the_holds_when_resume_runs():
    # Arrange
    snapshots = FakeSnapshots({"control.json": PAUSED})
    target = _target(snapshots)

    # Act
    target.execute(ResumeFactoryRequest())

    # Assert
    assert snapshots.documents["control.json"] == {
        "paused": False,
        "holds": ["review-lead"],
        "updated_at": "2026-11-02T09:00:00Z",
    }


def test_should_hold_the_mac_awake_again_when_resume_runs():
    # Arrange
    power = FakePower()
    target = _target(power=power)

    # Act
    target.execute(ResumeFactoryRequest())

    # Assert
    assert power.held == [48211]


def test_should_send_one_notice_to_every_agent_and_ring_it_when_resume_runs():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target(registry=FakeRegistry([SESSION]), records=records, bus=bus)

    # Act
    target.execute(ResumeFactoryRequest())

    # Assert
    [notice] = [record for _, record in records.appended]
    assert (notice.fields["to"], notice.fields["item"]) == ("po", "notice")
    assert notice.request_id == "runner:notice:resume:2026-11-02T09:00"
    assert [command.agent_id for command in bus.commands] == ["po"]


def test_should_answer_running_when_resume_runs():
    # Arrange
    target = _target()

    # Act
    result = target.execute(ResumeFactoryRequest())

    # Assert
    assert result.to_data()["state"] == "running"


def test_should_keep_the_pause_when_another_reason_is_still_open():
    # Arrange
    snapshots = FakeSnapshots(
        {
            "control.json": {
                "paused": True,
                "holds": [],
                "paused_at": "2026-11-02T08:00:00Z",
                "pause_reason": "User asked",
                "pause_reasons": ["User asked", "Claude Code is not logged in."],
            }
        }
    )
    power, records, bus = FakePower(), FakeRecords(), FakeBus()
    target = _target(snapshots, power=power, registry=FakeRegistry([SESSION]), records=records, bus=bus)

    # Act
    result = target.execute(ResumeFactoryRequest(), "Claude Code is not logged in.")

    # Assert
    assert snapshots.documents["control.json"]["paused"] is True
    assert snapshots.documents["control.json"]["pause_reasons"] == ["User asked"]
    assert snapshots.documents["control.json"]["pause_reason"] == "User asked"
    assert (power.held, records.appended, bus.commands) == ([], [], [])
    assert result.to_data()["state"] == "paused"


def test_should_unpause_when_the_named_reason_is_the_last_one():
    # Arrange
    snapshots = FakeSnapshots(
        {
            "control.json": {
                "paused": True,
                "holds": [],
                "paused_at": "2026-11-02T08:00:00Z",
                "pause_reason": "Claude Code is not logged in.",
                "pause_reasons": ["Claude Code is not logged in."],
            }
        }
    )
    target = _target(snapshots)

    # Act
    result = target.execute(ResumeFactoryRequest(), "Claude Code is not logged in.")

    # Assert
    assert snapshots.documents["control.json"]["paused"] is False
    assert "pause_reasons" not in snapshots.documents["control.json"]
    assert result.to_data()["state"] == "running"
