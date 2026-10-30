import os
import subprocess

import pytest

from celestia.shared.api.impl.macos_process_tree_api import MacosProcessTreeApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PS_OUTPUT = "    1     0\n  300     1\n  500   300\n  900   500\n  901   300\n"


def _ps(output):
    def run(argv, **options):
        return subprocess.CompletedProcess(argv, 0, output, "")

    return run


def test_should_walk_parents_up_to_launchd_when_pid_runs():
    # Arrange
    target = MacosProcessTreeApi(_ps(PS_OUTPUT))

    # Act
    result = target.ancestors(900)

    # Assert
    assert result == [900, 500, 300, 1]


def test_should_return_empty_chain_when_pid_is_not_running():
    # Arrange
    target = MacosProcessTreeApi(_ps(PS_OUTPUT))

    # Act
    result = target.ancestors(4242)

    # Assert
    assert result == []


def test_should_start_with_own_pid_and_parent_when_real_ps_runs():
    # Arrange
    target = MacosProcessTreeApi()

    # Act
    result = target.ancestors(os.getpid())

    # Assert
    assert result[:2] == [os.getpid(), os.getppid()]


@pytest.mark.parametrize(
    "failure",
    [subprocess.CalledProcessError(1, ["ps"]), subprocess.TimeoutExpired(["ps"], 5), FileNotFoundError("ps")],
)
def test_should_raise_factory_error_when_ps_fails(failure):
    # Arrange
    def run(argv, **options):
        raise failure

    target = MacosProcessTreeApi(run)

    # Act
    act = lambda: target.ancestors(900)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
