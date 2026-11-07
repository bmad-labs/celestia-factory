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


class FakeAdvanceStop:
    """Records each `tick`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def execute(self, request):
        self.calls += 1
        return "stop"


class FakeConfirmFinalSave:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return "save"


class FakeCountCompaction:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return "compact"


class FakeRestartOnSignal:
    """Records each `tick`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def execute(self, request):
        self.calls += 1
        return "restart"


class FakeCompactSession:
    """Records each `tick`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def execute(self, request):
        self.calls += 1
        return "compact-session"


class FakeEpicRestart:
    """Records each `loop`; the controller calls it with no field."""

    def __init__(self):
        self.calls = 0

    def retry(self):
        self.calls += 1


def _controller():
    register, refresh, recover = FakeRegisterStart(), FakeRefresh(), FakeRecoverAfterSleep()
    advance_stop, final_save = FakeAdvanceStop(), FakeConfirmFinalSave()
    count_compaction, restart = FakeCountCompaction(), FakeRestartOnSignal()
    compact_session, epic_restart = FakeCompactSession(), FakeEpicRestart()
    return (
        SessionsController(
            register,
            refresh,
            recover,
            advance_stop,
            final_save,
            count_compaction,
            restart,
            compact_session,
            epic_restart,
        ),
        register,
        refresh,
        recover,
        advance_stop,
        final_save,
        count_compaction,
        restart,
        compact_session,
        epic_restart,
    )


def test_should_hold_the_session_start_compaction_and_final_save_methods_when_the_module_is_read():
    # Arrange
    controller, *_ = _controller()

    # Act
    methods = rpc_methods(controller)

    # Assert
    assert list(methods) == ["hook.session-start", "hook.pre-compact", "agent.final-save"]


def test_should_run_the_stop_entry_first_and_the_restart_last_when_the_module_is_read():
    # Arrange
    controller, *_ = _controller()

    # Act
    entries = timer_entries(controller)

    # Assert
    assert list(entries) == ["tick", "loop"]
    assert list(entries["tick"]) == [
        "sessions.stop-sessions",
        "sessions.recover-after-sleep",
        "sessions.refresh-status",
        "sessions.compact-sessions",
        "sessions.restart-on-signal",
    ]
    assert list(entries["loop"]) == ["sessions.epic-restart"]


def test_should_refresh_every_session_when_the_refresh_entry_runs():
    # Arrange
    controller, _, refresh, *_ = _controller()
    run = timer_entries(controller)["tick"]["sessions.refresh-status"]

    # Act
    result = run()

    # Assert
    assert result == "tick"
    assert refresh.calls == 1


def test_should_recover_after_sleep_when_the_sleep_entry_runs():
    # Arrange
    controller, _, _, recover, *_ = _controller()
    run = timer_entries(controller)["tick"]["sessions.recover-after-sleep"]

    # Act
    result = run()

    # Assert
    assert result == "sleep"
    assert recover.calls == 1


def test_should_advance_the_stop_when_the_stop_entry_runs():
    # Arrange
    controller, _, _, _, advance_stop, *_ = _controller()
    run = timer_entries(controller)["tick"]["sessions.stop-sessions"]

    # Act
    result = run()

    # Assert
    assert result == "stop"
    assert advance_stop.calls == 1


def test_should_advance_every_compaction_step_when_the_compact_entry_runs():
    # Arrange
    controller, *_, compact_session, _epic_restart = _controller()
    run = timer_entries(controller)["tick"]["sessions.compact-sessions"]

    # Act
    result = run()

    # Assert
    assert result == "compact-session"
    assert compact_session.calls == 1


def test_should_retry_the_pending_epic_restarts_when_the_loop_entry_runs():
    # Arrange
    controller, *_, epic_restart = _controller()
    run = timer_entries(controller)["loop"]["sessions.epic-restart"]

    # Act
    result = run()

    # Assert
    assert result is None
    assert epic_restart.calls == 1


def test_should_restart_the_due_sessions_when_the_restart_entry_runs():
    # Arrange
    controller, *_, restart, _compact_session, _epic_restart = _controller()
    run = timer_entries(controller)["tick"]["sessions.restart-on-signal"]

    # Act
    result = run()

    # Assert
    assert result == "restart"
    assert restart.calls == 1
