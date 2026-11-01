import logging

from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.repositories.compaction_state_repository import CompactionStateRepository
from celestia.shared.domain.rules import compaction

logger = logging.getLogger(__name__)


class NoteCheckpointDueUseCase:
    """`PostToolUse`: add the "checkpoint due" note while the session has no state checkpoint (D23).

    The runner writes `meter/<session_id>.state.json` each tick and this hook only reads it: the hot path
    makes no socket call, and a state file that does not read adds no note.
    """

    def __init__(self, states: CompactionStateRepository) -> None:
        self._states = states

    def execute(self, hook_input: dict) -> HookDecisionResponse:
        session_id = hook_input.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            return HookDecisionResponse.allow()
        try:
            state = self._states.read(session_id)
        except OSError as error:
            logger.warning("the compaction state did not read, no note: %r", error)
            return HookDecisionResponse.allow()
        if state is None or not state.checkpoint_due:
            return HookDecisionResponse.allow()
        return HookDecisionResponse.context(compaction.checkpoint_note(state.context_pct))
