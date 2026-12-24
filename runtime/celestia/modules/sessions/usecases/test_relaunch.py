from pathlib import Path

import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.usecases.fakes import FakeClaudeConfig
from celestia.modules.sessions.usecases.relaunch import RelaunchSession, relaunch_command
from celestia.shared.domain.entities.shutdown import Relaunch
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.file_change import FileChange
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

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
    target = RelaunchSession(bus, FakeGit(), FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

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
    target = RelaunchSession(bus, FakeGit(), FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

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
    target = RelaunchSession(bus, FakeGit(), FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("po", Relaunch(Role.PO, SESSION, holdout_read=True))

    # Assert
    assert bus.commands[0].resume_session_id is None


def test_should_relaunch_without_a_resume_when_the_epic_restart_is_fresh():
    # Arrange
    bus = FakeBus()
    target = RelaunchSession(bus, FakeGit(), FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("delivery-manager", Relaunch(Role.DELIVERY_MANAGER, SESSION, fresh=True))

    # Assert
    [command] = bus.commands
    assert (command.resume_session_id, command.agent_id) == (None, "delivery-manager")


def _idle_git(head="old", **overrides):
    """A detached, clean worktree whose HEAD `origin/staging` already holds."""
    git = FakeGit(refs={"HEAD": head}, **overrides)
    git.merge_bases[("origin/staging", "HEAD")] = "old"
    return git


def _resets(git):
    return [call for call in git.calls if call[0] == "reset_hard"]


def test_should_move_the_worktree_to_staging_before_the_launch_when_a_shared_role_relaunches():
    # Arrange
    git = _idle_git()
    bus = FakeBus()
    resets_at_launch = []
    bus.execute = lambda command: resets_at_launch.extend(_resets(git))
    target = RelaunchSession(bus, git, FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("po", Relaunch(Role.PO, SESSION))

    # Assert
    assert resets_at_launch == [("reset_hard", HOME.work / "po", "origin/staging")]
    assert [call[0] for call in git.calls] == ["fetch", "reset_hard"]
    assert git.calls[0] == ("fetch", HOME.work, "token1")


@pytest.mark.parametrize(
    "git",
    [
        _idle_git(branches={HOME.work / "po": "plan/epic-2"}),
        _idle_git(changes=[FileChange("notes.md", tracked=True, deleted=False)]),
        _idle_git(head="own-commit"),
        FakeGit(),
    ],
    ids=["named-branch", "uncommitted-change", "commit-staging-lacks", "no-head"],
)
def test_should_leave_the_worktree_and_launch_when_it_may_hold_the_agents_own_work(git):
    # Arrange
    bus = FakeBus()
    target = RelaunchSession(bus, git, FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("po", Relaunch(Role.PO, SESSION))

    # Assert
    assert _resets(git) == []
    assert [command.agent_id for command in bus.commands] == ["po"]


def test_should_leave_the_worktree_when_a_lab_member_relaunches():
    # Arrange
    git = _idle_git()
    bus = FakeBus()
    target = RelaunchSession(bus, git, FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("lab-1-validator", Relaunch(Role.VALIDATOR, SESSION))

    # Assert
    assert _resets(git) == []
    assert [command.agent_id for command in bus.commands] == ["lab-1-validator"]


def test_should_still_launch_when_git_cannot_move_the_worktree():
    # Arrange
    git = _idle_git()
    git.failures["reset_hard"] = [FactoryError(ErrorCode.UNKNOWN, "index.lock exists")]
    bus = FakeBus()
    target = RelaunchSession(bus, git, FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("po", Relaunch(Role.PO, SESSION))

    # Assert
    assert [command.agent_id for command in bus.commands] == ["po"]


def test_should_use_the_last_known_staging_when_the_fetch_fails():
    # Arrange
    git = _idle_git()
    git.failures["fetch"] = [FactoryError(ErrorCode.UNKNOWN, "no network")]
    bus = FakeBus()
    target = RelaunchSession(bus, git, FakeAppToken(), HOME, FakeClaudeConfig(transcripts={SESSION}))

    # Act
    target.execute("po", Relaunch(Role.PO, SESSION))

    # Assert
    assert _resets(git) == [("reset_hard", HOME.work / "po", "origin/staging")]
    assert [command.agent_id for command in bus.commands] == ["po"]
