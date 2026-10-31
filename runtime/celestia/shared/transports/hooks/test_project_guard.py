from pathlib import Path

import pytest

from celestia.shared.transports.hooks.project_guard import answer
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

CELESTIA_ROOT = Path("/Users/u/.celestia")
WORKTREE = "/Users/u/.celestia/acme-shop/work/review-lead"
CHECKOUT = "/Users/u/Work/acme-shop"
INPUT = {"session_id": "s-1", "cwd": WORKTREE, "hook_event_name": "SessionStart", "source": "startup"}


@pytest.mark.parametrize(
    ("cwd", "marker", "expected"),
    [
        (WORKTREE, "n-1", {"exit_code": 0, "stdout": None}),
        (WORKTREE, "", {"exit_code": 0, "stdout": {"continue": False}}),
        (WORKTREE, None, {"exit_code": 0, "stdout": {"continue": False}}),
        (CHECKOUT, "", {"exit_code": 0, "stdout": None}),
        (CHECKOUT, None, {"exit_code": 0, "stdout": None}),
        ("/Users/u/.celestia/acme-shop/work", None, {"exit_code": 0, "stdout": {"continue": False}}),
        ("/Users/u/.celestia/tools/claude/2.1.308", None, {"exit_code": 0, "stdout": None}),
    ],
)
def test_should_end_only_a_factory_worktree_session_without_a_marker_when_one_starts(cwd, marker, expected):
    # Arrange
    hook_input = {**INPUT, "cwd": cwd}
    environment = {} if marker is None else {"FACTORY_SETTINGS_MARKER": marker}

    # Act
    decision = answer(hook_input, environment, CELESTIA_ROOT)

    # Assert
    stdout = None if decision.stdout is None else {"continue": decision.stdout["continue"]}
    assert {"exit_code": decision.exit_code, "stdout": stdout} == expected


def test_should_name_the_code_when_the_session_is_ended():
    # Arrange
    environment = {}

    # Act
    decision = answer(INPUT, environment, CELESTIA_ROOT)

    # Assert
    assert decision.stdout == {
        "continue": False,
        "stopReason": f"CF207 {ErrorCode.SESSION_NOT_FACTORY.message}",
    }


def test_should_raise_when_the_input_has_no_cwd():
    # Arrange
    hook_input = {"session_id": "s-1"}

    # Act
    act = lambda: answer(hook_input, {}, CELESTIA_ROOT)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert "cwd" in str(raised.value)
