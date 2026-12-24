from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.control.usecases.fakes import FakeBus, FakeHealth
from celestia.modules.control.usecases.watch_runtime_usecase import RETURNED_PROBLEM, WatchRuntimeUseCase
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.domain.constants.timings import RUNTIME_PROOF_LOOPS
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.types.main_branch import MainBranch

NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
GOOD, BAD = "a" * 40, "b" * 40
DIRECTOR_LOG = "agents/operations-director/inbox.jsonl"


class FakeRuntimeMarkers:
    def __init__(self, returned=None, good=None, deployed=GOOD):
        self.returned_, self.good_ = returned, good
        self.deployed_ = deployed
        self.good_marks = []
        self.cleared = []

    def mark_good(self, sha):
        self.good_marks.append(sha)

    def clear_starts(self, sha):
        self.cleared.append(sha)

    def good(self):
        return self.good_

    def deployed(self):
        return RuntimeDeploy(self.deployed_, "e" * 64, NOW, Path(f"/runtime/{self.deployed_}"))

    def use(self, sha):
        self.deployed_ = sha
        return self.deployed()

    def give_up(self, sha):
        self.returned_ = sha

    def returned(self):
        return self.returned_


class FakeHistory:
    def commit_subjects(self, path, base, head):
        return ("Faster review (#12)", "older")


def _target(runtime, records, health, bus, running=GOOD, reads_main=True):
    return WatchRuntimeUseCase(
        runtime,
        FakeHistory(),
        records,
        health,
        bus,
        Path("/gate"),
        running,
        lambda: reads_main,
        lambda: NOW,
        main_branch=MainBranch(),
    )


def test_should_mark_its_tree_good_and_close_the_problem_when_no_return_is_open():
    # Arrange
    runtime, health, bus = FakeRuntimeMarkers(), FakeHealth(), FakeBus()
    health.add(RETURNED_PROBLEM, "older", NOW)
    target = _target(runtime, FakeRecords(), health, bus)

    # Act
    target.execute()

    # Assert
    assert (runtime.good_marks, health.open, bus.commands) == ([GOOD], {}, [])


def test_should_tell_the_user_and_the_director_once_when_a_newer_tree_did_not_run():
    # Arrange
    records, health, bus = FakeRecords(), FakeHealth(), FakeBus()
    target = _target(FakeRuntimeMarkers(BAD), records, health, bus)

    # Act
    target.execute()
    target.execute()

    # Assert
    assert [type(command) for command in bus.commands] == [OpenEscalationCommand, WakeAgentCommand]
    assert "Faster review (#12)" in bus.commands[0].context
    assert len(records.records(DIRECTOR_LOG)) == 1
    assert "Faster review (#12)" in str(health.open[RETURNED_PROBLEM])


def test_should_write_nothing_when_the_runner_runs_from_a_checkout():
    # Arrange
    runtime = FakeRuntimeMarkers(BAD)
    target = _target(runtime, FakeRecords(), FakeHealth(), FakeBus(), running=None)

    # Act
    target.execute()

    # Assert
    assert runtime.good_marks == []


def test_should_keep_the_problem_open_when_the_repair_is_copied_but_does_not_run_yet():
    # Arrange
    health = FakeHealth()
    health.add(RETURNED_PROBLEM, "older", NOW)
    target = _target(FakeRuntimeMarkers(deployed="c" * 40), FakeRecords(), health, FakeBus())

    # Act
    target.execute()

    # Assert
    assert RETURNED_PROBLEM in health.open


def test_should_go_back_to_the_good_tree_when_the_new_one_never_reads_main():
    # Arrange
    runtime = FakeRuntimeMarkers(good=GOOD, deployed=BAD)
    target = _target(runtime, FakeRecords(), FakeHealth(), FakeBus(), running=BAD, reads_main=False)
    states = []

    # Act
    for _ in range(RUNTIME_PROOF_LOOPS):
        target.execute()
        states.append((runtime.deployed_, runtime.returned_))

    # Assert
    assert states == [*[(BAD, None)] * (RUNTIME_PROOF_LOOPS - 1), (GOOD, BAD)]
    assert (runtime.good_marks, set(runtime.cleared)) == ([], {BAD})


@pytest.mark.parametrize("good", [None, GOOD])
def test_should_keep_its_tree_when_it_never_reads_main_and_no_other_good_tree_exists(good):
    # Arrange
    runtime = FakeRuntimeMarkers(good=good)
    target = _target(runtime, FakeRecords(), FakeHealth(), FakeBus(), reads_main=False)

    # Act
    for _ in range(RUNTIME_PROOF_LOOPS + 2):
        target.execute()

    # Assert
    assert (runtime.deployed_, runtime.returned_) == (GOOD, None)
