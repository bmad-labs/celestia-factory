from pathlib import Path

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.usecases.fakes import FakeClaudeConfig
from celestia.modules.sessions.usecases.relaunch import RelaunchSession, relaunch_command
from celestia.shared.domain.entities.shutdown import Relaunch
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome

HOME = FactoryHome(Path("/home/.celestia/acme-shop"))
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


def test_should_resume_the_transcript_when_the_session_left_one():
    # Arrange
    config = FakeClaudeConfig(transcripts={SESSION})

    # Act
    command = relaunch_command("po", Role.PO, SESSION, HOME, config)

    # Assert
    assert command == LaunchSessionCommand(
        "po",
        Role.PO,
        HOME.work / "po",
        "Load the factory-po skill and follow its boot read order.",
        SESSION,
    )


def test_should_start_fresh_when_no_transcript_exists():
    # Arrange
    config = FakeClaudeConfig()

    # Act
    command = relaunch_command("po", Role.PO, SESSION, HOME, config)

    # Assert
    assert (command.resume_session_id, command.cwd) == (None, HOME.work / "po")


def test_should_send_the_launch_command_of_the_step_when_a_relaunch_runs():
    # Arrange
    bus = FakeBus()
    target = RelaunchSession(bus, HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("po", Relaunch(Role.PO, SESSION))

    # Assert
    assert [command.agent_id for command in bus.commands] == ["po"]
    assert bus.commands[0].resume_session_id == SESSION


def test_should_resume_a_validator_on_its_labs_worktree_when_it_relaunches():
    # Arrange
    config = FakeClaudeConfig(transcripts={SESSION})

    # Act
    command = relaunch_command("lab-1-validator", Role.VALIDATOR, SESSION, HOME, config)

    # Assert
    assert (command.cwd, command.resume_session_id) == (HOME.work / "lab-1" / "validator", SESSION)


def test_should_send_no_command_when_a_dev_agent_relaunches():
    # Arrange
    bus = FakeBus()
    target = RelaunchSession(bus, HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("lab-1-dev", Relaunch(Role.DEV, SESSION))

    # Assert
    assert bus.commands == []


def test_should_start_fresh_when_the_transcript_read_holdouts_and_the_role_is_not_the_validator():
    # Arrange
    config = FakeClaudeConfig(transcripts={SESSION})

    # Act
    command = relaunch_command("po", Role.PO, SESSION, HOME, config, holdout_read=True)

    # Assert
    assert (command.resume_session_id, command.cwd) == (None, HOME.work / "po")


def test_should_resume_when_the_transcript_read_holdouts_and_the_role_is_the_validator():
    # Arrange
    config = FakeClaudeConfig(transcripts={SESSION})

    # Act
    command = relaunch_command("lab-1-validator", Role.VALIDATOR, SESSION, HOME, config, holdout_read=True)

    # Assert
    assert command.resume_session_id == SESSION


def test_should_carry_the_flag_into_the_launch_when_a_flagged_session_relaunches():
    # Arrange
    bus = FakeBus()
    target = RelaunchSession(bus, HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("po", Relaunch(Role.PO, SESSION, holdout_read=True))

    # Assert
    assert bus.commands[0].resume_session_id is None


def test_should_relaunch_without_a_resume_when_the_epic_restart_is_fresh():
    # Arrange
    bus = FakeBus()
    target = RelaunchSession(bus, HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("delivery-manager", Relaunch(Role.DELIVERY_MANAGER, SESSION, fresh=True))

    # Assert
    [command] = bus.commands
    assert (command.resume_session_id, command.agent_id) == (None, "delivery-manager")
