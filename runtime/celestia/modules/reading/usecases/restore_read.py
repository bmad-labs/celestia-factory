from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.repositories.compaction_state_repository import CompactionStateRepository
from celestia.shared.domain.rules import compaction
from celestia.shared.domain.types.caller import Caller


class RestoreRead:
    """The checkpoint read of a session that restores its state: its phase goes back to `normal` (D23).

    The runner sees the read, because the call came through its socket. An Agent can read its checkpoint by
    id, or as the newest Handover Note of its boot read order, so both commands report here.
    """

    def __init__(
        self, states: CompactionStateRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._states = states
        self._now = now

    def note(self, records: Iterable[Record], caller: Caller) -> None:
        served = {record.id for record in records if record.kind == compaction.KIND}
        if not served or not caller.session_id:
            return
        state = self._states.read(caller.session_id)
        if state is None or state.phase is not CompactionPhase.RESTORE_SENT:
            return
        if state.last_checkpoint_id not in served:
            return
        self._states.save(
            replace(state, phase=CompactionPhase.NORMAL, checkpoint_due=False, written_at=self._now())
        )
