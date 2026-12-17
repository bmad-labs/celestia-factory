import pytest

from celestia.modules.auth.commands.handlers.require_login_handler import RequireLoginHandler
from celestia.modules.auth.commands.require_login_command import RequireLoginCommand
from celestia.modules.auth.usecases.fakes import FakeLoginGate


def test_should_ask_the_gate_to_name_the_url_when_start_runs_the_command():
    # Arrange
    gate = FakeLoginGate()
    target = RequireLoginHandler(gate)

    # Act
    target.execute(RequireLoginCommand())

    # Assert
    assert (gate.calls, gate.revealed) == (1, True)


def test_should_let_the_refusal_of_the_gate_through_when_claude_code_is_logged_out():
    # Arrange
    refusal = RuntimeError("refused")
    target = RequireLoginHandler(FakeLoginGate(error=refusal))

    # Act
    act = lambda: target.execute(RequireLoginCommand())

    # Assert
    with pytest.raises(RuntimeError):
        act()
