from datetime import UTC, datetime, timedelta

from celestia.modules.sessions.models.presenters.wake_presenter import WakePresenter
from celestia.modules.sessions.models.requests.compact_session_request import CompactSessionRequest
from celestia.modules.sessions.usecases.compact_session_usecase import CompactSessionUseCase
from celestia.modules.sessions.usecases.fakes import (
    FakeCompactionStates,
    FakeHealth,
    FakeRecords,
    FakeRegistry,
    FakeTmux,
)
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules import compaction
from celestia.shared.domain.rules.doorbell import checkpoint_message, restore_message
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.types.awake_duration import AwakeDuration

NOW = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
STARTED = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
CHECKPOINT = "0199a6f0-0800-7000-8000-000000000800"
HANDOVER = record_source("handover", agent_id="po")
PROFILE = Profile(
    model="opus",
    effort="high",
    autocompact_window=500_000,
    active_compact_at=0.80,
    active_compact_idle_min=40,
    active_compact_idle_min_tokens=100_000,
    late_checkpoint_at=0.90,
    checkpoint_wait_min=10,
    max_compactions=2,
    max_rss_mb=6144,
)


class Clock:
    """The two clocks the step reads; `slept` is awake time the Mac lost."""

    def __init__(self, at=NOW, slept=0.0):
        self.at = at
        self.slept = slept

    def now(self):
        return self.at

    def advance(self, seconds):
        self.at += timedelta(seconds=seconds)

    def awake_since(self, moment):
        return AwakeDuration(max(0.0, (self.at - moment).total_seconds() - self.slept))


class FakeMeters:
    def __init__(self, readings=()):
        self.current = list(readings)

    def readings(self):
        return list(self.current)

    def save(self, reading):
        self.current = [reading]


class FakeSnapshots:
    def __init__(self, document=None):
        self.document = document

    def read(self, name):
        return self.document

    def replace(self, name, document):
        self.document = document


class FakeBus:
    """Answers one landed rung per carried line, or none when `step` is None."""

    def __init__(self, step="socket"):
        self.commands = []
        self.step = step

    def execute(self, command):
        self.commands.append(command)
        if command.message is None:
            return WakePresenter(command.agent_id)
        return WakePresenter(command.agent_id, "w-1", self.step)


def _checkpoint(record_id: str = CHECKPOINT, at: datetime = NOW, scope: str = "checkpoint") -> Record:
    return Record(
        record_id,
        at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "po",
        "handover.written",
        f"po:handover:{record_id}",
        {"scope": scope, "text": "## Doing\n- merging 1-2"},
    )


def _state(**changes) -> CompactionState:
    fields = {
        "session_id": SESSION,
        "phase": CompactionPhase.NORMAL,
        "checkpoint_due": False,
        "written_at": NOW,
    }
    return CompactionState(**{**fields, **changes})


def _reading(context_tokens: int | None = 460_000, cost_usd: float = 4.21) -> MeterReading:
    return MeterReading(session_id=SESSION, cost_usd=cost_usd, written_at=NOW, context_tokens=context_tokens)


def _target(
    status=SessionStatus.IDLE,
    state=None,
    reading=None,
    checkpoints=(),
    clock=None,
    tmux=None,
    bus=None,
    health=None,
    profile=PROFILE,
    started_at=STARTED,
):
    entry = make_session(
        "po",
        Role.PO,
        SESSION,
        1001,
        status=status,
        profile=profile,
        started_at=started_at,
        display_name="Nahida",
        window_id="@7",
    )
    records = FakeRecords()
    for record in checkpoints:
        records.append(HANDOVER, record)
    states = FakeCompactionStates([state] if state is not None else [])
    target = CompactSessionUseCase(
        FakeRegistry([entry]),
        FakeMeters([reading] if reading is not None else []),
        states,
        records,
        FakeSnapshots(),
        health if health is not None else FakeHealth(),
        bus if bus is not None else FakeBus(),
        tmux if tmux is not None else FakeTmux(),
        clock if clock is not None else Clock(),
    )
    return target, states, records


def _run(target, times: int = 1):
    for _ in range(times):
        target.execute(CompactSessionRequest())


def test_should_ring_the_checkpoint_doorbell_when_the_context_reaches_the_share():
    # Arrange
    bus = FakeBus()
    target, states, _ = _target(reading=_reading(), bus=bus)

    # Act
    _run(target)

    # Assert
    [command] = bus.commands
    assert command.message == checkpoint_message()
    assert states.states[SESSION].phase is CompactionPhase.CHECKPOINT_REQUESTED


def test_should_ring_the_doorbell_when_an_idle_session_passes_the_idle_limits_and_has_activity():
    # Arrange
    bus = FakeBus()
    idle = _state(written_at=NOW - timedelta(minutes=41))
    target, states, _ = _target(state=idle, reading=_reading(context_tokens=150_000), bus=bus)

    # Act
    _run(target)

    # Assert
    [command] = bus.commands
    assert command.message == checkpoint_message()
    assert states.states[SESSION].phase is CompactionPhase.CHECKPOINT_REQUESTED


def test_should_ring_nothing_when_the_idle_session_is_below_the_minimum_tokens():
    # Arrange
    bus = FakeBus()
    idle = _state(written_at=NOW - timedelta(minutes=60))
    target, states, _ = _target(state=idle, reading=_reading(context_tokens=99_999), bus=bus)

    # Act
    _run(target)

    # Assert
    assert bus.commands == []
    assert states.states[SESSION].phase is CompactionPhase.NORMAL


def test_should_ring_nothing_when_the_quiet_session_cost_did_not_rise_above_the_baseline():
    # Arrange
    bus = FakeBus()
    quiet = _state(written_at=NOW - timedelta(minutes=90), quiet_baseline_cost_usd=4.21)
    target, _, _ = _target(state=quiet, reading=_reading(context_tokens=150_000, cost_usd=4.21), bus=bus)

    # Act
    _run(target)

    # Assert
    assert bus.commands == []


def test_should_save_the_quiet_baseline_when_the_first_idle_tick_after_a_restore_runs():
    # Arrange
    restored = _state(last_checkpoint_id=CHECKPOINT, quiet_baseline_cost_usd=None)
    target, states, _ = _target(state=restored, reading=_reading(context_tokens=150_000, cost_usd=4.21))

    # Act
    _run(target)

    # Assert
    assert states.states[SESSION].quiet_baseline_cost_usd == 4.21


def test_should_ring_the_doorbell_again_and_then_open_one_problem_when_no_checkpoint_arrives():
    # Arrange
    bus, health = FakeBus(), FakeHealth()
    clock = Clock()
    waiting = _state(phase=CompactionPhase.CHECKPOINT_REQUESTED, written_at=NOW)
    target, states, _ = _target(state=waiting, bus=bus, health=health, clock=clock)

    # Act
    clock.advance(601)
    _run(target)
    clock.advance(601)
    _run(target)

    # Assert
    assert [command.message for command in bus.commands] == [checkpoint_message()]
    assert list(health.messages) == [f"compaction:{'po'}"]
    assert states.states[SESSION].phase is CompactionPhase.CHECKPOINT_REQUESTED


def test_should_type_the_focus_note_at_once_when_the_checkpoint_exists_and_the_session_is_idle():
    # Arrange
    tmux = FakeTmux()
    waiting = _state(phase=CompactionPhase.CHECKPOINT_REQUESTED)
    target, states, _ = _target(state=waiting, checkpoints=[_checkpoint()], tmux=tmux)

    # Act
    _run(target)

    # Assert: `/compact`, Tab for the command menu, the note, Enter
    note = compaction.focus_note(CHECKPOINT).removeprefix("/compact ")
    assert tmux.typed == [("@7", "/compact"), ("@7", " " + note)]
    assert tmux.keys_pressed == [("@7", "Tab")]
    assert tmux.enters == 1
    saved = states.states[SESSION]
    assert (saved.phase, saved.last_checkpoint_id) == (CompactionPhase.COMPACT_SENT, CHECKPOINT)


def test_should_type_the_focus_note_on_a_later_tick_when_the_gate_refused_the_first_one():
    # Arrange: the User typed a minute ago, so the first tick must not type.
    clock = Clock()
    tmux = FakeTmux(activity=NOW - timedelta(minutes=1))
    waiting = _state(phase=CompactionPhase.CHECKPOINT_REQUESTED)
    target, _, _ = _target(state=waiting, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)
    _run(target)
    refused = list(tmux.typed)

    # Act
    clock.advance(301)
    _run(target)

    # Assert
    assert refused == []
    assert tmux.typed[0] == ("@7", "/compact")
    assert tmux.enters == 1


def test_should_not_type_a_second_line_when_the_runner_restarts_during_a_compaction():
    # Arrange: this process typed nothing, but the state says that the line went out a minute ago.
    tmux = FakeTmux()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=1),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux)

    # Act
    _run(target)

    # Assert
    assert (tmux.typed, tmux.enters) == ([], 0)


def test_should_not_type_the_focus_note_when_the_session_became_busy_before_the_line_was_typed():
    # Arrange
    tmux = FakeTmux()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(status=SessionStatus.BUSY, state=sent, checkpoints=[_checkpoint()], tmux=tmux)

    # Act
    _run(target)

    # Assert
    assert (tmux.typed, tmux.enters) == ([], 0)


def test_should_keep_the_keys_shut_and_open_one_problem_when_the_typed_line_starts_nothing():
    # Arrange
    health = FakeHealth()
    clock = Clock()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], health=health, clock=clock)

    # Act
    _run(target)
    clock.advance(179)
    _run(target)
    early = list(health.messages)
    clock.advance(1)
    _run(target)

    # Assert
    assert early == []
    assert list(health.messages) == ["compaction:po"]


def test_should_remove_the_compaction_problem_when_the_compaction_finished_late():
    # Arrange
    health = FakeHealth()
    health.add("compaction:po", "po started no compaction within 180 s of the typed focus note", NOW)
    restored = _state(phase=CompactionPhase.RESTORE_SENT, last_checkpoint_id=CHECKPOINT)
    target, _, _ = _target(state=restored, health=health)

    # Act
    _run(target)

    # Assert
    assert list(health.messages) == []


def test_should_remove_the_compaction_problem_when_the_agent_runs_a_new_session():
    # Arrange
    health = FakeHealth()
    health.add("compaction:po", "po started no compaction within 180 s of the typed focus note", NOW)
    target, _, _ = _target(state=None, health=health)

    # Act
    _run(target)

    # Assert
    assert list(health.messages) == []


def test_should_keep_the_compaction_problem_when_the_same_session_goes_on():
    # Arrange
    health = FakeHealth()
    health.add("compaction:po", "po read no checkpoint within 5 minutes of two restore messages", NOW)
    target, _, _ = _target(state=_state(), health=health)

    # Act
    _run(target)

    # Assert
    assert list(health.messages) == ["compaction:po"]


def test_should_not_type_the_focus_note_when_the_user_typed_in_the_last_five_minutes():
    # Arrange
    clock = Clock()
    tmux = FakeTmux(activity=NOW - timedelta(minutes=1))
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)

    # Act
    clock.advance(31)
    _run(target)

    # Assert
    assert (tmux.typed, tmux.enters) == ([], 0)


def test_should_send_the_restore_message_when_the_session_start_report_moved_the_step():
    # Arrange
    bus = FakeBus()
    restored = _state(phase=CompactionPhase.RESTORE_SENT, last_checkpoint_id=CHECKPOINT)
    target, _, _ = _target(state=restored, bus=bus)

    # Act
    _run(target)

    # Assert
    [command] = bus.commands
    assert command.message == restore_message(CHECKPOINT, "po")


def test_should_name_no_checkpoint_when_the_compaction_had_none_to_restore_from():
    # Arrange
    bus = FakeBus()
    restored = _state(phase=CompactionPhase.RESTORE_SENT, last_checkpoint_id=None)
    target, _, _ = _target(state=restored, bus=bus)

    # Act
    _run(target)

    # Assert
    [command] = bus.commands
    assert command.message.startswith("This session was just compacted. Restore your state: read your")
    assert "checkpoint" not in command.message


def test_should_send_the_restore_message_once_more_then_open_one_problem_when_nothing_is_read():
    # Arrange
    bus, health = FakeBus(), FakeHealth()
    clock = Clock()
    restored = _state(phase=CompactionPhase.RESTORE_SENT, last_checkpoint_id=CHECKPOINT)
    target, states, _ = _target(state=restored, bus=bus, health=health, clock=clock)

    # Act
    _run(target)
    clock.advance(301)
    _run(target)
    clock.advance(301)
    _run(target)

    # Assert
    assert len(bus.commands) == 2
    assert list(health.messages) == ["compaction:po"]
    assert states.states[SESSION].phase is CompactionPhase.NORMAL


def test_should_write_checkpoint_due_when_a_busy_session_is_past_the_late_share():
    # Arrange
    target, states, _ = _target(status=SessionStatus.BUSY, reading=_reading())

    # Act
    _run(target)

    # Assert
    assert states.states[SESSION].checkpoint_due is True


def test_should_clear_checkpoint_due_when_the_checkpoint_arrives():
    # Arrange
    busy = _state(checkpoint_due=True, written_at=NOW)
    target, states, _ = _target(
        status=SessionStatus.BUSY, state=busy, reading=_reading(), checkpoints=[_checkpoint()]
    )

    # Act
    _run(target)

    # Assert
    assert states.states[SESSION].checkpoint_due is False


def test_should_wait_for_a_busy_session_to_go_idle_before_it_rings_the_doorbell():
    # Arrange
    bus = FakeBus()
    target, states, _ = _target(status=SessionStatus.BUSY, reading=_reading(), bus=bus)

    # Act
    _run(target)

    # Assert
    assert bus.commands == []
    assert states.states[SESSION].phase is CompactionPhase.NORMAL


def test_should_read_the_same_step_again_when_the_runner_restarts_with_the_saved_state():
    # Arrange
    bus = FakeBus()
    target, states, records = _target(reading=_reading(), bus=bus)
    _run(target)
    saved = states.states[SESSION]
    restarted = CompactSessionUseCase(
        FakeRegistry(
            [
                make_session(
                    "po",
                    Role.PO,
                    SESSION,
                    1001,
                    status=SessionStatus.IDLE,
                    profile=PROFILE,
                    started_at=STARTED,
                )
            ]
        ),
        FakeMeters([_reading()]),
        states,
        records,
        FakeSnapshots(),
        FakeHealth(),
        bus,
        FakeTmux(),
        Clock(),
    )

    # Act
    restarted.execute(CompactSessionRequest())

    # Assert
    assert saved.phase is CompactionPhase.CHECKPOINT_REQUESTED
    assert len(bus.commands) == 1


def test_should_not_expire_the_checkpoint_wait_when_the_mac_slept():
    # Arrange
    bus, health = FakeBus(), FakeHealth()
    clock = Clock(slept=601)
    waiting = _state(phase=CompactionPhase.CHECKPOINT_REQUESTED, written_at=NOW)
    target, _, _ = _target(state=waiting, bus=bus, health=health, clock=clock)

    # Act
    clock.advance(601)
    _run(target)

    # Assert
    assert bus.commands == []
    assert health.messages == {}


def test_should_leave_a_session_with_no_profile_alone():
    # Arrange
    bus = FakeBus()
    target, states, _ = _target(profile=None, reading=_reading(), bus=bus)

    # Act
    _run(target)

    # Assert
    assert bus.commands == []
    assert states.saves == []


def test_should_answer_no_line_when_the_ring_reached_no_rung():
    # Arrange
    bus = FakeBus(step=None)
    target, states, _ = _target(reading=_reading(), bus=bus)

    # Act
    _run(target)

    # Assert
    assert states.saves == []


def test_should_keep_the_step_of_one_session_when_its_meter_reading_does_not_read():
    # Arrange
    waiting = _state(phase=CompactionPhase.CHECKPOINT_REQUESTED, written_at=NOW - timedelta(minutes=2))
    target, states, _ = _target(state=waiting, reading=None)

    # Act
    _run(target)

    # Assert
    assert states.states[SESSION] == waiting


def test_should_use_the_share_of_the_state_when_a_late_tick_has_no_new_reading():
    # Arrange
    busy = _state(context_pct=91.4, written_at=NOW)
    target, states, _ = _target(status=SessionStatus.BUSY, state=busy, reading=None)

    # Act
    _run(target)

    # Assert
    assert states.states[SESSION].context_pct == 91.4


def test_should_count_the_session_and_no_more_when_the_tick_runs():
    # Arrange
    target, _, _ = _target(reading=_reading(context_tokens=1_000))

    # Act
    response = target.execute(CompactSessionRequest())

    # Assert
    assert response.checked == 1


def test_should_press_enter_again_when_the_typed_line_is_still_a_draft():
    # Arrange
    tmux = FakeTmux()
    clock = Clock()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)
    clock.advance(31)
    _run(target)

    # Act: the typed line stayed in the prompt, and two seconds have passed since the typing
    tmux.prompt = f"❯ {compaction.focus_note(CHECKPOINT)}"
    clock.advance(2)
    _run(target)

    # Assert: one Enter typed the line, one more submitted the draft
    assert tmux.enters == 2


def test_should_press_enter_no_more_than_twice_when_the_draft_stays():
    # Arrange
    tmux = FakeTmux()
    clock = Clock()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)
    clock.advance(31)
    _run(target)
    tmux.prompt = f"❯ {compaction.focus_note(CHECKPOINT)}"

    # Act
    for _ in range(3):
        clock.advance(2)
        _run(target)

    # Assert: the typing Enter plus the two bounded retries
    assert tmux.enters == 3


def test_should_not_press_enter_when_the_prompt_is_empty():
    # Arrange
    tmux = FakeTmux(prompt="❯ ")
    clock = Clock()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)
    clock.advance(31)
    _run(target)

    # Act
    clock.advance(2)
    _run(target)

    # Assert: only the Enter that sent the typed line
    assert tmux.enters == 1


def test_should_clear_an_old_focus_note_before_typing_the_next_one():
    # Arrange
    tmux = FakeTmux(prompt=f"❯ {compaction.focus_note(CHECKPOINT)}")
    clock = Clock()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)

    # Act
    clock.advance(31)
    _run(target)

    # Assert
    assert tmux.clears == 1
    assert tmux.typed[0] == ("@7", "/compact")


def test_should_not_clear_a_draft_that_is_not_a_focus_note():
    # Arrange
    tmux = FakeTmux(prompt="❯ the User's own draft")
    clock = Clock()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)

    # Act
    clock.advance(31)
    _run(target)

    # Assert
    assert tmux.clears == 0
    assert tmux.typed == []


class RowTmux(FakeTmux):
    """Ctrl-U removes the last wrapped row only, as Claude Code does."""

    def __init__(self, rows, **given):
        super().__init__(prompt="❯ " + "\n  ".join(rows), **given)

    def clear_line(self, window_id):
        self.clears += 1
        head, _, _ = self.prompt.rpartition("\n")
        self.prompt = head or "❯ "


def _note_rows(width=40):
    note = compaction.focus_note(CHECKPOINT)
    return [note[start : start + width] for start in range(0, len(note), width)]


def test_should_clear_every_row_when_the_old_focus_note_is_wrapped():
    # Arrange
    rows = _note_rows()
    tmux = RowTmux(rows)
    clock = Clock()
    sent = _state(
        phase=CompactionPhase.COMPACT_SENT,
        written_at=NOW - timedelta(minutes=3),
        last_checkpoint_id=CHECKPOINT,
    )
    target, _, _ = _target(state=sent, checkpoints=[_checkpoint()], tmux=tmux, clock=clock)

    # Act
    clock.advance(31)
    _run(target)

    # Assert
    assert tmux.clears == len(rows)
    assert tmux.typed[0] == ("@7", "/compact")


def test_should_not_press_ctrl_u_when_the_user_scrolls_the_pane():
    # Arrange
    tmux = RowTmux(_note_rows())
    entry = make_session("po", Role.PO, SESSION, 1, window_id="@7")
    target, _, _ = _target(checkpoints=[_checkpoint()], tmux=tmux)
    tmux.mode = True

    # Act
    target._clear_own_draft(entry)

    # Assert
    assert tmux.clears == 0
