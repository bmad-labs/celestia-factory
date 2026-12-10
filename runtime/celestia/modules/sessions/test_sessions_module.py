from celestia.modules.sessions.sessions_controller import SessionsController
from celestia.modules.sessions.sessions_module import rpc_methods, timer_entries
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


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


class FakeAnswer:
    def __init__(self, data):
        self._data = data

    def to_data(self):
        return self._data


class FakeCheckTurn:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return FakeAnswer("turn-check")


class FakeEndTurn:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return FakeAnswer("turn-done")


class FakeNoteOutcome:
    def __init__(self):
        self.calls = []

    def execute(self, caller, method):
        self.calls.append((caller, method))


def _controller():
    register, refresh, recover = FakeRegisterStart(), FakeRefresh(), FakeRecoverAfterSleep()
    advance_stop, final_save = FakeAdvanceStop(), FakeConfirmFinalSave()
    count_compaction, restart = FakeCountCompaction(), FakeRestartOnSignal()
    compact_session, epic_restart = FakeCompactSession(), FakeEpicRestart()
    check_turn, end_turn, note_outcome = FakeCheckTurn(), FakeEndTurn(), FakeNoteOutcome()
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
            check_turn=check_turn,
            end_turn=end_turn,
            note_outcome=note_outcome,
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
        check_turn,
        end_turn,
        note_outcome,
    )


def test_should_hold_the_hook_and_agent_methods_when_the_module_is_read():
    # Arrange
    controller, *_ = _controller()

    # Act
    methods = rpc_methods(controller)

    # Assert
    assert list(methods) == [
        "hook.session-start",
        "hook.pre-compact",
        "hook.turn-check",
        "agent.final-save",
        "agent.turn.done",
    ]


def test_should_pass_the_turn_check_to_its_use_case_when_the_hook_calls_it():
    # Arrange
    controller, *_, check_turn, _end_turn, _note = _controller()
    caller, params = Caller("delivery-manager", Role.DELIVERY_MANAGER, "s-dm"), {"session_id": "s-dm"}

    # Act
    rpc_methods(controller)["hook.turn-check"](caller, params)

    # Assert
    assert [request.session_id for request in check_turn.requests] == ["s-dm"]


def test_should_pass_the_end_turn_call_to_its_use_case_when_turn_done_runs():
    # Arrange
    controller, *_, _check, end_turn, _note = _controller()
    caller = Caller("delivery-manager", Role.DELIVERY_MANAGER, "s-dm")
    params = {"request_id": "delivery-manager:turn:0001", "reason": "nothing comes next"}

    # Act
    rpc_methods(controller)["agent.turn.done"](caller, params)

    # Assert
    assert [request.request_id for request in end_turn.requests] == ["delivery-manager:turn:0001"]


def test_should_mark_the_outcome_on_the_caller_when_the_transport_callback_runs():
    # Arrange
    controller, *_, note_outcome = _controller()
    caller = Caller("delivery-manager", Role.DELIVERY_MANAGER, "s-dm")

    # Act
    controller.note_outcome(caller, "agent.push")

    # Assert
    assert note_outcome.calls == [(caller, "agent.push")]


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
    items = _controller()
    controller, compact_session = items[0], items[8]
    run = timer_entries(controller)["tick"]["sessions.compact-sessions"]

    # Act
    result = run()

    # Assert
    assert result == "compact-session"
    assert compact_session.calls == 1


def test_should_retry_the_pending_epic_restarts_when_the_loop_entry_runs():
    # Arrange
    items = _controller()
    controller, epic_restart = items[0], items[9]
    run = timer_entries(controller)["loop"]["sessions.epic-restart"]

    # Act
    result = run()

    # Assert
    assert result is None
    assert epic_restart.calls == 1


def test_should_restart_the_due_sessions_when_the_restart_entry_runs():
    # Arrange
    items = _controller()
    controller, restart = items[0], items[7]
    run = timer_entries(controller)["tick"]["sessions.restart-on-signal"]

    # Act
    result = run()

    # Assert
    assert result == "restart"
    assert restart.calls == 1
