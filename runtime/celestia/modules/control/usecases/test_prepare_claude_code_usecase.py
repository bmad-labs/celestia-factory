import pytest

from celestia.modules.control.models.requests.prepare_claude_code_request import (
    PrepareClaudeCodeRequest,
)
from celestia.modules.control.usecases.fakes import (
    NOW,
    PIN,
    FakeClaudeInstall,
    FakeConfig,
    FakeSmokeTest,
)
from celestia.modules.control.usecases.prepare_claude_code_usecase import (
    SMOKE_PROBLEM,
    PrepareClaudeCodeUseCase,
)
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.domain.types.smoke_check import FILE_CHANGED_WAKE
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class FakeHealth:
    """The open problems by key, with the message each was opened or updated with."""

    def __init__(self, problems=()):
        self.open = {problem.key: problem for problem in problems}

    def problems(self):
        return list(self.open.values())

    def add(self, key, message, now):
        since = self.open[key].since if key in self.open else now
        self.open[key] = HealthProblem(key, message, since)

    def remove(self, key):
        self.open.pop(key, None)


def _target(config, install=None, smoke=None, health=None):
    return PrepareClaudeCodeUseCase(
        FakeConfig(config),
        install or FakeClaudeInstall(),
        smoke or FakeSmokeTest(passed={PIN}),
        health or FakeHealth(),
    )


def test_should_return_the_pin_without_installing_when_the_factory_install_answers_it(config):
    # Arrange
    install = FakeClaudeInstall()
    target = _target(config, install=install)

    # Act
    result = target.execute(PrepareClaudeCodeRequest())

    # Assert
    assert result == PIN
    assert install.installs == []


def test_should_install_the_pin_beside_the_old_version_when_the_factory_install_is_missing(config):
    # Arrange
    install = FakeClaudeInstall(installed=("2.1.300",))
    target = _target(config, install=install)

    # Act
    result = target.execute(PrepareClaudeCodeRequest())

    # Assert
    assert result == PIN
    assert install.installs == [PIN]
    assert "2.1.300" in install.pins


def test_should_refuse_with_cf605_when_the_install_did_not_answer_the_pin_after_it_ran(config):
    # Arrange
    install = FakeClaudeInstall(installed=(), failures={PIN})
    target = _target(config, install=install)

    # Act
    act = lambda: target.execute(PrepareClaudeCodeRequest())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CLAUDE_VERSION_MISMATCH
    assert "npm did not install Claude Code 2.1.308" in raised.value.message


def test_should_run_no_smoke_test_when_the_pin_already_passed(config):
    # Arrange
    smoke = FakeSmokeTest(passed={PIN})
    target = _target(config, smoke=smoke)

    # Act
    target.execute(PrepareClaudeCodeRequest())

    # Assert
    assert smoke.runs == []


def test_should_run_the_smoke_test_and_close_the_problem_when_a_new_pin_passes(config):
    # Arrange
    smoke = FakeSmokeTest()
    health = FakeHealth([HealthProblem(SMOKE_PROBLEM, "old failure", NOW)])
    target = _target(config, smoke=smoke, health=health)

    # Act
    result = target.execute(PrepareClaudeCodeRequest())

    # Assert
    assert result == PIN
    assert smoke.runs == [PIN]
    assert health.open == {}


def test_should_refuse_with_cf606_naming_the_check_and_open_a_health_problem_when_the_pin_fails(config):
    # Arrange
    smoke = FakeSmokeTest(failing=FILE_CHANGED_WAKE, detail="the bell line never woke the idle session")
    health = FakeHealth()
    target = _target(config, smoke=smoke, health=health)

    # Act
    act = lambda: target.execute(PrepareClaudeCodeRequest())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SMOKE_TEST_FAILED
    assert "file-changed-wake" in raised.value.message
    assert "stay on the version they run" in raised.value.message
    problem = health.open[SMOKE_PROBLEM]
    assert problem.message == raised.value.message


def test_should_keep_the_old_version_installed_when_the_new_pin_fails(config):
    # Arrange
    install = FakeClaudeInstall(installed=("2.1.300",))
    smoke = FakeSmokeTest(failing=FILE_CHANGED_WAKE)
    target = _target(config, install=install, smoke=smoke)

    # Act
    act = lambda: target.execute(PrepareClaudeCodeRequest())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert "2.1.300" in install.pins
    assert PIN in install.pins
    assert install.pruned == []


def test_should_prune_the_older_installs_when_the_proved_pin_answers(config):
    # Arrange
    install = FakeClaudeInstall(installed=("2.1.300",))
    target = _target(config, install=install)

    # Act
    target.execute(PrepareClaudeCodeRequest())

    # Assert
    assert install.pruned == [PIN]
