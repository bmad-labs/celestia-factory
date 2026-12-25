import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.models.requests.compact_session_request import CompactSessionRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import (
    COMPACT_CLEAR_ROWS,
    COMPACT_REPORT_WAIT,
    COMPACT_SUBMIT_CHECK,
    COMPACT_SUBMIT_RETRIES,
    RESTORE_READ_WAIT,
)
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.compaction_state_repository import CompactionStateRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.meter_repository import MeterRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules import compaction
from celestia.shared.domain.rules.doorbell import (
    checkpoint_message,
    restore_message,
    restore_message_without_checkpoint,
)
from celestia.shared.domain.rules.prompt_draft import prompt_has_draft
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.send_keys_gate import may_type_keys
from celestia.shared.domain.rules.wake_policy import may_wake
from celestia.utils.factory_error import FactoryError

CONTROL = "control.json"
HANDOVER = "handover"
# One problem per Agent: the status line and the digest name the session that is stuck.
PROBLEM = "compaction"

logger = logging.getLogger(__name__)


class CompactSessionUseCase:
    """`tick`: move one session's active compaction to its next step (D23, Story 2.5).

    The step lives in `meter/<session_id>.state.json`, so a runner restart re-reads it and the tick sees
    the same step again. Every wait is awake time (`ClockApi.awake_since`), so a Mac sleep never expires
    a checkpoint wait or the restore window. The doorbell and the restore message ride the wake path
    (`WakeAgentCommand` with its own body). `/compact` is typed through the gated `send-keys`: a line on
    the messaging socket reaches the model as text, and Claude Code never runs it as a command.
    """

    def __init__(
        self,
        registry: RegistryRepository,
        meters: MeterRepository,
        states: CompactionStateRepository,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        health: HealthProblemRepository,
        bus: CommandBus,
        tmux: TmuxApi,
        clock: ClockApi,
    ) -> None:
        self._registry = registry
        self._meters = meters
        self._states = states
        self._records = records
        self._snapshots = snapshots
        self._health = health
        self._bus = bus
        self._tmux = tmux
        self._clock = clock
        # Pacing of one step, per session id. A restart loses it and repeats a send once; the step itself,
        # its phase and its clock are in the state file.
        self._rang_again: set[str] = set()
        self._keys_at: dict[str, datetime] = {}
        # A typed line that never left the prompt: when the last Enter went, and how many did.
        self._entered_at: dict[str, datetime] = {}
        self._entered: dict[str, int] = {}
        self._reported: set[str] = set()
        self._restore_at: dict[str, datetime] = {}
        self._restore_sends: dict[str, int] = {}

    def execute(self, request: CompactSessionRequest) -> TickResponse:
        readings = {reading.session_id: reading for reading in self._meters.readings()}
        entries = self._sessions()
        for entry in entries:
            try:
                self._advance(entry, readings.get(entry.session_id))
            except (FactoryError, OSError) as error:
                # One session never stops the tick; the next tick re-reads its step.
                logger.warning("%s: the compaction step waits for the next tick: %r", entry.agent_id, error)
        return TickResponse(checked=len(entries))

    def _advance(self, entry: Session, reading: MeterReading | None) -> None:
        profile = entry.profile
        if profile is None:
            return
        now = self._clock.now()
        state = self._states.read(entry.session_id)
        if state is None:
            # A new session: a problem about the Agent's earlier session has no step left that ends it.
            self._clear_problem(entry)
            state = CompactionState(
                session_id=entry.session_id,
                phase=CompactionPhase.NORMAL,
                checkpoint_due=False,
                written_at=now,
            )
        step = self._step(entry, state, reading, profile, now)
        if step != state:
            self._states.save(step)

    def _step(
        self,
        entry: Session,
        state: CompactionState,
        reading: MeterReading | None,
        profile: Profile,
        now: datetime,
    ) -> CompactionState:
        if state.phase is CompactionPhase.CHECKPOINT_REQUESTED:
            return self._await_checkpoint(entry, state, profile, now)
        if state.phase is CompactionPhase.COMPACT_SENT:
            return self._await_pre_compact(entry, state, now)
        if state.phase is CompactionPhase.RESTORE_SENT:
            return self._await_restore(entry, state, now)
        return self._normal(entry, state, reading, profile, now)

    def _normal(
        self,
        entry: Session,
        state: CompactionState,
        reading: MeterReading | None,
        profile: Profile,
        now: datetime,
    ) -> CompactionState:
        """Evaluate the triggers; a busy session only learns that a checkpoint is due (D27)."""
        share = self._share(reading, profile)
        checkpoint = self._checkpoint(entry, state)
        if entry.status is not SessionStatus.IDLE:
            # The idle clock has not started: the next idle tick measures from this one.
            return replace(
                state,
                checkpoint_due=compaction.checkpoint_due(share, profile) and checkpoint is None,
                context_pct=self._percent(share, state.context_pct),
                written_at=now,
            )
        if state.last_checkpoint_id is not None and state.quiet_baseline_cost_usd is None:
            return self._save_baseline(state, reading, now)
        tokens = reading.context_tokens if reading is not None else None
        cost_usd = reading.cost_usd if reading is not None else None
        idle_seconds = self._clock.awake_since(state.written_at).total_seconds
        triggered = compaction.context_due(tokens, profile) or compaction.idle_due(
            idle_seconds, tokens, cost_usd, state.quiet_baseline_cost_usd, profile
        )
        if not triggered:
            return replace(
                state,
                checkpoint_due=False,
                context_pct=self._percent(share, state.context_pct),
            )
        if checkpoint is not None:
            return self._send_compact(entry, state, checkpoint, share, now)
        return self._ring_checkpoint(entry, state, share, now)

    def _save_baseline(
        self, state: CompactionState, reading: MeterReading | None, now: datetime
    ) -> CompactionState:
        """The first idle tick after a restore: this cost is the quiet baseline (D27).

        A session that goes idle with no new turn keeps its context, and the idle trigger stays shut
        until the meter cost rises above this value.
        """
        if reading is None:
            return state
        return replace(
            state,
            checkpoint_due=False,
            quiet_baseline_cost_usd=reading.cost_usd,
            written_at=now,
        )

    def _ring_checkpoint(
        self, entry: Session, state: CompactionState, share: float | None, now: datetime
    ) -> CompactionState:
        if not self._wake(entry, checkpoint_message()):
            return state
        logger.info("%s: the checkpoint doorbell rang for %s %% of its window", entry.agent_id, share)
        return replace(
            state,
            phase=CompactionPhase.CHECKPOINT_REQUESTED,
            checkpoint_due=False,
            context_pct=self._percent(share, state.context_pct),
            written_at=now,
        )

    def _send_compact(
        self,
        entry: Session,
        state: CompactionState,
        checkpoint: Record,
        share: float | None,
        now: datetime,
    ) -> CompactionState:
        """Step 2: type `/compact <focus note>`; a line the gate refuses is typed on a later tick."""
        self._keys_at.pop(entry.session_id, None)
        self._entered_at.pop(entry.session_id, None)
        self._entered.pop(entry.session_id, None)
        self._reported.discard(f"keys:{entry.session_id}")
        self._reported.discard(f"checkpoint:{entry.session_id}")
        self._restore_at.pop(entry.session_id, None)
        self._restore_sends.pop(entry.session_id, None)
        self._clear_problem(entry)
        self._type_note(entry, checkpoint.id, now)
        return replace(
            state,
            phase=CompactionPhase.COMPACT_SENT,
            checkpoint_due=False,
            context_pct=self._percent(share, state.context_pct),
            last_checkpoint_id=checkpoint.id,
            written_at=now,
        )

    def _type_note(self, entry: Session, checkpoint_id: str, now: datetime) -> None:
        if self._type_keys(entry, compaction.focus_note(checkpoint_id), now):
            self._keys_at[entry.session_id] = now
            self._entered_at[entry.session_id] = now

    def _await_checkpoint(
        self, entry: Session, state: CompactionState, profile: Profile, now: datetime
    ) -> CompactionState:
        """Step 1: wait for the checkpoint; then one more doorbell, then a health problem."""
        checkpoint = self._checkpoint(entry, state)
        if checkpoint is not None:
            if entry.status is SessionStatus.IDLE:
                return self._send_compact(entry, state, checkpoint, None, now)
            return state
        wait = profile.checkpoint_wait_min * 60
        waited = self._clock.awake_since(state.written_at).total_seconds
        if waited < wait:
            return state
        if waited < 2 * wait:
            if entry.session_id not in self._rang_again:
                self._rang_again.add(entry.session_id)
                self._wake(entry, checkpoint_message())
            return state
        if f"checkpoint:{entry.session_id}" not in self._reported:
            self._reported.add(f"checkpoint:{entry.session_id}")
            self._problem(
                entry,
                f"{entry.agent_id} wrote no state checkpoint within "
                f"{2 * profile.checkpoint_wait_min} minutes; the runner did not compact it",
                now,
            )
        return state

    def _await_pre_compact(self, entry: Session, state: CompactionState, now: datetime) -> CompactionState:
        """Step 2, second half: a line not typed yet is typed; one that started no compaction is reported."""
        if f"keys:{entry.session_id}" in self._reported:
            return state
        typed_at = self._keys_at.get(entry.session_id)
        if typed_at is None:
            if self._clock.awake_since(state.written_at).total_seconds < COMPACT_REPORT_WAIT.total_seconds():
                # After a runner restart the line can be typed already, and its compaction still runs.
                return state
            if state.last_checkpoint_id is not None and entry.status is SessionStatus.IDLE:
                self._type_note(entry, state.last_checkpoint_id, now)
            return state
        if self._still_a_draft(entry, typed_at, now):
            return state
        if self._clock.awake_since(typed_at).total_seconds < COMPACT_REPORT_WAIT.total_seconds():
            return state
        self._reported.add(f"keys:{entry.session_id}")
        self._problem(
            entry,
            f"{entry.agent_id} started no compaction within "
            f"{int(COMPACT_REPORT_WAIT.total_seconds())} s of the typed focus note",
            now,
        )
        return state

    def _await_restore(self, entry: Session, state: CompactionState, now: datetime) -> CompactionState:
        """Step 4: the restore message, once more after the wait, then a health problem."""
        sends = self._restore_sends.get(entry.session_id, 0)
        sent_at = self._restore_at.get(entry.session_id)
        if sent_at is None:
            # The compaction is done, so a report that it did not start is wrong now.
            self._clear_problem(entry)
            if self._wake(entry, self._restore_body(entry, state)):
                self._restore_sends[entry.session_id] = 1
                self._restore_at[entry.session_id] = now
            return state
        if self._clock.awake_since(sent_at).total_seconds < RESTORE_READ_WAIT.total_seconds():
            return state
        if sends == 1:
            if self._wake(entry, self._restore_body(entry, state)):
                self._restore_sends[entry.session_id] = 2
                self._restore_at[entry.session_id] = now
            return state
        self._problem(
            entry,
            f"{entry.agent_id} read no checkpoint within "
            f"{int(RESTORE_READ_WAIT.total_seconds() // 60)} minutes of two restore messages",
            now,
        )
        self._restore_sends.pop(entry.session_id, None)
        self._restore_at.pop(entry.session_id, None)
        return replace(state, phase=CompactionPhase.NORMAL, checkpoint_due=False, written_at=now)

    def _restore_body(self, entry: Session, state: CompactionState) -> str:
        """`compaction.md`: name the checkpoint when there is one, else the Diary and the Handover Note."""
        if state.last_checkpoint_id is not None:
            return restore_message(state.last_checkpoint_id, entry.agent_id)
        return restore_message_without_checkpoint(entry.agent_id)

    def _checkpoint(self, entry: Session, state: CompactionState) -> Record | None:
        path = record_source(HANDOVER, agent_id=entry.agent_id)
        if path is None:
            return None
        return compaction.latest_checkpoint(
            self._records.records(path), entry.started_at, state.last_checkpoint_id
        )

    def _share(self, reading: MeterReading | None, profile: Profile) -> float | None:
        if reading is None or reading.context_tokens is None:
            return None
        return compaction.context_pct(reading.context_tokens, profile.autocompact_window)

    def _percent(self, share: float | None, previous: float) -> float:
        return previous if share is None else share

    def _wake(self, entry: Session, message: str) -> bool:
        """Send one line of this step through the wake path; False when no rung took it."""
        try:
            presenter = self._bus.execute(WakeAgentCommand(entry.agent_id, message=message))
        except FactoryError as error:
            logger.warning("%s: the line reached no rung: %s", entry.agent_id, error.message)
            return False
        return presenter.step is not None

    def _type_compact(self, entry: Session, text: str) -> None:
        """Type `/compact`, Tab (the command menu), the note, Enter.

        Claude Code needs the Tab: typing the whole line and pressing Enter leaves it in the prompt as a
        draft, which is exactly what TC-2.5-10 observed.
        """
        if text == compaction.COMPACT_COMMAND:
            self._tmux.type_text(entry.window_id, compaction.COMPACT_COMMAND)
            self._tmux.press_enter(entry.window_id)
            return
        note = text.removeprefix(compaction.COMPACT_COMMAND + " ")
        self._clear_own_draft(entry)
        self._tmux.type_text(entry.window_id, compaction.COMPACT_COMMAND)
        self._tmux.press_key(entry.window_id, "Tab")
        self._tmux.type_text(entry.window_id, " " + note)
        self._tmux.press_enter(entry.window_id)

    def _clear_own_draft(self, entry: Session) -> None:
        """Clear a `/compact` line a failed submit left behind; never touch the User's own text.

        Ctrl-U scrolls a pane in copy mode, so such a pane is left alone.
        """
        try:
            if self._tmux.pane_in_mode(entry.window_id):
                return
            if not compaction.shows_focus_note(self._tmux.prompt_text(entry.window_id)):
                return
            logger.info("%s: an old focus note was still in the prompt; it is cleared", entry.agent_id)
            for _ in range(COMPACT_CLEAR_ROWS):
                self._tmux.clear_line(entry.window_id)
                if not prompt_has_draft(self._tmux.prompt_text(entry.window_id)):
                    return
        except FactoryError, OSError:
            return

    def _still_a_draft(self, entry: Session, typed_at: datetime, now: datetime) -> bool:
        """Press Enter again when the typed `/compact` line is still sitting in the prompt.

        A first Enter can land while the session is still settling, and then the text stays a draft
        forever. Bounded: two more Enters, each after a short pause, and only while the
        prompt still holds the note and nothing else; an empty prompt never gets one.
        """
        entered_at = self._entered_at.get(entry.session_id, typed_at)
        if self._clock.awake_since(entered_at).total_seconds < COMPACT_SUBMIT_CHECK.total_seconds():
            return False
        if self._entered.get(entry.session_id, 0) >= COMPACT_SUBMIT_RETRIES:
            return False
        try:
            prompt = self._tmux.prompt_text(entry.window_id)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the prompt did not read: %r", entry.agent_id, error)
            return False
        if not compaction.shows_focus_note(prompt):
            return False
        try:
            self._tmux.press_enter(entry.window_id)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the Enter did not land: %r", entry.agent_id, error)
            return False
        self._entered[entry.session_id] = self._entered.get(entry.session_id, 0) + 1
        self._entered_at[entry.session_id] = now
        logger.info("%s: the typed focus note was still a draft; Enter sent again", entry.agent_id)
        return True

    def _type_keys(self, entry: Session, text: str, now: datetime) -> bool:
        """The gated `send-keys`, with the four gates a wake uses."""
        control = self._control()
        if not may_wake(control.paused, []):
            return False
        # A `/compact` line a failed submit left behind is ours: clear it before the gate reads it, or
        # the gate would refuse to type for the rest of the session.
        self._clear_own_draft(entry)
        try:
            allowed = may_type_keys(
                control,
                entry.agent_id,
                now,
                self._tmux.last_client_activity(),
                self._tmux.pane_in_mode(entry.window_id),
                self._tmux.prompt_text(entry.window_id),
            )
            if not allowed:
                return False
            self._type_compact(entry, text)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the keys were not sent: %r", entry.agent_id, error)
            return False
        return True

    def _control(self) -> ControlState:
        """The User's switches; a `control.json` that does not read holds and pauses nothing."""
        try:
            return ControlState.from_document(self._snapshots.read(CONTROL))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the Factory counts as running: %r", CONTROL, error)
            return ControlState()

    def _problem(self, entry: Session, message: str, now: datetime) -> None:
        self._write(lambda: self._health.add(f"{PROBLEM}:{entry.agent_id}", message, now))

    def _clear_problem(self, entry: Session) -> None:
        self._write(lambda: self._health.remove(f"{PROBLEM}:{entry.agent_id}"))

    def _write(self, write: Callable[[], None]) -> None:
        try:
            write()
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)

    def _sessions(self) -> list[Session]:
        try:
            return self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, no compaction step runs: %s", error)
            return []
