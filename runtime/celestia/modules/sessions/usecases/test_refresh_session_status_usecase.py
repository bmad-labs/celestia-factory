from datetime import UTC, datetime, timedelta
from pathlib import Path

from celestia.modules.control.usecases.fakes import FakeBus, FakeConfig
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.models.requests.advance_stop_request import AdvanceStopRequest
from celestia.modules.sessions.models.requests.confirm_final_save_request import (
    ConfirmFinalSaveRequest,
)
from celestia.modules.sessions.models.requests.refresh_sessions_request import RefreshSessionsRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.modules.sessions.usecases.advance_stop_usecase import AdvanceStopUseCase
from celestia.modules.sessions.usecases.confirm_final_save_usecase import ConfirmFinalSaveUseCase
from celestia.modules.sessions.usecases.fakes import (
    FakeClaudeCli,
    FakeClaudeConfig,
    FakeHealth,
    FakeProcess,
    FakeRecords,
    FakeRegistry,
    FakeStops,
    FakeTmux,
)
from celestia.modules.sessions.usecases.refresh_session_status_usecase import (
    AGENTS_PROBLEM,
    RUNNER,
    RefreshSessionStatusUseCase,
)
from celestia.modules.sessions.usecases.stop_session_usecase import StopSessionUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import (
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.tmux_window_state import TmuxWindowState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
NEXT_SESSION = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
PID = 48211
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STARTED = NOW - timedelta(minutes=5)
EARLY_START = NOW - timedelta(seconds=5)
PROMPT = "Load the factory-po skill and follow its boot read order."
OTHER_WINDOW = TmuxWindowState("@9", 999, False)
WINDOW_DEAD = TmuxWindowState("@3", PID, True)


class Clock:
    """The runner's clock, moved by a test."""

    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


class Case:
    """The use case over in-memory stores; `tick` runs one tick."""

    def __init__(
        self,
        config,
        sessions=(),
        agents=(),
        windows=(),
        transcripts=(),
        error: FactoryError | None = None,
        config_error: FactoryError | None = None,
        windows_error: FactoryError | None = None,
        clock: Clock | None = None,
        stops: FakeStops | None = None,
        tail: str = "Error: the session ended\n",
    ) -> None:
        self.registry = FakeRegistry(sessions)
        self.claude = FakeClaudeCli(agents, error)
        self.tmux = FakeTmux(windows, windows_error, tail=tail)
        self.claude_config = FakeClaudeConfig(transcripts)
        self.records = FakeRecords()
        self.bus = FakeBus()
        self.health = FakeHealth()
        self.stops = stops or FakeStops()
        self.clock = clock or Clock()
        self.home = FactoryHome(Path("/home/registry-root"))
        self.target = RefreshSessionStatusUseCase(
            FakeConfig(config, config_error),
            self.claude,
            self.tmux,
            self.registry,
            self.claude_config,
            self.records,
            self.bus,
            self.health,
            self.home,
            self.stops,
            now=self.clock,
        )

    def tick(self):
        return self.target.execute(RefreshSessionsRequest())


def _entry(
    session_id: str = SESSION,
    marker: str = "n-1",
    *,
    agent_id: str = "po",
    role: Role = Role.PO,
    pid: int = PID,
    **changes,
):
    values = {
        "display_name": role.value,
        "window_id": "@3",
        "marker": marker,
        "started_at": STARTED,
    } | changes
    return make_session(agent_id, role, session_id, pid, **values)


def test_should_follow_a_live_idle_agent_and_write_no_record_when_the_tick_runs(config):
    # Arrange
    case = Case(config, [_entry()], agents=[AgentStatus(SESSION, "po", PID, "idle")])

    # Act
    result = case.tick()

    # Assert
    assert [session.status for session in case.registry.saved] == [SessionStatus.IDLE]
    assert (case.records.appended, case.bus.commands) == ([], [])
    assert (result.checked, result.blocked, result.ended, result.resumed) == (1, (), (), ())


def test_should_mark_a_waiting_session_blocked_and_wake_nobody_when_the_tick_runs(config):
    # Arrange
    case = Case(
        config,
        [_entry(status=SessionStatus.STARTING)],
        agents=[AgentStatus(SESSION, "po", PID, "waiting")],
    )

    # Act
    result = case.tick()

    # Assert
    assert [session.status for session in case.registry.saved] == [SessionStatus.BLOCKED]
    assert (case.bus.commands, case.tmux.calls, case.records.appended) == ([], 1, [])
    assert result.blocked == ("po",)


def test_should_clear_blocked_and_leave_the_session_alone_when_the_agent_goes_idle(config):
    # Arrange
    case = Case(
        config,
        [_entry(status=SessionStatus.BLOCKED)],
        agents=[AgentStatus(SESSION, "po", PID, "idle")],
        windows=[WINDOW_DEAD],
    )

    # Act
    result = case.tick()

    # Assert
    assert [session.status for session in case.registry.saved] == [SessionStatus.IDLE]
    assert (case.records.appended, case.bus.commands, result.resumed) == ([], [], ())


def test_should_end_and_resume_a_session_when_its_window_is_gone(config):
    # Arrange
    case = Case(config, [_entry()], windows=[OTHER_WINDOW], transcripts=[SESSION])

    # Act
    result = case.tick()

    # Assert
    [(path, record)] = case.records.appended
    assert path == "agents/po/sessions.jsonl"
    assert (record.kind, record.agent) == ("session.ended", "runner")
    assert record.request_id == f"runner:session:{SESSION}:end:n-1"
    assert record.fields == {
        "agent_id": "po",
        "session_id": SESSION,
        "end_reason": "window-closed",
        "compactions": 0,
        "final_save": False,
    }
    [command] = case.bus.commands
    assert (command.agent_id, command.role, command.cwd) == ("po", Role.PO, case.home.work / "po")
    assert (command.first_prompt, command.resume_session_id) == (PROMPT, SESSION)
    assert (result.ended, result.resumed) == (("po",), ("po",))
    # The tab took its window with it: there is nothing left to kill.
    assert case.tmux.killed == []


def test_should_record_a_crash_and_resume_when_the_pane_is_dead(config):
    # Arrange
    case = Case(config, [_entry()], windows=[WINDOW_DEAD], transcripts=[SESSION])

    # Act
    case.tick()

    # Assert
    ended = [record for _, record in case.records.appended if record.kind == "session.ended"]
    assert [record.fields["end_reason"] for record in ended] == ["crash"]
    assert case.bus.commands == [
        WakeAgentCommand("delivery-manager", "notice"),
        LaunchSessionCommand("po", Role.PO, Path("/home/registry-root/work/po"), PROMPT, SESSION),
    ]
    assert case.tmux.killed == []
    assert case.tmux.printed == [("@3", SESSION, "session ended crash at 2026-11-02T09:00:00Z")]


def test_should_start_a_fresh_session_when_the_dead_one_left_no_transcript(config):
    # Arrange
    case = Case(config, [_entry()])

    # Act
    case.tick()

    # Assert
    [command] = case.bus.commands
    assert command.resume_session_id is None


def test_should_retry_once_then_open_the_health_problem_when_a_session_ends_early_twice(config):
    # Arrange
    clock = Clock()
    case = Case(
        config,
        [_entry(started_at=EARLY_START)],
        transcripts=[SESSION],
        clock=clock,
    )

    # Act
    first = case.tick()
    clock.now = NOW + timedelta(seconds=10)
    case.registry.registered = [_entry(marker="n-2", started_at=NOW + timedelta(seconds=5), window_id="@4")]
    second = case.tick()

    # Assert
    assert (first.resumed, second.resumed) == (("po",), ())
    assert len(case.bus.commands) == 1
    assert [record.fields["end_reason"] for _, record in case.records.appended] == [
        "window-closed",
        "window-closed",
    ]
    assert second.ended == ("po",)
    assert case.health.messages[AGENTS_PROBLEM] == (
        "po ended within 10 s of its start twice; the runner does not resume it"
    )


def test_should_charge_the_retry_to_the_agent_when_the_retry_starts_a_new_session(config):
    # Arrange
    clock = Clock()
    case = Case(config, [_entry(started_at=EARLY_START)], clock=clock)

    # Act
    case.tick()
    clock.now = NOW + timedelta(seconds=10)
    case.registry.registered = [_entry(NEXT_SESSION, marker="n-2", started_at=NOW + timedelta(seconds=5))]
    second = case.tick()

    # Assert
    assert len(case.bus.commands) == 1
    assert second.resumed == ()
    assert case.health.messages[AGENTS_PROBLEM].endswith("the runner does not resume it")


def test_should_keep_the_problem_open_and_launch_nothing_when_the_stopped_session_ends_again_later(config):
    # Arrange
    clock = Clock()
    case = Case(config, [_entry(started_at=EARLY_START)], clock=clock)
    case.tick()
    clock.now = NOW + timedelta(seconds=10)
    case.registry.registered = [_entry(marker="n-2", started_at=NOW + timedelta(seconds=5))]
    case.tick()

    # Act
    clock.now = NOW + timedelta(minutes=1)
    third = case.tick()

    # Assert
    assert len(case.bus.commands) == 1
    # The launch's end is already recorded: a later tick reports no second end.
    assert third.ended == ()
    assert third.resumed == ()
    assert len(case.records.appended) == 2
    assert case.health.messages[AGENTS_PROBLEM].endswith("the runner does not resume it")


def test_should_close_claude_agents_when_the_stopped_session_runs_again_past_the_window(config):
    # Arrange
    clock = Clock()
    case = Case(config, [_entry(started_at=EARLY_START)], clock=clock)
    case.tick()
    clock.now = NOW + timedelta(seconds=10)
    case.registry.registered = [_entry(marker="n-2", started_at=NOW + timedelta(seconds=5))]
    case.tick()
    clock.now = NOW + timedelta(minutes=1)
    case.claude.listed = [AgentStatus(SESSION, "po", PID, "idle")]

    # Act
    third = case.tick()

    # Assert
    assert case.health.messages == {}
    assert (third.ended, third.resumed) == ((), ())
    assert [session.status for session in case.registry.saved] == [SessionStatus.IDLE]


def test_should_not_resume_again_when_the_same_launch_is_already_ended(config):
    # Arrange
    case = Case(config, [_entry()])

    # Act
    case.tick()
    case.tick()

    # Assert
    assert len(case.records.appended) == 1
    assert len(case.bus.commands) == 1


def test_should_change_nothing_when_no_agent_lists_the_live_pane(config):
    # Arrange
    case = Case(config, [_entry()], windows=[TmuxWindowState("@3", PID, False)])

    # Act
    result = case.tick()

    # Assert
    assert (case.records.appended, case.bus.commands, case.registry.saved) == ([], [], [])
    assert (result.ended, result.resumed) == ((), ())


def test_should_end_and_resume_when_the_only_live_agent_has_another_pid(config):
    # Arrange
    case = Case(config, [_entry()], agents=[AgentStatus(SESSION, "po", PID + 1, "idle")])

    # Act
    result = case.tick()

    # Assert
    assert [record.fields["end_reason"] for _, record in case.records.appended] == ["window-closed"]
    assert result.resumed == ("po",)


def test_should_keep_every_status_when_the_window_list_fails(config):
    # Arrange
    case = Case(
        config,
        [_entry()],
        windows_error=FactoryError(ErrorCode.UNKNOWN, "tmux list-windows did not run"),
    )

    # Act
    result = case.tick()

    # Assert
    assert (case.records.appended, case.bus.commands, case.registry.saved) == ([], [], [])
    assert (result.statuses_kept, result.checked) == (True, 1)


def test_should_skip_a_failing_entry_and_follow_the_next_when_the_tick_runs(config):
    # Arrange
    case = Case(config, [_entry(), _entry(SESSION, agent_id="architect", role=Role.ARCHITECT, pid=PID + 1)])
    case.records.append(
        "agents/po/sessions.jsonl",
        Record.create(
            RUNNER,
            "session.ended",
            f"runner:session:{SESSION}:end:n-1",
            {"end_reason": "crash"},
            NOW,
        ),
    )

    # Act
    result = case.tick()

    # Assert
    assert result.ended == ("architect",)
    assert [command.agent_id for command in case.bus.commands] == ["architect"]


def test_should_end_a_dead_dev_agent_and_leave_it_to_the_reconcile_when_the_tick_runs(config):
    # Arrange
    case = Case(config, [_entry(agent_id="lab-1-dev", role=Role.DEV)])

    # Act
    result = case.tick()

    # Assert
    assert result.ended == ("lab-1-dev",)
    assert (case.bus.commands, case.tmux.killed) == ([], [])
    assert [record.fields["end_reason"] for _, record in case.records.appended] == ["window-closed"]


def test_should_start_fresh_when_a_flagged_session_resumes_and_its_role_is_not_the_validator(config):
    # Arrange
    case = Case(config, [_entry(holdout_read=True)], windows=[OTHER_WINDOW], transcripts=[SESSION])

    # Act
    case.tick()

    # Assert
    [command] = case.bus.commands
    assert (command.agent_id, command.resume_session_id) == ("po", None)


def test_should_resume_a_flagged_validator_when_its_window_is_gone(config):
    # Arrange
    case = Case(
        config,
        [_entry(agent_id="lab-1-validator", role=Role.VALIDATOR, holdout_read=True)],
        windows=[OTHER_WINDOW],
        transcripts=[SESSION],
    )

    # Act
    case.tick()

    # Assert
    [command] = case.bus.commands
    assert (command.agent_id, command.resume_session_id) == ("lab-1-validator", SESSION)


def test_should_resume_a_dead_lab_validator_on_its_own_worktree_when_the_tick_runs(config):
    # Arrange
    case = Case(config, [_entry(agent_id="lab-1-validator", role=Role.VALIDATOR)], transcripts={SESSION})

    # Act
    result = case.tick()

    # Assert
    assert (result.ended, result.resumed) == (("lab-1-validator",), ("lab-1-validator",))
    [command] = case.bus.commands
    assert (command.agent_id, command.cwd, command.resume_session_id) == (
        "lab-1-validator",
        FactoryHome(Path("/home/registry-root")).work / "lab-1" / "validator",
        SESSION,
    )


def test_should_keep_the_last_status_when_the_agent_list_fails_once(config):
    # Arrange
    case = Case(
        config,
        [_entry()],
        agents=[AgentStatus(SESSION, "po", PID, "idle")],
        error=FactoryError(ErrorCode.UNKNOWN, "claude agents --json did not answer"),
    )

    # Act
    result = case.tick()

    # Assert
    assert (case.registry.saved, case.records.appended, case.bus.commands) == ([], [], [])
    assert case.health.messages == {}
    assert (result.statuses_kept, result.checked) == (True, 1)


def test_should_open_claude_agents_problem_when_the_agent_list_fails_twice_in_a_row(config):
    # Arrange
    case = Case(
        config,
        [_entry()],
        error=FactoryError(ErrorCode.UNKNOWN, "claude agents --json did not answer"),
    )

    # Act
    case.tick()
    case.tick()

    # Assert
    assert (
        "failed 2 times in a row: claude agents --json did not answer" in case.health.messages[AGENTS_PROBLEM]
    )
    assert (case.registry.saved, case.records.appended, case.claude.calls) == ([], [], 2)


def test_should_close_the_problem_and_write_statuses_when_the_agent_list_recovers(config):
    # Arrange
    case = Case(
        config,
        [_entry()],
        error=FactoryError(ErrorCode.UNKNOWN, "claude agents --json did not answer"),
    )
    case.tick()
    case.tick()

    # Act
    case.claude.error = None
    case.claude.listed = [AgentStatus(SESSION, "po", PID, "idle")]
    case.tick()

    # Assert
    assert case.health.messages == {}
    assert [session.status for session in case.registry.saved] == [SessionStatus.IDLE]


def test_should_spend_the_retry_budget_when_the_resume_is_refused_and_open_the_problem_next(config):
    # Arrange
    case = Case(config, [_entry(started_at=EARLY_START)], transcripts=[SESSION])
    case.bus.failures = [
        FactoryError(ErrorCode.SESSION_RUNNING, "A live process already holds session"),
    ]

    # Act
    first = case.tick()
    second = case.tick()

    # Assert
    assert (first.resumed, second.resumed) == ((), ())
    assert case.health.messages[AGENTS_PROBLEM].startswith("po ended within")


def test_should_keep_every_status_when_the_config_does_not_load():
    # Arrange
    case = Case(
        None,
        [_entry()],
        config_error=FactoryError(ErrorCode.CONFIG_INVALID, "factory.toml is broken"),
    )

    # Act
    result = case.tick()

    # Assert
    assert (case.claude.calls, case.registry.saved, case.bus.commands) == (0, [], [])
    assert result == TickResponse(statuses_kept=True)


def test_should_resume_nothing_and_keep_every_status_when_a_stop_is_recorded(config):
    # Arrange
    stop = Shutdown(
        stopping=True,
        started_at=NOW,
        sessions=(SessionShutdown("po", ShutdownPhase.TERM, NOW),),
    )
    case = Case(
        config,
        sessions=[_entry()],
        windows=[],
        stops=FakeStops(stop),
    )

    # Act
    result = case.tick()

    # Assert
    assert result.statuses_kept is True
    assert case.bus.commands == []
    assert case.records.appended == []


def test_should_keep_every_status_when_a_restart_record_is_running(config):
    # Arrange
    stop = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(SessionShutdown("po", ShutdownPhase.TERM, NOW, end_reason="runtime-update"),),
    )
    case = Case(config, sessions=[_entry()], windows=[], stops=FakeStops(stop))

    # Act
    result = case.tick()

    # Assert
    assert (result.statuses_kept, case.bus.commands, case.records.appended) == (True, [], [])


def test_should_follow_every_session_when_a_lab_destroy_record_is_running(config):
    # Arrange
    stop = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.SESSION,
        sessions=(SessionShutdown("lab-1-validator", ShutdownPhase.NOTICE, NOW, end_reason="lab-destroyed"),),
    )
    case = Case(config, sessions=[_entry()], windows=[], stops=FakeStops(stop))

    # Act
    result = case.tick()

    # Assert
    assert (result.statuses_kept, result.checked) == (False, 1)


def test_should_keep_the_pane_tail_in_the_dm_notice_and_wake_the_dm_when_a_session_crashes(config):
    # Arrange
    case = Case(
        config,
        [_entry()],
        windows=[WINDOW_DEAD],
        transcripts=[SESSION],
        tail="Error: no API key\nsecond line\n",
    )

    # Act
    case.tick()

    # Assert
    [ended] = [record for _, record in case.records.appended if record.kind == "session.ended"]
    [item] = [record for _, record in case.records.appended if record.kind == "inbox.item"]
    assert case.tmux.tails == ["@3"]
    assert (item.fields["to"], item.fields["item"], item.fields["ref"]) == (
        "delivery-manager",
        "notice",
        ended.id,
    )
    assert item.fields["summary"] == "po crashed; its pane's last lines are kept by the runner"
    # The inbox is committed to the product repo: no pane text may reach a record.
    assert all("Error: no API key" not in str(record.fields) for _, record in case.records.appended)
    assert WakeAgentCommand("delivery-manager", "notice") in case.bus.commands


def test_should_put_the_pane_tail_in_the_health_problem_when_the_crash_ends_the_session(config):
    # Arrange
    clock = Clock()
    case = Case(
        config,
        [_entry(started_at=EARLY_START)],
        windows=[WINDOW_DEAD],
        transcripts=[SESSION],
        clock=clock,
        tail="Error: no API key\n",
    )
    case.tick()
    clock.now = NOW + timedelta(seconds=10)
    case.registry.registered = [_entry(marker="n-2", started_at=NOW + timedelta(seconds=5), window_id="@4")]
    case.tmux.listed = [WINDOW_DEAD, TmuxWindowState("@4", PID, True)]

    # Act
    case.tick()

    # Assert
    assert case.health.messages[AGENTS_PROBLEM] == (
        "po ended within 10 s of its start twice; the runner does not resume it. "
        "Last lines: po: Error: no API key"
    )


def test_should_tell_the_delivery_manager_once_when_the_same_crash_tick_runs_twice(config):
    # Arrange
    case = Case(config, [_entry()], windows=[WINDOW_DEAD], transcripts=[SESSION])

    # Act
    case.tick()
    case.tick()

    # Assert
    notices = [record for _, record in case.records.appended if record.kind == "inbox.item"]
    assert len(notices) == 1
    assert [command for command in case.bus.commands if isinstance(command, WakeAgentCommand)] == [
        WakeAgentCommand("delivery-manager", "notice")
    ]


def test_should_keep_the_pane_tail_in_the_problem_when_a_later_tick_runs(config):
    # Arrange
    clock = Clock()
    case = Case(
        config,
        [_entry(started_at=EARLY_START)],
        windows=[WINDOW_DEAD],
        tail="Error: no API key\n",
        clock=clock,
    )
    case.tick()
    case.tick()
    first_message = case.health.messages[AGENTS_PROBLEM]
    assert "Error: no API key" in first_message

    # Act
    clock.now = NOW + timedelta(minutes=1)
    case.tick()

    # Assert
    assert "Error: no API key" in case.health.messages[AGENTS_PROBLEM]


def test_should_keep_the_story_end_when_the_window_closed_tick_follows_a_final_save(config):
    # Arrange
    entry = _entry(agent_id="lab-1-dev", role=Role.DEV, story_id="4-5")
    case = Case(config, [entry], windows=[OTHER_WINDOW], transcripts=[SESSION])
    save = ConfirmFinalSaveUseCase(case.stops, case.records, case.registry, now=case.clock)
    save.execute(ConfirmFinalSaveRequest("lab-1-dev:final-save:1", "lab-1-dev", SESSION))

    # Act
    result = case.tick()

    # Assert
    [record] = case.records.records("labs/lab-1/agents/lab-1-dev/sessions.jsonl")
    assert record.fields["end_reason"] == "story-end"
    assert (result.ended, case.bus.commands) == ((), [])


def test_should_print_the_story_end_line_when_an_agents_own_process_recorded_the_end(config):
    # Arrange: `celestia final-save` writes `session.ended` before the pane's process exits.
    entry = _entry(agent_id="lab-1-dev", role=Role.DEV, story_id="4-5")
    case = Case(config, [entry], windows=[TmuxWindowState(entry.window_id, PID, True)], transcripts=[SESSION])
    save = ConfirmFinalSaveUseCase(case.stops, case.records, case.registry, now=case.clock)
    save.execute(ConfirmFinalSaveRequest("lab-1-dev:final-save:1", "lab-1-dev", SESSION))
    case.clock.now = NOW + timedelta(minutes=3)

    # Act
    result = case.tick()

    # Assert: the record's time, not this late tick's.
    assert result.ended == ()
    assert case.tmux.printed == [
        (entry.window_id, SESSION, "session ended story-end at 2026-11-02T09:00:00Z")
    ]
    assert case.tmux.killed == []


def test_should_keep_the_story_end_and_its_save_when_the_window_closed_tick_falls_in_the_stop_grace(config):
    # Arrange
    clock = Clock()
    entry = _entry(agent_id="lab-1-dev", role=Role.DEV, story_id="4-5")
    case = Case(config, [entry], windows=[], transcripts=[SESSION], clock=clock)
    stop = StopSessionUseCase(case.stops, case.registry, case.records, case.bus, now=clock)
    advance = AdvanceStopUseCase(case.stops, case.registry, case.records, FakeProcess(), case.tmux, now=clock)
    save = ConfirmFinalSaveUseCase(case.stops, case.records, case.registry, now=clock)
    stop.execute("lab-1-dev", "story-end")
    save.execute(ConfirmFinalSaveRequest("lab-1-dev:final-save:1", "lab-1-dev", SESSION))
    advance.execute(AdvanceStopRequest())
    announced = list(case.bus.commands)

    # Act
    clock.now += timedelta(seconds=6)
    result = case.tick()
    clock.now += timedelta(seconds=6)
    advance.execute(AdvanceStopRequest())

    # Assert
    [record] = case.records.records("labs/lab-1/agents/lab-1-dev/sessions.jsonl")
    assert (record.fields["end_reason"], record.fields["final_save"]) == ("story-end", True)
    assert (result.ended, case.bus.commands) == ((), announced)
