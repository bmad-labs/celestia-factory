from celestia.modules.control.control_module import rpc_methods, timer_entries


class FakeStart:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return "start"


class FakeStatus:
    def execute(self, request):
        return "status"


class FakeWatchPower:
    """Records each `loop`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def execute(self, request):
        self.calls += 1


def _controller():
    from celestia.modules.control.control_controller import ControlController

    watch_power = FakeWatchPower()
    return ControlController(FakeStart(), FakeStatus(), watch_power), watch_power


def test_should_hold_the_two_control_methods_when_the_module_is_read():
    # Arrange
    controller, _ = _controller()

    # Act
    methods = rpc_methods(controller)

    # Assert
    assert list(methods) == ["control.start", "control.status"]


def test_should_hold_one_named_loop_entry_that_watches_the_power_when_the_module_is_read():
    # Arrange
    controller, _ = _controller()

    # Act
    entries = timer_entries(controller)

    # Assert
    assert list(entries) == ["loop"]
    assert list(entries["loop"]) == ["control.watch-power"]


def test_should_watch_the_power_when_the_loop_entry_runs():
    # Arrange
    controller, watch_power = _controller()
    [run] = timer_entries(controller)["loop"].values()

    # Act
    run()

    # Assert
    assert watch_power.calls == 1
