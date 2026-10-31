from celestia.modules.sessions.sessions_controller import SessionsController
from celestia.modules.sessions.sessions_module import rpc_methods, timer_entries


class FakeRegisterStart:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return "start"


class FakeRefresh:
    """Records each `tick`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def execute(self, request):
        self.calls += 1
        return "tick"


def _controller():
    register, refresh = FakeRegisterStart(), FakeRefresh()
    return SessionsController(register, refresh), register, refresh


def test_should_hold_the_session_start_method_when_the_module_is_read():
    # Arrange
    controller, _, _ = _controller()

    # Act
    methods = rpc_methods(controller)

    # Assert
    assert list(methods) == ["hook.session-start"]


def test_should_hold_one_named_tick_entry_that_runs_the_refresh_when_the_module_is_read():
    # Arrange
    controller, _, _ = _controller()

    # Act
    entries = timer_entries(controller)

    # Assert
    assert list(entries) == ["tick"]
    assert list(entries["tick"]) == ["sessions.refresh-status"]


def test_should_refresh_every_session_when_the_tick_entry_runs():
    # Arrange
    controller, _, refresh = _controller()
    [run] = timer_entries(controller)["tick"].values()

    # Act
    result = run()

    # Assert
    assert result == "tick"
    assert refresh.calls == 1
