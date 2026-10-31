import pytest

from celestia.shared.api.impl.macos_power_api import MacosPowerApi
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

BATTERY = (
    "Now drawing from 'Battery Power'\n"
    " -InternalBattery-0 (id=1)\t93%; discharging; 6:47 remaining present: true\n"
)
AC = "Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t100%; charged; 0:00 remaining present: true\n"


class FakeProcess:
    """A `caffeinate` child: `exited` makes `poll` answer a code, as a dead process does."""

    def __init__(self, exited: bool = False):
        self.exited = exited
        self.terminated = 0
        self.waited = 0

    def poll(self):
        return 0 if self.exited else None

    def terminate(self):
        self.terminated += 1
        self.exited = True

    def wait(self, timeout=None):
        self.waited += 1
        return 0


class FakeSpawn:
    """Records each argv; `error` is raised instead of a child while it is set."""

    def __init__(self, error: OSError | None = None):
        self.error = error
        self.argvs = []
        self.children = []

    def __call__(self, argv, **options):
        self.argvs.append(list(argv))
        if self.error is not None:
            raise self.error
        child = FakeProcess()
        self.children.append(child)
        return child


def _target(output: str = AC, spawn: FakeSpawn | None = None) -> MacosPowerApi:
    return MacosPowerApi(FakeRun(lambda argv: (0, output, "")), spawn or FakeSpawn())


def test_should_spawn_caffeinate_with_the_runner_pid_when_awake_is_held():
    # Arrange
    spawn = FakeSpawn()
    target = _target(spawn=spawn)

    # Act
    target.hold_awake(48211)

    # Assert
    assert spawn.argvs == [["caffeinate", "-i", "-m", "-s", "-w", "48211"]]


def test_should_keep_one_holder_when_awake_is_held_twice():
    # Arrange
    spawn = FakeSpawn()
    target = _target(spawn=spawn)

    # Act
    target.hold_awake(48211)
    target.hold_awake(48211)

    # Assert
    assert len(spawn.argvs) == 1


def test_should_replace_a_dead_holder_when_awake_is_held_again():
    # Arrange
    spawn = FakeSpawn()
    target = _target(spawn=spawn)

    # Act
    target.hold_awake(48211)
    spawn.children[0].exited = True
    target.hold_awake(48211)

    # Assert
    assert len(spawn.children) == 2


def test_should_terminate_the_holder_when_awake_is_released():
    # Arrange
    spawn = FakeSpawn()
    target = _target(spawn=spawn)
    target.hold_awake(48211)

    # Act
    target.release_awake()

    # Assert
    assert [(child.terminated, child.waited) for child in spawn.children] == [(1, 1)]


def test_should_do_nothing_when_awake_is_released_with_no_holder():
    # Arrange
    spawn = FakeSpawn()
    target = _target(spawn=spawn)

    # Act
    target.release_awake()

    # Assert
    assert spawn.argvs == []


def test_should_terminate_nothing_more_when_awake_is_released_twice():
    # Arrange
    spawn = FakeSpawn()
    target = _target(spawn=spawn)
    target.hold_awake(48211)

    # Act
    target.release_awake()
    target.release_awake()

    # Assert
    assert [child.terminated for child in spawn.children] == [1]


def test_should_answer_battery_when_pmset_reports_battery_power():
    # Arrange
    target = _target(BATTERY)

    # Act
    result = target.on_battery()

    # Assert
    assert result is True


def test_should_answer_ac_power_when_pmset_reports_a_drawn_source():
    # Arrange
    target = _target(AC)

    # Act
    result = target.on_battery()

    # Assert
    assert result is False


def test_should_run_pmset_with_the_batt_query_when_the_source_is_read():
    # Arrange
    mock_run = FakeRun(lambda argv: (0, AC, ""))
    target = MacosPowerApi(mock_run, FakeSpawn())

    # Act
    target.on_battery()

    # Assert
    assert mock_run.argvs == [["pmset", "-g", "batt"]]


def test_should_raise_when_pmset_names_no_power_source():
    # Arrange
    target = _target("Now drawing from 'A Battery Near You'\n")

    # Act
    act = lambda: target.on_battery()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN


def test_should_raise_when_pmset_does_not_run():
    # Arrange
    target = MacosPowerApi(FakeRun(lambda argv: OSError("pmset is missing")), FakeSpawn())

    # Act
    act = lambda: target.on_battery()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN


def test_should_raise_when_caffeinate_cannot_start():
    # Arrange
    target = _target(spawn=FakeSpawn(error=OSError("caffeinate is missing")))

    # Act
    act = lambda: target.hold_awake(48211)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
