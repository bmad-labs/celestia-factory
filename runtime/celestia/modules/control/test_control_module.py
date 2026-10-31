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


class FakeDeployRuntime:
    """Records each `loop`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def execute(self):
        self.calls += 1


class FakeUseCase:
    """Any `control.*` use case of Story 1.14: records each request and answers what it is given."""

    def __init__(self, answer):
        self.answer = answer
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return self.answer


def _controller():
    from celestia.modules.control.control_controller import ControlController

    watch_power, deploy_runtime = FakeWatchPower(), FakeDeployRuntime()
    return (
        ControlController(
            FakeStart(),
            FakeStatus(),
            watch_power,
            FakeUseCase("paused"),
            FakeUseCase("running"),
            FakeUseCase("stopping"),
            FakeUseCase("held"),
            deploy_runtime,
        ),
        watch_power,
        deploy_runtime,
    )


def test_should_hold_the_six_control_methods_when_the_module_is_read():
    # Arrange
    controller, *_ = _controller()

    # Act
    methods = rpc_methods(controller)

    # Assert
    assert list(methods) == [
        "control.start",
        "control.status",
        "control.pause",
        "control.resume",
        "control.stop",
        "control.hold",
    ]


def test_should_hold_the_power_and_deploy_loop_entries_when_the_module_is_read():
    # Arrange
    controller, *_ = _controller()

    # Act
    entries = timer_entries(controller)

    # Assert
    assert list(entries) == ["loop"]
    assert list(entries["loop"]) == ["control.watch-power", "control.deploy-runtime"]


def test_should_watch_the_power_when_the_loop_entry_runs():
    # Arrange
    controller, watch_power, _ = _controller()
    run = timer_entries(controller)["loop"]["control.watch-power"]

    # Act
    run()

    # Assert
    assert watch_power.calls == 1


def test_should_deploy_the_runtime_when_the_deploy_entry_runs():
    # Arrange
    controller, _, deploy_runtime = _controller()
    run = timer_entries(controller)["loop"]["control.deploy-runtime"]

    # Act
    run()

    # Assert
    assert deploy_runtime.calls == 1
