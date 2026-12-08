from datetime import UTC, datetime

from celestia.modules.control.commands.handlers.pause_factory_handler import PauseFactoryHandler
from celestia.modules.control.commands.handlers.resume_factory_handler import ResumeFactoryHandler
from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.control.commands.resume_factory_command import ResumeFactoryCommand
from celestia.modules.control.usecases.fakes import (
    FakeBus,
    FakeHealth,
    FakePower,
    FakeRegistry,
    FakeSnapshots,
)
from celestia.modules.control.usecases.pause_factory_usecase import PauseFactoryUseCase
from celestia.modules.control.usecases.resume_factory_usecase import ResumeFactoryUseCase
from celestia.modules.sessions.usecases.fakes import FakeRecords
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = make_session("po", Role.PO, "s-po", 48211, display_name="Nahida")


def _pause(snapshots=None, records=None):
    return PauseFactoryUseCase(
        FakePower(),
        snapshots or FakeSnapshots(),
        FakeRegistry([SESSION]),
        records or FakeRecords(),
        FakeBus(),
        FakeHealth(),
        now=lambda: NOW,
    )


def test_should_pause_with_the_commands_words_when_the_pause_command_runs():
    # Arrange
    snapshots = FakeSnapshots()
    target = PauseFactoryHandler(_pause(snapshots))
    command = PauseFactoryCommand("rate-limit", "The plan rate limit was reached.", "Wait for the reset.")

    # Act
    result = target.execute(command)

    # Assert
    assert snapshots.documents["control.json"]["paused"] is True
    assert snapshots.documents["control.json"]["pause_reason"] == "The plan rate limit was reached."
    assert result.state == "paused"


def test_should_clear_the_pause_when_the_resume_command_runs():
    # Arrange
    snapshots = FakeSnapshots({"control.json": {"paused": True, "holds": []}})
    target = ResumeFactoryHandler(
        ResumeFactoryUseCase(
            FakePower(),
            snapshots,
            FakeRegistry([SESSION]),
            FakeRecords(),
            FakeBus(),
            FakeHealth(),
            now=lambda: NOW,
        )
    )

    # Act
    result = target.execute(ResumeFactoryCommand())

    # Assert
    assert snapshots.documents["control.json"]["paused"] is False
    assert result.state == "running"


def test_should_release_only_the_named_reason_when_the_resume_command_names_one():
    # Arrange
    snapshots = FakeSnapshots(
        {
            "control.json": {
                "paused": True,
                "holds": [],
                "pause_reasons": ["User asked", "Claude Code is not logged in."],
            }
        }
    )
    target = ResumeFactoryHandler(
        ResumeFactoryUseCase(
            FakePower(),
            snapshots,
            FakeRegistry([SESSION]),
            FakeRecords(),
            FakeBus(),
            FakeHealth(),
            now=lambda: NOW,
        )
    )

    # Act
    result = target.execute(ResumeFactoryCommand("Claude Code is not logged in."))

    # Assert
    assert snapshots.documents["control.json"]["paused"] is True
    assert snapshots.documents["control.json"]["pause_reasons"] == ["User asked"]
    assert result.state == "paused"
