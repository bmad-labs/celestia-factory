"""Story 9.19: an outcome marked on the session's registry entry (RD-14)."""

from datetime import UTC, datetime

from celestia.modules.sessions.usecases.fakes import FakeRegistry
from celestia.modules.sessions.usecases.note_turn_outcome_usecase import NoteTurnOutcomeUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller

DM = "delivery-manager"
SESSION = "7a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"
NOW = datetime(2026, 12, 6, 2, 42, tzinfo=UTC)


def test_should_mark_the_outcome_and_clear_the_blocks_when_a_write_answers():
    # Arrange
    registry = FakeRegistry([make_session(DM, Role.DELIVERY_MANAGER, SESSION, 501, turn_blocks=3)])
    target = NoteTurnOutcomeUseCase(registry, now=lambda: NOW)
    caller = Caller(DM, Role.DELIVERY_MANAGER, SESSION)

    # Act
    target.execute(caller, "agent.push")

    # Assert
    [saved] = registry.saved
    assert (saved.last_outcome_at, saved.turn_blocks) == (NOW, 0)
