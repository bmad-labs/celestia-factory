import logging
import shlex
from datetime import UTC, datetime, timedelta

import jsonschema
import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.models.requests.advance_stop_request import AdvanceStopRequest
from celestia.modules.sessions.usecases.advance_stop_usecase import AdvanceStopUseCase
from celestia.modules.sessions.usecases.epic_restart_usecase import EpicRestartUseCase
from celestia.modules.sessions.usecases.fakes import (
    FakeEpicRestarts,
    FakeHealth,
    FakeProcess,
    FakeRecords,
    FakeRegistry,
    FakeStops,
    FakeTmux,
)
from celestia.shared.domain.entities.epic_restart_ask import EpicRestartAsk
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import (
    Relaunch,
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.agent_commands import METHODS, field_of
from celestia.shared.domain.rules.epic_restart import epic_restart_key, epic_restart_notice
from celestia.shared.domain.rules.inbox import notice
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.files.repositories.json_epic_restart_repository import (
    JsonEpicRestartRepository,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
TIMEOUT = NOW + timedelta(seconds=181)
EARLIER = NOW - timedelta(minutes=5)
UNIT = "epic-6"
EPIC = WorkUnit(
    id=UNIT,
    flow="project",
    path=".ai-aftifacts/planning-artifacts/epics.md",
    reason="Several Stories share one design.",
    approved_by="po:decision:plan",
)
DM = make_session(
    "delivery-manager", Role.DELIVERY_MANAGER, "s-dm", 41001, display_name="Ganyu", status=SessionStatus.IDLE
)
LEAD = make_session(
    "review-lead", Role.REVIEW_LEAD, "s-lead", 41002, display_name="Keqing", status=SessionStatus.IDLE
)


class Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


class FakePlan:
    """`factory-plan.yaml` as one unit and its Stories, or a read that refused."""

    def __init__(self, stories=(), error: Exception | None = None) -> None:
        self._stories = list(stories)
        self._error = error

    def index(self):
        if self._error is not None:
            raise self._error
        return [EPIC], self._stories

    def add_story(self, story: Story) -> None:
        """A re-plan gains one Story of the same unit."""
        self._stories.append(story)


def _story(story_id: str, unit: str = UNIT) -> Story:
    return Story(
        id=story_id,
        unit=unit,
        title=f"Story {story_id}",
        kind="feature",
        depends_on=(),
        touches=(),
        blueprint_refs=(),
        order=1,
        spec_file=None,
    )


class _Records(FakeRecords):
    """`FakeRecords` that also answers the run-state log paths a Story's run is read from."""

    def __init__(self, runs=(), error: Exception | None = None):
        super().__init__(error)
        self._runs = list(runs)

    def log_paths(self, pattern):
        return tuple(f"runs/{story_id}/state.jsonl" for story_id in self._runs)

    def add_run(self, story_id: str, state: RunState) -> None:
        """One more Story's run state, as the runner writes it."""
        self._runs.append(story_id)
        self.append(f"runs/{story_id}/state.jsonl", _run(story_id, state))


def test_should_open_a_health_problem_when_the_ask_passes_the_attempt_cap():
    # Arrange
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP))
    pending = FakeEpicRestarts([EpicRestartAsk(UNIT, None, EARLIER, 19)])
    health = FakeHealth()
    target = _target(stops=stops, pending=pending, health=health)

    # Act
    target.execute(UNIT)

    # Assert
    [key] = health.messages
    assert key == f"epic-restart:{UNIT}"
    assert "registry/stop.json" in health.messages[key]


def test_should_drop_the_ask_when_the_health_problem_is_opened():
    # Arrange
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP))
    pending = FakeEpicRestarts([EpicRestartAsk(UNIT, None, EARLIER, 19)])
    target = _target(stops=stops, pending=pending, health=FakeHealth())

    # Act
    target.execute(UNIT)

    # Assert
    assert (pending.asks, pending.saves[-1]) == ([], ())


def test_should_keep_the_bad_snapshot_and_open_a_problem_when_it_does_not_parse(tmp_path):
    # Arrange
    snapshot = tmp_path / "registry" / "epic-restart.json"
    snapshot.parent.mkdir()
    snapshot.write_text("{not json", encoding="utf-8")
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP))
    health = FakeHealth()
    target = _target(stops=stops, pending=JsonEpicRestartRepository(snapshot), health=health)

    # Act
    target.execute(UNIT)

    # Assert
    assert snapshot.read_text(encoding="utf-8") == "{not json"
    assert list(health.messages) == ["epic-restart:registry"]


class _FailingRegistry:
    def __init__(self, error: Exception):
        self._error = error

    def sessions(self):
        raise self._error


class _CrashingStops(FakeStops):
    """A stop file that cannot be written, so the test sees what landed before the record did."""

    def save(self, shutdown):
        raise OSError("the stop file does not write")


def _run(story_id: str, state: RunState):
    return Record.create(
        "runner",
        "run.state-changed",
        f"run:{story_id}:{state}",
        {"story_id": story_id, "to": str(state)},
        NOW,
    )


def _ended_plan(*story_ids: str) -> tuple[FakePlan, _Records]:
    """A plan whose named Stories all merged, and the run states that prove it."""
    records = _Records(runs=story_ids)
    for story_id in story_ids:
        records.append(f"runs/{story_id}/state.jsonl", _run(story_id, RunState.MERGED))
    return FakePlan([_story(story_id) for story_id in story_ids]), records


def _target(
    *,
    stops=None,
    registry=None,
    records=None,
    plan=None,
    pending=None,
    bus=None,
    health=None,
    now=None,
) -> EpicRestartUseCase:
    return EpicRestartUseCase(
        stops or FakeStops(),
        registry if registry is not None else FakeRegistry([DM, LEAD]),
        records or FakeRecords(),
        plan or FakePlan(),
        pending if pending is not None else FakeEpicRestarts(),
        bus or FakeBus(),
        health if health is not None else FakeHealth(),
        now=now or Clock(),
    )


def _notices(records, agent_id: str):
    path = record_source("inbox", agent_id=agent_id)
    return [record for record in records.records(path) if record.fields.get("item") == "notice"]


def _ended(records, agent_id: str, session_id: str, end_reason: str = "epic-restart", now=NOW) -> None:
    """The `session.ended` a launch writes when the stop order ends it."""
    records.append(
        record_source("sessions", agent_id=agent_id),
        Record.create(
            "runner",
            "session.ended",
            f"runner:session:{session_id}:end:m-1",
            {
                "agent_id": agent_id,
                "session_id": session_id,
                "end_reason": end_reason,
                "compactions": 0,
                "final_save": True,
            },
            now,
        ),
    )


def test_should_put_both_roles_in_one_restart_record_when_the_retro_pr_merged():
    # Arrange
    stops = FakeStops()
    target = _target(stops=stops)

    # Act
    target.execute(UNIT)

    # Assert
    [shutdown] = stops.saves
    assert shutdown.mode is ShutdownMode.RESTART
    assert [step.agent_id for step in shutdown.sessions] == ["delivery-manager", "review-lead"]
    assert {step.end_reason for step in shutdown.sessions} == {"epic-restart"}
    assert [step.relaunch for step in shutdown.sessions] == [
        Relaunch(Role.DELIVERY_MANAGER, "s-dm", fresh=True),
        Relaunch(Role.REVIEW_LEAD, "s-lead", fresh=True),
    ]


def test_should_restart_the_review_lead_alone_when_the_dm_has_no_session():
    # Arrange
    stops = FakeStops()
    target = _target(stops=stops, registry=FakeRegistry([LEAD]))

    # Act
    target.execute(UNIT)

    # Assert
    [shutdown] = stops.saves
    assert [step.agent_id for step in shutdown.sessions] == ["review-lead"]


def test_should_write_one_notice_for_each_role_when_the_restart_is_due():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target(records=records, bus=bus)

    # Act
    target.execute(UNIT)

    # Assert
    dm, lead = _notices(records, "delivery-manager"), _notices(records, "review-lead")
    assert (dm[0].fields["summary"], lead[0].fields["summary"]) == (
        epic_restart_notice(UNIT),
        epic_restart_notice(UNIT),
    )
    assert (dm[0].fields["ref"], dm[0].request_id) == (
        EPIC.path,
        epic_restart_key(EPIC, None, "delivery-manager"),
    )
    assert [command.agent_id for command in bus.commands] == ["delivery-manager", "review-lead"]
    assert all(isinstance(command, WakeAgentCommand) for command in bus.commands)


def _printed_params(line: str) -> dict[str, str]:
    """The flags of a printed `celestia` line, as the CLI reads them."""
    words = shlex.split(line)
    assert words[:3] == ["celestia", "handover", "write"]
    return {field_of(words[index]): words[index + 1] for index in range(3, len(words), 2)}


@pytest.mark.parametrize("unit", ["epic-7", f"spec-{'a' * 20}"], ids=["epic", "quick"])
def test_should_print_a_command_the_handover_schema_accepts_when_the_restart_notice_is_written(unit):
    # Arrange
    command = METHODS["agent.handover.write"]

    # Act
    printed = epic_restart_notice(unit).split("`")[1]
    # Every flag is printed; only the two placeholder values are the Agent's own.
    params = {
        **_printed_params(printed),
        "request_id": "delivery-manager:handover:1",
        "text": "## Handover Note",
    }
    accepted = jsonschema.validate(params, command.schema)

    # Assert
    assert accepted is None


def test_should_write_no_second_notice_when_the_restart_is_asked_twice():
    # Arrange
    stops, records = FakeStops(), FakeRecords()
    target = _target(stops=stops, records=records)
    target.execute(UNIT)
    first = list(stops.saves)
    # The stop order ends both launches, then a relaunch deletes the record; the inbox keeps the key.
    _ended(records, "delivery-manager", "s-dm")
    _ended(records, "review-lead", "s-lead")
    stops.clear()

    # Act
    target.execute(UNIT)

    # Assert
    assert (len(_notices(records, "delivery-manager")), len(_notices(records, "review-lead"))) == (1, 1)
    assert stops.saves == first


def test_should_restart_again_when_the_replanned_unit_ends_again():
    # Arrange
    plan, records = _ended_plan("6-1")
    stops, pending = FakeStops(), FakeEpicRestarts()
    target = _target(stops=stops, records=records, plan=plan, pending=pending)
    target.execute(UNIT)
    # A relaunch deletes the record once both sessions run again; the inbox keeps the first key.
    stops.clear()

    # Act
    plan.add_story(_story("6-2"))
    records.add_run("6-2", RunState.MERGED)
    target.execute(UNIT)

    # Assert
    assert (len(_notices(records, "delivery-manager")), len(_notices(records, "review-lead"))) == (2, 2)
    assert [step.agent_id for step in stops.saves[-1].sessions] == ["delivery-manager", "review-lead"]


def test_should_write_nothing_when_the_factory_stop_owns_the_record(caplog):
    # Arrange
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP))
    records = FakeRecords()
    target = _target(stops=stops, records=records)

    # Act
    with caplog.at_level(logging.INFO):
        target.execute(UNIT)

    # Assert
    assert (stops.saves, records.appended) == ([], [])
    assert "owns registry/stop.json" in caplog.text


def test_should_keep_the_pending_ask_when_a_session_record_owns_the_stop():
    # Arrange
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.SESSION))
    pending, records = FakeEpicRestarts(), FakeRecords()
    target = _target(stops=stops, records=records, pending=pending)

    # Act
    target.execute(UNIT)

    # Assert
    assert (records.appended, [ask.work_unit for ask in pending.asks]) == ([], [UNIT])


def test_should_restart_on_the_next_tick_when_the_stop_record_cleared():
    # Arrange
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.SESSION))
    pending = FakeEpicRestarts()
    target = _target(stops=stops, pending=pending)
    target.execute(UNIT)
    stops.clear()

    # Act
    target.retry()

    # Assert
    [shutdown] = stops.saves
    assert [step.agent_id for step in shutdown.sessions] == ["delivery-manager", "review-lead"]
    assert pending.asks == []


def test_should_drop_the_pending_ask_when_the_restart_lands():
    # Arrange
    plan, records = FakePlan([_story("6-1")]), _Records(runs=["6-1"])
    records.append("runs/6-1/state.jsonl", _run("6-1", RunState.BUILDING))
    stops, pending = FakeStops(), FakeEpicRestarts()
    target = _target(stops=stops, plan=plan, records=records, pending=pending)
    target.execute(UNIT)

    # Act
    records.append("runs/6-1/state.jsonl", _run("6-1", RunState.MERGED))
    target.execute(UNIT)

    # Assert
    assert pending.asks == []
    assert [step.agent_id for step in stops.shutdown.sessions] == ["delivery-manager", "review-lead"]


def test_should_write_no_restart_and_log_when_the_unit_still_runs(caplog):
    # Arrange
    plan = FakePlan([_story("6-2")])
    records = _Records(runs=["6-2"])
    records.add_run("6-2", RunState.BUILDING)
    stops = FakeStops()
    target = _target(stops=stops, records=records, plan=plan)

    # Act
    with caplog.at_level(logging.INFO):
        target.execute(UNIT)

    # Assert
    assert "Story 6-2 has not ended" in caplog.text
    assert stops.saves == []


def test_should_hold_when_a_story_of_the_unit_has_no_run_state(caplog):
    # Arrange
    plan = FakePlan([_story("6-1"), _story("6-2")])
    records = _Records(runs=["6-1"])
    records.add_run("6-1", RunState.MERGED)
    stops, pending = FakeStops(), FakeEpicRestarts()
    target = _target(stops=stops, records=records, plan=plan, pending=pending)

    # Act
    with caplog.at_level(logging.INFO):
        target.execute(UNIT)

    # Assert
    assert "Story 6-2 has not ended" in caplog.text
    assert ([ask.work_unit for ask in pending.asks], stops.saves) == ([UNIT], [])


def test_should_hold_when_the_review_lead_still_reviews_a_story(caplog):
    # Arrange
    plan = FakePlan([_story("6-1")])
    records = _Records(runs=["6-1", "5-7"])
    records.add_run("6-1", RunState.MERGED)
    records.add_run("5-7", RunState.REVIEWING)
    stops, pending = FakeStops(), FakeEpicRestarts()
    target = _target(stops=stops, records=records, plan=plan, pending=pending)

    # Act
    with caplog.at_level(logging.INFO):
        target.execute(UNIT)

    # Assert
    assert "the Review Lead still works Story 5-7" in caplog.text
    assert ([ask.work_unit for ask in pending.asks], stops.saves) == ([UNIT], [])


def test_should_hold_a_role_that_is_not_idle_when_the_restart_is_due(caplog):
    # Arrange
    busy = make_session(
        "delivery-manager",
        Role.DELIVERY_MANAGER,
        "s-dm",
        41001,
        display_name="Ganyu",
        status=SessionStatus.BUSY,
    )
    stops, pending = FakeStops(), FakeEpicRestarts()
    target = _target(stops=stops, registry=FakeRegistry([busy, LEAD]), pending=pending)

    # Act
    with caplog.at_level(logging.INFO):
        target.execute(UNIT)

    # Assert
    assert "delivery-manager is busy" in caplog.text
    assert ([ask.work_unit for ask in pending.asks], stops.saves) == ([UNIT], [])


def test_should_upgrade_a_signal_restart_step_to_fresh_when_the_epic_restart_is_due():
    # Arrange
    signal = SessionShutdown(
        agent_id="delivery-manager",
        phase=ShutdownPhase.NOTICE,
        noticed_at=NOW,
        end_reason="signal-restart",
        relaunch=Relaunch(Role.DELIVERY_MANAGER, "s-dm"),
    )
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, sessions=(signal,), mode=ShutdownMode.RESTART))
    records = FakeRecords()
    target = _target(stops=stops, records=records)

    # Act
    target.execute(UNIT)

    # Assert
    step = stops.shutdown.session("delivery-manager")
    assert (step.end_reason, step.relaunch) == (
        "epic-restart",
        Relaunch(Role.DELIVERY_MANAGER, "s-dm", fresh=True),
    )
    assert len(_notices(records, "delivery-manager")) == 1


def test_should_send_the_handover_notice_when_a_signal_restart_step_is_upgraded():
    # Arrange
    signal = SessionShutdown(
        agent_id="delivery-manager",
        phase=ShutdownPhase.NOTICE,
        noticed_at=EARLIER,
        end_reason="signal-restart",
        relaunch=Relaunch(Role.DELIVERY_MANAGER, "s-dm"),
    )
    stops = FakeStops(
        Shutdown(stopping=True, started_at=EARLIER, sessions=(signal,), mode=ShutdownMode.RESTART)
    )
    records = FakeRecords()
    target = _target(stops=stops, records=records)

    # Act
    target.execute(UNIT)

    # Assert
    [item] = _notices(records, "delivery-manager")
    assert item.fields["summary"] == epic_restart_notice(UNIT)
    assert item.fields["session_id"] == "s-dm"
    assert stops.shutdown.session("delivery-manager").noticed_at == NOW


def test_should_not_reset_the_clock_when_the_epic_step_notice_already_arrived():
    # Arrange
    epic = SessionShutdown(
        agent_id="delivery-manager",
        phase=ShutdownPhase.NOTICE,
        noticed_at=EARLIER,
        end_reason="epic-restart",
        relaunch=Relaunch(Role.DELIVERY_MANAGER, "s-dm", fresh=True),
    )
    stops = FakeStops(
        Shutdown(stopping=True, started_at=EARLIER, sessions=(epic,), mode=ShutdownMode.RESTART)
    )
    target = _target(stops=stops)

    # Act
    target.execute(UNIT)

    # Assert
    assert stops.shutdown.session("delivery-manager").noticed_at == EARLIER


def test_should_land_the_step_when_the_notice_exists_but_no_step_does():
    # Arrange
    records, stops = FakeRecords(), FakeStops()
    target = _target(stops=stops, records=records)
    for agent_id, role in (("delivery-manager", "delivery-manager"), ("review-lead", "review-lead")):
        records.append(
            record_source("inbox", agent_id=agent_id),
            notice(
                agent_id,
                epic_restart_key(EPIC, None, role),
                EPIC.path,
                epic_restart_notice(UNIT),
                EARLIER,
            ),
        )

    # Act
    target.execute(UNIT)

    # Assert
    [shutdown] = stops.saves
    assert [step.agent_id for step in shutdown.sessions] == ["delivery-manager", "review-lead"]
    assert (len(_notices(records, "delivery-manager")), len(_notices(records, "review-lead"))) == (1, 1)


def test_should_restart_both_roles_when_the_crash_falls_between_the_two_notices():
    # Arrange
    records = FakeRecords()
    bus = FakeBus()
    bus.failures = [KeyError("the second wake was cut")]
    stops, pending = FakeStops(), FakeEpicRestarts()
    target = _target(stops=stops, records=records, pending=pending, bus=bus)
    act = lambda: target.execute(UNIT)
    with pytest.raises(KeyError):
        act()
    # The first notice and its wake ran; the second Role's notice never did, and no record was saved.

    # Act
    target.execute(UNIT)

    # Assert
    [shutdown] = stops.saves
    assert [step.agent_id for step in shutdown.sessions] == ["delivery-manager", "review-lead"]
    assert (len(_notices(records, "delivery-manager")), len(_notices(records, "review-lead"))) == (1, 1)
    assert pending.asks == []


def test_should_write_the_notice_before_the_step_when_a_crash_cuts_the_restart():
    # Arrange
    records, stops, pending = FakeRecords(), _CrashingStops(), FakeEpicRestarts()
    target = _target(stops=stops, records=records, pending=pending)
    act = lambda: target.execute(UNIT)

    # Act
    with pytest.raises(OSError):
        act()

    # Assert
    assert (len(_notices(records, "delivery-manager")), len(_notices(records, "review-lead"))) == (1, 1)
    assert (stops.shutdown, [ask.work_unit for ask in pending.asks]) == (None, [UNIT])


def test_should_write_nothing_when_the_plan_does_not_read(caplog):
    # Arrange
    stops = FakeStops()
    pending = FakeEpicRestarts()
    target = _target(
        stops=stops, plan=FakePlan(error=FactoryError(ErrorCode.INPUT_INVALID, "no")), pending=pending
    )

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(UNIT)

    # Assert
    assert (stops.saves, [ask.work_unit for ask in pending.asks]) == ([], [UNIT])
    assert "the Epic restart waits" in caplog.text


def test_should_keep_the_pending_ask_when_the_registry_does_not_read():
    # Arrange
    stops, pending = FakeStops(), FakeEpicRestarts()
    target = _target(registry=_FailingRegistry(OSError("no registry")), stops=stops, pending=pending)

    # Act
    target.execute(UNIT)

    # Assert
    assert ([ask.work_unit for ask in pending.asks], stops.saves) == ([UNIT], [])


def _advance(stops, registry, clock=None, records=None) -> AdvanceStopUseCase:
    return AdvanceStopUseCase(
        stops,
        registry,
        records or FakeRecords(),
        FakeProcess(),
        FakeTmux(),
        now=clock or Clock(),
    )


def test_should_end_both_sessions_with_epic_restart_when_no_final_save_arrives():
    # Arrange
    stops, registry = FakeStops(), FakeRegistry([DM, LEAD])
    _target(stops=stops, registry=registry).execute(UNIT)
    advance = _advance(stops, registry)

    # Act
    advance.execute(AdvanceStopRequest())
    clock = Clock(TIMEOUT)
    _advance(stops, registry, clock).execute(AdvanceStopRequest())
    _advance(stops, registry, Clock(TIMEOUT + timedelta(seconds=11))).execute(AdvanceStopRequest())

    # Assert
    assert stops.shutdown is not None
    assert [step.phase for step in stops.shutdown.sessions] == [ShutdownPhase.DONE, ShutdownPhase.DONE]
    assert registry.sessions() == []


def test_should_log_a_missed_save_when_the_epic_restart_step_times_out(caplog):
    # Arrange
    stops, registry = FakeStops(), FakeRegistry([DM, LEAD])
    _target(stops=stops, registry=registry).execute(UNIT)
    advance = _advance(stops, registry, Clock(TIMEOUT))
    advance.execute(AdvanceStopRequest())

    # Act
    with caplog.at_level(logging.WARNING):
        _advance(stops, registry, Clock(TIMEOUT)).execute(AdvanceStopRequest())

    # Assert
    assert "no final save within" in caplog.text
    assert "epic-restart" in caplog.text
