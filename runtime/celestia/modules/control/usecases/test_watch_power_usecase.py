from types import SimpleNamespace

from celestia.modules.control.models.requests.watch_power_request import WatchPowerRequest
from celestia.modules.control.usecases.fakes import FakeConfig, FakeHealth, FakePower, FakeSnapshots
from celestia.modules.control.usecases.watch_power_usecase import (
    BATTERY_PROBLEM,
    WatchPowerUseCase,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PAUSED = {"paused": True, "holds": []}
RUNNING = {"paused": False, "holds": []}


def _settings(warn_on_battery):
    return SimpleNamespace(factory=SimpleNamespace(warn_on_battery=warn_on_battery))


def _target(snapshots, power=None, health=None, config=None):
    return WatchPowerUseCase(
        power or FakePower(),
        snapshots,
        health or FakeHealth(),
        config or FakeConfig(_settings(True)),
        pid=lambda: 48211,
    )


def test_should_hold_the_mac_awake_when_the_factory_runs():
    # Arrange
    power = FakePower()
    target = _target(FakeSnapshots(), power)

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert power.held == [48211]


def test_should_release_the_holder_when_the_factory_is_paused():
    # Arrange
    power = FakePower()
    target = _target(FakeSnapshots({"control.json": PAUSED}), power)

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert power.released == 1
    assert power.held == []


def test_should_hold_again_when_the_factory_is_resumed():
    # Arrange
    snapshots = FakeSnapshots({"control.json": PAUSED})
    power = FakePower()
    target = _target(snapshots, power)
    target.execute(WatchPowerRequest())
    snapshots.documents["control.json"] = RUNNING

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert power.held == [48211]
    assert power.released == 1


def test_should_hold_when_control_json_does_not_read():
    # Arrange
    power = FakePower()
    target = _target(FakeSnapshots(error=OSError("no file")), power)

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert power.held == [48211]


def test_should_keep_the_loop_alive_when_the_hold_fails():
    # Arrange
    power = FakePower(error=FactoryError(ErrorCode.UNKNOWN, "caffeinate did not run"))
    target = _target(FakeSnapshots(), power)

    # Act
    act = lambda: target.execute(WatchPowerRequest())

    # Assert
    assert act() is None


def test_should_warn_once_when_the_mac_runs_on_battery():
    # Arrange
    power = FakePower(battery=True)
    health = FakeHealth()
    target = _target(FakeSnapshots(), power, health)

    # Act
    target.execute(WatchPowerRequest())
    target.execute(WatchPowerRequest())

    # Assert
    assert health.added == [BATTERY_PROBLEM]
    assert list(health.open) == [BATTERY_PROBLEM]


def test_should_close_the_warning_when_the_mac_is_back_on_ac_power():
    # Arrange
    power = FakePower(battery=True)
    health = FakeHealth()
    target = _target(FakeSnapshots(), power, health)
    target.execute(WatchPowerRequest())
    power.battery = False

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert health.removed == [BATTERY_PROBLEM]
    assert health.open == {}


def test_should_warn_again_when_a_new_battery_period_starts():
    # Arrange
    power = FakePower(battery=True)
    health = FakeHealth()
    target = _target(FakeSnapshots(), power, health)
    target.execute(WatchPowerRequest())
    power.battery = False
    target.execute(WatchPowerRequest())

    # Act
    power.battery = True
    target.execute(WatchPowerRequest())

    # Assert
    assert health.added == [BATTERY_PROBLEM, BATTERY_PROBLEM]


def test_should_warn_nothing_when_the_power_source_does_not_read():
    # Arrange
    power = FakePower(error=FactoryError(ErrorCode.UNKNOWN, "pmset -g batt did not run"))
    health = FakeHealth()
    target = _target(FakeSnapshots(), power, health)

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert health.added == []
    assert health.open == {}


def test_should_hold_awake_and_warn_nothing_when_the_battery_warning_is_off():
    # Arrange
    power = FakePower(battery=True)
    health = FakeHealth()
    target = _target(FakeSnapshots(), power, health, FakeConfig(_settings(False)))

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert health.added == []
    assert power.held == [48211]


def test_should_close_the_open_warning_when_the_user_turns_it_off_on_battery():
    # Arrange
    health = FakeHealth()
    config = FakeConfig(_settings(True))
    target = _target(FakeSnapshots(), FakePower(battery=True), health, config)
    target.execute(WatchPowerRequest())
    config.config = _settings(False)

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert health.removed == [BATTERY_PROBLEM]
    assert health.open == {}


def test_should_still_warn_when_the_settings_do_not_read():
    # Arrange
    health = FakeHealth()
    config = FakeConfig(error=FactoryError(ErrorCode.UNKNOWN, "factory.toml did not read"))
    target = _target(FakeSnapshots(), FakePower(battery=True), health, config)

    # Act
    target.execute(WatchPowerRequest())

    # Assert
    assert health.added == [BATTERY_PROBLEM]
