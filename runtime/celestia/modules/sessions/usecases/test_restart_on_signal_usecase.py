from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.clocks.models.requests.sweep_obligations_request import (
    SweepObligationsRequest,
)
from celestia.modules.clocks.usecases.sweep_obligations_usecase import SweepObligationsUseCase
from celestia.modules.control.usecases.fakes import FakeBus, FakeHealth, FakeLocks, FakeSnapshots
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.models.requests.restart_sessions_request import RestartSessionsRequest
from celestia.modules.sessions.usecases.fakes import (
    FakeClaudeConfig,
    FakeProcess,
    FakeRecords,
    FakeRegistry,
    FakeStops,
)
from celestia.modules.sessions.usecases.relaunch import RelaunchSession
from celestia.modules.sessions.usecases.restart_on_signal_usecase import (
    RELAUNCH_ATTEMPTS,
    RESTART_PROBLEM,
    RestartOnSignalUseCase,
)
from celestia.shared.domain.entities.config import Profile, TimeoutSettings
from celestia.shared.domain.entities.fakes import SHA, make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.entities.shutdown import (
    Relaunch,
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.inbox import inbox_log, unacked
from celestia.shared.domain.rules.shutdown_notice import shutdown_notice
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
HOME = FactoryHome(Path("/home/.celestia/acme-shop"))
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
DEPLOYED = RuntimeDeploy(SHA, "d" * 64, NOW, Path(f"/runtime/{SHA}"))
PROFILE = Profile(
    model="claude-sonnet-5-5",
    effort="high",
    autocompact_window=500000,
    active_compact_at=0.7,
    active_compact_idle_min=40,
    active_compact_idle_min_tokens=100000,
    late_checkpoint_at=0.9,
    checkpoint_wait_min=10,
    max_compactions=2,
    max_rss_mb=6144,
    max_age_hours=168,
)


class FakeRuntime:
    def __init__(self, deployed=DEPLOYED):
        self.deployed_ = deployed

    def deployed(self):
        return self.deployed_

    def install(self, sha, export, check):
        raise AssertionError("a restart never deploys")

    def digest(self, sha):
        return None


def _session(**changes):
    values = {
        "runtime_sha": SHA,
        "status": SessionStatus.IDLE,
        "profile": PROFILE,
        "started_at": NOW,
    } | changes
    return make_session("po", Role.PO, SESSION, 4321, display_name="Nahida", **values)


class Clock:
    """The use case's `now`: a test moves it to the next tick without waiting."""

    def __init__(self, at=NOW):
        self.at = at

    def __call__(self):
        return self.at

    def advance(self, minutes):
        self.at += timedelta(minutes=minutes)


class FakeConfig:
    def __init__(self, settings=None):
        self.settings = settings or TimeoutSettings()

    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(timeouts=self.settings))


def _target(
    sessions=(),
    shutdown=None,
    deployed=DEPLOYED,
    rss_mb=1024,
    transcripts=(),
    relaunch_failure=None,
    health=None,
    control=None,
    config=None,
    clock=None,
    commands=None,
    records=None,
):
    bus = FakeBus()
    bus.failures = [relaunch_failure] if relaunch_failure is not None else []
    health = health or FakeHealth()
    target = RestartOnSignalUseCase(
        FakeRegistry(sessions),
        FakeStops(shutdown),
        FakeRuntime(deployed),
        FakeProcess(commands=commands if commands is not None else {4321: f"claude --session-id {SESSION}"}),
        FakeLocks(),
        RelaunchSession(bus, FakeGit(), FakeAppToken(), HOME, FakeClaudeConfig(transcripts)),
        records or FakeRecords(),
        bus,
        health,
        FakeSnapshots({"control.json": control} if control is not None else {}),
        FakeConfig(config),
        now=clock or Clock(),
    )
    target._process.rss_mb = lambda pid: rss_mb
    return target, bus, health


def test_should_enqueue_a_runtime_update_step_and_ring_the_session_when_it_runs_an_older_sha():
    # Arrange
    entry = _session(runtime_sha="a" * 40)
    target, bus, _ = _target([entry])

    # Act
    result = target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert (step.agent_id, step.phase, step.end_reason) == ("po", ShutdownPhase.NOTICE, "runtime-update")
    assert step.relaunch == Relaunch(Role.PO, SESSION)
    assert target._stop.read().mode is ShutdownMode.RESTART
    assert result.checked == 1
    assert [type(command).__name__ for command in bus.commands] == ["WakeAgentCommand"]
    [record] = target._records.records("agents/po/inbox.jsonl")
    assert (record.kind, record.fields["item"], record.fields["ref"]) == (
        "inbox.item",
        "notice",
        f"runtime/{SHA}",
    )
    assert record.fields["summary"] == shutdown_notice("runtime-update")
    assert record.fields["session_id"] == SESSION


@pytest.mark.parametrize(
    "changes",
    [
        {"compactions": 2},
        {"compactions": 5},
        {"compactions": 0, "started_at": NOW - timedelta(hours=168)},
    ],
    ids=["at-the-compaction-limit", "past-the-compaction-limit", "at-the-age-limit"],
)
def test_should_enqueue_a_signal_restart_step_when_the_profile_limit_is_reached(changes):
    # Arrange
    target, _, _ = _target([_session(**changes)])

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert (step.end_reason, step.relaunch) == ("signal-restart", Relaunch(Role.PO, SESSION))
    [record] = target._records.records("agents/po/inbox.jsonl")
    assert record.fields["summary"] == shutdown_notice("signal-restart")


def test_should_enqueue_a_signal_restart_step_when_the_memory_limit_is_reached():
    # Arrange
    target, _, _ = _target([_session()], rss_mb=6144)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert [step.end_reason for step in target._stop.read().sessions] == ["signal-restart"]


@pytest.mark.parametrize(
    ("changes", "rss_mb"),
    [
        ({}, 1024),
        ({"runtime_sha": SHA, "compactions": 1, "status": SessionStatus.BUSY}, 8192),
        ({"profile": None}, 8192),
    ],
    ids=["inside-every-limit", "busy-session", "pre-1-17-entry"],
)
def test_should_enqueue_no_step_when_the_session_is_not_due(changes, rss_mb):
    # Arrange
    target, bus, _ = _target([_session(**changes)], rss_mb=rss_mb)

    # Act
    result = target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert (result.checked, bus.commands) == (0, [])


def test_should_skip_the_rss_check_when_the_profile_holds_no_memory_limit():
    # Arrange
    entry = _session(profile=Profile(**{**PROFILE.to_document(), "max_rss_mb": 0}))
    target, _, _ = _target([entry], rss_mb=100_000)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None


def test_should_read_the_stored_profile_not_the_file_on_disk_when_the_config_changed():
    # Arrange
    # The session launched with `max_compactions = 2`; `config/` now says 9, and only the entry decides.
    entry = _session(compactions=2, profile=Profile(**{**PROFILE.to_document(), "max_compactions": 2}))
    target, _, _ = _target([entry])

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert [step.end_reason for step in target._stop.read().sessions] == ["signal-restart"]


def test_should_leave_every_session_alone_when_a_factory_stop_is_recorded():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        sessions=(SessionShutdown("po", ShutdownPhase.NOTICE, NOW),),
    )
    target, bus, _ = _target([_session(runtime_sha="a" * 40)], shutdown=shutdown)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() == shutdown
    assert (bus.commands, target._records.appended) == ([], [])


def test_should_leave_every_session_alone_when_a_lab_destroy_record_is_running():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.SESSION,
        sessions=(SessionShutdown("lab-1-validator", ShutdownPhase.NOTICE, NOW, end_reason="lab-destroyed"),),
    )
    target, bus, _ = _target([_session(runtime_sha="a" * 40)], shutdown=shutdown)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() == shutdown
    assert (bus.commands, target._records.appended) == ([], [])


def test_should_drop_the_lab_destroy_step_when_it_is_done_and_relaunch_nothing():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(SessionShutdown("lab-1-validator", ShutdownPhase.DONE, NOW, end_reason="lab-destroyed"),),
    )
    target, bus, _ = _target([], shutdown=shutdown)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert bus.commands == []


def test_should_carry_the_holdout_flag_into_the_restart_step_when_the_session_read_holdouts():
    # Arrange
    target, _, _ = _target([_session(runtime_sha="a" * 40, holdout_read=True)])

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert step.relaunch == Relaunch(Role.PO, SESSION, True)


def test_should_start_fresh_when_a_flagged_session_restarts_and_leaves_a_transcript():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            SessionShutdown(
                "po",
                ShutdownPhase.DONE,
                NOW,
                end_reason="signal-restart",
                relaunch=Relaunch(Role.PO, SESSION, True),
            ),
        ),
    )
    target, bus, _ = _target([], shutdown=shutdown, transcripts={SESSION})

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert bus.commands[0].resume_session_id is None


def test_should_launch_the_session_again_and_drop_its_step_when_the_step_is_done():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            SessionShutdown(
                "po",
                ShutdownPhase.DONE,
                NOW,
                end_reason="runtime-update",
                relaunch=Relaunch(Role.PO, SESSION),
            ),
        ),
    )
    target, bus, _ = _target([], shutdown=shutdown, transcripts={SESSION})

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    [command] = bus.commands
    assert command == LaunchSessionCommand(
        "po",
        Role.PO,
        HOME.work / "po",
        "Load the factory-po skill and follow its boot read order.",
        SESSION,
    )


def test_should_start_fresh_when_the_restarted_session_left_no_transcript():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            SessionShutdown(
                "po",
                ShutdownPhase.DONE,
                NOW,
                end_reason="signal-restart",
                relaunch=Relaunch(Role.PO, SESSION),
            ),
        ),
    )
    target, bus, _ = _target([], shutdown=shutdown)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert bus.commands[0].resume_session_id is None


def test_should_keep_the_step_and_open_no_problem_when_the_first_relaunch_is_refused():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            SessionShutdown(
                "po",
                ShutdownPhase.DONE,
                NOW,
                end_reason="runtime-update",
                relaunch=Relaunch(Role.PO, SESSION),
            ),
        ),
    )
    refused = FactoryError(ErrorCode.SESSION_RUNNING, "A live process already holds session")
    target, _bus, health = _target([], shutdown=shutdown, relaunch_failure=refused)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert [step.agent_id for step in target._stop.read().sessions] == ["po"]
    assert health.open == {}


def test_should_drop_the_step_and_open_the_restart_problem_when_three_relaunches_are_refused():
    # Arrange
    shutdown = Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            SessionShutdown(
                "po",
                ShutdownPhase.DONE,
                NOW,
                end_reason="runtime-update",
                relaunch=Relaunch(Role.PO, SESSION),
            ),
        ),
    )
    refused = FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Nahida")
    target, bus, health = _target([], shutdown=shutdown)

    # Act
    for _ in range(3):
        bus.failures = [refused]
        target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    [problem] = health.problems()
    assert (problem.key, "Nahida" in problem.message) == (RESTART_PROBLEM, True)


def test_should_enqueue_nothing_when_no_runtime_is_deployed():
    # Arrange
    target, bus, _ = _target([_session(runtime_sha="a" * 40)], deployed=None)

    # Act
    result = target.execute(RestartSessionsRequest())

    # Assert
    assert (result.checked, bus.commands, target._stop.read()) == (0, [], None)


def test_should_enqueue_a_runtime_update_step_for_a_lab_validator_when_it_runs_an_older_sha():
    # Arrange: a Lab is open and its App Validator still runs the tree before the deploy.
    lab = make_session(
        "lab-1-validator",
        Role.VALIDATOR,
        SESSION,
        4321,
        status=SessionStatus.IDLE,
        runtime_sha="a" * 40,
        profile=PROFILE,
    )
    target, bus, _ = _target([lab])

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert (step.agent_id, step.phase, step.end_reason) == (
        "lab-1-validator",
        ShutdownPhase.NOTICE,
        "runtime-update",
    )
    assert step.relaunch == Relaunch(Role.VALIDATOR, SESSION)
    assert [type(command).__name__ for command in bus.commands] == ["WakeAgentCommand"]


def test_should_give_a_later_restart_its_own_attempts_when_an_earlier_one_was_given_up():
    # Arrange
    def done_step():
        return Shutdown(
            stopping=True,
            started_at=NOW,
            mode=ShutdownMode.RESTART,
            sessions=(
                SessionShutdown(
                    "po",
                    ShutdownPhase.DONE,
                    NOW,
                    end_reason="runtime-update",
                    relaunch=Relaunch(Role.PO, SESSION),
                ),
            ),
        )

    refused = FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Nahida")
    target, bus, _ = _target([], shutdown=done_step())
    for _ in range(3):
        bus.failures = [refused]
        target.execute(RestartSessionsRequest())

    # Act: a new restart of the same Agent, refused once, must still wait for its next tick.
    target._stop.save(done_step())
    bus.failures = [refused]
    target.execute(RestartSessionsRequest())

    # Assert
    assert [step.agent_id for step in target._stop.read().sessions] == ["po"]


def _stuck():
    return Shutdown(
        stopping=True,
        started_at=NOW,
        mode=ShutdownMode.RESTART,
        sessions=(
            SessionShutdown(
                "po",
                ShutdownPhase.DONE,
                NOW,
                end_reason="signal-restart",
                relaunch=Relaunch(Role.PO, SESSION),
            ),
        ),
    )


def test_should_keep_the_restart_record_when_the_deploy_read_fails_once():
    # Arrange
    target, _, health = _target([], shutdown=_stuck(), deployed=None)

    # Act
    result = target.execute(RestartSessionsRequest())

    # Assert
    assert (target._stop.cleared, target._stop.read() == _stuck(), result.checked) == (0, True, 0)
    assert health.problems() == []


def test_should_clear_the_restart_record_when_the_deploy_cannot_be_read():
    # Arrange
    target, _, health = _target([], shutdown=_stuck(), deployed=None)

    # Act
    for _ in range(RELAUNCH_ATTEMPTS):
        target.execute(RestartSessionsRequest())

    # Assert
    assert (target._stop.cleared, target._stop.read()) == (1, None)
    assert [problem.key for problem in health.problems()] == [RESTART_PROBLEM]


def test_should_restart_the_od_when_it_waited_on_a_prompt_for_blocked_session_restart_min():
    # Arrange
    clock = Clock()
    target, _, _ = _target([_session(status=SessionStatus.BLOCKED)], clock=clock)

    # Act
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    result = target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert (step.agent_id, step.phase, step.end_reason) == ("po", ShutdownPhase.NOTICE, "signal-restart")
    assert step.relaunch == Relaunch(Role.PO, SESSION)
    assert result.checked == 1


def test_should_restart_a_deaf_idle_session_when_its_problem_lasts_blocked_session_restart_min():
    # Arrange
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    target, _, _ = _target([_session(status=SessionStatus.IDLE)], health=health, records=records)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert (step.agent_id, step.end_reason) == ("po", "signal-restart")


def test_should_not_restart_a_stuck_session_when_the_factory_holds():
    # Arrange
    clock = Clock()
    control = {"paused": False, "holds": ["po"]}
    target, _, _ = _target([_session(status=SessionStatus.BLOCKED)], control=control, clock=clock)

    # Act
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None


def test_should_not_restart_a_stuck_session_when_the_factory_is_paused():
    # Arrange
    clock = Clock()
    target, _, _ = _target([_session(status=SessionStatus.BLOCKED)], control={"paused": True}, clock=clock)

    # Act
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None


def test_should_resume_the_same_session_id_when_a_stuck_session_restarts():
    # Arrange
    clock = Clock()
    target, bus, _ = _target([_session(status=SessionStatus.BLOCKED)], clock=clock, transcripts={SESSION})
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    record = target._stop.read()
    [step] = record.sessions
    target._stop.save(record.with_session(replace(step, phase=ShutdownPhase.DONE)))
    target._registry.registered = []

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    launches = [command for command in bus.commands if isinstance(command, LaunchSessionCommand)]
    assert [command.resume_session_id for command in launches] == [SESSION]


def test_should_write_one_restart_limit_problem_when_the_cap_is_reached():
    # Arrange
    clock = Clock()
    target, _, health = _target(
        [_session(status=SessionStatus.BLOCKED)],
        clock=clock,
        config=TimeoutSettings(session_restart_cap=2),
    )

    # Act
    target.execute(RestartSessionsRequest())
    for _ in range(2):
        clock.advance(10)
        target.execute(RestartSessionsRequest())
        target._stop.clear()
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert health.added.count("session-restart-limit:po") == 1
    [problem] = health.problems()
    assert problem.key == "session-restart-limit:po"
    assert "restarted it 2 times" in problem.message
    assert "the last at 2026-11-02T09:20:00" in problem.message
    assert "(blocked-session)" in problem.message


def test_should_clear_the_restart_limit_marker_when_a_busy_session_is_working_again():
    # Arrange
    health = FakeHealth()
    health.add("session-restart-limit:po", "the runner restarted it 2 times", NOW)
    target, _, _ = _target([_session(status=SessionStatus.BUSY)], health=health)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert health.problems() == []


def _deaf_health():
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    return health


def test_should_clear_the_deaf_problem_when_the_agent_acked_every_item():
    # Arrange
    records = FakeRecords()
    item = Record.create(
        "runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message", "ref": "r"}, NOW
    )
    records.append(inbox_log("po"), item)
    records.append(
        inbox_log("po"),
        Record.create("po", "inbox.acked", "po:ack:1", {"items": [item.id]}, NOW),
    )
    health = _deaf_health()
    target, _, _ = _target([_session(status=SessionStatus.IDLE)], health=health, records=records)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert health.problems() == []


def test_should_clear_the_deaf_problem_of_a_session_that_has_no_registry_entry():
    # Arrange
    health = _deaf_health()
    target, _, _ = _target([], health=health)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert health.problems() == []


def test_should_not_restart_a_session_whose_process_is_gone():
    # Arrange
    health = _deaf_health()
    target, _, _ = _target([_session(status=SessionStatus.IDLE)], health=health, commands={})

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None


def test_should_clear_a_stale_restart_limit_marker_when_the_runner_starts():
    # Arrange
    health = FakeHealth()
    health.add("session-restart-limit:po", "the runner restarted it 2 times", NOW - timedelta(hours=2))
    target, _, _ = _target([_session(status=SessionStatus.BLOCKED)], health=health)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert health.problems() == []


def test_should_take_the_deploy_restart_at_the_cap_when_the_session_runs_an_older_sha():
    # Arrange
    clock = Clock()
    target, _, health = _target(
        [_session(status=SessionStatus.BLOCKED)],
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    target._registry.registered = [_session(runtime_sha="a" * 40, status=SessionStatus.BLOCKED)]

    # Act
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert step.end_reason == "runtime-update"
    assert health.added.count("session-restart-limit:po") == 0


def test_should_give_a_recovered_session_a_second_restart_episode():
    # Arrange
    clock = Clock()
    target, _, health = _target(
        [_session(status=SessionStatus.BLOCKED)],
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    target._registry.registered = [_session(status=SessionStatus.IDLE)]

    # Act: a real recovery lasts `blocked_session_restart_min` before the session is stuck again.
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    target._registry.registered = [_session(status=SessionStatus.BLOCKED)]
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert step.end_reason == "signal-restart"
    assert health.added.count("session-restart-limit:po") == 0


def test_should_clear_the_restart_limit_marker_of_a_session_that_ended_mid_run():
    # Arrange
    health = FakeHealth()
    target, _, _ = _target([_session(status=SessionStatus.IDLE)], health=health)
    target.execute(RestartSessionsRequest())

    # Act
    health.add("session-restart-limit:po", "the runner restarted it 2 times", NOW)
    target._registry.registered = []
    target.execute(RestartSessionsRequest())

    # Assert
    assert health.problems() == []


class SweepClock:
    """The sweep's clock: the current moment and the awake time since a moment."""

    def __init__(self, at):
        self.at = at

    def now(self):
        return self.at

    def awake_since(self, moment):
        return AwakeDuration((self.at - moment).total_seconds())


class SweepPlan:
    """A plan with no Story: these sweeps have none, so no title is read."""


class SweepCloseEscalation:
    """These sweeps hold no open owner question, so nothing is closed."""


class SweepGit:
    def ls_tree(self, path, ref):
        return ()


class FlakyHealth(FakeHealth):
    """The first `problems` read fails, as one transient file fault does."""

    def __init__(self):
        super().__init__()
        self.fail = True

    def problems(self):
        if self.fail:
            self.fail = False
            raise OSError("health did not read")
        return super().problems()


def test_should_clear_the_restart_markers_after_a_health_read_fault():
    # Arrange
    health = FlakyHealth()
    health.add("session-restart-limit:po", "the runner restarted it 2 times", NOW)
    target, _, _ = _target([_session(status=SessionStatus.BLOCKED)], health=health)

    # Act
    target.execute(RestartSessionsRequest())
    target.execute(RestartSessionsRequest())

    # Assert
    assert health.problems() == []


def test_should_hit_the_cap_when_a_starting_tick_sits_between_two_stuck_episodes():
    # Arrange
    clock = Clock()
    target, _, health = _target(
        [_session(status=SessionStatus.BLOCKED)],
        clock=clock,
        config=TimeoutSettings(session_restart_cap=2),
    )
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    target._registry.registered = [_session(status=SessionStatus.STARTING)]
    clock.advance(1)
    target.execute(RestartSessionsRequest())
    target._registry.registered = [_session(status=SessionStatus.BLOCKED)]
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    target._registry.registered = [_session(status=SessionStatus.STARTING)]
    clock.advance(1)
    target.execute(RestartSessionsRequest())
    target._registry.registered = [_session(status=SessionStatus.BLOCKED)]
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Act: the third stuck episode reaches the cap.
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    bus = FakeBus()
    sweep = SweepObligationsUseCase(
        FakeRecords(),
        FakeRegistry([_session(status=SessionStatus.BLOCKED)]),
        health,
        FakeConfig(TimeoutSettings()),
        bus,
        SweepClock(clock.at),
        SweepGit(),
        Path("/gate"),
        "acme-shop",
        SweepPlan(),
        SweepCloseEscalation(),
    )
    sweep.execute(SweepObligationsRequest())

    # Assert
    assert target._stop.read() is None
    [problem] = health.problems()
    assert problem.key == "session-restart-limit:po"
    assert "restarted it 2 times" in problem.message
    assert [command for command in bus.commands if command.__class__.__name__ == "OpenEscalationCommand"]


def test_should_reset_the_restart_count_when_a_proven_wake_shows_the_agent_busy():
    # Arrange
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()

    # Act: the wake proved itself, then a new unproven cycle starts.
    target._registry.registered = [_session(status=SessionStatus.BUSY)]
    target.execute(RestartSessionsRequest())
    target._registry.registered = [_session(status=SessionStatus.IDLE)]
    health.add("deaf-session:po", "po is idle", clock.at - timedelta(minutes=10))
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert step.end_reason == "signal-restart"
    assert health.added.count("session-restart-limit:po") == 0


def test_should_reset_the_restart_count_when_the_agent_acks_its_work():
    # Arrange
    records = FakeRecords()
    item = Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW)
    records.append(inbox_log("po"), item)
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    records.append(
        inbox_log("po"),
        Record.create(
            "po",
            "inbox.acked",
            "po:ack:1",
            {"items": [record.id for record in unacked(records.records(inbox_log("po")))]},
            clock.at,
        ),
    )

    # Act: the ack clears the deaf key, then new work goes unproven.
    target.execute(RestartSessionsRequest())
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:2", {"to": "po", "item": "message"}, NOW),
    )
    health.add("deaf-session:po", "po is idle", clock.at - timedelta(minutes=10))
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert step.end_reason == "signal-restart"
    assert health.added.count("session-restart-limit:po") == 0


def test_should_hit_the_cap_on_the_second_deaf_episode_when_boot_tick_keeps_the_key():
    # Arrange: cap 1, a deaf session restarted once, then it boots as STARTING.
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    target._registry.registered = [_session(status=SessionStatus.STARTING)]
    clock.advance(1)
    target.execute(RestartSessionsRequest())

    # Act: the session is idle again while the deaf key still stands.
    target._registry.registered = [_session(status=SessionStatus.IDLE)]
    clock.advance(1)
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    bus = FakeBus()
    sweep = SweepObligationsUseCase(
        FakeRecords(),
        FakeRegistry([_session(status=SessionStatus.IDLE)]),
        health,
        FakeConfig(TimeoutSettings()),
        bus,
        SweepClock(clock.at),
        SweepGit(),
        Path("/gate"),
        "acme-shop",
        SweepPlan(),
        SweepCloseEscalation(),
    )
    sweep.execute(SweepObligationsRequest())

    # Assert
    assert target._stop.read() is None
    keys = {problem.key for problem in health.problems()}
    assert "session-restart-limit:po" in keys
    assert [command for command in bus.commands if command.__class__.__name__ == "OpenEscalationCommand"]


def test_should_not_count_a_lingering_boot_as_healthy_time():
    # Arrange: the session was restarted once, then sits in STARTING.
    clock = Clock()
    target, _, health = _target(
        [_session(status=SessionStatus.BLOCKED)],
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    target._registry.registered = [_session(status=SessionStatus.STARTING)]

    # Act
    for _ in range(11):
        clock.advance(1)
        target.execute(RestartSessionsRequest())

    # Assert
    assert target._stuck_restarts == {"po": 1}
    assert health.added.count("session-restart-limit:po") == 0


def test_should_keep_the_stuck_clock_across_a_boot_tick():
    # Arrange: one deaf restart, then the session boots and returns idle two minutes later.
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=2),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    target._registry.registered = [_session(status=SessionStatus.STARTING)]
    clock.advance(1)
    target.execute(RestartSessionsRequest())

    # Act
    target._registry.registered = [_session(status=SessionStatus.IDLE)]
    clock.advance(1)
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert target._stuck_restarts == {"po": 1}


def test_should_not_count_a_health_read_fault_as_a_recovery():
    # Arrange: one deaf restart, then the health file does not read for one tick.
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FlakyHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    health.fail = False
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()

    # Act
    health.fail = True
    clock.advance(1)
    target.execute(RestartSessionsRequest())
    clock.advance(9)
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert "session-restart-limit:po" in {problem.key for problem in health.problems()}


def test_should_not_restart_again_when_a_new_item_clears_the_deaf_key():
    # Arrange: cap 1, one deaf restart, then a new item makes the handler drop the key.
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()
    health.remove("deaf-session:po")
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:2", {"to": "po", "item": "message"}, NOW),
    )

    # Act: the new cycle stays unproven, so its own clock runs and the cap still counts the first restart.
    target.execute(RestartSessionsRequest())
    health.add("deaf-session:po", "po is idle", clock.at - timedelta(minutes=10))
    target.execute(RestartSessionsRequest())
    bus = FakeBus()
    sweep = SweepObligationsUseCase(
        FakeRecords(),
        FakeRegistry([_session(status=SessionStatus.IDLE)]),
        health,
        FakeConfig(TimeoutSettings()),
        bus,
        SweepClock(clock.at),
        SweepGit(),
        Path("/gate"),
        "acme-shop",
        SweepPlan(),
        SweepCloseEscalation(),
    )
    sweep.execute(SweepObligationsRequest())

    # Assert
    assert target._stop.read() is None
    assert "session-restart-limit:po" in {problem.key for problem in health.problems()}
    assert [command for command in bus.commands if command.__class__.__name__ == "OpenEscalationCommand"]


def test_should_write_a_notice_for_each_restart_of_one_session():
    # Arrange
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=5),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()

    # Act: the session resumed with a new run, then goes deaf again.
    target._registry.registered = [
        _session(status=SessionStatus.IDLE, started_at=NOW + timedelta(minutes=10))
    ]
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    notices = [record for record in records.records(inbox_log("po")) if record.fields.get("item") == "notice"]
    assert len(notices) == 2
    assert notices[0].request_id != notices[1].request_id


def test_should_reset_the_restart_count_when_a_session_ends():
    # Arrange: cap 1, one deaf restart, then the session ends.
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW - timedelta(minutes=10))
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        config=TimeoutSettings(session_restart_cap=1),
    )
    target.execute(RestartSessionsRequest())
    target._stop.clear()

    # Act: the session ends, then a new session of the same Agent is blocked.
    target._registry.registered = []
    target.execute(RestartSessionsRequest())
    target._registry.registered = [_session(status=SessionStatus.BLOCKED)]
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert step.end_reason == "signal-restart"
    assert health.added.count("session-restart-limit:po") == 0


def test_should_not_restart_a_dead_session_that_still_has_an_unacked_item():
    # Arrange
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = _deaf_health()
    clock = Clock()
    target, _, _ = _target(
        [_session(status=SessionStatus.IDLE)],
        health=health,
        records=records,
        clock=clock,
        commands={},
    )

    # Act
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    assert target._stop.read() is None
    assert health.problems() == []


def test_should_clear_the_deaf_key_when_a_busy_session_is_working_again():
    # Arrange: the item still waits, so only the non-idle status decides the key.
    records = FakeRecords()
    records.append(
        inbox_log("po"),
        Record.create("runner", "inbox.item", "runner:item:1", {"to": "po", "item": "message"}, NOW),
    )
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW)
    target, _, _ = _target([_session(status=SessionStatus.BUSY)], health=health, records=records)

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert health.problems() == []


def test_should_not_count_a_runtime_update_restart_as_a_stuck_restart():
    # Arrange
    clock = Clock()
    target, _, _ = _target([_session(runtime_sha="a" * 40, status=SessionStatus.BLOCKED)], clock=clock)

    # Act
    target.execute(RestartSessionsRequest())
    clock.advance(10)
    target.execute(RestartSessionsRequest())

    # Assert
    [step] = target._stop.read().sessions
    assert (step.end_reason, target._stuck_restarts) == ("runtime-update", {})


def test_should_clear_the_stuck_clock_and_its_marker_when_the_session_is_idle_again():
    # Arrange
    health = FakeHealth()
    health.add("session-restart-limit:po", "the runner restarted it 2 times", NOW)
    clock = Clock()
    target, _, _ = _target([_session(status=SessionStatus.IDLE)], clock=clock, health=health)
    target._stuck_since["po"] = NOW
    target._limit_written.add("po")

    # Act
    target.execute(RestartSessionsRequest())

    # Assert
    assert (target._stuck_since, target._limit_written) == ({}, set())
    assert health.problems() == []
