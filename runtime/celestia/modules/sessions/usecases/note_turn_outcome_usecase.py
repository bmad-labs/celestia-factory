"""FR-34, RD-14: mark the session's newest outcome, so the next turn check allows the stop.

The transport calls this after a successful outcome method; it never raises into the answer.
"""

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.types.caller import Caller
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class NoteTurnOutcomeUseCase:
    """Set `last_outcome_at = now` and clear `turn_blocks` on the caller's registry entry."""

    def __init__(
        self,
        registry: RegistryRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._registry = registry
        self._now = now

    def execute(self, caller: Caller, method: str) -> None:
        try:
            entry = next(
                (session for session in self._registry.sessions() if session.session_id == caller.session_id),
                None,
            )
            if entry is None:
                return
            self._registry.save(replace(entry, last_outcome_at=self._now(), turn_blocks=0))
        except (FactoryError, OSError) as error:
            logger.warning("%s: %s was not marked as an outcome: %s", caller.agent_id, method, error)
