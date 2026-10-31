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


class FakeRecoverAfterSleep:
    """Records each `tick`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def execute(self, request):
        self.calls += 1
        return "sleep"


def _controller():
    register, refresh, recover = FakeRegisterStart(), FakeRefresh(), FakeRecoverAfterSleep()
    return SessionsController(register, refresh, recover), register, refresh, recover


def test_should_hold_the_session_start_method_when_the_module_is_read():
    # Arrange
    controller, _, _, _ = _controller()

    # Act
    methods = rpc_methods(controller)

    # Assert
    assert list(methods) == ["hook.session-start"]


def test_should_hold_the_sleep_entry_before_the_refresh_entry_when_the_module_is_read():
    # Arrange
    controller, _, _, _ = _controller()

    # Act
    entries = timer_entries(controller)

    # Assert
    assert list(entries) == ["tick"]
    assert list(entries["tick"]) == ["sessions.recover-after-sleep", "sessions.refresh-status"]


def test_should_refresh_every_session_when_the_refresh_entry_runs():
    # Arrange
    controller, _, refresh, _ = _controller()
    run = timer_entries(controller)["tick"]["sessions.refresh-status"]

    # Act
    result = run()

    # Assert
    assert result == "tick"
    assert refresh.calls == 1


def test_should_recover_after_sleep_when_the_sleep_entry_runs():
    # Arrange
    controller, _, _, recover = _controller()
    run = timer_entries(controller)["tick"]["sessions.recover-after-sleep"]

    # Act
    result = run()

    # Assert
    assert result == "sleep"
    assert recover.calls == 1
